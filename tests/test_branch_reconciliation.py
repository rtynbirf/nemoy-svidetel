#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""12 контрольных испытаний Branch Reconciliation Engine v0.8.3.

Тесты проверяют соблюдение заявленных контрактов самого механизма —
не «правильно ли мир устроен», а выполняет ли свидетель свои инварианты.

Запуск:
    python3 -m pytest -q tests/
    python3 -m unittest -v tests/test_branch_reconciliation.py
"""
import unittest

from branch_reconciliation import (
    Branch,
    BranchReconciliationEngine,
    ResultType,
)


def branch(
    name,
    *,
    context="PID0-A",
    origin=None,
    elements=(),
    relations=(),
    capabilities=(),
    constraints=(),
    parents=(),
):
    return Branch(
        branch_id=name,
        context_id=context,
        origin=origin or f"origin-{name}",
        elements=tuple(elements),
        relations=tuple(relations),
        capabilities=tuple(capabilities),
        constraints=tuple(constraints),
        parent_ids=tuple(parents),
        provenance=(f"fixture:{name}",),
    )


def types(findings):
    return {f.result_type for f in findings}


class TestBranchReconciliation(unittest.TestCase):

    def test_01_independent_histories_shared_relation(self):
        a = branch(
            "A",
            relations=(("x", "transfers", "y"),),
        )
        b = branch(
            "B",
            relations=(("x", "transfers", "y"),),
        )

        result = BranchReconciliationEngine().reconcile([a, b])

        self.assertIn(ResultType.MATCH, types(result))
        self.assertIn(ResultType.CROSSING, types(result))
        self.assertNotIn(ResultType.CONTINUATION, types(result))

    def test_02_same_function_different_origin(self):
        a = branch("A", capabilities=("transport",))
        b = branch("B", capabilities=("transport",))

        result = BranchReconciliationEngine().reconcile([a, b])

        self.assertIn(ResultType.MATCH, types(result))
        self.assertNotIn(ResultType.CONTINUATION, types(result))

    def test_03_multiple_branches_synthesis_candidate(self):
        a = branch(
            "A",
            elements=(("resource-1", "resource"),),
            capabilities=("capture",),
        )
        b = branch(
            "B",
            elements=(("resource-1", "resource"),),
            capabilities=("transform",),
        )
        c = branch(
            "C",
            elements=(("resource-1", "resource"),),
            capabilities=("store",),
        )

        result = BranchReconciliationEngine().reconcile([a, b, c])

        candidates = [
            f for f in result
            if f.result_type == ResultType.SYNTHESIS_CANDIDATE
        ]

        self.assertTrue(candidates)
        self.assertTrue(all(len(f.participants) >= 2 for f in candidates))

    def test_04_incompatible_constraints(self):
        a = branch("A", constraints=(("temperature", "low"),))
        b = branch("B", constraints=(("temperature", "high"),))

        result = BranchReconciliationEngine().reconcile([a, b])

        self.assertIn(ResultType.INCOMPATIBLE, types(result))

    def test_05_context_change_does_not_rewrite_origin(self):
        a = branch(
            "A",
            context="PID0-OLD",
            origin="origin-A",
            elements=(("r", "resource"),),
            capabilities=("capture",),
        )
        b = branch(
            "B",
            context="PID0-NEW",
            origin="origin-B",
            elements=(("r", "resource"),),
            capabilities=("transform",),
        )

        before_a = a.fingerprint()
        before_b = b.fingerprint()

        result = BranchReconciliationEngine().reconcile([a, b])

        self.assertEqual(a.origin, "origin-A")
        self.assertEqual(b.origin, "origin-B")
        self.assertEqual(a.fingerprint(), before_a)
        self.assertEqual(b.fingerprint(), before_b)

        # Разные контексты не дают автоматического кандидата
        # синтеза в одном PID0.
        self.assertNotIn(ResultType.SYNTHESIS_CANDIDATE, types(result))

    def test_06_same_label_different_types_is_not_match(self):
        a = branch("A", elements=(("same-label", "material"),))
        b = branch("B", elements=(("same-label", "signal"),))

        result = BranchReconciliationEngine().reconcile([a, b])

        self.assertNotIn(ResultType.MATCH, types(result))
        self.assertIn(ResultType.UNKNOWN, types(result))

    def test_07_explicit_continuation(self):
        parent = branch("P")
        child = branch("C", parents=("P",))

        result = BranchReconciliationEngine().reconcile([parent, child])

        self.assertIn(ResultType.CONTINUATION, types(result))

    def test_08_order_invariance(self):
        branches = [
            branch("A", relations=(("x", "r", "y"),)),
            branch("B", relations=(("x", "r", "y"),)),
            branch(
                "C",
                elements=(("resource", "resource"),),
                capabilities=("store",),
            ),
        ]

        first = BranchReconciliationEngine().reconcile(branches)
        second = BranchReconciliationEngine().reconcile(
            list(reversed(branches))
        )

        self.assertEqual(
            [f.finding_id for f in first],
            [f.finding_id for f in second],
        )

    def test_09_irrelevant_branch_does_not_change_existing_pair(self):
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        unrelated = branch(
            "Z",
            elements=(("alien", "unrelated"),),
            capabilities=("unrelated",),
        )

        engine = BranchReconciliationEngine()
        base = engine.reconcile([a, b])
        extended = engine.reconcile([a, b, unrelated])

        base_ids = {
            f.finding_id for f in base
            if set(f.participants) == {"A", "B"}
        }
        extended_ids = {
            f.finding_id for f in extended
            if set(f.participants) == {"A", "B"}
        }

        self.assertEqual(base_ids, extended_ids)

    def test_10_rebuttal_does_not_delete_finding(self):
        engine = BranchReconciliationEngine()
        a = branch("A", capabilities=("transport",))
        b = branch("B", capabilities=("transport",))

        result = engine.reconcile([a, b])
        finding = next(
            f for f in result if f.result_type == ResultType.MATCH
        )

        original_events = engine.ledger.events
        engine.ledger.rebut(
            finding.finding_id,
            reason="counterexample",
            evidence="fixture:counterexample-1",
        )

        self.assertEqual(
            engine.ledger.events[:len(original_events)],
            original_events,
        )
        self.assertEqual(len(engine.ledger.events), len(original_events) + 1)
        self.assertEqual(engine.ledger.events[-1].event_type, "REBUTTAL")

    def test_11_no_automatic_integrity_certification(self):
        a = branch(
            "A",
            elements=(("r", "resource"),),
            capabilities=("capture",),
        )
        b = branch(
            "B",
            elements=(("r", "resource"),),
            capabilities=("transform",),
        )

        result = BranchReconciliationEngine().reconcile([a, b])

        self.assertIn(ResultType.SYNTHESIS_CANDIDATE, types(result))
        self.assertFalse(hasattr(ResultType, "CERTIFIED"))
        self.assertFalse(hasattr(ResultType, "PROVEN_WHOLE"))

    def test_12_source_branches_are_immutable(self):
        a = branch("A", capabilities=("capture",))
        b = branch("B", capabilities=("transform",))

        before = (a.fingerprint(), b.fingerprint())

        BranchReconciliationEngine().reconcile([a, b])

        after = (a.fingerprint(), b.fingerprint())
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main(verbosity=2)
