#!/usr/bin/env python3
"""
Автономные тесты DGF-NCG v0.9.4
"""

import unittest
from branch_reconciliation import (
    DGFNCGEngine, Branch, ResultType, GateStatus, VERSION, kolmogorov_proxy,
    MutationLab, IndependentChecker, QualityDiversityArchive, BehavioralAttestation,
    audit_branch_lineage, estimate_effective_independence,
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
        self.assertTrue(VERSION.startswith("1.0") or VERSION.startswith("0.9") or VERSION.startswith("1.1"))  # 1.1.x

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

    def test_self_mutation_breaks_gates(self):
        eng = DGFNCGEngine(seed=12)
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        clean = eng.reconcile([a, b])
        self.assertTrue(any(f.all_mandatory_passed() for f in clean))
        fp1 = eng.engine_fingerprint()

        eng.force_gate_status("integrity", GateStatus.FAIL)
        broken = eng.reconcile([a, b])
        self.assertFalse(any(f.all_mandatory_passed() for f in broken))
        fp2 = eng.engine_fingerprint()
        self.assertNotEqual(fp1, fp2)

        eng.force_gate_status("integrity", None)
        restored = eng.reconcile([a, b])
        self.assertTrue(any(f.all_mandatory_passed() for f in restored))

    def test_detached_statement_and_independent_checker(self):
        eng = DGFNCGEngine(seed=14)
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        findings = eng.reconcile([a, b])
        bundle = findings[0].to_detached_statement()
        self.assertIn("statement", bundle)
        self.assertIn("receipt", bundle)
        stmt = bundle["statement"]
        self.assertIn("statement_hash", stmt)
        self.assertIn("residual_coverage", stmt)
        self.assertIn("all_mandatory_passed", stmt)
        self.assertIn("does_not_claim", bundle["receipt"])

        checker = IndependentChecker()
        verdict = checker.verify_statement(bundle, original_branches=[a, b])
        self.assertTrue(verdict["valid_structure"])
        self.assertTrue(verdict["hash_ok"])
        self.assertTrue(verdict["integrity_pass"])
        self.assertFalse(verdict["independent_pass"])
        self.assertEqual(verdict["independence_level"], "I1_PROCEDURAL_ONLY")
        self.assertEqual(verdict["semantic_truth"], "NOT_ASSESSED")
        self.assertEqual(
            verdict["same_implementation_recalc"]["independence"],
            "SAME_IMPLEMENTATION_FRESH_INSTANCE",
        )
        self.assertTrue(verdict.get("receipt_present"))

    def test_quality_diversity_archive(self):
        eng = DGFNCGEngine(seed=15)
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        findings = eng.reconcile([a, b])
        qd = QualityDiversityArchive()
        qd.add(findings)
        self.assertGreaterEqual(qd.diversity_count(), 1)


    def test_behavioral_attestation(self):
        eng = DGFNCGEngine(seed=17)
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        eng.reconcile([a, b])
        att = eng.last_attestation
        self.assertIsNotNone(att)
        self.assertGreaterEqual(att.findings_count, 1)
        self.assertEqual(att.engine_fingerprint, eng.engine_fingerprint())
        self.assertIn("runtime behavior", att.note.lower())


    def test_integrity_narrative(self):
        eng = DGFNCGEngine(seed=18)
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        findings = eng.reconcile([a, b])
        narr = findings[0].integrity_narrative()
        self.assertIn("residual", narr)
        self.assertIn("evidence_boundary", narr)
        self.assertIn("gates_passed", narr)


    def test_reproducibility_dossier(self):
        eng = DGFNCGEngine(seed=20)
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        dossier = eng.export_reproducibility_dossier([a, b])
        self.assertEqual(dossier["dossier_type"], "DGF-NCG-Reproducibility-Dossier")
        self.assertIn("dossier_hash", dossier)
        self.assertGreaterEqual(dossier["findings_count"], 1)
        self.assertIn("evidence_boundary", dossier)


    def test_dossier_round_trip(self):
        eng = DGFNCGEngine(seed=22)
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        dossier = eng.export_reproducibility_dossier([a, b])
        checker = IndependentChecker()
        verdict = checker.verify_dossier(dossier)
        self.assertTrue(verdict["valid"])
        self.assertTrue(verdict["hash_ok_all_statements"])



class TestPresenceAndErrorLineage(unittest.TestCase):
    """Presence/provenance facts must not be promoted into truth or independence."""

    def test_parent_cycle_is_a_failure(self):
        a = branch("A", parents=("B",))
        b = branch("B", parents=("A",))
        result = audit_branch_lineage([a, b])
        self.assertEqual(result["status"], "FAIL")
        self.assertFalse(result["acyclic"])
        self.assertTrue(result["cycles"])
        self.assertEqual(result["semantic_truth"], "NOT_ASSESSED")

    def test_unresolved_parent_is_unknown_not_absent(self):
        a = branch("A", parents=("external-parent-not-in-this-snapshot",))
        result = audit_branch_lineage([a])
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["unresolved_parent_ids"], ["external-parent-not-in-this-snapshot"])
        self.assertEqual(result["independence_status"], "UNKNOWN")

    def test_shared_provenance_is_reported_as_common_lineage(self):
        a = Branch("A", "ctx", "origin-A", provenance=("source_root:human-set-17",))
        b = Branch("B", "ctx", "origin-B", provenance=("source_root:human-set-17",))
        result = audit_branch_lineage([a, b])
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(len(result["shared_dependencies"]), 1)
        self.assertEqual(
            result["shared_dependencies"][0]["shared_provenance_atoms"],
            ["source_root:human-set-17"],
        )
        # An acyclic graph with no missing parent references still does not prove independence.
        self.assertEqual(result["independence_status"], "UNKNOWN")

    def test_distinct_roots_are_not_automatically_certified_independent(self):
        a = Branch("A", "ctx", "origin-A", provenance=("source_root:set-A",))
        b = Branch("B", "ctx", "origin-B", provenance=("source_root:set-B",))
        result = audit_branch_lineage([a, b])
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["shared_dependencies"], [])
        self.assertEqual(result["independence_status"], "UNKNOWN")

    def test_duplicate_error_vectors_collapse_effective_count_to_one(self):
        vector = (0, 0, 0, 0, 1, 1, 1, 1)
        result = estimate_effective_independence(
            {"judge-a": vector, "judge-b": vector, "judge-c": vector},
            calibration_ref="calibration://semantic-errors/v1",
            calibration_sha256="a" * 64,
            error_definition="wrong proposition frame after human adjudication",
            min_cases=8,
        )
        self.assertEqual(result["status"], "ESTIMATED")
        self.assertEqual(result["nominal_n"], 3)
        self.assertAlmostEqual(result["n_eff"], 1.0, places=8)
        self.assertEqual(result["semantic_truth"], "NOT_ASSESSED")

    def test_uncorrelated_error_vectors_preserve_nominal_effective_count(self):
        vectors = {
            "judge-a": (0, 0, 0, 0, 1, 1, 1, 1),
            "judge-b": (0, 0, 1, 1, 0, 0, 1, 1),
            "judge-c": (0, 1, 0, 1, 0, 1, 0, 1),
        }
        result = estimate_effective_independence(
            vectors,
            calibration_ref="calibration://semantic-errors/v1",
            calibration_sha256="b" * 64,
            error_definition="wrong proposition frame after human adjudication",
            min_cases=8,
        )
        self.assertEqual(result["status"], "ESTIMATED")
        self.assertAlmostEqual(result["n_eff"], 3.0, places=8)

    def test_unequal_marginal_error_variances_use_covariance_estimator(self):
        # Both witnesses have non-zero variance but different error rates:
        # p(A)=1/3, p(B)=1/2. Their centered error vectors are orthogonal.
        result = estimate_effective_independence(
            {
                "judge-a": (1, 1, 0, 0, 0, 0),
                "judge-b": (1, 0, 1, 0, 1, 0),
            },
            calibration_ref="calibration://unequal-marginals",
            calibration_sha256="9" * 64,
            error_definition="binary error after independent human adjudication",
            min_cases=6,
        )
        self.assertEqual(result["status"], "ESTIMATED")
        self.assertAlmostEqual(result["n_eff"], 2.0, places=8)
        self.assertIn("covariances", result)
        self.assertNotEqual(
            result["marginal_error_variances"]["judge-a"],
            result["marginal_error_variances"]["judge-b"],
        )

    def test_common_checkpoint_is_exposed_but_not_used_as_fake_correlation(self):
        vectors = {
            "judge-a": (0, 0, 0, 0, 1, 1, 1, 1),
            "judge-b": (0, 0, 1, 1, 0, 0, 1, 1),
        }
        result = estimate_effective_independence(
            vectors,
            calibration_ref="calibration://semantic-errors/v1",
            calibration_sha256="c" * 64,
            error_definition="wrong proposition frame after human adjudication",
            min_cases=8,
            lineage_metadata={
                "judge-a": {"checkpoint_sha256": "shared-checkpoint"},
                "judge-b": {"checkpoint_sha256": "shared-checkpoint"},
            },
        )
        self.assertEqual(result["status"], "ESTIMATED")
        self.assertAlmostEqual(result["n_eff"], 2.0, places=8)
        self.assertEqual(
            result["shared_dependencies"][0]["shared_declared_dependencies"],
            {"checkpoint_sha256": "shared-checkpoint"},
        )

    def test_n_eff_stays_unknown_without_predeclared_calibration_scope(self):
        result = estimate_effective_independence(
            {"judge-a": (0, 1, 0), "judge-b": (1, 0, 1)},
            calibration_ref="",
            calibration_sha256="d" * 64,
            error_definition="binary error",
            min_cases=3,
        )
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertIsNone(result["n_eff"])

    def test_n_eff_stays_unknown_when_calibration_is_too_small(self):
        result = estimate_effective_independence(
            {"judge-a": (0, 1, 0), "judge-b": (1, 0, 1)},
            calibration_ref="calibration://too-small",
            calibration_sha256="e" * 64,
            error_definition="binary error",
            min_cases=8,
        )
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertIsNone(result["n_eff"])

    def test_n_eff_stays_unknown_for_zero_variance_error_vector(self):
        result = estimate_effective_independence(
            {"judge-a": (0, 0, 0, 0), "judge-b": (0, 1, 0, 1)},
            calibration_ref="calibration://constant-vector",
            calibration_sha256="f" * 64,
            error_definition="binary error",
            min_cases=4,
        )
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertIsNone(result["n_eff"])


