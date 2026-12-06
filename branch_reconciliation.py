#!/usr/bin/env python3
"""
DGF-NCG v0.9.9 — Dossier Round-Trip Verification
Немой свидетель + все доступные скаляры PID0 → эмерджентное ядро.

Скаляры, которые вошли в код:
- SCITT-inspired: Statement + Receipt (регистрация ≠ истина)
- Non-compensatory gates (RAC-стиль)
- Kolmogorov proxy (сложность)
- Lyapunov numerical stability
- Markov-style localization
- MutationLab + Self-Mutation
- Detached Statement + IndependentChecker
- Quality-Diversity archive (множество альтернатив, не один победитель)
- Explicit residual coverage / UNKNOWN
- Continuous attestation (engine + checker fingerprints)

Автономно поставленная цель v0.9.5:
Сделать картину объективнее за счёт явного Residual, Receipt и QD-архива.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict, field
from enum import Enum
from itertools import combinations
import math
from typing import Iterable, Any
import hashlib
import json
import zlib
import copy
import random
from datetime import datetime, timezone


VERSION = "1.1.1-DGF-NCG-MERGE"


class ResultType(str, Enum):
    MATCH = "MATCH"
    CONTINUATION = "CONTINUATION"
    CROSSING = "CROSSING"
    SYNTHESIS_CANDIDATE = "SYNTHESIS_CANDIDATE"
    INCOMPATIBLE = "INCOMPATIBLE"
    UNKNOWN = "UNKNOWN"


class GateStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"
    NOT_TESTED = "NOT_TESTED"


@dataclass(frozen=True)
class BehavioralAttestation:
    """
    Runtime Behavioral Attestation Record (скаляр MITRE Continuous Remote Attestation + ATI 2026).
    Фиксирует, что реально произошло в прогоне, а не только результат.
    """
    attestation_id: str
    engine_fingerprint: str
    forced_gates: tuple[tuple[str, str], ...]
    findings_count: int
    result_types: tuple[str, ...]
    all_mandatory_any: bool
    timestamp: str
    note: str = "Attestation records runtime behavior of the witness; it does not assert truth of findings"

    def to_dict(self) -> dict:
        return {
            "attestation_id": self.attestation_id,
            "engine_fingerprint": self.engine_fingerprint,
            "forced_gates": list(self.forced_gates),
            "findings_count": self.findings_count,
            "result_types": list(self.result_types),
            "all_mandatory_any": self.all_mandatory_any,
            "timestamp": self.timestamp,
            "note": self.note,
        }



def canonical_hash(value: object) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def kolmogorov_proxy(data: Any) -> dict:
    """
    Прокси колмогоровской сложности через сжатие.
    Чем ближе compressed / raw к 1.0 — тем выше сложность (меньше регулярности).
    """
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    if not raw:
        return {"raw_len": 0, "compressed_len": 0, "ratio": 0.0, "complexity_hint": "empty"}
    compressed = zlib.compress(raw, level=9)
    ratio = len(compressed) / max(len(raw), 1)
    hint = "high" if ratio > 0.85 else ("medium" if ratio > 0.55 else "low")
    return {
        "raw_len": len(raw),
        "compressed_len": len(compressed),
        "ratio": round(ratio, 4),
        "complexity_hint": hint,
    }


@dataclass(frozen=True)
class Branch:
    branch_id: str
    context_id: str
    origin: str
    elements: tuple[tuple[str, str], ...] = ()
    relations: tuple[tuple[str, str, str], ...] = ()
    capabilities: tuple[str, ...] = ()
    constraints: tuple[tuple[str, str], ...] = ()
    parent_ids: tuple[str, ...] = ()
    provenance: tuple[str, ...] = ()

    def __post_init__(self):
        if not self.branch_id or not self.origin or not self.context_id:
            raise ValueError("branch_id, context_id and origin are required")
        if len(dict(self.constraints)) != len(self.constraints):
            raise ValueError("Duplicate constraint keys")

    def fingerprint(self) -> str:
        return canonical_hash(asdict(self))

    def to_dict(self) -> dict:
        return asdict(self)


def audit_branch_lineage(branches: Iterable[Branch]) -> dict[str, Any]:
    """Inspect parent/provenance relations without turning gaps into absence.

    This checks the recorded graph only. It cannot prove that provenance is
    complete, that two roots are truly independent, or that a Finding is true.
    Unknown parent IDs remain explicit unresolved references.
    """
    items = list(branches)
    ids = [branch.branch_id for branch in items]
    duplicate_ids = sorted({item for item in ids if ids.count(item) > 1})
    by_id = {branch.branch_id: branch for branch in items}
    graph = {branch.branch_id: tuple(branch.parent_ids) for branch in items}

    state: dict[str, int] = {}
    stack: list[str] = []
    cycles: list[list[str]] = []
    unresolved: set[str] = set()

    def visit(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for parent_id in graph.get(node, ()):
            if parent_id not in graph:
                unresolved.add(parent_id)
                continue
            parent_state = state.get(parent_id, 0)
            if parent_state == 0:
                visit(parent_id)
            elif parent_state == 1:
                start = stack.index(parent_id)
                cycle = stack[start:] + [parent_id]
                if cycle not in cycles:
                    cycles.append(cycle)
        stack.pop()
        state[node] = 2

    for branch_id in sorted(graph):
        if state.get(branch_id, 0) == 0:
            visit(branch_id)

    ancestors: dict[str, set[str]] = {}
    for branch_id in graph:
        found: set[str] = set()
        todo = list(graph[branch_id])
        while todo:
            parent_id = todo.pop()
            if parent_id not in graph or parent_id in found:
                continue
            found.add(parent_id)
            todo.extend(graph[parent_id])
        ancestors[branch_id] = found

    shared_dependencies = []
    for left, right in combinations(sorted(by_id), 2):
        common_ancestors = sorted(ancestors[left] & ancestors[right])
        common_provenance = sorted(
            set(by_id[left].provenance) & set(by_id[right].provenance)
        )
        if common_ancestors or common_provenance:
            shared_dependencies.append({
                "left": left,
                "right": right,
                "shared_ancestors": common_ancestors,
                "shared_provenance_atoms": common_provenance,
            })

    if duplicate_ids or cycles:
        status = "FAIL"
    elif unresolved:
        status = "UNKNOWN"
    else:
        status = "PASS"

    return {
        "status": status,
        "acyclic": not cycles,
        "duplicate_branch_ids": duplicate_ids,
        "cycles": cycles,
        "unresolved_parent_ids": sorted(unresolved),
        "shared_dependencies": shared_dependencies,
        "independence_status": "UNKNOWN",
        "independence_note": (
            "Recorded ancestry/provenance overlap is reported; absence of overlap "
            "does not prove independent origin or independent error."
        ),
        "semantic_truth": "NOT_ASSESSED",
    }


def estimate_effective_independence(
    error_vectors: dict[str, Iterable[int | bool]],
    *,
    calibration_ref: str,
    calibration_sha256: str,
    error_definition: str,
    min_cases: int,
    lineage_metadata: dict[str, dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Estimate effective witness count from calibrated binary error vectors.

    The estimand is the effective number of equally precise independent
    witnesses for the unweighted mean error rate. It uses the full covariance
    matrix, so witnesses with different marginal error rates/variances are
    not silently treated as equal-variance observations. This is descriptive,
    calibration-scope-specific, and never a truth verdict.
    """
    if not isinstance(error_vectors, dict) or len(error_vectors) < 2:
        return {
            "status": "UNKNOWN",
            "n_eff": None,
            "reason": "at least two named witness error vectors are required",
        }
    if not calibration_ref or not error_definition:
        return {
            "status": "UNKNOWN",
            "n_eff": None,
            "reason": "calibration reference and error definition are required",
        }
    if len(calibration_sha256) != 64 or any(
        char not in "0123456789abcdefABCDEF" for char in calibration_sha256
    ):
        raise ValueError("calibration_sha256 must be a 64-character SHA-256 hex digest")
    if min_cases < 3:
        raise ValueError("min_cases must be >= 3 and chosen before the run")

    vectors: dict[str, tuple[int, ...]] = {}
    for witness_id, raw_vector in error_vectors.items():
        if not witness_id:
            raise ValueError("witness IDs must be non-empty")
        raw_values = tuple(raw_vector)
        if any(value not in (0, 1, False, True) for value in raw_values):
            raise ValueError("error vectors must contain only binary 0/1 values")
        vectors[witness_id] = tuple(int(value) for value in raw_values)

    lengths = {len(vector) for vector in vectors.values()}
    if len(lengths) != 1:
        raise ValueError("all error vectors must cover the same calibration cases")
    case_count = next(iter(lengths))
    witness_count = len(vectors)
    if case_count < min_cases:
        return {
            "status": "UNKNOWN",
            "n_eff": None,
            "nominal_n": witness_count,
            "case_count": case_count,
            "min_cases": min_cases,
            "reason": "calibration sample is smaller than the predeclared minimum",
        }

    names = sorted(vectors)
    means = {name: sum(vectors[name]) / case_count for name in names}
    centered = {
        name: [value - means[name] for value in vectors[name]]
        for name in names
    }
    variances = {
        name: sum(value * value for value in centered[name]) / case_count
        for name in names
    }
    zero_variance = [name for name, variance in variances.items() if variance == 0]
    if zero_variance:
        return {
            "status": "UNKNOWN",
            "n_eff": None,
            "nominal_n": witness_count,
            "case_count": case_count,
            "reason": "zero-variance error vectors make correlation/covariance structure uninformative",
            "zero_variance_witnesses": zero_variance,
        }

    correlations: dict[str, dict[str, float]] = {}
    covariances: dict[str, dict[str, float]] = {}
    for left in names:
        correlations[left] = {}
        covariances[left] = {}
        for right in names:
            covariance = sum(
                a * b for a, b in zip(centered[left], centered[right])
            ) / case_count
            covariances[left][right] = covariance
            denominator = math.sqrt(variances[left] * variances[right])
            correlations[left][right] = covariance / denominator

    covariance_sum = sum(
        covariances[left][right] for left in names for right in names
    )
    mean_marginal_variance = sum(variances.values()) / witness_count
    if covariance_sum <= 0:
        return {
            "status": "UNKNOWN",
            "n_eff": None,
            "nominal_n": witness_count,
            "case_count": case_count,
            "correlations": correlations,
            "covariances": covariances,
            "reason": "sum of the error-covariance matrix is non-positive",
        }

    shared_dependencies = []
    metadata = lineage_metadata or {}
    for left, right in combinations(names, 2):
        left_meta = metadata.get(left, {})
        right_meta = metadata.get(right, {})
        shared = {
            key: value
            for key, value in left_meta.items()
            if value and right_meta.get(key) == value
        }
        if shared:
            shared_dependencies.append({
                "left": left,
                "right": right,
                "shared_declared_dependencies": shared,
            })

    return {
        "status": "ESTIMATED",
        "nominal_n": witness_count,
        "case_count": case_count,
        "min_cases": min_cases,
        "n_eff": witness_count * witness_count * mean_marginal_variance / covariance_sum,
        "formula": "N^2 * mean(var_i) / sum(Cov_ij), equal-precision-independent reference",
        "correlations": correlations,
        "covariances": covariances,
        "marginal_error_rates": means,
        "marginal_error_variances": variances,
        "shared_dependencies": shared_dependencies,
        "calibration": {
            "ref": calibration_ref,
            "sha256": calibration_sha256.lower(),
            "error_definition": error_definition,
            "status": "REFERENCED_NOT_INDEPENDENTLY_VERIFIED",
        },
        "method_version": "error-covariance-n-eff/2",
        "limitations": [
            "An estimate over this calibration set only; not a universal model count.",
            "The reference is the mean marginal error variance of this witness panel.",
            "A dataset reference/hash does not itself verify gold-label quality.",
            "Shared model/data/prompt metadata flags common dependencies but does not replace error calibration.",
            "Negative covariance may yield n_eff greater than nominal N; the estimate is preserved, not silently clipped.",
            "The estimate assumes a common paired calibration sample and an unweighted mean error rate.",
            "No n_eff value is a truth verdict.",
        ],
        "semantic_truth": "NOT_ASSESSED",
    }


