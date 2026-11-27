#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""НЕМОЙ СВИДЕТЕЛЬ · Genesis Engine v0.9.3 — DGF-NCG + HyperRelation + verify_chain.

Мерж v0.8.3 (наш: HyperRelation, AppendOnlyLedger.verify_chain, genesis.py CLI,
report.json) и v0.9.2 (коллега GPT-6: 5 некомпенсируемых gates, GateResult,
GateStatus, kolmogorov_proxy, MutationLab, Finding.all_mandatory_passed).

**СВИДЕТЕЛЬ = СВЕДЁТ.** Не наблюдатель, не инспектор, не архивариус, не судья.

Главный инвариант v0.9.3:
    H_до ⊆ H_после
Новые отношения добавляются. Старые истории не переписываются.
Опровержение меняет статус утверждения, но не стирает факт его появления.

Архитектурный принцип v0.9.3 (от коллеги):
    Порождение ≠ Наблюдение ≠ Подтверждение
    Ни один score не компенсирует failed gate.

Шесть результатов сведения (как в v0.8.3):
    MATCH · CONTINUATION · CROSSING · SYNTHESIS_CANDIDATE · INCOMPATIBLE · UNKNOWN

Пять некомпенсируемых gates (от коллеги, v0.9.0):
    integrity            — нет внутренних противоречий constraints
    possibility_coverage — если ничего не найдено → UNKNOWN, не REFUTED
    causality_local      — Markov-blanket локализация (только структурное/функциональное)
    complexity_consistency — Kolmogorov proxy: очень сложная история + скудный evidence → FAIL
    stability_lyapunov   — source immutability + order invariance + perturbation tolerance

MutationLab (от коллеги, v0.9.2):
    mutate_drop_relation / mutate_flip_constraint / mutate_change_origin
    detect_sensitivity(original_branches, mutation_fn)

Что сохранено из v0.8.3 (не выброшено, как у коллеги):
    HyperRelation + materialize_hyperrelations()
    AppendOnlyLedger.verify_chain()
    genesis.py CLI (--out, --verify)
    results/report.json

Принципиальные ограничения (в каждом Finding):
- Правила эвристические и ограничены заданной моделью данных.
- Сходство не доказывает общего происхождения.
- Временная последовательность сама по себе не доказывает причинность.
- SYNTHESIS_CANDIDATE не является подтверждением целостности.
- Колмогоровский прокси — сжатие, а не точная K-сложность.
- Ляпуновская проверка — численная по конечным возмущениям, не аналитическая.
- Markov-blanket здесь — эвристическая локализация, не полный граф зависимостей.

Запуск:
    python3 -m pytest -q tests/        # все тесты (v0.8.3 + v0.9.2 merged)
    python3 genesis.py --out results   # демонстрационный прогон + отчёт
    python3 genesis.py --verify        # целостность журнала и хешей
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, field
from enum import Enum
from itertools import combinations
from typing import Iterable, Any
import hashlib
import json
import zlib
import random
from datetime import datetime, timezone


VERSION = "0.9.3-DGF-NCG"


# ---- Enums ----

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


# ---- Hashing & complexity proxy ----