if __name__ == "__main__":
    unittest.main(verbosity=2)


# ---- v1.1.0 merge additions: HyperRelation + verify_chain (from our v0.8.3) ----

class TestV110MergePreserved(unittest.TestCase):
    """Что коллега выбросил в v0.9.x-v1.0.0, но мы вернули в v1.1.0."""

    def test_20_hyperrelation_materialized(self):
        """HyperRelation существует и материализуется из findings."""
        from branch_reconciliation import HyperRelation, materialize_hyperrelations
        a = branch("A", relations=(("x", "transfers", "y"),))
        b = branch("B", relations=(("x", "transfers", "y"),))
        engine = DGFNCGEngine(seed=7)
        findings = engine.reconcile([a, b])
        hyperrels = materialize_hyperrelations(findings, [a, b])
        self.assertTrue(hyperrels)
        for hr in hyperrels:
            self.assertIsInstance(hr, HyperRelation)
            self.assertTrue(hr.relation_id)
            self.assertTrue(hr.finding_id)
            self.assertIn(hr.relation_type, list(ResultType))
            self.assertTrue(hr.participants)
            self.assertTrue(hr.provenance)

    def test_21_ledger_verify_chain(self):
        """AppendOnlyLedger.verify_chain() существует и работает."""
        engine = DGFNCGEngine(seed=7)
        a = branch("A", capabilities=("transport",))
        b = branch("B", capabilities=("transport",))
        engine.reconcile([a, b])
        ok, n, msg = engine.ledger.verify_chain()
        self.assertTrue(ok, msg)
        self.assertGreater(n, 0)
        self.assertIn("chain intact", msg)

    def test_22_ledger_verify_chain_after_rebuttal(self):
        """verify_chain работает после rebuttal (additional event)."""
        engine = DGFNCGEngine(seed=7)
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        findings = engine.reconcile([a, b])
        first = findings[0]
        engine.ledger.rebut(first.finding_id, "test", "fixture")
        ok, n, msg = engine.ledger.verify_chain()
        self.assertTrue(ok, msg)
        # Should have at least: FINDING_CREATED events + 1 REBUTTAL
        self.assertGreater(n, len(findings))

    def test_23_version_is_v110(self):
        self.assertEqual(VERSION, "1.1.1-DGF-NCG-MERGE")

    def test_24_self_mutation_present(self):
        """Self-Mutation (force_gate_status + engine_fingerprint) from v0.9.3-dgf."""
        engine = DGFNCGEngine(seed=7)
        # engine_fingerprint should exist
        fp = engine.engine_fingerprint()
        self.assertTrue(fp)
        # force_gate_status should exist
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        engine.reconcile([a, b])
        # Force a gate to FAIL on next reconcile
        engine.force_gate_status("integrity", GateStatus.FAIL)
        fp_after = engine.engine_fingerprint()
        self.assertNotEqual(fp, fp_after, "engine_fingerprint should change after force_gate_status")

    def test_25_detached_statement_present(self):
        """Detached Statement (to_detached_statement) from v0.9.4-dgf."""
        engine = DGFNCGEngine(seed=7)
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        findings = engine.reconcile([a, b])
        for f in findings:
            stmt = f.to_detached_statement()
            self.assertIn("statement", stmt)
            self.assertEqual(stmt["statement"]["statement_type"], "DGF-NCG-Finding")
            self.assertIn("statement_hash", stmt["statement"])
            self.assertIn("receipt", stmt)

    def test_26_independent_checker_present(self):
        """IndependentChecker from v0.9.4-dgf."""
        from branch_reconciliation import IndependentChecker
        engine = DGFNCGEngine(seed=7)
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        findings = engine.reconcile([a, b])
        checker = IndependentChecker()
        stmt = findings[0].to_detached_statement()
        verdict = checker.verify_statement(stmt, [a, b])
        # verify_statement may return dict with 'valid' or detailed verdict
        self.assertIsInstance(verdict, dict)
        self.assertTrue(any(k in verdict for k in ("valid_structure", "valid", "verdict", "hash_ok")))

    def test_27_reproducibility_dossier_present(self):
        """Reproducibility Dossier + Round-Trip from v0.9.8/v0.9.9-dgf."""
        engine = DGFNCGEngine(seed=7)
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        dossier = engine.export_reproducibility_dossier([a, b])
        self.assertEqual(dossier["dossier_type"], "DGF-NCG-Reproducibility-Dossier")
        self.assertIn("dossier_hash", dossier)
        self.assertIn("evidence_boundary", dossier)

    def test_28_behavioral_attestation_present(self):
        """Behavioral Attestation from v0.9.6-dgf."""
        engine = DGFNCGEngine(seed=7)
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        engine.reconcile([a, b])
        attestation = engine.last_attestation  # property, not method
        self.assertIsNotNone(attestation)

    def test_29_quality_diversity_archive_present(self):
        """Quality-Diversity Archive from v1.0.0-dgf."""
        from branch_reconciliation import QualityDiversityArchive
        engine = DGFNCGEngine(seed=7)
        a = branch("A", relations=(("x", "r", "y"),))
        b = branch("B", relations=(("x", "r", "y"),))
        findings = engine.reconcile([a, b])
        archive = QualityDiversityArchive()
        archive.add(findings)
        self.assertGreater(archive.diversity_count(), 0)
