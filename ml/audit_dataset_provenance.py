"""Reproduce la selección histórica y coteja el CSV 4k con el original local."""

import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path

import pandas as pd


SOURCE_SHA256 = "9aae7120cf459fc27561febe29c7757c6d222bfebff50e8baa868991e57b87d1"
LOCAL_SHA256 = "ade38dba719f54bfd06d3fcd12a4c6ff031887eca5545a98c74fac97b10db11a"
METADATA = ("type", "queue", "priority", "business_type", "tag_1", "tag_2", "tag_3")
QUEUE_TARGET = 2500
SAMPLE_SEED = 42
LANGUAGES = ("en", "de")


def read_verified_csv(path: Path, expected_sha256: str, encoding: str) -> list[dict[str, str]]:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ValueError(f"El CSV no coincide con el SHA-256 esperado ({expected_sha256}).")
    return list(csv.DictReader(io.StringIO(data.decode(encoding), newline=""), strict=True))


def historical_sample(source: list[dict[str, str]]) -> pd.DataFrame:
    frame = pd.DataFrame(source)
    spanish_counts = Counter(row["queue"] for row in source if row["language"] == "es")
    pieces = [
        group.sample(n=min(max(0, QUEUE_TARGET - spanish_counts[queue]), len(group)),
                     random_state=SAMPLE_SEED)
        for queue, group in frame.groupby("queue", sort=False)
    ]
    # El script concatenó las colas y reinició el índice antes de separar idiomas.
    return pd.concat(pieces, ignore_index=True)


def compare_metadata(source: list[dict[str, str]], local: list[dict[str, str]]) -> dict:
    sample = historical_sample(source)
    groups = {language: sample.loc[sample["language"] == language] for language in LANGUAGES}
    expected = pd.concat(groups.values())
    if expected.index.tolist() != [int(row["indice_original"]) for row in local]:
        raise ValueError("Los índices o el orden no coinciden con la selección histórica.")
    for row, values in zip(local, expected[list(METADATA)].itertuples(index=False, name=None), strict=True):
        if tuple(row[column] for column in METADATA) != values:
            raise ValueError("Los metadatos no coinciden con la fila de origen seleccionada.")

    return {
        "source_rows": len(source),
        "source_languages": dict(Counter(row["language"] for row in source)),
        "sample_rows": len(sample),
        "matched_source_records": len(expected),
        "local_rows": len(local),
        "local_languages": dict(Counter(row["language"] for row in local)),
        "local_origin_labels": dict(Counter(row["origen"] for row in local)),
        "metadata_columns": METADATA,
        "blocks": {language: {"records": len(rows)} for language, rows in groups.items()},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-csv", required=True, type=Path, help="CSV 4k de Kaggle, versión 8.")
    parser.add_argument("--local-csv", required=True, type=Path, help="Original local tickets_esp.csv.")
    args = parser.parse_args()
    try:
        source = read_verified_csv(args.source_csv, SOURCE_SHA256, "utf-8")
        local = read_verified_csv(args.local_csv, LOCAL_SHA256, "utf-8-sig")
        report = compare_metadata(source, local)
    except OSError:
        parser.error("No se pudieron leer los archivos CSV.")
    except (ValueError, csv.Error) as error:
        parser.error(str(error))

    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