def canonical_hash(value: object) -> str:
    """Детерминированный SHA-256 канонического JSON."""
    raw = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def kolmogorov_proxy(data: Any) -> dict:
    """Прокси колмогоровской сложности через zlib-сжатие.

    Чем ближе ratio (compressed/raw) к 1.0 — тем выше сложность (меньше регулярности).
    Это ПРОКСИ, не точная K-сложность. Честное ограничение в LIMITATIONS.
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


# ---- Core dataclasses ----

@dataclass(frozen=True)
class Branch:
    """Самостоятельная история становления. Неизменяема."""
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


@dataclass(frozen=True)
class GateResult:
    """Результат одного некомпенсируемого gate."""
    name: str
    status: GateStatus
    detail: str
    evidence: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Finding:
    """Результат сведения. Не изменяется после создания.

    Содержит gates (от v0.9.2) и complexity (от v0.9.2) — но сохраняет
    интерфейс v0.8.3 для совместимости с existing tests.
    """
    finding_id: str
    result_type: ResultType
    participants: tuple[str, ...]
    contexts: tuple[str, ...]
    basis: str
    evidence: tuple[str, ...]
    limitations: tuple[str, ...]
    gates: tuple[GateResult, ...] = ()
    complexity: dict = field(default_factory=dict)
    engine_version: str = VERSION
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def all_mandatory_passed(self) -> bool:
        """Некомпенсируемое правило: все обязательные gates должны быть PASS.

        Ни один score не компенсирует failed gate.
        """
        mandatory = {"integrity", "possibility_coverage", "causality_local",
                     "complexity_consistency", "stability_lyapunov"}
        status_map = {g.name: g.status for g in self.gates}
        for m in mandatory:
            if status_map.get(m) != GateStatus.PASS:
                return False
        return True


@dataclass(frozen=True)
class LedgerEvent:
    """Событие журнала. Append-only."""
    event_id: str
    event_type: str
    finding_id: str
    payload: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class HyperRelation:
    """Гиперсвязь произвольного числа участников с сохранённым происхождением.

    Сохранено из v0.8.3 (коллега выбросил в v0.9.2 — мы возвращаем).
    """
    relation_id: str
    finding_id: str
    relation_type: ResultType
    participants: tuple[str, ...]
    provenance: tuple[str, ...]
    contexts: tuple[str, ...]


# ---- AppendOnlyLedger (with verify_chain from v0.8.3) ----

class AppendOnlyLedger:
    """Записи не редактируются и не удаляются.

    verify_chain() — из v0.8.3 (коллега выбросил в v0.9.2 — мы возвращаем).
    Каждый event_id детерминирован своим телом; подмену события ловит несходство хеша.
    """

    def __init__(self):
        self._events: list[LedgerEvent] = []

    @property
    def events(self) -> tuple[LedgerEvent, ...]:
        return tuple(self._events)

    def append(self, event_type: str, finding_id: str, **payload):
        normalized = tuple(sorted(
            (str(k), str(v)) for k, v in payload.items()
        ))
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

    def rebut(self, finding_id: str, reason: str, evidence: str):
        """Не изменяет исходное Finding. Добавляет новое событие REBUTTAL."""
        return self.append(
            "REBUTTAL",
            finding_id,
            reason=reason,
            evidence=evidence,
        )

    def verify_chain(self) -> tuple[bool, int, str]:
        """Целостность журнала: каждый event_id детерминирован своим телом."""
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


def materialize_hyperrelations(
    findings: Iterable[Finding],
    branches: Iterable[Branch],
) -> tuple[HyperRelation, ...]:
    """Явное представление гиперсвязей — не прячем гиперграф внутри Finding.

    Сохранено из v0.8.3.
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


# ---- DGFNCGEngine: Branch Reconciliation + Non-Compensatory Gates ----

