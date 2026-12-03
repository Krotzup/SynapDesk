"""Aplicación local real y aislada. No habilita app.aplicacion ni producción.

python -m herramientas.ingreso_local.demo --frontend RUTA --reporte RUTA
Agregar --browser-driver RUTA para ejecutar la comprobación de navegador.
Sin driver mantiene la aplicación abierta hasta Enter y conserva credenciales
de prueba solo en un archivo privado temporal, nunca en la salida.
"""
import argparse
import base64
from contextlib import ExitStack, contextmanager
import hashlib
import http.client
import json
import os
from pathlib import Path
import secrets
import shutil
import ssl
import subprocess
import sys
from time import monotonic, sleep
from uuid import UUID, uuid4

from dotenv import dotenv_values
from pydantic import SecretBytes, SecretStr
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from app.api.cookies_auth import preparar_perfil
from app.configuracion import Configuracion
from app.persistencia.entornos import seleccionar_configuracion_bd
from app.persistencia.modelos import Sesion, Usuario, Ticket, EventoAutenticacion
from app.persistencia.modelos.recomendacion import Recomendacion, RevisionRecomendacion
from app.seguridad.contrasenas import ServicioContrasenas
from app.seguridad.transacciones import transaccion_seguridad
from app.tickets.esquemas import TicketCreate
from app.tickets.repositorio import RepositorioTickets
from herramientas.arnes_http_seguro.infraestructura import (
    BACKEND, base_propia, borrar_temporal, certificados, detener, listener, puerto_libre,
)
from herramientas.ingreso_local.aplicacion import crear_aplicacion_local
from herramientas.ingreso_local.evidencia import VerificadorIngresoLocal
from herramientas.ingreso_local.rag_ensayo import preparar_rag
from pruebas.intermediario_auxiliar import credencial, politica
from pruebas.login_auxiliar import configuracion_login


