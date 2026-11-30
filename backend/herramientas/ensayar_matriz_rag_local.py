"""Evalúa los cinco casos EA3 con embeddings locales y generación simulada."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

from app.recomendaciones.generacion import generar
from herramientas.evaluar_matriz_rag import evaluar
from ml.semantic_retrieval.embeddings import LocalEmbedder
from ml.semantic_retrieval.relevance import build_profile, evaluate_observations, query_fingerprint

RAIZ = Path(__file__).resolve().parents[2]
TOP_K = 5

DOCUMENTOS = {
    "red": "Si el equipo pierde acceso a la red corporativa, comprueba la conexión física o inalámbrica. "
           "Revisa el estado del adaptador de red y si otros equipos tienen el mismo problema.",
    "impresora": "Si una impresora no responde, verifica que esté encendida y conectada. "
                 "Revisa si hay trabajos detenidos en la cola de impresión.",
    "correo": "Si el cliente de correo muestra mensajes antiguos, revisa si trabaja sin conexión. "
              "Comprueba si el correo web recibe mensajes nuevos y anota el error de sincronización.",
    "cuenta": "Si la cuenta de soporte no inicia sesión, registra el mensaje visible y verifica "
              "el nombre de usuario. Sigue el procedimiento oficial de recuperación de cuenta.",
    "espacio": "Si el equipo avisa que queda poco espacio libre, revisa el uso de almacenamiento "
               "en la configuración del sistema. Solicita orientación antes de borrar archivos.",
}

CALIBRACION = (
    ("C01", "El portátil se desconecta de la red de la oficina.", "red"),
    ("C02", "Los documentos quedan detenidos en la cola de la impresora.", "impresora"),
    ("C03", "El correo web está al día, pero el cliente funciona sin conexión.", "correo"),
    ("C04", "Veo un error al iniciar sesión con mi cuenta de soporte.", "cuenta"),
    ("C05", "Mi laptop muestra una advertencia de almacenamiento lleno.", "espacio"),
    ("C06", "Necesito configurar el sonido de una videollamada.", None),
    ("C07", "¿Cómo se tramita el reembolso de un viaje?", None),
    ("C08", "¿Cómo se ajusta el brillo de un monitor?", None),
    ("C09", "Quiero imprimir sobres con el diseño de una invitación.", None),
)

CASOS = (
    ("RAG-001", "En mi puesto de trabajo ya no puedo conectarme a la red corporativa.", "red"),
    ("RAG-002", "Envié un documento a imprimir y quedó pendiente sin salir por la impresora.", "impresora"),
    ("RAG-003", "El programa de correo no descarga los mensajes nuevos que sí veo en la web.", "correo"),
    ("RAG-004", "Quiero ajustar cuánto tiempo tarda en apagarse la pantalla del equipo.", None),
    ("RAG-005", "No consigo entrar al sistema. No sé si es un problema de acceso o de conexión.", None),
)


def huella(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class RecuperacionLocal:
    def __init__(self):
        self.embedder = LocalEmbedder()
        self.vectores = dict(zip(DOCUMENTOS, self.embedder.encode(list(DOCUMENTOS.values())), strict=True))
        self.min_score = -1

    def buscar(self, consulta, limit):
        vector, = self.embedder.encode([consulta])
        scored = sorted(((key, float(value @ vector)) for key, value in self.vectores.items()),
                        key=lambda item: (-item[1], item[0]))
        items = [
            {"documentId": key, "documentChunkId": key + "-1",
             "score": max(-1, min(1, score)), "excerpt": DOCUMENTOS[key]}
            for key, score in scored[:limit] if score >= self.min_score
        ]
        return {"status": "results" if items else "insufficient_information", "items": items}


def observacion(case, items):
    identifier, query, expected = case
    return {"queryId": identifier, "querySha256": query_fingerprint(query),
            "answerable": expected is not None, "expectedDocumentId": expected,
            "score": items[0]["score"] if items else None,
            "topDocumentId": items[0]["documentId"] if items else None,
            "expectedDocumentRank": next((i for i, item in enumerate(items, 1)
                                          if item["documentId"] == expected), None)}


def completar_fixture(_ticket, fragments, **_kwargs):
    fragment_id, excerpt = next(iter(fragments.items()))
    return json.dumps({"steps": [{"text": excerpt, "fragmentIds": [fragment_id]}]})


def registro(case, recuperacion, items, date, commit):
    identifier, query, expected = case
    result = generar(query, recuperacion, api_key="", timeout=1, max_chunks=TOP_K, completar=completar_fixture)
    content, sources = result if result else ("Información insuficiente.", [])
    ids = [item["documentChunkId"] for item in sources]
    ambiguous = identifier == "RAG-005"
    return {
        "caseId": identifier, "evaluatedAt": date, "commit": commit,
        "indexedDocumentIds": list(DOCUMENTOS), "models": {
            "retrieval": recuperacion.embedder.model_id, "generation": "fixture-extractivo-v1",
        },
        "query": query, "topK": TOP_K, "executionKind": "fixture", "dataKind": "synthetic",
        "annotationStatus": "pending", "results": [
            {"chunkId": item["documentChunkId"], "documentId": item["documentId"],
             "score": item["score"], "relevant": None if ambiguous else item["documentId"] == expected,
             "judgedBy": None if ambiguous else "referencia-sintetica-local"}
            for item in items
        ],
        "groundTruth": {"relevantDocumentIds": [expected] if expected else [],
                        "expectedDocumentId": expected, "complete": not ambiguous},
        "rag": {"outcome": "draft" if result else "fallback", "content": content,
                "sourceChunkIds": ids, "sourcesVisible": None,
                "fallbackAppropriate": None, "citations": [
                    {"chunkId": identifier, "supportsClaim": None, "reviewedBy": None} for identifier in ids
                ]},
        "humanReviews": [], "observations": "Corpus sintético en memoria. Juicios editoriales sin revisión independiente.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(RAIZ / "artifacts") or output.exists():
        parser.error("Usa un archivo nuevo dentro de artifacts/.")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=RAIZ, text=True).strip()
    date = datetime.now(timezone.utc).isoformat()
    recuperacion = RecuperacionLocal()
    cal = [observacion(case, recuperacion.buscar(case[1], TOP_K)["items"]) for case in CALIBRACION]
    profile = build_profile(cal, corpus_sha256=huella(DOCUMENTOS), cases_sha256=huella(CALIBRACION))
    ranked = {case[0]: recuperacion.buscar(case[1], TOP_K)["items"] for case in CASOS}
    search = evaluate_observations(
        [observacion(case, ranked[case[0]]) for case in CASOS if case[0] != "RAG-005"], profile
    )
    recuperacion.min_score = profile["minScore"]
    records = [registro(case, recuperacion, recuperacion.buscar(case[1], TOP_K)["items"], date, commit)
               for case in CASOS]
    report = {"calibration": profile, "search": search, "matrix": evaluar(records)}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as destination:
        json.dump(report, destination, ensure_ascii=False, indent=2, allow_nan=False)
    print(f"Matriz: {report['matrix']['verdict']}; casos: {len(records)}.")


if __name__ == "__main__":
    main()