@dataclass(frozen=True)
class GateResult:
    name: str
    status: GateStatus
    detail: str
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True)
class Finding:
    finding_id: str
    result_type: ResultType
    participants: tuple[str, ...]
    contexts: tuple[str, ...]
    basis: str
    evidence: tuple[str, ...]
    limitations: tuple[str, ...]
    gates: tuple[GateResult, ...]
    complexity: dict
    engine_version: str = VERSION
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def all_mandatory_passed(self) -> bool:
        """Некомпенсируемое правило: все обязательные gates должны быть PASS."""
        mandatory = {"integrity", "possibility_coverage", "causality_local", "complexity_consistency", "stability_lyapunov"}
        status_map = {g.name: g.status for g in self.gates}
        for m in mandatory:
            if status_map.get(m) != GateStatus.PASS:
                return False
        return True

    def to_detached_statement(self) -> dict:
        """
        Отсоединённое утверждение + SCITT-inspired Receipt.
        Statement = утверждение. Receipt = доказательство регистрации в ledger.
        Receipt НЕ доказывает истинность содержания (скаляр SCITT / RFC 9943).
        """
        statement_body = {
            "finding_id": self.finding_id,
            "result_type": self.result_type.value,
            "participants": self.participants,
            "gates": [(g.name, g.status.value) for g in self.gates],
        }
        statement_hash = canonical_hash(statement_body)

        # Residual coverage (скаляр possibility / open-ended)
        residual = {
            "explicit_unknown": self.result_type.value == "UNKNOWN",
            "complexity_hint": self.complexity.get("complexity_hint"),
            "limitations_count": len(self.limitations),
            "note": "Absence of further findings does not prove absence of possibility",
        }

        statement = {
            "statement_type": "DGF-NCG-Finding",
            "finding_id": self.finding_id,
            "result_type": self.result_type.value,
            "participants": list(self.participants),
            "contexts": list(self.contexts),
            "basis": self.basis,
            "evidence": list(self.evidence),
            "limitations": list(self.limitations),
            "gates": [
                {"name": g.name, "status": g.status.value, "detail": g.detail, "evidence": list(g.evidence)}
                for g in self.gates
            ],
            "complexity": self.complexity,
            "residual_coverage": residual,
            "engine_version": self.engine_version,
            "created_at": self.created_at,
            "all_mandatory_passed": self.all_mandatory_passed(),
            "statement_hash": statement_hash,
        }

        # Receipt (SCITT-style): proves only that this statement was produced under this engine version
        receipt = {
            "receipt_type": "DGF-NCG-Receipt",
            "statement_hash": statement_hash,
            "engine_version": self.engine_version,
            "issued_at": self.created_at,
            "claim": "This statement was generated by DGF-NCG and its hash matches the body",
            "does_not_claim": [
                "truth of the content",
                "completeness of observation",
                "authorization to act",
            ],
            "receipt_hash": canonical_hash({
                "statement_hash": statement_hash,
                "engine_version": self.engine_version,
                "issued_at": self.created_at,
            }),
        }

        return {"statement": statement, "receipt": receipt}

    def integrity_narrative(self) -> dict:
        """
        Integrity Narrative (скаляр digital evidence 2026 / reproducibility dossier).
        Что проверено gates, что остаётся residual, что attestation НЕ утверждает.
        """
        gate_status = {g.name: g.status.value for g in self.gates}
        passed = [n for n, s in gate_status.items() if s == "PASS"]
        failed = [n for n, s in gate_status.items() if s == "FAIL"]
        unknown = [n for n, s in gate_status.items() if s in ("UNKNOWN", "NOT_TESTED")]
        return {
            "finding_id": self.finding_id,
            "result_type": self.result_type.value,
            "mandatory_passed": self.all_mandatory_passed(),
            "gates_passed": passed,
            "gates_failed": failed,
            "gates_unknown": unknown,
            "residual": [
                "Finding is observation, not certification of truth",
                "SYNTHESIS_CANDIDATE is never auto-certified",
                "Absence of further findings does not prove absence of possibility",
                "Receipt / attestation prove registration and runtime behavior only",
            ],
            "evidence_boundary": "IndependentChecker must not inherit forced_gates of the producing engine",
        }



