#!/usr/bin/env python3
"""Verify the imported GENESIS→Lex→Nemoy finding from a clean checkout."""
from __future__ import annotations
import hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "WITNESS_LEDGER.jsonl"
EVIDENCE = ROOT / "evidence/genesis-lex-nemoy/vertical-slice-001.json"
sys.path.insert(0, str(ROOT))
from branch_reconciliation import IndependentChecker

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

def line_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]

def main() -> None:
    raw_lines = LEDGER.read_text(encoding="utf-8").splitlines()
    if not raw_lines or any(not line.strip() for line in raw_lines):
        raise SystemExit("FAIL: empty ledger or blank line")
    records = [json.loads(line) for line in raw_lines]
    for index, record in enumerate(records):
        expected = line_hash("NEMOY-WITNESS") if index == 0 else line_hash(canonical(records[index - 1]))
        if record.get("prev_hash") != expected:
            raise SystemExit(f"FAIL: chain mismatch at seq={record.get('seq')}")
    evidence_bytes = EVIDENCE.read_bytes()
    evidence_sha = hashlib.sha256(evidence_bytes).hexdigest()
    evidence = json.loads(evidence_bytes)
    if evidence.get("schema") != "NEMOY-EXTERNAL-FINDING-IMPORT-0.1":
        raise SystemExit("FAIL: evidence schema mismatch")
    imported = evidence["finding"]
    bundle = {"statement": imported["statement"], "receipt": imported["receipt"]}
    statement = bundle["statement"]
    matches = [r for r in records if r.get("finding_id") == statement["finding_id"][:12]]
    if len(matches) != 1:
        raise SystemExit(f"FAIL: expected one canonical ledger entry, found {len(matches)}")
    row = matches[0]
    if row.get("observation", {}).get("evidence_sha256") != evidence_sha:
        raise SystemExit("FAIL: ledger evidence SHA-256 mismatch")
    if row.get("detached_statement") != bundle:
        raise SystemExit("FAIL: ledger detached statement differs from preserved evidence")
    receipt = bundle["receipt"]
    if receipt.get("statement_hash") != statement.get("statement_hash"):
        raise SystemExit("FAIL: receipt does not bind statement hash")
    verdict = IndependentChecker().verify_statement(bundle)
    if not verdict.get("valid_structure") or not verdict.get("hash_ok") or not verdict.get("receipt_present"):
        raise SystemExit(f"FAIL: independent statement verification: {verdict}")
    if not verdict.get("gates_claim_all_pass") or statement.get("all_mandatory_passed") is not True:
        raise SystemExit("FAIL: finding's mandatory gate claim is not internally consistent")
    if evidence.get("epistemic_boundary") is None:
        raise SystemExit("FAIL: epistemic boundary missing")
    print(json.dumps({
        "ledger_records": len(records),
        "ledger_chain": "PASS",
        "finding_id": statement["finding_id"],
        "result_type": statement["result_type"],
        "independent_statement_hash": "PASS",
        "receipt_binding": "PASS",
        "evidence_sha256": evidence_sha,
        "lex_epistemic_status": "UNKNOWN",
        "semantic_truth_claimed": False,
    }, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
