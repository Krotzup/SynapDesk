"""Ensayo optativo del clasificador local de confianza con autenticación y PostgreSQL."""

import os
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clasificacion import ServicioClasificacion
from app.persistencia.modelos import PrediccionTicket
from pruebas.integracion.test_ingreso_local_http import http_local  # noqa: F401
from pruebas.integracion.test_tickets import tickets  # noqa: F401

pytest_plugins = ("pruebas.integracion.conftest",)


@pytest.fixture
def artefacto_clasificador():
    path = os.getenv("SYNAPDESK_TEST_CLASSIFIER_PATH")
    digest = os.getenv("SYNAPDESK_TEST_CLASSIFIER_SHA256")
    if not path and not digest:
        pytest.skip("Requiere un artefacto local de confianza y su SHA-256 verificado.")
    if not path or not digest:
        pytest.fail("Configura la ruta y el SHA-256 del artefacto de pruebas juntos.")
    return Path(path), digest


@pytest.mark.parametrize("actor", [0, 1], ids=["admin", "agente"])
def test_artefacto_real_persiste_prediccion_sin_editar_ticket(artefacto_clasificador, http_local, actor):
    path, digest = artefacto_clasificador
    env = http_local
    config = env["config"].model_copy(update={
        "classifier_model_path": path,
        "classifier_model_sha256": digest,
        "classifier_category_mapping": {},
        "classifier_area_mapping": {},
    })
    clasificador = ServicioClasificacion(config)
    env["app"].state.clasificacion = clasificador
    pedir = env["solicitar"]

    csrf = pedir("/api/v1/auth/csrf", actor)
    assert csrf.status_code == 200
    token = csrf.json()["csrfToken"]
    ticket = pedir("/api/v1/tickets", actor, "POST", token=token, cuerpo={
        "title": "Consulta de correo de laboratorio",
        "description": "El cliente de correo de la máquina de prueba no sincroniza mensajes.",
    })
    assert ticket.status_code == 201, ticket.json().get("error", {}).get("code")
    original = ticket.json()
    ruta = f"/api/v1/tickets/{original['id']}/prediction"
    detalle = f"/api/v1/tickets/{original['id']}"
    get_result = pedir(ruta, actor)
    assert get_result.status_code == 200
    primera = get_result.json()
    assert primera is not None
    assert primera["modelVersion"] == clasificador.model.artifact["model_version"]
    assert primera["predictedType"] in {"incident", "request", "problem", "change"}
    assert primera["predictedPriority"] in {"low", "medium", "high"}
    assert primera["suggestedQueue"]
    assert primera["predictedCategory"] is primera["predictedArea"] is primera["confidence"] is None
    assert set(primera["confidences"]) == {"type", "priority", "queue"}
    assert all(0 <= score <= 1 for score in primera["confidences"].values())

    repetida = pedir(ruta, actor, "POST", cuerpo={}, token=token)
    assert repetida.status_code == 200
    assert repetida.json() == primera
    assert pedir(detalle, actor).json() == original
    with Session(env["motor"]) as db:
        fila = db.scalars(
            select(PrediccionTicket).where(PrediccionTicket.ticket_id == UUID(original["id"]))
        ).one()
        assert str(fila.id) == primera["id"]
