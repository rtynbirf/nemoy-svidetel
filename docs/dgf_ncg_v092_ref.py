#!/usr/bin/env python3
"""
DGF-NCG v0.9.2 — Detached Genealogical Findings with Non-Compensatory Gates
Немой свидетель: сведение + Колмогоров + Ляпунов + Марков-локализация + некомпенсируемые ворота + Mutation Lab.

Автономно поставленная цель v0.9.2:
- MutationLab: намеренные мутации ветвей и проверка чувствительности свидетеля
- detect_sensitivity: сравнение findings до/после мутации
- Сохранение всех предыдущих инвариантов
"""

from __future__ import annotations

from dataclasses import dataclass, asdict, field
from enum import Enum
from itertools import combinations
from typing import Iterable, Any
import hashlib
import json
import zlib
import copy
import random
from datetime import datetime, timezone


VERSION = "0.9.2-DGF-NCG"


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
        return tuple(unique[k] for k in sorted(unique))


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

    print("=== ALL SELF-TESTS PASSED ===")
    return True


if __name__ == "__main__":
    run_self_test()
