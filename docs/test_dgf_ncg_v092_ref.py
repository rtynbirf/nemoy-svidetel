#!/usr/bin/env python3
"""
Автономные тесты DGF-NCG v0.9.2
"""

import unittest
from dgf_ncg import (
    DGFNCGEngine, Branch, ResultType, GateStatus, VERSION, kolmogorov_proxy, MutationLab
)


def branch(name, **kw):
    return Branch(
        branch_id=name,
        context_id=kw.get("context", "PID0-A"),
        origin=kw.get("origin", f"origin-{name}"),
        elements=tuple(kw.get("elements", ())),
        relations=tuple(kw.get("relations", ())),
        capabilities=tuple(kw.get("capabilities", ())),
        constraints=tuple(kw.get("constraints", ())),
        parent_ids=tuple(kw.get("parents", ())),
        provenance=(f"fixture:{name}",),
    )


class TestDGFNCG(unittest.TestCase):

    def test_version(self):
        self.assertTrue(VERSION.startswith("0.9"))

    def test_shared_relation_match_crossing(self):
        eng = DGFNCGEngine(seed=1)
        a = branch("A", relations=(("x", "transfers", "y"),))
        b = branch("B", relations=(("x", "transfers", "y"),))
        res = eng.reconcile([a, b])
        types = {f.result_type for f in res}
        self.assertIn(ResultType.MATCH, types)
        self.assertIn(ResultType.CROSSING, types)
        self.assertNotIn(ResultType.CONTINUATION, types)

    def test_explicit_continuation(self):
        eng = DGFNCGEngine()
        p = branch("P")
        c = branch("C", parents=("P",))
        res = eng.reconcile([p, c])
        self.assertTrue(any(f.result_type == ResultType.CONTINUATION for f in res))

    def test_incompatible(self):
        eng = DGFNCGEngine()
        a = branch("A", constraints=(("temperature", "low"),))
        b = branch("B", constraints=(("temperature", "high"),))
        res = eng.reconcile([a, b])
        self.assertTrue(any(f.result_type == ResultType.INCOMPATIBLE for f in res))

    def test_synthesis_candidate(self):
        eng = DGFNCGEngine()
        a = branch("A", elements=(("r1", "resource"),), capabilities=("capture",))
        b = branch("B", elements=(("r1", "resource"),), capabilities=("transform",))
        c = branch("C", elements=(("r1", "resource"),), capabilities=("store",))
        res = eng.reconcile([a, b, c])
        syn = [f for f in res if f.result_type == ResultType.SYNTHESIS_CANDIDATE]
        self.assertTrue(syn)
        for f in syn:
            self.assertGreaterEqual(len(f.participants), 2)

    def test_source_immutability(self):
        eng = DGFNCGEngine()
        a = branch("A", capabilities=("capture",))
        b = branch("B", capabilities=("transform",))
        before = (a.fingerprint(), b.fingerprint())
        eng.reconcile([a, b])
        after = (a.fingerprint(), b.fingerprint())
        self.assertEqual(before, after)

    def test_gates_present_and_noncompensatory(self):
        eng = DGFNCGEngine()
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        res = eng.reconcile([a, b])
        for f in res:
            self.assertTrue(f.gates)
            names = {g.name for g in f.gates}
            for required in ("integrity", "possibility_coverage", "causality_local",
                             "complexity_consistency", "stability_lyapunov"):
                self.assertIn(required, names)
            # all_mandatory_passed is a pure conjunction
            status = {g.name: g.status for g in f.gates}
            expected = all(status.get(n) == GateStatus.PASS for n in
                           ("integrity", "possibility_coverage", "causality_local",
                            "complexity_consistency", "stability_lyapunov"))
            self.assertEqual(f.all_mandatory_passed(), expected)

    def test_complexity_proxy(self):
        data = {"a": 1, "b": [1, 2, 3], "c": "test"}
        c = kolmogorov_proxy(data)
        self.assertIn("ratio", c)
        self.assertIn("raw_len", c)
        self.assertIn("compressed_len", c)
        self.assertGreater(c["raw_len"], 0)

    def test_rebuttal_append_only(self):
        eng = DGFNCGEngine()
        a = branch("A", capabilities=("transport",))
        b = branch("B", capabilities=("transport",))
        res = eng.reconcile([a, b])
        finding = next(f for f in res if f.result_type == ResultType.MATCH)
        n = len(eng.ledger.events)
        eng.ledger.rebut(finding.finding_id, "counter", "ev")
        self.assertEqual(len(eng.ledger.events), n + 1)
        self.assertEqual(eng.ledger.events[-1].event_type, "REBUTTAL")

    def test_order_invariance(self):
        branches = [
            branch("A", relations=(("x", "r", "y"),)),
            branch("B", relations=(("x", "r", "y"),)),
            branch("C", elements=(("res", "resource"),), capabilities=("store",)),
        ]
        r1 = DGFNCGEngine(seed=3).reconcile(branches)
        r2 = DGFNCGEngine(seed=3).reconcile(list(reversed(branches)))
        self.assertEqual([f.finding_id for f in r1], [f.finding_id for f in r2])

    def test_unknown_when_no_relation(self):
        eng = DGFNCGEngine()
        a = branch("A", elements=(("a", "type1"),))
        b = branch("B", elements=(("b", "type2"),))
        res = eng.reconcile([a, b])
        self.assertTrue(any(f.result_type == ResultType.UNKNOWN for f in res))

    def test_mutation_lab_sensitivity(self):
        eng = DGFNCGEngine(seed=11)
        lab = MutationLab(eng)
        a = branch("A", relations=(("x", "transfers", "y"),))
        b = branch("B", relations=(("x", "transfers", "y"),))
        sens = lab.detect_sensitivity([a, b], lab.mutate_drop_relation)
        self.assertIn("changed", sens)
        self.assertIn("base_types", sens)
        self.assertIn("after_types", sens)


if __name__ == "__main__":
    unittest.main(verbosity=2)