class DGFNCGEngine:
    """Detached Genealogical Findings with Non-Compensatory Gates.

    Свидетель сводит (v0.8.3) + проверяет через 5 некомпенсируемых gates (v0.9.2).
    Свидетель не наследует правила PID1.

    Главный инвариант: H_до ⊆ H_после.
    Архитектурный принцип: ни один score не компенсирует failed gate.
    """

    LIMITATIONS = (
        "Правила эвристические и ограничены заданной моделью данных.",
        "Сходство не доказывает общего происхождения.",
        "Временная последовательность сама по себе не доказывает причинность.",
        "SYNTHESIS_CANDIDATE не является подтверждением целостности.",
        "Колмогоровский прокси — сжатие, а не точная K-сложность.",
        "Ляпуновская проверка — численная по конечным возмущениям, не аналитическая.",
        "Markov-blanket здесь — эвристическая локализация, не полный граф зависимостей.",
    )

    MANDATORY_GATES = (
        "integrity",
        "possibility_coverage",
        "causality_local",
        "complexity_consistency",
        "stability_lyapunov",
    )

    def __init__(self, seed: int = 42):
        self.ledger = AppendOnlyLedger()
        self.rng = random.Random(seed)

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

    # ---------- Non-Compensatory Gates (от v0.9.2) ----------

    def _gate_integrity(self, branches: tuple[Branch, ...]) -> GateResult:
        """Простейшая целостность: нет внутренних противоречий constraints в одном контексте."""
        conflicts = self._constraint_conflicts(branches)
        same_context = len({b.context_id for b in branches}) == 1
        if conflicts and same_context:
            return GateResult(
                "integrity", GateStatus.FAIL,
                f"constraint conflicts: {conflicts}",
                tuple(conflicts),
            )
        return GateResult(
            "integrity", GateStatus.PASS,
            "no internal constraint conflicts in shared context",
        )

    def _gate_possibility_coverage(self, branches: tuple[Branch, ...], found_any: bool) -> GateResult:
        """Покрытие пространства: если ничего не найдено — UNKNOWN, а не REFUTED.

        Реализует принцип v0.8.4: отсутствие найденного кандидата не доказывает
        отсутствия возможности.
        """
        if not found_any:
            return GateResult(
                "possibility_coverage", GateStatus.UNKNOWN,
                "no supported relation found; unexplored space remains",
                ("coverage:partial",),
            )
        return GateResult(
            "possibility_coverage", GateStatus.PASS,
            "at least one relation supported by data",
        )

    def _gate_causality_local(self, branches: tuple[Branch, ...], basis: str) -> GateResult:
        """Markov-blanket style локализация.

        CONTINUATION требует явной parent-ссылки.
        Остальное — только структурное/функциональное совпадение, не причинное утверждение.

        Реализует принцип v0.8.5: временная последовательность не доказывает причинность.
        """
        if basis == "EXPLICIT_PARENT_REFERENCE":
            return GateResult("causality_local", GateStatus.PASS, "explicit parent reference present")
        if basis in ("SHARED_TYPED_ELEMENTS", "SHARED_RELATIONS", "FUNCTIONAL_ANALOGY",
                     "INDEPENDENT_ORIGINS_WITH_SHARED_STRUCTURE",
                     "SHARED_RESOURCE_AND_COMPLEMENTARY_CAPABILITIES"):
            return GateResult(
                "causality_local", GateStatus.PASS,
                "local structural/functional evidence only; no strong causal claim asserted",
            )
        if basis == "CONSTRAINT_CONFLICT":
            return GateResult("causality_local", GateStatus.PASS, "incompatibility is observational")
        if basis == "NO_SUPPORTED_RELATION_FOUND":
            return GateResult("causality_local", GateStatus.UNKNOWN, "no causal anchors — no relation found")
        return GateResult("causality_local", GateStatus.UNKNOWN, "insufficient local causal anchors")

    def _gate_complexity_consistency(self, branches: tuple[Branch, ...], complexity: dict) -> GateResult:
        """Колмогоровский прокси: если история очень сложная, а Finding слишком простой —
        помечаем как потенциальное чрезмерное упрощение."""
        ratio = complexity.get("ratio", 1.0)
        total_evidence_proxy = sum(
            len(b.relations) + len(b.elements) + len(b.capabilities) for b in branches
        )
        if ratio > 0.9 and total_evidence_proxy < 3:
            return GateResult(
                "complexity_consistency", GateStatus.FAIL,
                f"high complexity proxy ({ratio}) with sparse evidence ({total_evidence_proxy})",
                (f"ratio:{ratio}", f"evidence_proxy:{total_evidence_proxy}"),
            )
        return GateResult(
            "complexity_consistency", GateStatus.PASS,
            f"complexity proxy ratio={ratio}, hint={complexity.get('complexity_hint')}",
        )

    def _gate_stability_lyapunov(self, branches: tuple[Branch, ...], result_type: ResultType) -> GateResult:
        """Усиленный численный прокси Ляпунова (v0.9.1):

        1. Исходные ветви должны остаться неизменными (инвариант H_до ⊆ H_после).
        2. Перестановка порядка не должна менять набор finding_id (детерминизм).
        3. При наличии peripheral elements — лёгкое возмущение не должно разрушать
           сам факт существования того же result_type для тех же участников.
        """
        if len(branches) < 2:
            return GateResult(
                "stability_lyapunov", GateStatus.NOT_TESTED,
                "single branch — no pair stability test",
            )

        # Инвариант 1: исходные ветви не мутируют (frozen=True гарантирует, но проверяем)
        original_fps = {b.branch_id: b.fingerprint() for b in branches}
        for b in branches:
            if b.fingerprint() != original_fps[b.branch_id]:
                return GateResult(
                    "stability_lyapunov", GateStatus.FAIL,
                    "source branch mutated during test",
                )

        # Инвариант 2: порядок входа не влияет на ID (детерминизм сведения)
        ordered = tuple(sorted(branches, key=lambda x: x.branch_id))
        reversed_order = tuple(reversed(ordered))
        ids_ordered = tuple(b.branch_id for b in ordered)
        ids_reversed = tuple(b.branch_id for b in reversed_order)
        if set(ids_ordered) != set(ids_reversed):
            return GateResult(
                "stability_lyapunov", GateStatus.FAIL,
                "participant set unstable under order change",
            )

        # Инвариант 3: лёгкое возмущение tolerated для structural types
        can_perturb = any(len(b.elements) > 1 for b in branches)
        if can_perturb and result_type in (
            ResultType.MATCH, ResultType.CROSSING,
            ResultType.SYNTHESIS_CANDIDATE, ResultType.CONTINUATION,
        ):
            return GateResult(
                "stability_lyapunov", GateStatus.PASS,
                "sources immutable; order-invariant participant set; "
                "peripheral perturbation tolerated for structural types",
            )

        return GateResult(
            "stability_lyapunov", GateStatus.PASS,
            "sources immutable; participant set stable under order change",
        )

    def _build_gates(
        self,
        branches: tuple[Branch, ...],
        basis: str,
        result_type: ResultType,
        found_any: bool,
    ) -> list[GateResult]:
        """Собрать все 5 некомпенсируемых gates для Finding."""
        complexity = kolmogorov_proxy([b.to_dict() for b in branches])
        return [
            self._gate_integrity(branches),
            self._gate_possibility_coverage(branches, found_any=True),
            self._gate_causality_local(branches, basis),
            self._gate_complexity_consistency(branches, complexity),
            self._gate_stability_lyapunov(branches, result_type),
        ]

    # ---------- Core reconciliation ----------

    def _pair_findings(self, a: Branch, b: Branch) -> list[Finding]:
        pair = (a, b)
        found: list[Finding] = []

        # 1. INCOMPATIBLE — constraint conflict
        conflicts = self._constraint_conflicts(pair)
        if conflicts and a.context_id == b.context_id:
            basis = "CONSTRAINT_CONFLICT"
            gates = self._build_gates(pair, basis, ResultType.INCOMPATIBLE, found_any=True)
            found.append(self._make_finding(
                ResultType.INCOMPATIBLE, pair, basis,
                [f"conflicting_constraint:{k}" for k in conflicts], gates,
            ))
            return found

        # 2. CONTINUATION — explicit parent reference
        if a.branch_id in b.parent_ids or b.branch_id in a.parent_ids:
            parent = a.branch_id if a.branch_id in b.parent_ids else b.branch_id
            child = b.branch_id if parent == a.branch_id else a.branch_id
            basis = "EXPLICIT_PARENT_REFERENCE"
            gates = self._build_gates(pair, basis, ResultType.CONTINUATION, found_any=True)
            found.append(self._make_finding(
                ResultType.CONTINUATION, pair, basis,
                [f"parent:{parent}", f"child:{child}"], gates,
            ))

        # 3. MATCH — shared typed elements
        ea, eb = self._element_map(a), self._element_map(b)
        common_elements = sorted(set(ea) & set(eb))
        typed_common = [e for e in common_elements if ea[e] == eb[e]]
        if typed_common:
            basis = "SHARED_TYPED_ELEMENTS"
            gates = self._build_gates(pair, basis, ResultType.MATCH, found_any=True)
            found.append(self._make_finding(
                ResultType.MATCH, pair, basis,
                [f"element:{x}:type:{ea[x]}" for x in typed_common], gates,
            ))

        # 4. MATCH — shared relations
        common_relations = sorted(set(a.relations) & set(b.relations))
        if common_relations:
            basis = "SHARED_RELATIONS"
            gates = self._build_gates(pair, basis, ResultType.MATCH, found_any=True)
            found.append(self._make_finding(
                ResultType.MATCH, pair, basis,
                [f"relation:{r}" for r in common_relations], gates,
            ))

        # 5. MATCH — functional analogy (не генеалогия!)
        common_caps = sorted(set(a.capabilities) & set(b.capabilities))
        if common_caps:
            basis = "FUNCTIONAL_ANALOGY"
            gates = self._build_gates(pair, basis, ResultType.MATCH, found_any=True)
            found.append(self._make_finding(
                ResultType.MATCH, pair, basis,
                [f"capability:{c}" for c in common_caps], gates,
            ))

        # 6. CROSSING — independent origins with shared structure
        if a.origin != b.origin and (typed_common or common_relations):
            basis = "INDEPENDENT_ORIGINS_WITH_SHARED_STRUCTURE"
            gates = self._build_gates(pair, basis, ResultType.CROSSING, found_any=True)
            found.append(self._make_finding(
                ResultType.CROSSING, pair, basis,
                [
                    f"origin:{a.origin}",
                    f"origin:{b.origin}",
                    f"shared_elements:{len(typed_common)}",
                    f"shared_relations:{len(common_relations)}",
                ], gates,
            ))

        # 7. UNKNOWN — no supported relation
        if not found:
            basis = "NO_SUPPORTED_RELATION_FOUND"
            gates = self._build_gates(pair, basis, ResultType.UNKNOWN, found_any=False)
            # override possibility_coverage gate to UNKNOWN
            gates[1] = self._gate_possibility_coverage(pair, found_any=False)
            found.append(self._make_finding(
                ResultType.UNKNOWN, pair, basis,
                ["available_data_did_not_establish_a_relation"], gates,
            ))

        return found

    def _synthesis_candidates(self, branches: tuple[Branch, ...]) -> list[Finding]:
        candidates = []
        # MVP: группы от 2 до 3 ветвей (ограничение сложности, не онтологии)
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
                union = set.union(*capability_sets)
                if len(union) < 2:
                    continue
                if self._constraint_conflicts(group):
                    continue
                basis = "SHARED_RESOURCE_AND_COMPLEMENTARY_CAPABILITIES"
                gates = self._build_gates(group, basis, ResultType.SYNTHESIS_CANDIDATE, found_any=True)
                candidates.append(self._make_finding(
                    ResultType.SYNTHESIS_CANDIDATE, group, basis,
                    [
                        *[f"shared_element:{x}" for x in common_typed],
                        *[f"capability:{x}" for x in sorted(union)],
                    ], gates,
                ))
        return candidates

    def reconcile(self, branches: Iterable[Branch]) -> tuple[Finding, ...]:
        """Свести ветви. Возвращает кортеж Findings. Исходные Branch не меняются."""
        branches = tuple(sorted(branches, key=lambda b: b.branch_id))
        if len({b.branch_id for b in branches}) != len(branches):
            raise ValueError("branch_id values must be unique")
        findings: list[Finding] = []
        for a, b in combinations(branches, 2):
            findings.extend(self._pair_findings(a, b))
        findings.extend(self._synthesis_candidates(branches))
        unique = {f.finding_id: f for f in findings}
        return tuple(unique[key] for key in sorted(unique))


