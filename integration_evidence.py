"""Append-only evidence ledger for cross-repository integration episodes.

This ledger is separate from WITNESS_LEDGER.jsonl: DGF-NCG organism findings
and engineering integration evidence are different record types and must not
be silently mixed. Hash chaining proves ledger continuity, not truth of claims.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

ANCHOR = "NEMOY-INTEGRATION-EVIDENCE"
LEDGER_PATH = Path(__file__).with_name("INTEGRATION_EVIDENCE.jsonl")
VERDICTS = {"PASS", "FAIL", "UNKNOWN", "PENDING"}
CLAIM_STATUSES = {"PASS", "FAIL", "UNKNOWN", "OPEN"}
SHA_RE = re.compile(r"^[0-9a-f]{40}$")


class EvidenceLedgerError(Exception):
    pass


def canonical(record: dict[str, Any]) -> str:
    return json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def line_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def record_hash(record: dict[str, Any]) -> str:
    body = dict(record)
    body.pop("record_hash", None)
    return line_hash(canonical(body))


def validate_record(record: dict[str, Any]) -> list[str]:
    errors = []
    required = {
        "seq", "timestamp", "record_type", "subject", "implementation",
        "claims", "independent_verdict", "limitations", "prev_hash",
    }
    missing = sorted(required - set(record))
    if missing:
        errors.append("missing fields: " + ", ".join(missing))
    if record.get("record_type") != "INTEGRATION_EVIDENCE":
        errors.append("record_type must be INTEGRATION_EVIDENCE")
    if not isinstance(record.get("seq"), int) or record.get("seq", 0) < 1:
        errors.append("seq must be a positive integer")
    if not isinstance(record.get("timestamp"), str) or not record.get("timestamp"):
        errors.append("timestamp must be a non-empty string")
    impl = record.get("implementation")
    if not isinstance(impl, dict):
        errors.append("implementation must be an object")
    else:
        if not SHA_RE.fullmatch(str(impl.get("head_commit", ""))):
            errors.append("implementation.head_commit must be a full lowercase Git SHA")
        if not isinstance(impl.get("pull_request"), int):
            errors.append("implementation.pull_request must be an integer")
        if not isinstance(impl.get("workflow_run_id"), int):
            errors.append("implementation.workflow_run_id must be an integer")
        if impl.get("workflow_conclusion") not in {"success", "failure", "cancelled", "unknown"}:
            errors.append("implementation.workflow_conclusion is invalid")
    claims = record.get("claims")
    if not isinstance(claims, list) or not claims:
        errors.append("claims must be a non-empty list")
    else:
        for i, claim in enumerate(claims):
            if not isinstance(claim, dict):
                errors.append(f"claims[{i}] must be an object")
                continue
            if not claim.get("id") or not claim.get("claim"):
                errors.append(f"claims[{i}] needs id and claim")
            if claim.get("status") not in CLAIM_STATUSES:
                errors.append(f"claims[{i}].status is invalid")
            if not isinstance(claim.get("evidence"), list):
                errors.append(f"claims[{i}].evidence must be a list")
    independent = record.get("independent_verdict")
    if not isinstance(independent, dict) or independent.get("status") not in VERDICTS:
        errors.append("independent_verdict.status must be PASS/FAIL/UNKNOWN/PENDING")
    elif not independent.get("scope"):
        errors.append("independent_verdict.scope must state the review boundary")
    if not isinstance(record.get("limitations"), list):
        errors.append("limitations must be a list")
    if not isinstance(record.get("prev_hash"), str) or len(record.get("prev_hash", "")) != 12:
        errors.append("prev_hash must be a 12-character chain hash")
    if "record_hash" in record and (not isinstance(record["record_hash"], str) or len(record["record_hash"]) != 12):
        errors.append("record_hash, when present, must be a 12-character self hash")
    return errors


def read_records(path: Path = LEDGER_PATH) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records = []
    with path.open("r", encoding="utf-8") as stream:
        for number, raw in enumerate(stream, 1):
            line = raw.rstrip("\n")
            if not line:
                raise EvidenceLedgerError(f"blank line at row {number}")
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise EvidenceLedgerError(f"invalid JSON at row {number}: {exc}") from exc
            if not isinstance(record, dict):
                raise EvidenceLedgerError(f"row {number} is not an object")
            records.append(record)
    return records


def verify_ledger(path: Path = LEDGER_PATH) -> tuple[bool, int, str]:
    try:
        records = read_records(path)
        previous = line_hash(ANCHOR)
        for index, record in enumerate(records, 1):
            errors = validate_record(record)
            if errors:
                return False, index, f"row {index}: " + "; ".join(errors)
            if record["seq"] != index:
                return False, index, f"row {index}: sequence mismatch"
            if record["prev_hash"] != previous:
                return False, index, f"row {index}: prev_hash mismatch (expected {previous})"
            if "record_hash" in record and record["record_hash"] != record_hash(record):
                return False, index, f"row {index}: record_hash mismatch"
            previous = record.get("record_hash") or record_hash(record)
        return True, len(records), f"chain intact ({len(records)} records)"
    except (OSError, EvidenceLedgerError) as exc:
        return False, 0, str(exc)


def append_record(record: dict[str, Any], path: Path = LEDGER_PATH) -> dict[str, Any]:
    ok, count, message = verify_ledger(path)
    if not ok:
        raise EvidenceLedgerError("refusing append to invalid ledger: " + message)
    item = dict(record)
    item["seq"] = count + 1
    existing = read_records(path)
    item["prev_hash"] = line_hash(ANCHOR) if not existing else (existing[-1].get("record_hash") or record_hash(existing[-1]))
    item["record_hash"] = record_hash(item)
    errors = validate_record(item)
    if errors:
        raise EvidenceLedgerError("invalid record: " + "; ".join(errors))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(canonical(item) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    return item


def main() -> int:
    parser = argparse.ArgumentParser(description="Nemoy Svidetel integration evidence ledger")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--verify", action="store_true")
    group.add_argument("--last", action="store_true")
    group.add_argument("--append-json", metavar="PATH")
    args = parser.parse_args()
    if args.verify:
        ok, count, message = verify_ledger()
        print(f"INTEGRATION_EVIDENCE: {message}")
        return 0 if ok else 1
    if args.last:
        records = read_records()
        if not records:
            print("integration evidence ledger empty")
            return 1
        print(json.dumps(records[-1], ensure_ascii=False, indent=2))
        return 0
    payload = json.loads(Path(args.append_json).read_text(encoding="utf-8"))
    record = append_record(payload)
    ok, count, message = verify_ledger()
    print(f"APPENDED: seq={record['seq']} subject={record['subject']}")
    print(f"INTEGRATION_EVIDENCE: {message}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
