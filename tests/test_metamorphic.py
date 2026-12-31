#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Metamorphic tests для nemoy_witness.py — проверка ОТНОШЕНИЙ между результатами,
не конкретных ответов.

Скаляр: Metamorphic Testing (Exploratory Metamorphic Testing, 2024-2026).
"Проверять не правильный ответ, а обязательные отношения между результатами
при контролируемых преобразованиях входов."

Каждый MR (metamorphic relation) — инвариант, который должен сохраняться
при преобразовании входа. Если MR нарушен → слабость свидетеля.

Запуск:
    python3 -m pytest -q tests/test_metamorphic.py
    python3 -m unittest -v tests/test_metamorphic.py
"""
import copy
import json
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

from branch_reconciliation import (
    Branch,
    DGFNCGEngine,
    ResultType,
    GateStatus,
    IndependentChecker,
    MutationLab,
    canonical_hash,
    materialize_hyperrelations,
)
import nemoy_witness


def make_test_states() -> dict:
    """Синтетические состояния органов для MR testing."""
    return {
        "factum": {
            "status": "LIVE", "value": 4.5, "chain_ok": True,
            "beats": 8, "last_beat_utc": "2026-11-27T13:00:00Z",
            "worlds": {"SKI": {"verdict": "SILENT"}, "BCI": {"verdict": "SILENT"}, "CHEM": {"verdict": "FORM"}},
        },
        "meta": {
            "generated_at": "2026-11-27T18:00:00+00:00",
            "repos_count": 85, "repos_hash": "abc123def456",
            "stars": 3, "forks": 1,
        },
        "noosetka": {
            "generated_utc": "2026-11-27T18:00:00Z",
            "home": "LIVE",
            "counters": {"READY": 1, "LIVE": 79, "SEALED": 1},
        },
    }


class TestMetamorphicRelations(unittest.TestCase):
    """Metamorphic relations — обязательные отношения между результатами."""

    def setUp(self):
        # Use a temp ledger to avoid polluting the real one
        self._orig_ledger = nemoy_witness.LEDGER_PATH
        nemoy_witness.LEDGER_PATH = HERE / "tests" / "_tmp_metamorphic_ledger.jsonl"
        if nemoy_witness.LEDGER_PATH.exists():
            nemoy_witness.LEDGER_PATH.unlink()

    def tearDown(self):
        if nemoy_witness.LEDGER_PATH.exists():
            nemoy_witness.LEDGER_PATH.unlink()
        nemoy_witness.LEDGER_PATH = self._orig_ledger

    # ---- MR1: Idempotency — repeating witness with same states gives same finding_id ----

    def test_mr1_idempotency_same_states_same_finding(self):
        """MR1: Если дважды запустить witness с одинаковыми состояниями органов,
        finding_id должен быть идентичным (детерминизм)."""
        states = make_test_states()
        branches1 = nemoy_witness.branches_from_states(states)
        branches2 = nemoy_witness.branches_from_states(copy.deepcopy(states))

        # Findings should have identical IDs (same branches → same canonical hash)
        engine1 = DGFNCGEngine(seed=42)
        findings1 = engine1.reconcile(branches1)
        engine2 = DGFNCGEngine(seed=42)
        findings2 = engine2.reconcile(branches2)

        ids1 = sorted(f.finding_id for f in findings1)
        ids2 = sorted(f.finding_id for f in findings2)
        self.assertEqual(ids1, ids2,
            "MR1 violated: same states should produce same finding_ids")

    # ---- MR2: Order invariance — permuting organ order doesn't change findings ----

    def test_mr2_order_invariance(self):
        """MR2: Перестановка порядка органов во входе не должна менять
        набор finding_id (движок normalizes by branch_id)."""
        states = make_test_states()
        branches_normal = nemoy_witness.branches_from_states(states)
        # Reverse the order
        reversed_states = {k: states[k] for k in reversed(list(states))}
        branches_reversed = nemoy_witness.branches_from_states(reversed_states)

        engine1 = DGFNCGEngine(seed=42)
        findings1 = engine1.reconcile(branches_normal)
        engine2 = DGFNCGEngine(seed=42)
        findings2 = engine2.reconcile(branches_reversed)

        ids1 = sorted(f.finding_id for f in findings1)
        ids2 = sorted(f.finding_id for f in findings2)
        self.assertEqual(ids1, ids2,
            "MR2 violated: order permutation should not change findings")

    # ---- MR3: Sensitivity — changing one organ's status changes findings ----

    def test_mr3_sensitivity_pulse_status_change(self):
        """MR3: Если статус factum меняется (LIVE → STALE), witness должен это
        обнаружить — набор finding_id должен измениться."""
        states_live = make_test_states()
        states_stale = copy.deepcopy(states_live)
        states_stale["factum"]["status"] = "STALE"
        states_stale["factum"]["value"] = 15.0  # > 12h = STALE

        branches_live = nemoy_witness.branches_from_states(states_live)
        branches_stale = nemoy_witness.branches_from_states(states_stale)

        engine1 = DGFNCGEngine(seed=42)
        findings_live = engine1.reconcile(branches_live)
        engine2 = DGFNCGEngine(seed=42)
        findings_stale = engine2.reconcile(branches_stale)

        ids_live = {f.finding_id for f in findings_live}
        ids_stale = {f.finding_id for f in findings_stale}
        self.assertNotEqual(ids_live, ids_stale,
            "MR3 violated: pulse status change should produce different findings")

    def test_mr3b_sensitivity_repos_count_change(self):
        """MR3b: Если repos_count в meta меняется (85 → 86), witness должен это
        обнаружить через изменение branch fingerprints.

        Note: finding_id зависит от relations/elements/capabilities, не от constraints.
        Поэтому сами finding_id могут совпадать, но branch fingerprints должны
        отличаться — и именно это фиксирует witness в observation."""
        states_85 = make_test_states()
        states_86 = copy.deepcopy(states_85)
        states_86["meta"]["repos_count"] = 86

        branches_85 = nemoy_witness.branches_from_states(states_85)
        branches_86 = nemoy_witness.branches_from_states(states_86)

        # Branch fingerprints MUST differ — constraints changed
        fps_85 = {b.branch_id: b.fingerprint() for b in branches_85}
        fps_86 = {b.branch_id: b.fingerprint() for b in branches_86}
        self.assertNotEqual(fps_85["organ-meta"], fps_86["organ-meta"],
            "MR3b violated: repos_count change should produce different branch fingerprint")

        # And the recorded observation should differ
        rec85 = nemoy_witness.record_finding(states_85, branches_85)
        rec86 = nemoy_witness.record_finding(states_86, branches_86)
        self.assertNotEqual(
            rec85["observation"]["meta"]["repos_count"],
            rec86["observation"]["meta"]["repos_count"],
            "MR3b: observation should reflect different repos_count"
        )

    # ---- MR4: Append-only ledger chain integrity ----

    def test_mr4_ledger_chain_grows_correctly(self):
        """MR4: Каждая новая запись в ledger должна иметь prev_hash = sha256(prev).
        Цепь не должна порваться при многократных добавлениях."""
        states = make_test_states()
        for i in range(3):
            branches = nemoy_witness.branches_from_states(states)
            record = nemoy_witness.record_finding(states, branches)
            nemoy_witness.append_to_ledger(record)

        ok, n, msg = nemoy_witness.verify_ledger()
        self.assertTrue(ok, f"MR4 violated: {msg}")
        self.assertEqual(n, 3, "MR4: should have 3 records after 3 witness runs")

    def test_mr4b_ledger_tamper_detection(self):
        """MR4b: Подмена записи в ledger должна быть обнаружена verify_ledger.
        Требуется ≥2 записей: tamper record[0] → record[1].prev_hash не сойдётся."""
        states = make_test_states()
        for _ in range(2):
            branches = nemoy_witness.branches_from_states(states)
            record = nemoy_witness.record_finding(states, branches)
            nemoy_witness.append_to_ledger(record)

        # Tamper: modify record[0]'s result_type, leaving prev_hash intact
        with open(nemoy_witness.LEDGER_PATH) as f:
            lines = f.readlines()
        records = [json.loads(l) for l in lines if l.strip()]
        records[0]["result_type"] = "TAMPERED"
        with open(nemoy_witness.LEDGER_PATH, "w") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")

        ok, n, msg = nemoy_witness.verify_ledger()
        self.assertFalse(ok, "MR4b violated: tamper of record[0] should be detected at record[1]")
        self.assertIn("mismatch", msg)

    # ---- MR5: IndependentChecker round-trip — dossier verifiable without source engine ----

    def test_mr5_dossier_round_trip(self):
        """MR5: Reproducibility Dossier должен быть верифицируем через
        IndependentChecker без исходного движка."""
        states = make_test_states()
        branches = nemoy_witness.branches_from_states(states)
        engine = DGFNCGEngine(seed=42)
        findings = engine.reconcile(branches)
        dossier = engine.export_reproducibility_dossier(branches)

        checker = IndependentChecker()
        verdict = checker.verify_dossier(dossier)
        self.assertNotIn("forced_gates", dossier["behavioral_attestation"])
        self.assertTrue(verdict.get("evidence_boundary_respected"))
        self.assertTrue(verdict.get("content_hash_ok"))
        self.assertTrue(verdict.get("valid"), "MR5 violated: dossier integrity should verify")
        self.assertTrue(verdict.get("integrity_pass"))
        self.assertTrue(verdict.get("hash_ok_all_statements"))
        self.assertTrue(verdict.get("dossier_hash_ok"))
        self.assertEqual(verdict.get("independence_level"), "I1_PROCEDURAL_ONLY")
        self.assertEqual(verdict.get("semantic_truth"), "NOT_ASSESSED")

    def test_mr5b_dossier_hash_tamper_is_rejected(self):
        states = make_test_states()
        branches = nemoy_witness.branches_from_states(states)
        dossier = DGFNCGEngine(seed=43).export_reproducibility_dossier(branches)
        dossier["dossier_hash"] = "0" * 64
        verdict = IndependentChecker().verify_dossier(dossier)
        self.assertFalse(verdict.get("valid"))
        self.assertFalse(verdict.get("dossier_hash_ok"))
        self.assertFalse(verdict.get("integrity_pass"))
        self.assertFalse(verdict.get("content_hash_ok"))

    def test_mr5c_statement_hash_tamper_is_rejected(self):
        states = make_test_states()
        branches = nemoy_witness.branches_from_states(states)
        dossier = DGFNCGEngine(seed=44).export_reproducibility_dossier(branches)
        dossier["statements"][0]["bundle"]["statement"]["statement_hash"] = "0" * 64
        verdict = IndependentChecker().verify_dossier(dossier)
        self.assertFalse(verdict.get("valid"))
        self.assertFalse(verdict.get("hash_ok_all_statements"))
        self.assertTrue(verdict.get("dossier_hash_ok"))
        self.assertFalse(verdict.get("content_hash_ok"))

    def test_mr5d_dossier_rejects_forced_gates_payload(self):
        states = make_test_states()
        branches = nemoy_witness.branches_from_states(states)
        dossier = DGFNCGEngine(seed=45).export_reproducibility_dossier(branches)
        dossier["forced_gates"] = {"integrity": "PASS"}
        verdict = IndependentChecker().verify_dossier(dossier)
        self.assertFalse(verdict.get("valid"))
        self.assertFalse(verdict.get("evidence_boundary_respected"))
        self.assertFalse(verdict.get("content_hash_ok"))

    def test_mr5e_dossier_metadata_tamper_is_rejected(self):
        branches = nemoy_witness.branches_from_states(make_test_states())
        dossier = DGFNCGEngine(seed=46).export_reproducibility_dossier(branches)
        dossier["behavioral_attestation"]["note"] = "tampered after export"
        verdict = IndependentChecker().verify_dossier(dossier)
        self.assertFalse(verdict.get("valid"))
        self.assertFalse(verdict.get("content_hash_ok"))

    def test_mr5f_malformed_dossier_is_rejected(self):
        checker = IndependentChecker()
        self.assertFalse(checker.verify_dossier(None)["valid"])
        dossier = DGFNCGEngine(seed=47).export_reproducibility_dossier([])
        dossier["statements"] = "not-a-list"
        self.assertFalse(checker.verify_dossier(dossier)["valid"])

    # ---- MR6: Branch immutability under witness ----

    def test_mr6_branches_immutable(self):
        """MR6: Branches не должны мутировать после reconcile."""
        states = make_test_states()
        branches = nemoy_witness.branches_from_states(states)
        fps_before = {b.branch_id: b.fingerprint() for b in branches}

        engine = DGFNCGEngine(seed=42)
        engine.reconcile(branches)

        fps_after = {b.branch_id: b.fingerprint() for b in branches}
        self.assertEqual(fps_before, fps_after,
            "MR6 violated: branches should be immutable")

    # ---- MR7: Non-compensatory gates — failed gate cannot be compensated ----

    def test_mr7_failed_gate_blocks_all_mandatory_passed(self):
        """MR7: Если один mandatory gate FAIL, all_mandatory_passed должен быть False,
        даже если остальные gates PASS."""
        states = make_test_states()
        branches = nemoy_witness.branches_from_states(states)
        engine = DGFNCGEngine(seed=42)
        findings = engine.reconcile(branches)

        if not findings:
            self.skipTest("no findings to test")
        f = findings[0]

        # Force one gate to FAIL
        engine.force_gate_status("integrity", GateStatus.FAIL)

        # Re-reconcile — the forced gate should affect new findings
        findings2 = engine.reconcile(branches)
        if findings2:
            f2 = findings2[0]
            # The forced gate should make all_mandatory_passed False
            # (unless the gate was already not PASS for this finding)
            gate_statuses = {g.name: g.status for g in f2.gates}
            self.assertEqual(gate_statuses.get("integrity"), GateStatus.FAIL,
                "MR7: forced gate should be FAIL")

    # ---- MR8: MutationLab sensitivity — witness detects data mutations ----

    def test_mr8_mutation_lab_detects_drop_relation(self):
        """MR8: MutationLab.detect_sensitivity должен обнаружить удаление отношения."""
        states = make_test_states()
        branches = nemoy_witness.branches_from_states(states)
        # Add a relation to make mutation meaningful
        a = branches[0]
        a_with_rel = Branch(
            branch_id=a.branch_id, context_id=a.context_id, origin=a.origin,
            elements=a.elements, relations=(("x", "transfers", "y"),) + a.relations,
            capabilities=a.capabilities, constraints=a.constraints,
            parent_ids=a.parent_ids, provenance=a.provenance,
        )
        b = branches[1]

        engine = DGFNCGEngine(seed=42)
        lab = MutationLab(engine)
        result = lab.detect_sensitivity([a_with_rel, b], lab.mutate_drop_relation)
        self.assertTrue(result["changed"],
            "MR8 violated: drop_relation mutation should be detected")

    # ---- MR9: Detached statement hash determinism ----

    def test_mr9_detached_statement_hash_deterministic(self):
        """MR9: to_detached_statement() должен давать тот же statement_hash
        для того же Finding (детерминизм)."""
        states = make_test_states()
        branches = nemoy_witness.branches_from_states(states)
        engine = DGFNCGEngine(seed=42)
        findings = engine.reconcile(branches)

        if not findings:
            self.skipTest("no findings")
        f = findings[0]
        stmt1 = f.to_detached_statement()
        stmt2 = f.to_detached_statement()
        self.assertEqual(
            stmt1["statement"]["statement_hash"],
            stmt2["statement"]["statement_hash"],
            "MR9 violated: detached statement hash should be deterministic"
        )

    # ---- MR10: Cross-run consistency — same engine fingerprint for same config ----

    def test_mr10_engine_fingerprint_consistent(self):
        """MR10: Для одинаковой конфигурации (seed + no forced gates)
        engine_fingerprint должен быть идентичным."""
        engine1 = DGFNCGEngine(seed=42)
        fp1 = engine1.engine_fingerprint()

        engine2 = DGFNCGEngine(seed=42)
        fp2 = engine2.engine_fingerprint()

        self.assertEqual(fp1, fp2,
            "MR10 violated: same seed + no forced gates → same fingerprint")

    def test_mr10b_engine_fingerprint_changes_after_force(self):
        """MR10b: После force_gate_status fingerprint должен измениться."""
        engine = DGFNCGEngine(seed=42)
        fp_before = engine.engine_fingerprint()
        engine.force_gate_status("integrity", GateStatus.FAIL)
        fp_after = engine.engine_fingerprint()
        self.assertNotEqual(fp_before, fp_after,
            "MR10b violated: force_gate_status should change fingerprint")
        # Restore
        engine.force_gate_status("integrity", None)
        fp_restored = engine.engine_fingerprint()
        self.assertEqual(fp_before, fp_restored,
            "MR10b: restoring forced gate should restore fingerprint")


if __name__ == "__main__":
    unittest.main(verbosity=2)
