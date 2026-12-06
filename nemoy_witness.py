#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""НЕМОЙ СВИДЕТЕЛЬ · nemoy_witness.py — работающий механизм пасеки.

Запускается по cron (daily) или по dispatch. Читает состояние трёх органов
пасеки (factum/meta/noosetka) через GitHub API, производит DGF-NCG Findings
через движок v1.1.0, пишет их в append-only WITNESS_LEDGER.jsonl с sha256-chain.

Каждый Finding:
- имеет detached_statement + receipt (SCITT-inspired, receipt ≠ truth)
- имеет 5 некомпенсируемых gates
- доступен другим органам через WITNESS_LEDGER.jsonl (машиночитаемый)
- верифицируется через IndependentChecker.verify_dossier

Соты: append-only, prev_hash = sha256(prev raw line)[:12], anchor = sha256('NEMOY-WITNESS').

Запуск:
    python3 nemoy_witness.py --witness          # измерить органы + записать finding
    python3 nemoy_witness.py --verify-ledger    # целостность sha256-chain
    python3 nemoy_witness.py --last             # показать последний finding
    python3 nemoy_witness.py --dossier          # export reproducibility dossier
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from branch_reconciliation import (  # noqa: E402
    VERSION,
    Branch,
    DGFNCGEngine,
    ResultType,
    GateStatus,
    IndependentChecker,
    materialize_hyperrelations,
    canonical_hash,
)


LEDGER_PATH = HERE / "WITNESS_LEDGER.jsonl"
ANCHOR = "NEMOY-WITNESS"
OWNER = "rtynbirf"
TARGET_REPOS = ["factum", "meta", "noosetka"]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def line_hash(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:12]


# ---- Source 1: read organ states via GitHub API ----

def fetch_repo_file(repo: str, path: str, token: str | None = None) -> dict | str | None:
    """Read a file from a repo via GitHub Contents API. Returns parsed JSON or raw text."""
    token = token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"token {token}"
    url = f"https://api.github.com/repos/{OWNER}/{repo}/contents/{path}"
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8"))
        if data.get("encoding") != "base64":
            return None
        import base64
        content = base64.b64decode(data["content"]).decode("utf-8")
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            return content
    except Exception as e:
        return {"_error": f"{type(e).__name__}: {e}"}


def fetch_organ_states(token: str | None = None) -> dict:
    """Read state of all 3 organs."""
    states = {}
    # factum: pulse.json (LIVE/STALE), JOURNAL.md chain integrity via factum.py --verify is not API-callable,
    # so we read pulse.json which already contains chain_ok.
    states["factum"] = fetch_repo_file("factum", "pulse.json", token) or {}
    # meta: map.json (repos_count, repos_hash, generated_at)
    states["meta"] = fetch_repo_file("meta", "map.json", token) or {}
    # noosetka: noo/snapshot.json (home, counters)
    states["noosetka"] = fetch_repo_file("noosetka", "noo/snapshot.json", token) or {}
    return states


def summarize_organ_state(repo: str, state: dict) -> dict:
    """Extract a compact summary for the witness."""
    if "_error" in state:
        return {"repo": repo, "available": False, "error": state["_error"]}
    if repo == "factum":
        return {
            "repo": repo,
            "available": True,
            "pulse_status": state.get("status"),
            "pulse_age_hours": state.get("value"),
            "chain_ok": state.get("chain_ok"),
            "beats": state.get("beats"),
            "last_beat_utc": state.get("last_beat_utc"),
            "worlds": {k: v.get("verdict") for k, v in state.get("worlds", {}).items()},
        }
    if repo == "meta":
        return {
            "repo": repo,
            "available": True,
            "generated_at": state.get("generated_at"),
            "repos_count": state.get("repos_count") or state.get("repos_listed"),
            "repos_hash": state.get("repos_hash"),
            "stars": state.get("stars"),
            "forks": state.get("forks"),
        }
    if repo == "noosetka":
        return {
            "repo": repo,
            "available": True,
            "generated_utc": state.get("generated_utc"),
            "home": state.get("home"),
            "counters": state.get("counters"),
        }
    return {"repo": repo, "available": False, "error": "unknown repo"}


# ---- Source 2: build Branches from organ states ----

