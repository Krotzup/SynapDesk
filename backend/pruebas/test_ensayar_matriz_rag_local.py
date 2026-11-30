import json
from pathlib import Path
import sys

import numpy as np
import pytest

class EmbedderDeterminista:
    model_id = "fixture-determinista"

    def __init__(self, ensayo):
        vectores = np.eye(len(ensayo.DOCUMENTOS))
        self.documentos = dict(zip(ensayo.DOCUMENTOS.values(), vectores, strict=True))
        self.por_documento = dict(zip(ensayo.DOCUMENTOS, vectores, strict=True))
        self.consultas = {
            texto: esperado for _, texto, esperado in ensayo.CALIBRACION + ensayo.CASOS
        }
        self.consultas[ensayo.CASOS[3][1]] = "espacio"
        self.consultas[ensayo.CASOS[4][1]] = "cuenta"

    def encode(self, textos):
        return [self.vector(texto) for texto in textos]

    def vector(self, texto):
        if texto in self.documentos:
            return self.documentos[texto]
        esperado = self.consultas[texto]
        if esperado:
            return self.por_documento[esperado]
        return -self.por_documento["red"]


@pytest.fixture
def ensayo(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2]))
    from herramientas import ensayar_matriz_rag_local

    ensayo = ensayar_matriz_rag_local
    monkeypatch.setattr(ensayo, "RAIZ", tmp_path)
    (tmp_path / "artifacts").mkdir()
    return ensayo


@pytest.mark.parametrize("existe", [False, True], ids=["fuera-de-artifacts", "ya-existe"])
def test_rechaza_destino_invalido_antes_de_cargar_modelo(ensayo, monkeypatch, capsys, existe):
    destino = ensayo.RAIZ / ("artifacts/informe.json" if existe else "informe.json")
    if existe:
        destino.write_text("conservar", encoding="utf-8")

    def carga_inesperada():
        pytest.fail("El modelo no debe cargarse si el destino es inválido.")

    monkeypatch.setattr(ensayo, "LocalEmbedder", carga_inesperada)
    monkeypatch.setattr(sys, "argv", ["ensayo", "--output", str(destino)])
    with pytest.raises(SystemExit) as error:
        ensayo.main()
    assert error.value.code == 2
    assert "Usa un archivo nuevo dentro de artifacts/" in capsys.readouterr().err
    if existe:
        assert destino.read_text(encoding="utf-8") == "conservar"
    else:
        assert not destino.exists()


def test_registra_falso_positivo_y_excluye_caso_ambiguo(ensayo, monkeypatch, capsys):
    destino = ensayo.RAIZ / "artifacts/informe.json"
    monkeypatch.setattr(sys, "argv", ["ensayo", "--output", str(destino)])
    monkeypatch.setattr(ensayo, "LocalEmbedder", lambda: EmbedderDeterminista(ensayo))
    monkeypatch.setattr(ensayo.subprocess, "check_output", lambda *args, **kwargs: "a" * 40)

    ensayo.main()

    informe = json.loads(destino.read_text(encoding="utf-8"))
    assert set(informe) == {"calibration", "search", "matrix"}
    corte = informe["calibration"]["minScore"]
    assert informe["calibration"]["calibration"]["coveredAccepted"] == 5
    assert informe["calibration"]["calibration"]["uncoveredRejected"] == 4
    observaciones = {obs["queryId"]: obs for obs in informe["search"]["observations"]}
    assert set(observaciones) == {"RAG-001", "RAG-002", "RAG-003", "RAG-004"}
    assert observaciones["RAG-004"]["score"] >= corte
    assert observaciones["RAG-004"]["accepted"] is True
    assert informe["search"]["counts"]["uncoveredAccepted"] == 1
    matriz = informe["matrix"]
    assert matriz["verdict"] == "no_apto"
    casos = {caso["caseId"]: caso for caso in matriz["cases"]}
    assert len(casos) == 5
    assert casos["RAG-004"]["record"]["rag"]["outcome"] == "draft"
    assert casos["RAG-004"]["verdict"] == "no_apto"
    assert casos["RAG-005"]["verdict"] == "pendiente"
    assert "Matriz: no_apto" in capsys.readouterr().out
