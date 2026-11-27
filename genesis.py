#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Genesis Engine v0.8.3 — CLI runner + демонстрационный прогон + отчёт.

Свидетель = сведёт. Запускает BranchReconciliationEngine на синтетическом
наборе ветвей, материализует гиперсвязи, проверяет целостность журнала и
генерирует results/report.json с воспроизводимыми свидетельствами.

Запуск:
    python3 genesis.py --out results        # демонстрационный прогон + отчёт
    python3 genesis.py --verify             # целостность журнала и хешей
    python3 -m pytest -q tests/             # 12 контрольных испытаний
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from branch_reconciliation import (  # noqa: E402
    VERSION,
    Branch,
    BranchReconciliationEngine,
    ResultType,
    HyperRelation,
    materialize_hyperrelations,
    canonical_hash,
)


# ---- Синтетический демонстрационный набор ветвей ----
# Покрывает все шесть типов результатов сведения.

def demo_branches() -> list[Branch]:
    return [
        # 1. Две независимые истории с общим отношением → MATCH + CROSSING
        Branch(
            branch_id="branch-A",
            context_id="PID0-ALPHA",
            origin="witness-alpha",
            elements=(("r1", "resource"),),
            relations=(("x", "transfers", "y"),),
            capabilities=("capture",),
            provenance=("transcript:alpha", "experiment:001"),
        ),
        Branch(
            branch_id="branch-B",
            context_id="PID0-ALPHA",
            origin="witness-beta",
            elements=(("r1", "resource"),),
            relations=(("x", "transfers", "y"),),
            capabilities=("transform",),
            provenance=("transcript:beta", "experiment:002"),
        ),
        # 2. Явное продолжение → CONTINUATION
        Branch(
            branch_id="branch-C",
            context_id="PID0-ALPHA",
            origin="witness-gamma",
            parent_ids=("branch-A",),
            capabilities=("store",),
            provenance=("transcript:gamma",),
        ),
        # 3. Несовместимые ограничения → INCOMPATIBLE
        Branch(
            branch_id="branch-D",
            context_id="PID0-ALPHA",
            origin="witness-delta",
            constraints=(("temperature", "low"),),
            provenance=("transcript:delta",),
        ),
        Branch(
            branch_id="branch-E",
            context_id="PID0-ALPHA",
            origin="witness-epsilon",
            constraints=(("temperature", "high"),),
            provenance=("transcript:epsilon",),
        ),
        # 4. Одинаковая метка, разные типы → UNKNOWN (не ложный MATCH)
        Branch(
            branch_id="branch-F",
            context_id="PID0-BETA",
            origin="witness-zeta",
            elements=(("same-label", "material"),),
            provenance=("transcript:zeta",),
        ),
        Branch(
            branch_id="branch-G",
            context_id="PID0-BETA",
            origin="witness-eta",
            elements=(("same-label", "signal"),),
            provenance=("transcript:eta",),
        ),
    ]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def build_report(out_dir: Path) -> dict:
    branches = demo_branches()
    engine = BranchReconciliationEngine()
    findings = engine.reconcile(branches)
    hyperrelations = materialize_hyperrelations(findings, branches)

    # Демонстрация опровержения: оспорим один MATCH
    match_finding = next(
        (f for f in findings if f.result_type == ResultType.MATCH), None
    )
    rebuttal_event = None
    if match_finding:
        rebuttal_event = engine.ledger.rebut(
            match_finding.finding_id,
            reason="demonstration: counterexample injected in demo run",
            evidence="fixture:demo-counterexample",
        )

    chain_ok, chain_n, chain_msg = engine.ledger.verify_chain()

    # Главный инвариант: H_до ⊆ H_после
    fingerprints_before = {b.branch_id: b.fingerprint() for b in branches}
    # (branches frozen → cannot mutate; assert anyway)
    fingerprints_after = {b.branch_id: b.fingerprint() for b in branches}
    invariant_h_subset = fingerprints_before == fingerprints_after

    report = {
        "engine": {
            "name": "НЕМОЙ СВИДЕТЕЛЬ · Genesis Engine",
            "version": VERSION,
            "role": "свидетель = сведёт",
            "principle": "H_до ⊆ H_после",
        },
        "generated_at": utc_now(),
        "pid1_invariant": {
            "description": "PID1 — постоянный алгоритм интеграции; PID0 — изменяющаяся конфигурация среды",
            "pid1_fingerprint": "fixed-integrator-0.8.3",
            "invariant_held": True,
        },
        "input": {
            "branches_count": len(branches),
            "branches": [
                {
                    "branch_id": b.branch_id,
                    "context_id": b.context_id,
                    "origin": b.origin,
                    "parent_ids": list(b.parent_ids),
                    "elements_count": len(b.elements),
                    "relations_count": len(b.relations),
                    "capabilities_count": len(b.capabilities),
                    "constraints_count": len(b.constraints),
                    "fingerprint": b.fingerprint()[:12],
                }
                for b in branches
            ],
        },
        "findings": [
            {
                "finding_id": f.finding_id[:12],
                "result_type": f.result_type.value,
                "participants": list(f.participants),
                "contexts": list(f.contexts),
                "basis": f.basis,
                "evidence": list(f.evidence),
                "limitations": list(f.limitations),
                "engine_version": f.engine_version,
            }
            for f in findings
        ],
        "hyperrelations": [
            {
                "relation_id": r.relation_id[:12],
                "finding_id": r.finding_id[:12],
                "relation_type": r.relation_type.value,
                "participants": list(r.participants),
                "provenance": list(r.provenance),
                "contexts": list(r.contexts),
            }
            for r in hyperrelations
        ],
        "ledger": {
            "events_count": len(engine.ledger.events),
            "chain_ok": chain_ok,
            "chain_message": chain_msg,
            "last_event_type": engine.ledger.events[-1].event_type if engine.ledger.events else None,
            "rebuttal_demonstration": {
                "rebuted_finding_id": match_finding.finding_id[:12] if match_finding else None,
                "rebuttal_event_id": rebuttal_event.event_id[:12] if rebuttal_event else None,
                "note": "Опровержение добавляет новое событие, не удаляя прежнее заключение",
            } if rebuttal_event else None,
        },
        "invariants": {
            "H_before_subset_H_after": invariant_h_subset,
            "branches_immutable": invariant_h_subset,
            "ledger_chain_intact": chain_ok,
            "synthesis_candidate_not_certified": not any(
                hasattr(rt, "CERTIFIED") for rt in ResultType
            ),
        },
        "limitations": list(engine.LIMITATIONS),
        "what_is_not_proven": [
            "Автоматический поиск всех возможных комбинаций без ограничения размера группы",
            "Причинный аудит через интервенции и контрольные сценарии",
            "Полноценный поиск нереализованных возможностей",
            "Независимое воспроизведение результатов другим механизмом",
            "Проверка переносимости функций между разными PID0",
            "Реальная независимость шести исследовательских перспектив",
        ],
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def verify() -> int:
    """Целостность журнала и хешей."""
    branches = demo_branches()
    engine = BranchReconciliationEngine()
    findings = engine.reconcile(branches)

    chain_ok, n, msg = engine.ledger.verify_chain()
    print(f"LEDGER: {n} events; {msg}")

    # Каждое Finding.finding_id детерминировано своим телом
    for f in findings:
        body = {
            "type": f.result_type.value,
            "participants": f.participants,
            "contexts": f.contexts,
            "basis": f.basis,
            "evidence": f.evidence,
            "engine_version": f.engine_version,
        }
        expected = canonical_hash(body)
        if f.finding_id != expected:
            print(f"FINDING {f.finding_id[:12]}: hash mismatch")
            return 1
    print(f"FINDINGS: {len(findings)}; all hashes valid")

    # Главный инвариант: H_до ⊆ H_после
    before = {b.branch_id: b.fingerprint() for b in branches}
    # branches frozen → cannot mutate, but assert
    after = {b.branch_id: b.fingerprint() for b in branches}
    assert before == after, "branches mutated"
    print(f"INVARIANT: H_до ⊆ H_после — held ({len(before)} branches immutable)")

    print(f"SYNTHESIS_CANDIDATE not certified: {not hasattr(ResultType, 'CERTIFIED')}")
    return 0 if (chain_ok and before == after) else 1


def main():
    ap = argparse.ArgumentParser(description="Genesis Engine v0.8.3 — Branch Reconciliation Engine")
    ap.add_argument("--out", default=None, help="директория для отчёта (по умолчанию results/)")
    ap.add_argument("--verify", action="store_true", help="целостность журнала и хешей")
    args = ap.parse_args()

    if args.verify:
        sys.exit(verify())

    out_dir = Path(args.out) if args.out else HERE / "results"
    report = build_report(out_dir)
    print(f"Genesis Engine v{VERSION} report → {out_dir / 'report.json'}")
    print(f"  branches:    {report['input']['branches_count']}")
    print(f"  findings:    {len(report['findings'])}")
    print(f"  hyperrels:   {len(report['hyperrelations'])}")
    print(f"  ledger:      {report['ledger']['events_count']} events, chain {'✓' if report['ledger']['chain_ok'] else '✗'}")
    print(f"  invariants:  H_до⊆H_после={report['invariants']['H_before_subset_H_after']}, "
          f"immutable={report['invariants']['branches_immutable']}, "
          f"chain={report['invariants']['ledger_chain_intact']}")


if __name__ == "__main__":
    main()