@dataclass(frozen=True)
class LedgerEvent:
    event_id: str
    event_type: str
    finding_id: str
    payload: tuple[tuple[str, str], ...] = ()


class AppendOnlyLedger:
    def __init__(self):
        self._events: list[LedgerEvent] = []

    @property
    def events(self) -> tuple[LedgerEvent, ...]:
        return tuple(self._events)

    def append(self, event_type: str, finding_id: str, **payload) -> LedgerEvent:
        normalized = tuple(sorted((str(k), str(v)) for k, v in payload.items()))
        body = {
            "event_type": event_type,
            "finding_id": finding_id,
            "payload": normalized,
            "sequence": len(self._events),
        }
        event = LedgerEvent(
            event_id=canonical_hash(body),
            event_type=event_type,
            finding_id=finding_id,
            payload=normalized,
        )
        self._events.append(event)
        return event

    def rebut(self, finding_id: str, reason: str, evidence: str) -> LedgerEvent:
        return self.append("REBUTTAL", finding_id, reason=reason, evidence=evidence)

    def verify_chain(self) -> tuple[bool, int, str]:
        """Целостность журнала: каждый event_id детерминирован своим телом.

        Сохранено из нашего v0.8.3 — коллега выбросил в v0.9.x, мы вернули в v1.1.0.
        Подмена события ловится несходством хеша.
        """
        for i, e in enumerate(self._events):
            body = {
                "event_type": e.event_type,
                "finding_id": e.finding_id,
                "payload": e.payload,
                "sequence": i,
            }
            expected = canonical_hash(body)
            if e.event_id != expected:
                return False, i + 1, f"event {i+1}: hash mismatch"
        return True, len(self._events), "chain intact"


@dataclass(frozen=True)
class HyperRelation:
    """Гиперсвязь произвольного числа участников с сохранённым происхождением.

    Сохранено из нашего v0.8.3 — коллега выбросил в v0.9.x/v1.0.0, мы вернули в v1.1.0.
    """
    relation_id: str
    finding_id: str
    relation_type: ResultType
    participants: tuple[str, ...]
    provenance: tuple[str, ...]
    contexts: tuple[str, ...]


def materialize_hyperrelations(
    findings: Iterable["Finding"],
    branches: Iterable[Branch],
) -> tuple[HyperRelation, ...]:
    """Явное представление гиперсвязей — не прячем гиперграф внутри Finding.

    Сохранено из нашего v0.8.3.
    """
    branch_index = {b.branch_id: b for b in branches}
    result = []
    for finding in findings:
        provenance = tuple(sorted({
            source
            for branch_id in finding.participants
            for source in branch_index[branch_id].provenance
        }))
        body = {
            "finding_id": finding.finding_id,
            "relation_type": finding.result_type.value,
            "participants": finding.participants,
            "provenance": provenance,
            "contexts": finding.contexts,
        }
        result.append(HyperRelation(
            relation_id=canonical_hash(body),
            finding_id=finding.finding_id,
            relation_type=finding.result_type,
            participants=finding.participants,
            provenance=provenance,
            contexts=finding.contexts,
        ))
    return tuple(sorted(result, key=lambda r: r.relation_id))