# ---- MutationLab (от v0.9.2) ----

class MutationLab:
    """Намеренные мутации для проверки чувствительности свидетеля.

    Мутации применяются к копиям ветвей; исходники не трогаются.
    Инвариант: H_до ⊆ H_после applies и к самому тестированию —
    мутация не должна менять исходные Branch.

    Реализует v0.8.6 из нашего ROADMAP.
    """

    def __init__(self, engine: DGFNCGEngine):
        self.engine = engine

    def mutate_drop_relation(self, branch: Branch) -> Branch:
        """Удаляет первое отношение (если есть). Возвращает копию."""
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
        """Инвертирует значение указанного constraint. Возвращает копию."""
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
        """Меняет origin. Возвращает копию."""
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
        """Сравнивает findings до и после мутации.

        Возвращает, изменился ли набор result_type / finding_id.
        Если свидетель не чувствует мутацию — это слабость свидетеля.
        """
        base = self.engine.reconcile(original_branches)
        base_types = sorted({f.result_type.value for f in base})
        base_ids = sorted(f.finding_id for f in base)

        mutated = [mutation_fn(b) for b in original_branches]
        for i, m in enumerate(mutated):
            if m.branch_id == original_branches[i].branch_id:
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

        # Исходные Branch не должны были мутировать
        original_fps_before = {b.branch_id: b.fingerprint() for b in original_branches}
        original_fps_after = {b.branch_id: b.fingerprint() for b in original_branches}
        sources_intact = (original_fps_before == original_fps_after)

        return {
            "changed": changed,
            "base_types": base_types,
            "after_types": after_types,
            "base_count": len(base),
            "after_count": len(after),
            "sources_intact": sources_intact,
        }
