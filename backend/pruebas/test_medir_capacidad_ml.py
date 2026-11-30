from hashlib import sha256
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from herramientas import medir_capacidad_ml as medicion


def test_summary_uses_median_and_nearest_rank_without_mutating_samples():
    samples = [20, *range(1, 20)]

    assert medicion.summary(samples) == {"n": 20, "p50Ms": 10.5, "p95Ms": 19}
    assert samples[0] == 20


@pytest.mark.parametrize(
    ("sistema", "argumentos", "mensaje"),
    [
        ("Windows", ["embeddings"], "requiere Linux"),
        ("Linux", ["classifier"], "SHA-256 verificado"),
        ("Linux", ["combined", "--artifact", "fixture.joblib"], "SHA-256 verificado"),
        ("Linux", ["classifier", "--sha256", "0" * 64], "SHA-256 verificado"),
        ("Linux", ["desconocido"], "invalid choice"),
    ],
)
def test_cli_rechaza_argumentos_sin_iniciar_medicion(monkeypatch, capsys, sistema, argumentos, mensaje):
    monkeypatch.setattr(sys, "argv", ["medir_capacidad_ml", *argumentos])
    monkeypatch.setattr(medicion.platform, "system", lambda: sistema)
    medir = Mock()
    monkeypatch.setattr(medicion, "measure", medir)

    with pytest.raises(SystemExit) as error:
        medicion.main()

    assert error.value.code == 2
    assert mensaje in capsys.readouterr().err
    medir.assert_not_called()


def test_rechaza_sha_incorrecto_antes_de_deserializar(monkeypatch, tmp_path):
    artifact = tmp_path / "fixture.joblib"
    artifact.write_bytes(b"fixture para comprobar la huella")
    digest_distinto = sha256(b"otros bytes").hexdigest()
    getrusage = Mock()
    monkeypatch.setitem(sys.modules, "resource", SimpleNamespace(RUSAGE_SELF=0, getrusage=getrusage))
    rss = Mock(return_value=12.5)
    monkeypatch.setattr(medicion, "rss_mib", rss)
    cargar = Mock()
    monkeypatch.setitem(sys.modules, "joblib", SimpleNamespace(load=cargar))

    with pytest.raises(ValueError, match="no coincide con su SHA-256"):
        medicion.measure("classifier", artifact, digest_distinto)

    rss.assert_called_once_with()
    cargar.assert_not_called()
    getrusage.assert_not_called()