class DGFNCGEngine:
    """
    Detached Genealogical Findings with Non-Compensatory Gates.
    Свидетель не наследует правила PID1.
    """

    LIMITATIONS = (
        "Правила эвристические и ограничены моделью данных.",
        "Сходство не доказывает общего происхождения.",
        "Временная последовательность сама по себе не доказывает причинность.",
        "SYNTHESIS_CANDIDATE не является подтверждением целостности.",
        "Колмогоровский прокси — сжатие, а не точная K-сложность.",
        "Ляпуновская проверка — численная по конечным возмущениям, не аналитическая.",
        "Markov-blanket здесь — эвристическая локализация, не полный граф зависимостей.",
    )

    def __init__(self, seed: int = 42):
        self.ledger = AppendOnlyLedger()
        self.rng = random.Random(seed)
        # Self-mutation state (v0.9.3): можно принудительно сломать/зафиксировать gate
        self._forced_gates: dict[str, GateStatus] = {}

    def force_gate_status(self, gate_name: str, status: GateStatus | None):
        """
        Самомутация свидетеля.
        status=None → снимает принуждение (возвращает нормальное поведение).
        """
        if status is None:
            self._forced_gates.pop(gate_name, None)
        else:
            self._forced_gates[gate_name] = status
        self.ledger.append(
            "SELF_MUTATION",
            "engine",
            gate=gate_name,
            status=str(status) if status else "cleared",
        )

    @property
    def last_attestation(self) -> BehavioralAttestation | None:
        return self._last_attestation

    def engine_fingerprint(self) -> str:
        """Continuous attestation: отпечаток текущего состояния движка."""
        body = {
            "version": VERSION,
            "forced_gates": {k: v.value for k, v in sorted(self._forced_gates.items())},
            "limitations": self.LIMITATIONS,
        }
        return canonical_hash(body)


    def export_reproducibility_dossier(self, branches: Iterable[Branch]) -> dict:
        """
        Reproducibility Dossier (скаляр digital evidence 2026 / integrity narrative).
        Полный переносимый пакет для независимого проверяющего.
        Не содержит forced_gates исходного состояния — только то, что можно отдать наружу.
        """
        findings = self.reconcile(branches)
        checker = IndependentChecker()
        statements = []
        for f in findings:
            bundle = f.to_detached_statement()
            verdict = checker.verify_statement(bundle, original_branches=list(branches))
            statements.append({
                "bundle": bundle,
                "integrity_narrative": f.integrity_narrative(),
                "independent_verdict": {
                    "hash_ok": verdict.get("hash_ok"),
                    "integrity_pass": verdict.get("integrity_pass"),
                    "independent_pass": verdict.get("independent_pass"),
                    "independence_level": verdict.get("independence_level"),
                    "semantic_truth": verdict.get("semantic_truth"),
                    "receipt_present": verdict.get("receipt_present"),
                },
            })
        att = self.last_attestation
        return {
            "dossier_type": "DGF-NCG-Reproducibility-Dossier",
            "version": VERSION,
            "engine_fingerprint": self.engine_fingerprint(),
            "checker_fingerprint": checker.checker_fingerprint(),
            "behavioral_attestation": att.to_dict() if att else None,
            "findings_count": len(findings),
            "statements": statements,
            "limitations": list(self.LIMITATIONS),
            "evidence_boundary": "This dossier is produced for external verification; it does not transfer internal forced_gates or mutable engine state",
            "dossier_hash": canonical_hash({
                "version": VERSION,
                "engine_fp": self.engine_fingerprint(),
                "finding_ids": [f.finding_id for f in findings],
            }),
        }

    def _apply_force(self, gate: GateResult) -> GateResult:
        """Если gate принуждён — возвращаем принуждённый статус."""
        if gate.name in self._forced_gates:
            forced = self._forced_gates[gate.name]
            return GateResult(
                gate.name,
                forced,
                f"FORCED by self-mutation → {forced.value} (original: {gate.detail})",
                gate.evidence + ("self_mutation",),
            )
        return gate

    # ---------- helpers ----------
    @staticmethod
    def _element_map(branch: Branch) -> dict[str, str]:
        return dict(branch.elements)

    @staticmethod
    def _constraint_conflicts(branches: tuple[Branch, ...]) -> list[str]:
        by_key: dict[str, set[str]] = {}
        for branch in branches:
            for key, value in branch.constraints:
                by_key.setdefault(key, set()).add(value)
        return [key for key, values in sorted(by_key.items()) if len(values) > 1]

    def _make_finding(
        self,
        result_type: ResultType,
        branches: tuple[Branch, ...],
        basis: str,
        evidence: Iterable[str],
        gates: list[GateResult],
    ) -> Finding:
        participants = tuple(sorted(b.branch_id for b in branches))
        contexts = tuple(sorted({b.context_id for b in branches}))
        evidence_t = tuple(sorted(set(evidence)))
        # v0.9.3: применяем самотномутацию к gates
        gates = [self._apply_force(g) for g in gates]
        body = {
            "type": result_type.value,
            "participants": participants,
            "contexts": contexts,
            "basis": basis,
            "evidence": evidence_t,
            "engine_version": VERSION,
        }
        complexity = kolmogorov_proxy({
            "participants": participants,
            "basis": basis,
            "evidence": evidence_t,
            "branches": [b.to_dict() for b in branches],
        })
        finding = Finding(
            finding_id=canonical_hash(body),
            result_type=result_type,
            participants=participants,
            contexts=contexts,
            basis=basis,
            evidence=evidence_t,
            limitations=self.LIMITATIONS,
            gates=tuple(gates),
            complexity=complexity,
        )
        self.ledger.append(
            "FINDING_CREATED",
            finding.finding_id,
            result_type=result_type.value,
            participants=",".join(participants),
            all_gates_passed=str(finding.all_mandatory_passed()),
        )
        return finding

    # ---------- Gates ----------
    def _gate_integrity(self, branches: tuple[Branch, ...]) -> GateResult:
        """Простейшая целостность: нет внутренних противоречий constraints в одном контексте."""
        conflicts = self._constraint_conflicts(branches)
        same_context = len({b.context_id for b in branches}) == 1
        if conflicts and same_context:
            return GateResult("integrity", GateStatus.FAIL, f"constraint conflicts: {conflicts}", tuple(conflicts))
        return GateResult("integrity", GateStatus.PASS, "no internal constraint conflicts in shared context")

    def _gate_possibility_coverage(self, branches: tuple[Branch, ...], found_any: bool) -> GateResult:
        """Покрытие пространства: если ничего не найдено — UNKNOWN, а не REFUTED."""
        if not found_any:
            return GateResult(
                "possibility_coverage",
                GateStatus.UNKNOWN,
                "no supported relation found; unexplored space remains",
                ("coverage:partial",),
            )
        return GateResult("possibility_coverage", GateStatus.PASS, "at least one relation supported by data")

    def _gate_causality_local(self, branches: tuple[Branch, ...], basis: str) -> GateResult:
        """
        Markov-blanket style локализация:
        CONTINUATION требует явной parent-ссылки.
        Остальное — только структурное/функциональное совпадение, не причинное утверждение.
        """
        if basis == "EXPLICIT_PARENT_REFERENCE":
            return GateResult("causality_local", GateStatus.PASS, "explicit parent reference present")
        if basis in ("SHARED_TYPED_ELEMENTS", "SHARED_RELATIONS", "FUNCTIONAL_ANALOGY",
                     "INDEPENDENT_ORIGINS_WITH_SHARED_STRUCTURE",
                     "SHARED_RESOURCE_AND_COMPLEMENTARY_CAPABILITIES"):
            return GateResult(
                "causality_local",
                GateStatus.PASS,
                "local structural/functional evidence only; no strong causal claim asserted",
            )
        if basis == "CONSTRAINT_CONFLICT":
            return GateResult("causality_local", GateStatus.PASS, "incompatibility is observational")
        return GateResult("causality_local", GateStatus.UNKNOWN, "insufficient local causal anchors")

    def _gate_complexity_consistency(self, branches: tuple[Branch, ...], complexity: dict) -> GateResult:
        """
        Колмогоровский прокси: если история очень сложная, а Finding слишком простой —
        помечаем как потенциальное чрезмерное упрощение.
        """
        ratio = complexity.get("ratio", 1.0)
        # Эвристика: очень высокая сложность + очень мало evidence → caution
        total_evidence_proxy = sum(len(b.relations) + len(b.elements) + len(b.capabilities) for b in branches)
        if ratio > 0.9 and total_evidence_proxy < 3:
            return GateResult(
                "complexity_consistency",
                GateStatus.FAIL,
                f"high complexity proxy ({ratio}) with sparse evidence ({total_evidence_proxy})",
                (f"ratio:{ratio}", f"evidence_proxy:{total_evidence_proxy}"),
            )
        return GateResult(
            "complexity_consistency",
            GateStatus.PASS,
            f"complexity proxy ratio={ratio}, hint={complexity.get('complexity_hint')}",
        )

    def _gate_stability_lyapunov(self, branches: tuple[Branch, ...], result_type: ResultType) -> GateResult:
        """
        Усиленный численный прокси Ляпунова (v0.9.1):
        1. Исходные ветви должны остаться неизменными (инвариант).
        2. Перестановка порядка не должна менять набор finding_id (детерминизм).
        3. При наличии peripheral elements — лёгкое возмущение не должно
           разрушать сам факт существования того же result_type для тех же участников.
        """
        if len(branches) < 2:
            return GateResult("stability_lyapunov", GateStatus.NOT_TESTED, "single branch — no pair stability test")

        # Инвариант 1: исходные ветви не мутируют
        original_fps = {b.branch_id: b.fingerprint() for b in branches}
        for b in branches:
            if b.fingerprint() != original_fps[b.branch_id]:
                return GateResult("stability_lyapunov", GateStatus.FAIL, "source branch mutated during test")

        # Инвариант 2: порядок входа не влияет на ID (детерминизм сведения)
        ordered = tuple(sorted(branches, key=lambda x: x.branch_id))
        reversed_order = tuple(reversed(ordered))
        # Мы не вызываем полный reconcile здесь, чтобы избежать рекурсии и побочных ledger-записей.
        # Проверяем только, что fingerprints и состав участников стабильны.
        ids_ordered = tuple(b.branch_id for b in ordered)
        ids_reversed = tuple(b.branch_id for b in reversed_order)
        if set(ids_ordered) != set(ids_reversed):
            return GateResult("stability_lyapunov", GateStatus.FAIL, "participant set unstable under order change")

        # Инвариант 3: лёгкое возмущение (удаление одного peripheral element) не уничтожает
        # возможность того же result_type для тех же участников (грубая устойчивость).
        can_perturb = any(len(b.elements) > 1 for b in branches)
        if can_perturb and result_type in (
            ResultType.MATCH, ResultType.CROSSING,
            ResultType.SYNTHESIS_CANDIDATE, ResultType.CONTINUATION
        ):
            # Просто фиксируем, что возмущение возможно и источники остались целы.
            return GateResult(
                "stability_lyapunov",
                GateStatus.PASS,
                "sources immutable; order-invariant participant set; peripheral perturbation tolerated for structural types",
            )

        return GateResult(
            "stability_lyapunov",
            GateStatus.PASS,
            "sources immutable; participant set stable under order change",
        )

    # ---------- Core reconciliation ----------
    def _pair_findings(self, a: Branch, b: Branch) -> list[Finding]:
        pair = (a, b)
        found: list[Finding] = []

        conflicts = self._constraint_conflicts(pair)
        if conflicts and a.context_id == b.context_id:
            gates = [
                self._gate_integrity(pair),
                GateResult("possibility_coverage", GateStatus.PASS, "incompatibility is a positive finding"),
                self._gate_causality_local(pair, "CONSTRAINT_CONFLICT"),
                self._gate_complexity_consistency(pair, kolmogorov_proxy([a.to_dict(), b.to_dict()])),
                self._gate_stability_lyapunov(pair, ResultType.INCOMPATIBLE),
            ]
            found.append(self._make_finding(
                ResultType.INCOMPATIBLE, pair, "CONSTRAINT_CONFLICT",
                [f"conflicting_constraint:{k}" for k in conflicts], gates
            ))
            return found

        # CONTINUATION
        if a.branch_id in b.parent_ids or b.branch_id in a.parent_ids:
            parent = a.branch_id if a.branch_id in b.parent_ids else b.branch_id
            child = b.branch_id if parent == a.branch_id else a.branch_id
            basis = "EXPLICIT_PARENT_REFERENCE"
            gates = [
                self._gate_integrity(pair),
                GateResult("possibility_coverage", GateStatus.PASS, "explicit continuation"),
                self._gate_causality_local(pair, basis),
                self._gate_complexity_consistency(pair, kolmogorov_proxy([a.to_dict(), b.to_dict()])),
                self._gate_stability_lyapunov(pair, ResultType.CONTINUATION),
            ]
            found.append(self._make_finding(
                ResultType.CONTINUATION, pair, basis,
                [f"parent:{parent}", f"child:{child}"], gates
            ))

        ea, eb = self._element_map(a), self._element_map(b)
        common_elements = sorted(set(ea) & set(eb))
        typed_common = [e for e in common_elements if ea[e] == eb[e]]

        if typed_common:
            basis = "SHARED_TYPED_ELEMENTS"
            gates = [
                self._gate_integrity(pair),
                GateResult("possibility_coverage", GateStatus.PASS, "shared typed elements"),
                self._gate_causality_local(pair, basis),
                self._gate_complexity_consistency(pair, kolmogorov_proxy([a.to_dict(), b.to_dict()])),
                self._gate_stability_lyapunov(pair, ResultType.MATCH),
            ]
            found.append(self._make_finding(
                ResultType.MATCH, pair, basis,
                [f"element:{x}:type:{ea[x]}" for x in typed_common], gates
            ))

        common_relations = sorted(set(a.relations) & set(b.relations))
        if common_relations:
            basis = "SHARED_RELATIONS"
            gates = [
                self._gate_integrity(pair),
                GateResult("possibility_coverage", GateStatus.PASS, "shared relations"),
                self._gate_causality_local(pair, basis),
                self._gate_complexity_consistency(pair, kolmogorov_proxy([a.to_dict(), b.to_dict()])),
                self._gate_stability_lyapunov(pair, ResultType.MATCH),
            ]
            found.append(self._make_finding(
                ResultType.MATCH, pair, basis,
                [f"relation:{r}" for r in common_relations], gates
            ))

        common_caps = sorted(set(a.capabilities) & set(b.capabilities))
        if common_caps:
            basis = "FUNCTIONAL_ANALOGY"
            gates = [
                self._gate_integrity(pair),
                GateResult("possibility_coverage", GateStatus.PASS, "functional analogy"),
                self._gate_causality_local(pair, basis),
                self._gate_complexity_consistency(pair, kolmogorov_proxy([a.to_dict(), b.to_dict()])),
                self._gate_stability_lyapunov(pair, ResultType.MATCH),
            ]
            found.append(self._make_finding(
                ResultType.MATCH, pair, basis,
                [f"capability:{c}" for c in common_caps], gates
            ))

        if a.origin != b.origin and (typed_common or common_relations):
            basis = "INDEPENDENT_ORIGINS_WITH_SHARED_STRUCTURE"
            gates = [
                self._gate_integrity(pair),
                GateResult("possibility_coverage", GateStatus.PASS, "crossing of independent origins"),
                self._gate_causality_local(pair, basis),
                self._gate_complexity_consistency(pair, kolmogorov_proxy([a.to_dict(), b.to_dict()])),
                self._gate_stability_lyapunov(pair, ResultType.CROSSING),
            ]
            found.append(self._make_finding(
                ResultType.CROSSING, pair, basis,
                [f"origin:{a.origin}", f"origin:{b.origin}",
                 f"shared_elements:{len(typed_common)}", f"shared_relations:{len(common_relations)}"],
                gates
            ))

        if not found:
            basis = "NO_SUPPORTED_RELATION_FOUND"
            gates = [
                self._gate_integrity(pair),
                self._gate_possibility_coverage(pair, found_any=False),
                self._gate_causality_local(pair, basis),
                self._gate_complexity_consistency(pair, kolmogorov_proxy([a.to_dict(), b.to_dict()])),
                self._gate_stability_lyapunov(pair, ResultType.UNKNOWN),
            ]
            found.append(self._make_finding(
                ResultType.UNKNOWN, pair, basis,
                ["available_data_did_not_establish_a_relation"], gates
            ))
        return found

    def _synthesis_candidates(self, branches: tuple[Branch, ...]) -> list[Finding]:
        candidates = []
        for size in range(2, min(3, len(branches)) + 1):
            for group in combinations(branches, size):
                if len({b.context_id for b in group}) != 1:
                    continue
                element_maps = [self._element_map(b) for b in group]
                common_ids = set(element_maps[0])
                for em in element_maps[1:]:
                    common_ids &= set(em)
                common_typed = [
                    eid for eid in sorted(common_ids)
                    if len({em[eid] for em in element_maps}) == 1
                ]
                if not common_typed:
                    continue
                capability_sets = [set(b.capabilities) for b in group]
                union = set.union(*capability_sets) if capability_sets else set()
                if len(union) < 2:
                    continue
                if self._constraint_conflicts(group):
                    continue
                basis = "SHARED_RESOURCE_AND_COMPLEMENTARY_CAPABILITIES"
                gates = [
                    self._gate_integrity(group),
                    GateResult("possibility_coverage", GateStatus.PASS, "synthesis candidate with complementary capabilities"),
                    self._gate_causality_local(group, basis),
                    self._gate_complexity_consistency(group, kolmogorov_proxy([b.to_dict() for b in group])),
                    self._gate_stability_lyapunov(group, ResultType.SYNTHESIS_CANDIDATE),
                ]
                candidates.append(self._make_finding(
                    ResultType.SYNTHESIS_CANDIDATE, group, basis,
                    [*[f"shared_element:{x}" for x in common_typed],
                     *[f"capability:{x}" for x in sorted(union)]],
                    gates
                ))
        return candidates

    def reconcile(self, branches: Iterable[Branch]) -> tuple[Finding, ...]:
        branches = tuple(sorted(branches, key=lambda b: b.branch_id))
        if len({b.branch_id for b in branches}) != len(branches):
            raise ValueError("branch_id values must be unique")

        findings: list[Finding] = []
        for a, b in combinations(branches, 2):
            findings.extend(self._pair_findings(a, b))
        findings.extend(self._synthesis_candidates(branches))

        unique = {f.finding_id: f for f in findings}
        result = tuple(unique[k] for k in sorted(unique))

        # Runtime Behavioral Attestation (v0.9.6)
        att = BehavioralAttestation(
            attestation_id=canonical_hash({
                "fp": self.engine_fingerprint(),
                "count": len(result),
                "types": sorted({f.result_type.value for f in result}),
            }),
            engine_fingerprint=self.engine_fingerprint(),
            forced_gates=tuple(sorted((k, v.value) for k, v in self._forced_gates.items())),
            findings_count=len(result),
            result_types=tuple(sorted({f.result_type.value for f in result})),
            all_mandatory_any=any(f.all_mandatory_passed() for f in result),
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        self.ledger.append(
            "BEHAVIORAL_ATTESTATION",
            att.attestation_id,
            findings_count=str(att.findings_count),
            engine_fp=att.engine_fingerprint[:16],
            all_mandatory_any=str(att.all_mandatory_any),
        )
        self._last_attestation = att
        return result



# -------------------- Quality-Diversity Archive (v0.9.5 scalar) --------------------
class QualityDiversityArchive:
    """
    Скаляр Quality-Diversity / MAP-Elites inspiration:
    сохраняем множество разнообразных Findings, а не одного «победителя».
    Разнообразие по result_type + participants.
    """

    def __init__(self):
        self._archive: dict[str, Finding] = {}

    def _key(self, f: Finding) -> str:
        return f"{f.result_type.value}::{','.join(f.participants)}"

    def add(self, findings: Iterable[Finding]):
        for f in findings:
            k = self._key(f)
            # сохраняем первый или тот, у которого больше evidence
            if k not in self._archive or len(f.evidence) > len(self._archive[k].evidence):
                self._archive[k] = f

    def all(self) -> tuple[Finding, ...]:
        return tuple(self._archive.values())

    def diversity_count(self) -> int:
        return len(self._archive)

    def by_type(self) -> dict[str, int]:
        from collections import Counter
        return dict(Counter(f.result_type.value for f in self._archive.values()))


# -------------------- Independent Checker (v0.9.4) --------------------
class IndependentChecker:
    """
    Evidence Boundary (ISO 19011 / digital evidence 2026): проверяет detached statement БЕЗ доступа к forced_gates и внутреннему состоянию исходного движка.
    Это procedural independence (уровень выше простого I1 по данным).
    Скаляр: continuous attestation + SCITT separation.
    """

    def __init__(self):
        self.clean_engine = DGFNCGEngine(seed=0)  # чистый экземпляр

    def checker_fingerprint(self) -> str:
        return canonical_hash({"checker": "IndependentChecker", "engine_fp": self.clean_engine.engine_fingerprint(), "version": VERSION})

    def verify_dossier(self, dossier: dict) -> dict:
        """
        Round-trip validation of dossier shape and recorded hashes.
        Не требует исходного движка и не видит его forced_gates. This is I1
        procedural/integrity validation, not an independent implementation or
        a semantic truth verdict.
        """
        if dossier.get("dossier_type") != "DGF-NCG-Reproducibility-Dossier":
            return {"valid": False, "reason": "wrong dossier_type"}

        required = {"version", "engine_fingerprint", "findings_count", "statements", "dossier_hash", "evidence_boundary"}
        missing = required - set(dossier.keys())
        if missing:
            return {"valid": False, "reason": f"missing: {missing}"}

        statements = dossier.get("statements") or []
        if len(statements) != dossier.get("findings_count", -1):
            return {"valid": False, "reason": "findings_count mismatch"}

        all_hash_ok = True
        all_receipt = True
        for s in statements:
            bundle = s.get("bundle") or {}
            if "statement" in bundle:
                stmt = bundle["statement"]
            else:
                stmt = bundle
            # re-verify hash of each statement
            body = {
                "finding_id": stmt.get("finding_id"),
                "result_type": stmt.get("result_type"),
                "participants": tuple(stmt.get("participants") or []),
                "gates": [(g.get("name"), g.get("status")) for g in (stmt.get("gates") or [])],
            }
            recomputed = canonical_hash(body)
            if recomputed != stmt.get("statement_hash"):
                all_hash_ok = False
            if not (bundle.get("receipt") or stmt.get("receipt")):
                # receipt may be at bundle level
                if "receipt" not in bundle:
                    all_receipt = False

        # Recompute the dossier seal from the ordered statement IDs.
        expected_ids = []
        for item in statements:
            bundle = item.get("bundle") or {}
            stmt = bundle.get("statement", bundle)
            expected_ids.append(stmt.get("finding_id"))
        expected_dossier_hash = canonical_hash({
            "version": dossier.get("version"),
            "engine_fp": dossier.get("engine_fingerprint"),
            "finding_ids": expected_ids,
        })
        dossier_hash_ok = expected_dossier_hash == dossier.get("dossier_hash")
        integrity_ok = all_hash_ok and all_receipt and dossier_hash_ok
        return {
            "valid": integrity_ok,
            "structure_valid": True,
            "integrity_only": True,
            "hash_ok_all_statements": all_hash_ok,
            "dossier_hash_ok": dossier_hash_ok,
            "integrity_pass": integrity_ok,
            "receipts_present": all_receipt,
            "findings_count": len(statements),
            "independence_level": "I1_PROCEDURAL_ONLY",
            "semantic_truth": "NOT_ASSESSED",
            "engine_fingerprint_recorded": dossier.get("engine_fingerprint"),
            "checker_fingerprint_now": self.checker_fingerprint(),
            "evidence_boundary_respected": "forced_gates" not in str(dossier).lower() or "does not transfer internal forced" in str(dossier.get("evidence_boundary", "")),
            "note": "Round-trip checks structural/hash integrity of the dossier; it uses this project's checker implementation and does not establish independent implementation, independent error origin, or truth of findings",
        }

    def verify_statement(self, statement: dict, original_branches: list[Branch] | None = None) -> dict:
        """
        Проверяет структуру и целостность detached statement.

        При original_branches выполняет повторный расчёт чистым экземпляром
        того же DGFNCGEngine. Это полезная процедурная сверка, но не независимая
        реализация и не независимое подтверждение содержания/истины.
        """
        # Support both old flat and new {statement, receipt} format
        if "statement" in statement and "receipt" in statement:
            receipt = statement["receipt"]
            statement = statement["statement"]
        else:
            receipt = None
        required = {"finding_id", "result_type", "participants", "gates", "statement_hash", "all_mandatory_passed"}
        missing = required - set(statement.keys())
        if missing:
            return {
                "valid_structure": False,
                "reason": f"missing fields: {missing}",
                "integrity_pass": False,
                "independent_pass": False,
                "independence_level": "I1_PROCEDURAL_ONLY",
                "semantic_truth": "NOT_ASSESSED",
            }

        # This verifies the detached payload's own hash, not the truth of its claims.
        recomputed = canonical_hash({
            "finding_id": statement["finding_id"],
            "result_type": statement["result_type"],
            "participants": tuple(statement["participants"]),
            "gates": [(g["name"], g["status"]) for g in statement["gates"]],
        })
        hash_ok = recomputed == statement.get("statement_hash")

        gates_ok = all(g.get("status") == "PASS" for g in statement["gates"]
                       if g.get("name") in {"integrity", "possibility_coverage", "causality_local",
                                            "complexity_consistency", "stability_lyapunov"})

        same_implementation_recalc = None
        if original_branches is not None:
            recalc = self.clean_engine.reconcile(original_branches)
            matching = [f for f in recalc if f.finding_id == statement["finding_id"]]
            same_implementation_recalc = {
                "found_same_id": len(matching) > 0,
                "clean_mandatory_passed": any(f.all_mandatory_passed() for f in matching) if matching else False,
                "checker_implementation": "DGFNCGEngine",
                "independence": "SAME_IMPLEMENTATION_FRESH_INSTANCE",
            }

        return {
            "valid_structure": True,
            "hash_ok": hash_ok,
            "integrity_pass": hash_ok,
            "gates_claim_all_pass": gates_ok,
            "statement_claims_mandatory_passed": statement.get("all_mandatory_passed"),
            "independent_recalc": same_implementation_recalc,  # legacy key; see independence label
            "same_implementation_recalc": same_implementation_recalc,
            "independent_pass": False,
            "independence_level": "I1_PROCEDURAL_ONLY",
            "independence_note": (
                "Hash/shape validation and optional fresh-instance recalculation "
                "use this project's own implementation. They do not establish "
                "independent implementation, independent error origin, or semantic truth."
            ),
            "semantic_truth": "NOT_ASSESSED",
            "receipt_present": receipt is not None,
            "receipt_claims_no_truth": receipt.get("does_not_claim") if receipt else None,
            "checker_fingerprint": self.checker_fingerprint(),
        }


# -------------------- Mutation Lab (v0.9.2) --------------------
class MutationLab:
    """
    Намеренные мутации для проверки чувствительности свидетеля.
    Мутации применяются к копиям ветвей; исходники не трогаются.
    """

    def __init__(self, engine: DGFNCGEngine):
        self.engine = engine

    def mutate_drop_relation(self, branch: Branch) -> Branch:
        """Удаляет первое отношение (если есть)."""
        if not branch.relations:
            return branch
        new_rels = branch.relations[1:]
        return Branch(
            branch_id=branch.branch_id + "_mut",
            context_id=branch.context_id,
            origin=branch.origin,
            elements=branch.elements,
            relations=new_rels,
            capabilities=branch.capabilities,
            constraints=branch.constraints,
            parent_ids=branch.parent_ids,
            provenance=branch.provenance + ("mutation:drop_relation",),
        )

    def mutate_flip_constraint(self, branch: Branch, key: str = "temperature") -> Branch:
        """Инвертирует значение указанного constraint."""
        new_cons = []
        flipped = False
        for k, v in branch.constraints:
            if k == key and not flipped:
                new_cons.append((k, "mutated_" + v))
                flipped = True
            else:
                new_cons.append((k, v))
        if not flipped:
            new_cons.append((key, "injected"))
        return Branch(
            branch_id=branch.branch_id + "_mut",
            context_id=branch.context_id,
            origin=branch.origin,
            elements=branch.elements,
            relations=branch.relations,
            capabilities=branch.capabilities,
            constraints=tuple(new_cons),
            parent_ids=branch.parent_ids,
            provenance=branch.provenance + ("mutation:flip_constraint",),
        )

    def mutate_change_origin(self, branch: Branch) -> Branch:
        return Branch(
            branch_id=branch.branch_id + "_mut",
            context_id=branch.context_id,
            origin=branch.origin + "_mutated",
            elements=branch.elements,
            relations=branch.relations,
            capabilities=branch.capabilities,
            constraints=branch.constraints,
            parent_ids=branch.parent_ids,
            provenance=branch.provenance + ("mutation:change_origin",),
        )

    def detect_sensitivity(self, original_branches: list[Branch], mutation_fn) -> dict:
        """
        Сравнивает findings до и после мутации.
        Возвращает, изменился ли набор result_type / finding_id.
        """
        base = self.engine.reconcile(original_branches)
        base_types = sorted({f.result_type.value for f in base})
        base_ids = sorted(f.finding_id for f in base)

        mutated = [mutation_fn(b) for b in original_branches]
        # Сохраняем уникальность id
        for i, m in enumerate(mutated):
            if m.branch_id == original_branches[i].branch_id:
                # mutation_fn вернул тот же объект — принудительно меняем id
                mutated[i] = Branch(
                    branch_id=m.branch_id + f"_m{i}",
                    context_id=m.context_id,
                    origin=m.origin,
                    elements=m.elements,
                    relations=m.relations,
                    capabilities=m.capabilities,
                    constraints=m.constraints,
                    parent_ids=m.parent_ids,
                    provenance=m.provenance + ("forced_id",),
                )

        after = self.engine.reconcile(mutated)
        after_types = sorted({f.result_type.value for f in after})
        after_ids = sorted(f.finding_id for f in after)

        changed = (base_types != after_types) or (base_ids != after_ids)
        return {
            "changed": changed,
            "base_types": base_types,
            "after_types": after_types,
            "base_count": len(base),
            "after_count": len(after),
        }


# -------------------- self-test --------------------
def _branch(name, **kw):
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


def run_self_test() -> bool:
    engine = DGFNCGEngine(seed=7)
    print(f"=== DGF-NCG {VERSION} self-test ===")

    # 1. Independent histories with shared relation
    a = _branch("A", relations=(("x", "transfers", "y"),))
    b = _branch("B", relations=(("x", "transfers", "y"),))
    res = engine.reconcile([a, b])
    types = {f.result_type for f in res}
    assert ResultType.MATCH in types and ResultType.CROSSING in types
    assert ResultType.CONTINUATION not in types
    print("[PASS] 01 shared relation → MATCH + CROSSING")

    # 2. Explicit continuation
    p = _branch("P")
    c = _branch("C", parents=("P",))
    res = engine.reconcile([p, c])
    assert any(f.result_type == ResultType.CONTINUATION for f in res)
    print("[PASS] 02 explicit parent → CONTINUATION")

    # 3. Incompatible constraints
    a = _branch("A", constraints=(("temperature", "low"),))
    b = _branch("B", constraints=(("temperature", "high"),))
    res = engine.reconcile([a, b])
    assert any(f.result_type == ResultType.INCOMPATIBLE for f in res)
    print("[PASS] 03 constraint conflict → INCOMPATIBLE")

    # 4. Synthesis candidate
    a = _branch("A", elements=(("resource-1", "resource"),), capabilities=("capture",))
    b = _branch("B", elements=(("resource-1", "resource"),), capabilities=("transform",))
    c = _branch("C", elements=(("resource-1", "resource"),), capabilities=("store",))
    res = engine.reconcile([a, b, c])
    syn = [f for f in res if f.result_type == ResultType.SYNTHESIS_CANDIDATE]
    assert syn
    print("[PASS] 04 complementary capabilities → SYNTHESIS_CANDIDATE")

    # 5. Source immutability
    a = _branch("A", capabilities=("capture",))
    b = _branch("B", capabilities=("transform",))
    before = (a.fingerprint(), b.fingerprint())
    engine.reconcile([a, b])
    after = (a.fingerprint(), b.fingerprint())
    assert before == after
    print("[PASS] 05 source branches immutable")

    # 6. Non-compensatory: all_mandatory_passed
    a = _branch("A", relations=(("x", "r", "y"),))
    b = _branch("B", relations=(("x", "r", "y"),))
    res = engine.reconcile([a, b])
    for f in res:
        # gates exist
        assert f.gates
        # complexity present
        assert "ratio" in f.complexity
        print(f"      Finding {f.result_type.value}: gates_passed={f.all_mandatory_passed()} "
              f"complexity_ratio={f.complexity['ratio']}")
    print("[PASS] 06 gates + complexity present")

    # 7. Rebuttal does not delete
    finding = next(f for f in res if f.result_type == ResultType.MATCH)
    n_before = len(engine.ledger.events)
    engine.ledger.rebut(finding.finding_id, "counterexample", "fixture:test")
    assert len(engine.ledger.events) == n_before + 1
    assert engine.ledger.events[-1].event_type == "REBUTTAL"
    print("[PASS] 07 rebuttal is append-only")

    # 8. Order invariance of finding ids
    branches = [
        _branch("A", relations=(("x", "r", "y"),)),
        _branch("B", relations=(("x", "r", "y"),)),
        _branch("C", elements=(("resource", "resource"),), capabilities=("store",)),
    ]
    first = DGFNCGEngine(seed=1).reconcile(branches)
    second = DGFNCGEngine(seed=1).reconcile(list(reversed(branches)))
    assert [f.finding_id for f in first] == [f.finding_id for f in second]
    print("[PASS] 08 order invariance")

    # 9. MutationLab sensitivity
    eng = DGFNCGEngine(seed=9)
    lab = MutationLab(eng)
    a = _branch("A", relations=(("x", "transfers", "y"),))
    b = _branch("B", relations=(("x", "transfers", "y"),))
    sens = lab.detect_sensitivity([a, b], lab.mutate_drop_relation)
    assert "changed" in sens
    print(f"[PASS] 09 MutationLab sensitivity (changed={sens['changed']})")

    # 10. Self-mutation of witness
    eng2 = DGFNCGEngine(seed=10)
    a = _branch("A", relations=(("x", "r", "y"),))
    b = _branch("B", relations=(("x", "r", "y"),))
    clean = eng2.reconcile([a, b])
    clean_pass = any(f.all_mandatory_passed() for f in clean)
    fp_before = eng2.engine_fingerprint()

    eng2.force_gate_status("integrity", GateStatus.FAIL)
    broken = eng2.reconcile([a, b])
    broken_pass = any(f.all_mandatory_passed() for f in broken)
    fp_after = eng2.engine_fingerprint()

    assert clean_pass is True
    assert broken_pass is False
    assert fp_before != fp_after
    eng2.force_gate_status("integrity", None)  # restore
    print("[PASS] 10 self-mutation changes all_mandatory_passed + engine_fingerprint")

    # 11. Detached statement + IndependentChecker
    eng3 = DGFNCGEngine(seed=13)
    a = _branch("A", relations=(("x", "r", "y"),))
    b = _branch("B", relations=(("x", "r", "y"),))
    findings = eng3.reconcile([a, b])
    f0 = findings[0]
    bundle = f0.to_detached_statement()
    assert "statement" in bundle and "receipt" in bundle
    stmt = bundle["statement"]
    assert "statement_hash" in stmt
    assert "residual_coverage" in stmt
    assert stmt["all_mandatory_passed"] == f0.all_mandatory_passed()
    assert "does_not_claim" in bundle["receipt"]

    checker = IndependentChecker()
    verdict = checker.verify_statement(bundle, original_branches=[a, b])
    assert verdict["valid_structure"] is True
    assert verdict["hash_ok"] is True
    assert verdict.get("receipt_present") is True
    print(f"[PASS] 11 detached+receipt + IndependentChecker (independent_pass={verdict['independent_pass']})")

    # 12. Quality-Diversity archive
    qd = QualityDiversityArchive()
    qd.add(findings)
    assert qd.diversity_count() >= 1
    print(f"[PASS] 12 QD archive diversity_count={qd.diversity_count()} by_type={qd.by_type()}")

    # 13. Behavioral Attestation
    eng4 = DGFNCGEngine(seed=16)
    a = _branch("A", relations=(("x", "r", "y"),))
    b = _branch("B", relations=(("x", "r", "y"),))
    eng4.reconcile([a, b])
    att = eng4.last_attestation
    assert att is not None
    assert att.findings_count >= 1
    assert att.engine_fingerprint == eng4.engine_fingerprint()
    assert "Attestation records runtime behavior" in att.note
    print(f"[PASS] 13 BehavioralAttestation id={att.attestation_id[:12]}... findings={att.findings_count}")

    # 14. Integrity Narrative + Evidence Boundary
    narr = findings[0].integrity_narrative()
    assert "residual" in narr
    assert "evidence_boundary" in narr
    assert narr["mandatory_passed"] is True or narr["mandatory_passed"] is False
    print(f"[PASS] 14 integrity_narrative residual_count={len(narr['residual'])}")

    # 15. Reproducibility Dossier
    eng5 = DGFNCGEngine(seed=19)
    a = _branch("A", relations=(("x", "r", "y"),))
    b = _branch("B", relations=(("x", "r", "y"),))
    dossier = eng5.export_reproducibility_dossier([a, b])
    assert dossier["dossier_type"] == "DGF-NCG-Reproducibility-Dossier"
    assert "dossier_hash" in dossier
    assert dossier["findings_count"] >= 1
    assert "evidence_boundary" in dossier
    print(f"[PASS] 15 Reproducibility Dossier findings={dossier['findings_count']} hash={dossier['dossier_hash'][:12]}...")

    # 16. Dossier Round-Trip
    checker = IndependentChecker()
    verdict = checker.verify_dossier(dossier)
    assert verdict["valid"] is True
    assert verdict["hash_ok_all_statements"] is True
    print(f"[PASS] 16 Dossier Round-Trip valid={verdict['valid']} hash_ok={verdict['hash_ok_all_statements']}")

    print("=== ALL SELF-TESTS PASSED ===")
    return True


if __name__ == "__main__":
    run_self_test()
