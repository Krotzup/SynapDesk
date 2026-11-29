"""Coteja los metadatos del original local con el CSV 4k de Kaggle."""

import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path


SOURCE_SHA256 = "9aae7120cf459fc27561febe29c7757c6d222bfebff50e8baa868991e57b87d1"
LOCAL_SHA256 = "ade38dba719f54bfd06d3fcd12a4c6ff031887eca5545a98c74fac97b10db11a"
METADATA = ("type", "queue", "priority", "business_type", "tag_1", "tag_2", "tag_3")


def read_verified_csv(path: Path, expected_sha256: str, encoding: str) -> list[dict[str, str]]:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ValueError(f"El CSV no coincide con el SHA-256 esperado ({expected_sha256}).")
    return list(csv.DictReader(io.StringIO(data.decode(encoding), newline=""), strict=True))


def metadata_key(row: dict[str, str]) -> tuple[str, ...]:
    return tuple(row[column] for column in METADATA)


def compare_metadata(source: list[dict[str, str]], local: list[dict[str, str]]) -> dict:
    blocks = {}
    offset = 0
    for language in ("en", "de"):
        source_keys = Counter(metadata_key(row) for row in source if row["language"] == language)
        size = sum(source_keys.values())
        local_block = local[offset:offset + size]
        local_keys = Counter(map(metadata_key, local_block))
        if not size or local_keys != source_keys:
            raise ValueError(f"Los metadatos del bloque local no coinciden con el grupo {language}.")

        positional_matches = 0
        for row in local_block:
            position = int(row["indice_original"])
            if 0 <= position < len(source):
                candidate = source[position]
                positional_matches += (
                    candidate["language"] == language and metadata_key(candidate) == metadata_key(row)
                )

        unique_matches = sum(count == 1 for count in local_keys.values())
        blocks[language] = {
            "records": size,
            "unique_metadata_matches": unique_matches,
            "ambiguous_metadata_matches": size - unique_matches,
            "matches_at_original_index": positional_matches,
        }
        offset += size

    if offset != len(local):
        raise ValueError("El original local contiene filas fuera de los bloques cotejados.")

    return {
        "source_rows": len(source),
        "source_languages": dict(Counter(row["language"] for row in source)),
        "local_rows": len(local),
        "local_languages": dict(Counter(row["language"] for row in local)),
        "local_origin_labels": dict(Counter(row["origen"] for row in local)),
        "metadata_columns": METADATA,
        "blocks": blocks,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-csv", required=True, type=Path, help="CSV 4k de Kaggle, versión 8.")
    parser.add_argument("--local-csv", required=True, type=Path, help="Original local tickets_esp.csv.")
    args = parser.parse_args()
    try:
        source = read_verified_csv(args.source_csv, SOURCE_SHA256, "latin-1")
        local = read_verified_csv(args.local_csv, LOCAL_SHA256, "utf-8-sig")
        report = compare_metadata(source, local)
    except OSError:
        parser.error("No se pudieron leer los archivos CSV.")
    except (ValueError, csv.Error) as error:
        parser.error(str(error))

    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
