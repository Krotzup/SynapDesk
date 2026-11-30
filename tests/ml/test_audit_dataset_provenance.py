import csv
import hashlib
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from ml import audit_dataset_provenance as audit


class AuditDatasetProvenanceTests(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.source_path = Path(directory) / "kaggle.csv"
        self.local_path = Path(directory) / "local.csv"
        german = self.metadata("soporte", "incidente")
        english = self.metadata("red", "consulta")
        spanish = self.metadata("impresora", "problema")
        self.source = [
            {"language": "de", **german},
            {"language": "en", **english},
            {"language": "es", **spanish},
        ]
        self.local = [
            {"indice_original": 1, "language": "es", "origen": "en", **english},
            {"indice_original": 0, "language": "es", "origen": "de", **german},
        ]

    def metadata(self, queue, category):
        return dict.fromkeys(audit.METADATA, "sintético") | {
            "queue": queue, "type": category, "priority": "medium",
        }

    def write_csv(self, path, rows, encoding):
        with path.open("w", encoding=encoding, newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def invoke(self, digest_override=None):
        source_digest = self.write_csv(self.source_path, self.source, "utf-8")
        local_digest = self.write_csv(self.local_path, self.local, "utf-8-sig")
        stdout, stderr = io.StringIO(), io.StringIO()
        argv = ["audit", "--source-csv", str(self.source_path), "--local-csv", str(self.local_path)]
        with (patch.object(audit, "SOURCE_SHA256", source_digest),
              patch.object(audit, "LOCAL_SHA256", digest_override or local_digest),
              patch("sys.argv", argv), redirect_stdout(stdout), redirect_stderr(stderr)):
            try:
                audit.main()
            except SystemExit as error:
                return error.code, stdout.getvalue(), stderr.getvalue()
        return 0, stdout.getvalue(), stderr.getvalue()

    def assert_rejected(self, message, digest_override=None):
        code, stdout, stderr = self.invoke(digest_override)
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertIn(message, stderr)
        self.assertNotIn("Traceback", stderr)

    def test_reports_the_expected_language_blocks_and_counts(self):
        code, stdout, stderr = self.invoke()
        self.assertEqual((code, stderr), (0, ""))
        report = json.loads(stdout)
        self.assertEqual(report["source_rows"], 3)
        self.assertEqual(report["sample_rows"], 3)
        self.assertEqual(report["matched_source_records"], 2)
        self.assertEqual(report["local_rows"], 2)
        self.assertEqual(report["local_languages"], {"es": 2})
        self.assertEqual(report["blocks"], {"en": {"records": 1}, "de": {"records": 1}})
        self.assertNotIn("sintético", stdout)

    def test_rejects_an_unexpected_hash(self):
        self.assert_rejected("SHA-256 esperado", digest_override="0" * 64)

    def test_rejects_reordered_rows(self):
        self.local.reverse()
        self.assert_rejected("orden no coinciden")

    def test_rejects_a_changed_metadata_value(self):
        self.local[0]["priority"] = "high"
        self.assert_rejected("metadatos no coinciden")

    def test_rejects_a_missing_row(self):
        self.local.pop()
        self.assert_rejected("índices o el orden no coinciden")