def escribir(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    path.chmod(0o600)


def version_checkout(carpeta: Path) -> dict[str, str | bool | None]:
    """Registra el commit y si hay cambios sin copiar las rutas ni el diff."""
    git = ["git", "--no-optional-locks", "-C", str(carpeta)]
    try:
        commit = subprocess.run(
            [*git, "rev-parse", "--verify", "HEAD"], capture_output=True, timeout=5, check=True,
        ).stdout.decode("ascii").strip()
    except (OSError, subprocess.SubprocessError):
        return {"commit": None, "dirty": None}
    try:
        estado = subprocess.run(
            [*git, "status", "--porcelain", "--untracked-files=normal"],
            capture_output=True, timeout=5, check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return {"commit": commit, "dirty": None}
    return {"commit": commit, "dirty": bool(estado)}


def responder_checkpoint(path, value):
    # Edge sondea este archivo. Publicarlo después de cerrar la escritura evita
    # que lea JSON vacío o parcial entre truncado y flush, también en Windows.
    temporal = path.with_name(path.name + ".new")
    escribir(temporal, value)
    limite = monotonic() + 2
    while True:
        try:
            temporal.replace(path)
            return
        except PermissionError:
            if monotonic() >= limite:
                raise
            sleep(.01)


def comprobar_punto_sql(motor, solicitud, cuentas, evidencia):
    """Solo el supervisor del ensayo accede a SQL; Edge no recibe credenciales BD."""
    cuenta = next(c for c in cuentas if c["role"] == solicitud["role"])
    fase = solicitud["phase"]
    with Session(motor) as db:
        fila = db.get(Ticket, UUID(solicitud["ticketId"]))
        assert fila is not None and str(fila.creado_por_id) == cuenta["id"]
        assert fila.titulo == solicitud["title"] and fila.descripcion == solicitud["description"]
        assert fila.estado == solicitud["status"]
        assert db.scalar(select(func.count(Ticket.id)).where(Ticket.titulo == fila.titulo)) == 1
        evidencia.setdefault("sql_checkpoints", []).append(dict(role=cuenta["role"], phase=fase,
            ticket_id=str(fila.id), status=fila.estado, unique_row=True))
        if fase == "logged_out":
            sesiones = list(db.scalars(select(Sesion).where(Sesion.usuario_id == UUID(cuenta["id"]))))
            assert len(sesiones) == 1 and sesiones[0].revocada_en is not None
            evidencia["sql_checkpoints"][-1]["session_revoked"] = True
        elif fase == "revoke":
            db.execute(update(Sesion).where(Sesion.usuario_id == UUID(cuenta["id"])).values(
                revocada_en=func.clock_timestamp(), motivo_revocacion="individual"))
            db.commit()
        elif fase == "deactivate":
            db.execute(update(Usuario).where(Usuario.id == UUID(cuenta["id"])).values(activo=False))
            db.commit()
        elif fase == "recommendation_accepted":
            recomendacion = db.scalar(select(Recomendacion).where(Recomendacion.ticket_id == fila.id))
            assert recomendacion is not None and recomendacion.estado == "accepted"
            revision = db.scalar(select(RevisionRecomendacion).where(
                RevisionRecomendacion.recomendacion_id == recomendacion.id))
            assert revision is not None and revision.decision == "accepted"
            assert revision.revisor_id == UUID(cuenta["id"]) and fila.estado == "open"
            evidencia["sql_checkpoints"][-1]["recommendation_accepted"] = True
        elif fase == "recommendation_abstained":
            assert db.scalar(select(func.count(Recomendacion.id)).where(Recomendacion.ticket_id == fila.id)) == 0
            assert fila.estado == "open"
            evidencia["sql_checkpoints"][-1]["recommendation_count"] = 0
        else:
            assert fase in {"created", "updated", "reloaded", "negative_unchanged"}


@contextmanager
def next_local(frontend, carpeta, control, evidencia, ocultos):
    node = shutil.which("node")
    if not node or not (frontend / "node_modules/next/package.json").is_file():
        raise ValueError("Next y Node deben estar instalados en la copia de integración.")
    if (frontend / "src/lib/backend-proxy.ts").read_text(encoding="utf-8").find("part.trim()") >= 0:
        raise ValueError("El transporte todavía normaliza cookies: usar la corrección estricta.")
    rutas = ["src/lib/backend-proxy.ts", "src/lib/api.ts", "src/lib/csrf.ts",
        "src/lib/transport/client.ts", "src/lib/transport/server.ts", "src/services/auth.ts",
        "src/services/tickets.ts", "src/app/api/v1/[...path]/route.ts",
        "src/app/api/local/csrf/route.ts", "src/components/auth/LoginForm.tsx",
        "src/components/tickets/TicketStatusControl.tsx", "src/app/(dashboard)/layout.tsx",
        "src/app/(dashboard)/tickets/page.tsx", "src/app/(dashboard)/tickets/[id]/page.tsx",
        "src/app/(dashboard)/inicio/page.tsx", "tests/proxy/rag-result.mjs", "src/app/api/v1/search/route.ts", "src/lib/server/search-proxy.ts",
        "src/components/search/SearchResults.tsx"]
    evidencia["frontend_sources"] = [dict(path=p, sha256=hashlib.sha256((frontend / p).read_bytes()).hexdigest()) for p in rutas]
    archivo = carpeta / "next-control.json"
    escribir(archivo, dict(control, repo=str(frontend.parent), project=str(frontend)))
    env = os.environ.copy()
    for nombre in ("NODE_TLS_REJECT_UNAUTHORIZED", "NODE_OPTIONS", "NODE_EXTRA_CA_CERTS"):
        env.pop(nombre, None)
    env.update(NODE_PATH=str(frontend / "node_modules"), NEXT_TELEMETRY_DISABLED="1",
        NEXT_PUBLIC_USE_MOCKS="false", NEXT_PUBLIC_TRUSTED_LOCAL_INGRESS="true",
        AUTH_COOKIE_PROFILE="local", SEARCH_PUBLIC_ORIGIN=f"http://127.0.0.1:{control['port']}",
        SEARCH_SESSION_COOKIE_NAME="synapdesk_session_dev", BACKEND_INTERNAL_URL=control["backend"],
        BACKEND_SERVICE_CREDENTIAL=control["credential"], NODE_EXTRA_CA_CERTS=str(carpeta / "ca.pem"))
    with (carpeta / "next.log").open("wb") as salida:
        proceso = subprocess.Popen([node, str(Path(__file__).with_name("servidor_next.mjs")), str(archivo)],
            cwd=frontend, env=env, stdout=salida, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        try:
            limite = monotonic() + 60
            listo = False
            while proceso.poll() is None and monotonic() < limite:
                cliente = http.client.HTTPConnection("127.0.0.1", control["port"], timeout=2)
                try:
                    cliente.request("GET", "/_mvp04/ready")
                    response = cliente.getresponse()
                    listo = response.status == 200 and json.loads(response.read()).get("harness") == control["identity"]
                    if listo:
                        break
                except (OSError, ValueError, http.client.HTTPException):
                    pass
                finally:
                    cliente.close()
                sleep(.1)
            if not listo:
                raise RuntimeError("No inició la aplicación Next local.")
            yield env
        finally:
            detener(proceso)
            evidencia["next_stopped"] = proceso.poll() is not None
            salida.flush()
            logs = (carpeta / "next.log").read_text(encoding="utf-8", errors="replace")
            evidencia["next_logs_without_secrets"] = not any(s and s in logs for s in ocultos)
            evidencia["next_diagnostics"] = [line for line in logs.splitlines()
                if line.startswith(("MVP04_", "LOCAL_BRIDGE_"))]
            assert evidencia["next_logs_without_secrets"], "Secreto en registro Next."


def ejecutar(frontend: Path, reporte: Path, driver: Path | None, *, rag: bool = False,
             rag_fixture: str | None = None, rag_expect: str = "draft", search: bool = False,
             search_fixture: bool = False, classifier: bool = False, documents: bool = False):
    if documents and (search or rag):
        raise ValueError("Ensaya la carga de documentos por separado de la búsqueda y RAG.")
    if search_fixture and (not search or rag):
        raise ValueError("El fixture de búsqueda requiere --search y no se combina con --rag.")
    if (rag_fixture is not None and (not rag or rag_fixture not in {"draft", "abstention"})
            or rag_expect not in {"draft", "abstention", "either"}):
        raise ValueError("Opciones del ensayo RAG inválidas.")
    if reporte.exists():
        raise ValueError("El reporte ya existe; conservar evidencia anterior.")
    if driver is not None and not driver.is_file():
        raise ValueError("El driver de navegador no existe o no es un archivo.")
    evidencia = dict(
        checkouts={"backend": version_checkout(BACKEND), "frontend": version_checkout(frontend)},
        production_enabled=False,
        browser_verified=False, rag_enabled=rag, search_requested=search,
        classifier_enabled=classifier, documents_enabled=documents,
        search_mode="fixture" if search_fixture or rag_fixture else "live" if search or rag else "disabled")
    carpeta = BACKEND / (".arnes-auth07d2-" + uuid4().hex)
    carpeta.mkdir()
    fuentes = [BACKEND / p for p in (
        "app/api/adaptadores_auth.py", "app/api/adaptadores_tickets.py",
        "app/tickets/servicio.py", "app/tickets/repositorio.py",
        "herramientas/ingreso_local/aplicacion.py", "herramientas/ingreso_local/evidencia.py",
        "herramientas/ingreso_local/protocolo.mjs", "herramientas/ingreso_local/servidor_next.mjs",
        "herramientas/ingreso_local/demo.py", "herramientas/ingreso_local/rag_ensayo.py",
        "app/api/recomendaciones.py", "app/recomendaciones/generacion.py", "app/api/busqueda.py",
        "app/recuperacion/acceso.py")]
    evidencia["backend_sources"] = [dict(path=str(p.relative_to(BACKEND.parent)).replace("\\", "/"),
        sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in fuentes]
    if driver is not None:
        evidencia["browser_driver_sha256"] = hashlib.sha256(driver.read_bytes()).hexdigest()
    ocultos = []
    recursos = ExitStack()
    try:
        certificados(carpeta)
        with base_propia(carpeta, evidencia) as (motor, nombre):
            with motor.connect() as db:
                evidencia["pgvector"] = db.scalar(text("SELECT extversion FROM pg_extension WHERE extname='vector'"))
                assert evidencia["pgvector"] == "0.8.6"
                assert 170000 <= int(evidencia["database"]["version"]) < 180000
            puerto = puerto_libre()
            origen = f"http://127.0.0.1:{puerto}"
            servicio, clave = credencial(), SecretBytes(secrets.token_bytes(32))
            audiencia = uuid4().hex
            datos = seleccionar_configuracion_bd("testing").model_dump()
            privada = Configuracion().model_dump()
            datos.update({k: v for k, v in configuracion_login().model_dump().items() if k.startswith("auth_")})
            datos.update({k: privada[k] for k in (
                "classifier_model_path", "classifier_model_sha256", "classifier_category_mapping",
                "classifier_area_mapping", "search_relevance_profile", "search_session_cookie_name",
                "synapdesk_semantic_database_url", "gemini_api_key", "rag_timeout_seconds",
                "rag_max_context_chunks", "rag_external_data_approved",
            )})
            datos.update(postgres_db=nombre, auth_intermediario=politica([servicio]),
                auth_origenes_permitidos=[origen], auth_proxies_autorizados=["127.0.0.1/32"],
                auth_cookie_profile="local", rag_enabled=rag, search_enabled=search or rag,
                classifier_enabled=classifier, documents_enabled=documents,
                application_public_origin=origen,
                rag_public_origin=origen if rag else None)
            if rag_fixture:
                datos.update(gemini_api_key=SecretStr("proveedor-sintetico-sin-egress"),
                             rag_external_data_approved=True)
            if classifier or documents or rag or (search and not search_fixture):
                sys.path.insert(0, str(BACKEND.parent))
                recursos.callback(sys.path.pop, 0)
            if documents:
                import psycopg
                from ml.semantic_retrieval.repository import init_schema

                evidencia["documents_database"] = {}
                motor_documentos, _ = recursos.enter_context(base_propia(carpeta, evidencia["documents_database"]))
                url_documentos = motor_documentos.url.set(drivername="postgresql").render_as_string(hide_password=False)
                with psycopg.connect(url_documentos, connect_timeout=5) as conexion:
                    init_schema(conexion)
                datos["synapdesk_semantic_database_url"] = SecretStr(url_documentos)
            config = Configuracion(_env_file=None, **datos)
            assert config.app_env == "testing"
            if rag and (not config.search_enabled or not config.gemini_api_key or
                        not config.rag_external_data_approved):
                raise ValueError("El ensayo RAG requiere recuperación, Gemini y aprobación de datos explícitos.")
            evidencia["app_env"] = config.app_env
            perfil = preparar_perfil(config, origen_publico=origen,
                nombre_sesion="synapdesk_session_dev", nombre_contexto="synapdesk_csrf_context_dev")
            verificador = VerificadorIngresoLocal(config, clave, audiencia, ventana_segundos=30, capacidad_nonces=2048)
            if rag:
                recuperacion = recursos.enter_context(preparar_rag(config, rag_fixture, evidencia))
            elif search_fixture:
                from herramientas.ingreso_local.rag_ensayo import RecuperacionSintetica
                recuperacion = RecuperacionSintetica()
                evidencia["search_mode"] = "fixture"
            elif search:
                from app.recuperacion.servicio import ServicioRecuperacion
                recuperacion = ServicioRecuperacion(config)
                evidencia["search_mode"] = "live"
            else:
                recuperacion = None
            app = crear_aplicacion_local(config, motor, perfil, verificador, capacidad_argon2=1,
                max_cuerpo_bytes=65536, recuperacion=recuperacion)
            if classifier and app.state.clasificacion is None:
                raise ValueError("No se cargó el clasificador. Comprueba el artefacto, su SHA-256 y las dependencias.")
            cuentas, tickets = [], []
            with Session(motor) as db, transaccion_seguridad(db):
                for rol in ("agent", "admin"):
                    password = secrets.token_urlsafe(32)
                    usuario = Usuario(nombre="Operador de demostración " + rol, correo=f"{uuid4()}@example.invalid",
                        hash_contrasena=ServicioContrasenas(config).generar_hash(password), rol=rol, activo=True)
                    db.add(usuario); db.flush()
                    cuentas.append(dict(id=str(usuario.id), email=usuario.correo, password=password, role=rol))
                    ocultos.extend([password, usuario.hash_contrasena])
                    # Datos iniciales propios; no crean sesiones ni simulan una operación HTTP.
                    for indice in range(6):
                        ticket = RepositorioTickets(db).crear(TicketCreate(
                            title=f"Solicitud persistida de {rol} {indice + 1}",
                            description="Registro real PostgreSQL para verificar listado paginado y detalle desde el navegador."), creador_id=usuario.id)
                        tickets.append(dict(id=str(ticket.id), title=ticket.title, description=ticket.description))
            with motor.connect() as db:
                assert db.scalar(select(func.count(Sesion.id))) == 0
                assert set(map(str, db.scalars(select(Ticket.id)))) == {t["id"] for t in tickets}
            ocultos.extend([servicio.get_secret_value(), clave.get_secret_value().hex(),
                base64.urlsafe_b64encode(clave.get_secret_value()).decode().rstrip("=")])
            evidencia["seed_committed_before_browser"] = True
            with listener(app, carpeta, evidencia) as privado:
                cliente_tls = http.client.HTTPSConnection("localhost", privado,
                    context=ssl.create_default_context(cafile=str(carpeta / "ca.pem")), timeout=15)
                try:
                    cliente_tls.request("GET", "/api/v1/auth/me", headers={
                        "Authorization": "Bearer " + secrets.token_urlsafe(32)})
                    respuesta = cliente_tls.getresponse()
                    assert respuesta.status == 503
                    assert json.loads(respuesta.read())["error"]["code"] == "SERVICE_UNAVAILABLE"
                    evidencia["sec01b_invalid_rejected_over_tls"] = True
                finally:
                    cliente_tls.close()
                control = dict(appEnv="testing", database=nombre, backend=f"https://localhost:{privado}",
                    port=puerto, identity=uuid4().hex, audience=audiencia,
                    ingressKey=base64.urlsafe_b64encode(clave.get_secret_value()).decode().rstrip("="),
                    credential=servicio.get_secret_value())
                privado_browser = carpeta / "browser-input.json"
                escribir(privado_browser, dict(origin=origen, accounts=cuentas, tickets=tickets,
                    classifierEnabled=classifier, documentsEnabled=documents,
                    ragEnabled=rag, searchEnabled=recuperacion is not None, searchMode="fixture" if search_fixture or rag_fixture else "live",
                    ragMode="fixture" if rag_fixture else "live",
                    ragExpectedOutcome=rag_fixture or rag_expect,
                    backend=control["backend"], ca=str(carpeta / "ca.pem"), output=str(carpeta / "browser-result.json"),
                    privateCookies=str(carpeta / "cookies-private.json"),
                    checkpointRequest=str(carpeta / "checkpoint-request.json"),
                    checkpointReply=str(carpeta / "checkpoint-reply.json"),
                    screenshotBase=str(reporte.with_suffix(""))))
                with next_local(frontend, carpeta, control, evidencia, ocultos) as env:
                    if driver is None:
                        print(json.dumps(dict(url=origen + "/login", private_credentials_file=str(privado_browser))))
                        input("Enter para cerrar solo los recursos de esta demostración: ")
                    else:
                        with (carpeta / "driver-private.log").open("wb") as log:
                            run = subprocess.Popen([shutil.which("node"), str(driver), str(privado_browser)],
                                cwd=frontend, env=env, stdout=log, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
                            try:
                                limite, procesado = monotonic() + 480, 0
                                while run.poll() is None:
                                    assert monotonic() < limite, "Agotado el plazo del navegador."
                                    # Un archivo por secuencia: ningún proceso reemplaza
                                    # un archivo que el otro pueda tener abierto en Windows.
                                    punto = carpeta / f"checkpoint-request.json.{procesado + 1}"
                                    if punto.exists():
                                        try:
                                            pedido = json.loads(punto.read_text(encoding="utf-8"))
                                        except (PermissionError, json.JSONDecodeError):
                                            # El archivo puede estar bloqueado o incompleto al leerlo.
                                            # El reintento conserva el punto y el plazo del navegador.
                                            sleep(.05)
                                            continue
                                        assert pedido["sequence"] == procesado + 1
                                        comprobar_punto_sql(motor, pedido, cuentas, evidencia)
                                        procesado = pedido["sequence"]
                                        responder_checkpoint(carpeta / f"checkpoint-reply.json.{procesado}",
                                                             dict(sequence=procesado, passed=True))
                                    sleep(.05)
                            finally:
                                detener(run)
                        assert not any(s and s in (carpeta / "driver-private.log").read_text(
                            encoding="utf-8", errors="replace") for s in ocultos)
                        result_path = carpeta / "browser-result.json"
                        if result_path.exists():
                            evidencia["browser"] = json.loads(result_path.read_text(encoding="utf-8"))
                        assert run.returncode == 0, "Falló la validación de navegador; consultar casos saneados."
                        evidencia["browser_verified"] = evidencia["browser"]["passed"]
                        cookies = json.loads((carpeta / "cookies-private.json").read_text(encoding="utf-8"))
                        ocultos.extend(par.split("=", 1)[1] for cuenta in cookies
                            for par in cuenta["cookie"].split("; ") if "=" in par)
                        with motor.begin() as db:
                            db.execute(update(Sesion).where(Sesion.usuario_id == cuentas[0]["id"]).values(
                                revocada_en=func.clock_timestamp(), motivo_revocacion="individual"))
                            db.execute(update(Usuario).where(Usuario.id == cuentas[1]["id"]).values(activo=False))
                        negativos = []
                        for cuenta in cookies:
                            for ruta in ("/api/v1/tickets", "/api/v1/tickets/" + tickets[0]["id"]):
                                cliente = http.client.HTTPConnection("127.0.0.1", puerto, timeout=15)
                                try:
                                    cliente.request("GET", ruta, headers={"Cookie": cuenta["cookie"]})
                                    response = cliente.getresponse()
                                    response.read()
                                    assert response.status == 401
                                    negativos.append(dict(role=cuenta["role"], path=ruta, status=401))
                                finally:
                                    cliente.close()
                        evidencia["revoked_or_inactive_http_rejected"] = negativos
                    with motor.connect() as db:
                        evidencia["persisted_sessions_from_http"] = db.scalar(select(func.count(Sesion.id)))
                        evidencia["persisted_tickets"] = db.scalar(select(func.count(Ticket.id)))
                        evidencia["persisted_login_audits"] = db.scalar(select(func.count(EventoAutenticacion.id)).where(
                            EventoAutenticacion.tipo_evento == "login", EventoAutenticacion.resultado == "success"))
                    evidencia["ip_proof_statistics"] = dict(verificador.estadisticas)
    except Exception as error:
        evidencia["error_type"] = type(error).__name__
        raise
    finally:
        recursos.close()
        if "verificador" in locals():
            evidencia["ip_proof_statistics"] = dict(verificador.estadisticas)
        # Preservar el resultado saneado incluso si Windows impide limpiar un recurso.
        serializado = json.dumps(evidencia)
        assert not any(s and s in serializado for s in ocultos)
        escribir(reporte, evidencia)
        borrar_temporal(carpeta)
        evidencia["temporary_deleted"] = not carpeta.exists()
        serializado = json.dumps(evidencia)
        assert not any(s and s in serializado for s in ocultos)
        escribir(reporte, evidencia)
    return evidencia


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frontend", type=Path, required=True)
    parser.add_argument("--reporte", type=Path, required=True)
    parser.add_argument("--browser-driver", type=Path)
    parser.add_argument("--classifier", action="store_true", help="Carga el artefacto de clasificación fijado por SHA-256.")
    parser.add_argument("--documents", action="store_true", help="Activa la carga en una base semántica temporal propia.")
    parser.add_argument("--search", action="store_true", help="Activa búsqueda protegida sin requerir Gemini.")
    parser.add_argument("--search-fixture", action="store_true", help="Con --search: recuperación sintética, sesión y CSRF reales.")
    parser.add_argument("--rag", action="store_true", help="Activa recomendaciones solo en este ensayo aislado.")
    parser.add_argument("--rag-fixture", choices=("draft", "abstention"),
                        help="Con --rag: dependencias sintéticas sin llamadas externas; no acredita Gemini.")
    parser.add_argument("--rag-expect", choices=("draft", "abstention", "either"), default="draft",
                        help="Resultado esperado con proveedor real; either no exige cubrir la revisión.")
    parser.add_argument("--env-file", type=Path, help="Configuración privada; nunca se copia al reporte.")
    args = parser.parse_args()
    if args.env_file is not None:
        if not args.env_file.is_file():
            raise ValueError("Archivo privado ausente.")
        for nombre, valor in dotenv_values(args.env_file).items():
            if valor is not None:
                os.environ.setdefault(nombre, valor)
    result = ejecutar(args.frontend.resolve(), args.reporte.resolve(),
        args.browser_driver.resolve() if args.browser_driver else None, rag=args.rag,
        rag_fixture=args.rag_fixture, rag_expect=args.rag_expect, search=args.search, search_fixture=args.search_fixture,
        classifier=args.classifier, documents=args.documents)
    print(json.dumps({k: result.get(k) for k in ("browser_verified", "persisted_sessions_from_http",
        "persisted_tickets", "database_deleted", "next_stopped", "fastapi_stopped", "temporary_deleted")}))


if __name__ == "__main__":
    main()