def branches_from_states(states: dict) -> list[Branch]:
    """Each organ becomes a Branch. The branch_id is the repo name.
    All branches share context_id 'APIARY-PID0' (they're observed at the same time).
    The origin is the witness run timestamp.
    """
    timestamp = utc_now()
    branches = []
    for repo in TARGET_REPOS:
        state = states.get(repo, {})
        summary = summarize_organ_state(repo, state)
        # Elements: typed identifiers for cross-organ matching
        elements = []
        if summary.get("available"):
            elements.append(("apiary", "rtynbirf"))  # all organs belong to the same apiary
            elements.append(("owner", OWNER))
        # Capabilities: what this organ does
        capabilities = []
        if repo == "factum":
            capabilities.extend(["heartbeat", "verify_chain", "pulse_monitor"])
            if summary.get("pulse_status") == "LIVE":
                capabilities.append("live")
        elif repo == "meta":
            capabilities.extend(["map", "drift_detect"])
        elif repo == "noosetka":
            capabilities.extend(["badge", "world_state"])
        # Constraints: status indicators
        constraints = []
        if repo == "factum" and summary.get("available"):
            constraints.append(("pulse_status", str(summary.get("pulse_status", "UNKNOWN"))))
            constraints.append(("chain_ok", str(summary.get("chain_ok", False))))
        elif repo == "meta" and summary.get("available"):
            constraints.append(("repos_count", str(summary.get("repos_count", 0))))
        elif repo == "noosetka" and summary.get("available"):
            constraints.append(("home", str(summary.get("home", "UNKNOWN"))))
        branches.append(Branch(
            branch_id=f"organ-{repo}",
            context_id="APIARY-PID0",
            origin=f"witness-run:{timestamp}",
            elements=tuple(elements),
            capabilities=tuple(capabilities),
            constraints=tuple(constraints),
            provenance=(f"github:{OWNER}/{repo}", f"fetched_at:{timestamp}"),
        ))
    return branches


# ---- Witness: produce Finding and record ----

def record_finding(states: dict, branches: list[Branch]) -> dict:
    """Run DGFNCGEngine.reconcile() on the organ branches, build a witness record."""
    engine = DGFNCGEngine(seed=42)
    findings = engine.reconcile(branches)

    # Pick the most informative finding (prefer MATCH/CROSSING/SYNTHESIS_CANDIDATE over UNKNOWN)
    priority = {
        ResultType.SYNTHESIS_CANDIDATE: 5,
        ResultType.CROSSING: 4,
        ResultType.MATCH: 3,
        ResultType.CONTINUATION: 2,
        ResultType.INCOMPATIBLE: 1,
        ResultType.UNKNOWN: 0,
    }
    findings_sorted = sorted(findings, key=lambda f: -priority.get(f.result_type, 0))
    primary = findings_sorted[0] if findings_sorted else None

    if primary is None:
        # No findings — create a synthetic UNKNOWN finding
        return {
            "finding_id": None,
            "result_type": "NO_BRANCHES",
            "note": "no organ branches to reconcile",
        }

    # Build the witness record
    stmt = primary.to_detached_statement()
    summaries = {repo: summarize_organ_state(repo, states.get(repo, {})) for repo in TARGET_REPOS}

    record = {
        "seq": 0,  # filled by caller
        "timestamp": utc_now(),
        "engine_version": VERSION,
        "finding_id": primary.finding_id[:12],
        "result_type": primary.result_type.value,
        "participants": list(primary.participants),
        "basis": primary.basis,
        "all_mandatory_passed": primary.all_mandatory_passed(),
        "gates": [
            {"name": g.name, "status": g.status.value, "detail": g.detail}
            for g in primary.gates
        ],
        "complexity_ratio": primary.complexity.get("ratio"),
        "complexity_hint": primary.complexity.get("complexity_hint"),
        "observation": summaries,
        "detached_statement": stmt,
        "all_findings_count": len(findings),
        "limitations": list(primary.limitations),
    }
    return record


# ---- Append-only ledger with sha256-chain ----

