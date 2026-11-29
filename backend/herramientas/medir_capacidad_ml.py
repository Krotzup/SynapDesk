"""Mide carga, latencia y RSS de un proceso ML en Linux con entradas sintéticas."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version
import json
from math import ceil
from pathlib import Path
import platform
from statistics import median
from threading import Lock
from time import perf_counter
from types import SimpleNamespace


SUBJECT = "Conectividad en el equipo de laboratorio"
DESCRIPTION = "La estación de prueba pierde la conexión inalámbrica al cambiar de escritorio."


def rss_mib():
    with open("/proc/self/status", encoding="ascii") as status:
        line = next(line for line in status if line.startswith("VmRSS:"))
    return int(line.split()[1]) / 1024


def timed(operation):
    started = perf_counter()
    result = operation()
    return result, (perf_counter() - started) * 1000


def summary(samples):
    ordered = sorted(samples)
    return {"n": len(ordered), "p50Ms": round(median(ordered), 2),
            "p95Ms": round(ordered[ceil(len(ordered) * 0.95) - 1], 2)}


def measure(profile, path, digest):
    import resource

    base = rss_mib()
    operations, loads = [], {}
    runtime = {"python": platform.python_version()}
    identities = {}
    if profile in {"classifier", "combined"}:
        def load_classifier():
            from app.clasificacion import ServicioClasificacion
            config = SimpleNamespace(classifier_model_path=path, classifier_model_sha256=digest,
                                     classifier_category_mapping={}, classifier_area_mapping={})
            return ServicioClasificacion(config)

        classifier, loads["classifierMs"] = timed(load_classifier)
        identities["classifier"] = classifier.model.artifact["model_version"]
        identities["artifactSha256"] = classifier.digest
        runtime.update({name: version(name) for name in ("scikit-learn", "joblib")})
        operations.append(lambda: classifier.predecir(SUBJECT, DESCRIPTION))
    if profile in {"embeddings", "combined"}:
        def load_embedder():
            from ml.semantic_retrieval.embeddings import LocalEmbedder
            return LocalEmbedder()

        embedder, loads["embeddingsMs"] = timed(load_embedder)
        identities["embedding"] = embedder.model_id
        runtime.update({name: version(name) for name in ("torch", "sentence-transformers", "transformers")})
        lock = Lock()

        def encode():
            with lock:
                return embedder.encode([DESCRIPTION])

        operations.append(encode)

    def request():
        for operation in operations:
            operation()

    steady = rss_mib()
    _, first = timed(request)
    sequential = [timed(request)[1] for _ in range(30)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        concurrent = []
        for _ in range(5):
            concurrent.extend(pool.map(lambda _: timed(request)[1], range(4)))
    return {
        "profile": profile, "runtime": runtime, "models": identities,
        "baseRssMiB": round(base, 2), "loadedRssMiB": round(steady, 2),
        "peakRssMiB": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 2),
        "loadMs": {name: round(value, 2) for name, value in loads.items()},
        "firstMs": round(first, 2), "sequential": summary(sequential), "concurrent": summary(concurrent),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=("classifier", "embeddings", "combined"))
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--sha256")
    args = parser.parse_args()
    if platform.system() != "Linux":
        parser.error("La medición de RSS requiere Linux.")
    if args.profile != "embeddings" and (not args.artifact or not args.sha256):
        parser.error("Indica el archivo de confianza y su SHA-256 verificado.")
    print(json.dumps(measure(args.profile, args.artifact, args.sha256), allow_nan=False))


if __name__ == "__main__":
    main()
