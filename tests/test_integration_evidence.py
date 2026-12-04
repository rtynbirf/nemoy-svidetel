import json
import tempfile
import unittest
from pathlib import Path
from integration_evidence import EvidenceLedgerError, append_record, verify_ledger


def sample_record():
    return {
        "timestamp": "2026-12-04T20:17:32Z",
        "record_type": "INTEGRATION_EVIDENCE",
        "subject": "SINGULAR browser SNG to local Python EIR route-proposal handoff",
        "implementation": {
            "repository": "rtynbirf/singulyar",
            "pull_request": 114,
            "head_commit": "b86c15f99a7ebc9d782e552cefe602b8be8e218f",
            "workflow_run_id": 47416905180,
            "workflow_url": "https://github.com/rtynbirf/singulyar/actions/runs/47416905180",
            "workflow_conclusion": "success"
        },
        "claims": [{
            "id": "EIR-TEST-01",
            "claim": "Local HTTP ingress validates an Agent-Message and reaches the EIR runtime.",
            "status": "PASS",
            "verification": "INTEGRATION",
            "evidence": ["test_local_eir_http.py", "91 Python tests passed"]
        }],
        "independent_verdict": {
            "status": "UNKNOWN",
            "scope": "Ledger integrity is checked independently; behavioral correctness and human G-D1 quality have not yet received an independent verdict."
        },
        "limitations": ["The selected door is not executed.", "Nemoy's behavioral independent audit remains open."]
    }


class IntegrationEvidenceLedgerTests(unittest.TestCase):
    def test_append_and_verify_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "INTEGRATION_EVIDENCE.jsonl"
            first = append_record(sample_record(), path)
            second = append_record(sample_record(), path)
            self.assertEqual((first["seq"], second["seq"]), (1, 2))
            self.assertEqual(len(first["record_hash"]), 12)
            self.assertEqual(len(second["record_hash"]), 12)
            self.assertEqual(verify_ledger(path), (True, 2, "chain intact (2 records)"))

    def test_tampering_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "INTEGRATION_EVIDENCE.jsonl"
            append_record(sample_record(), path)
            append_record(sample_record(), path)
            rows = path.read_text(encoding="utf-8").splitlines()
            rows[1] = rows[1].replace('"status":"PASS"', '"status":"FAIL"', 1)
            path.write_text("\n".join(rows) + "\n", encoding="utf-8")
            ok, row, message = verify_ledger(path)
            self.assertFalse(ok)
            self.assertEqual(row, 2)
            self.assertIn("record_hash mismatch", message)

    def test_tampering_with_previous_record_is_detected_by_self_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "INTEGRATION_EVIDENCE.jsonl"
            append_record(sample_record(), path)
            append_record(sample_record(), path)
            rows = path.read_text(encoding="utf-8").splitlines()
            rows[0] = rows[0].replace('"status":"PASS"', '"status":"FAIL"', 1)
            path.write_text("\n".join(rows) + "\n", encoding="utf-8")
            ok, row, message = verify_ledger(path)
            self.assertFalse(ok)
            self.assertEqual(row, 1)
            self.assertIn("record_hash mismatch", message)

    def test_tampering_with_next_prev_hash_breaks_chain(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "INTEGRATION_EVIDENCE.jsonl"
            append_record(sample_record(), path)
            append_record(sample_record(), path)
            rows = path.read_text(encoding="utf-8").splitlines()
            second = json.loads(rows[1])
            second["prev_hash"] = "000000000000"
            rows[1] = json.dumps(second, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            path.write_text("\n".join(rows) + "\n", encoding="utf-8")
            ok, row, message = verify_ledger(path)
            self.assertFalse(ok)
            self.assertEqual(row, 2)
            self.assertIn("prev_hash mismatch", message)

    def test_invalid_commit_sha_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "INTEGRATION_EVIDENCE.jsonl"
            record = sample_record()
            record["implementation"]["head_commit"] = "short"
            with self.assertRaises(EvidenceLedgerError):
                append_record(record, path)
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