def read_ledger() -> list[dict]:
    if not LEDGER_PATH.exists():
        return []
    records = []
    with open(LEDGER_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return records


def append_to_ledger(record: dict) -> dict:
    """Append record to WITNESS_LEDGER.jsonl with sha256-chain."""
    existing = read_ledger()
    seq = len(existing) + 1
    record["seq"] = seq
    # Compute prev_hash from anchor or previous raw line
    if not existing:
        prev_hash = line_hash(ANCHOR)
    else:
        # prev_hash = sha256 of previous record's canonical JSON
        prev_record = existing[-1]
        prev_raw = json.dumps(prev_record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        prev_hash = line_hash(prev_raw)
    record["prev_hash"] = prev_hash

    # Write append-only
    line = json.dumps(record, ensure_ascii=False, sort_keys=False, separators=(",", ":"))
    with open(LEDGER_PATH, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    return record


def verify_ledger() -> tuple[bool, int, str]:
    """Verify sha256-chain: prev_hash[i] == sha256(prev record's canonical JSON)[:12]."""
    records = read_ledger()
    if not records:
        return False, 0, "ledger empty"
    for i, r in enumerate(records):
        expected = line_hash(ANCHOR) if i == 0 else line_hash(
            json.dumps(records[i-1], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        )
        if r.get("prev_hash") != expected:
            return False, i + 1, f"row {i+1}: prev_hash mismatch (expected {expected}, got {r.get('prev_hash')})"
    return True, len(records), f"chain intact ({len(records)} records)"


# ---- Reproducibility dossier for external verification ----

def export_dossier() -> dict:
    """Build a reproducibility dossier from the current ledger state.
    Other organs can verify structure/hash integrity via IndependentChecker.verify_dossier(); this does not attest semantic truth or independent error origin."""
    records = read_ledger()
    if not records:
        return {"error": "ledger empty"}
    # Build branches from the last record's observation
    last = records[-1]
    states = last.get("observation", {})
    # Reconstruct branches
    branches = []
    timestamp = last.get("timestamp", utc_now())
    for repo in TARGET_REPOS:
        summary = states.get(repo, {})
        if not summary.get("available"):
            continue
        elements = (("apiary", "rtynbirf"), ("owner", OWNER))
        capabilities = []
        if repo == "factum": capabilities = ["heartbeat", "verify_chain", "pulse_monitor"]
        elif repo == "meta": capabilities = ["map", "drift_detect"]
        elif repo == "noosetka": capabilities = ["badge", "world_state"]
        constraints = tuple((k, str(v)) for k, v in summary.items() if k in
                            ("pulse_status", "chain_ok", "repos_count", "home"))
        branches.append(Branch(
            branch_id=f"organ-{repo}",
            context_id="APIARY-PID0",
            origin=f"witness-run:{timestamp}",
            elements=elements,
            capabilities=tuple(capabilities),
            constraints=constraints,
            provenance=(f"github:{OWNER}/{repo}", f"fetched_at:{timestamp}"),
        ))
    # Build dossier
    engine = DGFNCGEngine(seed=42)
    findings = engine.reconcile(branches)
    dossier = engine.export_reproducibility_dossier(branches)
    dossier["witness_ledger_seq"] = last.get("seq")
    dossier["witness_ledger_count"] = len(records)
    dossier["witness_ledger_chain_ok"] = verify_ledger()[0]
    return dossier


# ---- CLI ----

def main():
    ap = argparse.ArgumentParser(description="nemoy-svidetel witness — работающий механизм пасеки")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--witness", action="store_true", help="измерить органы + записать finding в ledger")
    g.add_argument("--verify-ledger", action="store_true", help="целостность sha256-chain")
    g.add_argument("--last", action="store_true", help="показать последний finding")
    g.add_argument("--dossier", action="store_true", help="export reproducibility dossier")
    ap.add_argument("--token", default=None, help="GitHub token (по умолчанию env GITHUB_TOKEN)")
    args = ap.parse_args()

    if args.verify_ledger:
        ok, n, msg = verify_ledger()
        print(f"WITNESS_LEDGER: {msg}")
        sys.exit(0 if ok else 1)

    if args.last:
        records = read_ledger()
        if not records:
            print("ledger empty")
            sys.exit(1)
        last = records[-1]
        print(json.dumps(last, ensure_ascii=False, indent=2))
        return

    if args.dossier:
        dossier = export_dossier()
        print(json.dumps(dossier, ensure_ascii=False, indent=2))
        return

    if args.witness:
        token = args.token or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        states = fetch_organ_states(token)
        branches = branches_from_states(states)
        record = record_finding(states, branches)
        appended = append_to_ledger(record)
        ok, n, msg = verify_ledger()
        print(f"WITNESS: seq={appended['seq']} result={appended['result_type']} "
              f"all_mandatory_passed={appended['all_mandatory_passed']} "
              f"participants={appended['participants']}")
        print(f"  gates: {[(g['name'], g['status']) for g in appended['gates']]}")
        print(f"  complexity: ratio={appended.get('complexity_ratio')} hint={appended.get('complexity_hint')}")
        print(f"  observations: {len(appended['observation'])} organs")
        print(f"LEDGER: {msg}")
        return

    ap.print_help()


if __name__ == "__main__":
    main()
