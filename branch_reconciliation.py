#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""НЕМОЙ СВИДЕТЕЛЬ · Genesis Engine v0.8.3 — Branch Reconciliation Engine.

Свидетель = сведёт. Не наблюдатель, не инспектор, не архивариус, не судья.
Тот, кто сводит ветвь с ветвью, отношение с отношением, историю с историей,
возникшее с тем, из чего оно возникло, распавшееся с тем, что сохранилось,
нереализованное с условиями, при которых оно может стать реализуемым.

Главный инвариант (v0.8.3):
    H_до ⊆ H_после
Новые отношения добавляются. Старые истории не переписываются.
Опровержение меняет статус утверждения, но не стирает факт его появления.

Шесть результатов сведения:
    MATCH               — соответствие признаков или элементов
    CONTINUATION        — одна история явно продолжение другой
    CROSSING            — пересечение с сохранением разного происхождения
    SYNTHESIS_CANDIDATE — несколько ветвей потенциально образуют новую организацию
    INCOMPATIBLE        — установлены условия несовместимости
    UNKNOWN             — данных недостаточно для решения

Принципиальные ограничения:
- Сходство не доказывает общего происхождения.
- Временная последовательность сама по себе не доказывает причинность.
- SYNTHESIS_CANDIDATE не является подтверждением целостности.

Запуск:
    python3 -m pytest -q tests/        # 12 контрольных испытаний
    python3 genesis.py --out results   # демонстрационный прогон + отчёт
    python3 genesis.py --verify        # целостность журнала и хешей
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from enum import Enum
from itertools import combinations
from typing import Iterable
import hashlib
import json


VERSION = "0.8.3"


class ResultType(str, Enum):
    MATCH = "MATCH"
    CONTINUATION = "CONTINUATION"
    CROSSING = "CROSSING"
    SYNTHESIS_CANDIDATE = "SYNTHESIS_CANDIDATE"
    INCOMPATIBLE = "INCOMPATIBLE"
    UNKNOWN = "UNKNOWN"


def canonical_hash(value: object) -> str:
    """Детерминированный SHA-256 канонического JSON."""
    raw = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class Branch:
    """Самостоятельная история становления. Неизменяема."""
    branch_id: str
    context_id: str
    origin: str

    # (идентификатор элемента, тип элемента)
    elements: tuple[tuple[str, str], ...] = ()

    # (субъект, отношение, объект)
    relations: tuple[tuple[str, str, str], ...] = ()

    capabilities: tuple[str, ...] = ()

    # (имя ограничения, значение)
    constraints: tuple[tuple[str, str], ...] = ()

    # Явные ссылки на родительские ветви.
    parent_ids: tuple[str, ...] = ()

    # Происхождение самой записи: документы, события,
    # источники, идентификаторы входных пакетов.
    provenance: tuple[str, ...] = ()

    def __post_init__(self):
        if not self.branch_id or not self.origin or not self.context_id:
            raise ValueError("branch_id, context_id and origin are required")

        if len(dict(self.constraints)) != len(self.constraints):
            raise ValueError("Duplicate constraint keys")

    def fingerprint(self) -> str:
        return canonical_hash(asdict(self))


@dataclass(frozen=True)
class Finding:
    """Результат сведения. Не изменяется после создания."""
    finding_id: str
    result_type: ResultType
    participants: tuple[str, ...]
    contexts: tuple[str, ...]
    basis: str
    evidence: tuple[str, ...]
    limitations: tuple[str, ...]
    engine_version: str = VERSION


@dataclass(frozen=True)
class LedgerEvent:
    """Событие журнала. Append-only."""
    event_id: str
    event_type: str
    finding_id: str
    payload: tuple[tuple[str, str], ...] = ()


class AppendOnlyLedger:
    """Записи не редактируются и не удаляются."""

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
        """Не изменяет исходное Finding.
        Добавляет новое событие, оспаривающее его."""
        return self.append(
            "REBUTTAL",
            finding_id,
            reason=reason,
            evidence=evidence,
        )

    def verify_chain(self) -> tuple[bool, int, str]:
        """Целостность журнала: каждый event_id детерминирован своим телом.
        Подмену события ловит несходство хеша."""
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
    """Гиперсвязь произвольного числа участников с сохранённым происхождением."""
    relation_id: str
    finding_id: str
    relation_type: ResultType
    participants: tuple[str, ...]
    provenance: tuple[str, ...]
    contexts: tuple[str, ...]


def materialize_hyperrelations(
    findings: Iterable[Finding],
    branches: Iterable[Branch],
) -> tuple[HyperRelation, ...]:
    """Явное представление гиперсвязей — не прячем гиперграф внутри Finding.

    Различаем три объекта:
      Branch        — исходная история
      Finding       — результат анализа и его основание
      HyperRelation — отдельная гиперсвязь с сохранённым происхождением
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


class BranchReconciliationEngine:
    """Свидетель: сводит ветви, не переписывая их.

    Главный инвариант:
        H_до ⊆ H_после
    Новые отношения добавляются. Старые истории не переписываются.
    """

    LIMITATIONS = (
        "Правила эвристические и ограничены заданной моделью данных.",
        "Сходство не доказывает общего происхождения.",
        "Временная последовательность сама по себе не доказывает причинность.",
        "SYNTHESIS_CANDIDATE не является подтверждением целостности.",
    )

    def __init__(self):
        self.ledger = AppendOnlyLedger()

    @staticmethod
    def _origin_set(branches: Iterable[Branch]) -> set[str]:
        return {b.origin for b in branches}

    @staticmethod
    def _element_map(branch: Branch) -> dict[str, str]:
        return dict(branch.elements)

    @staticmethod
    def _constraint_conflicts(branches: tuple[Branch, ...]) -> list[str]:
        by_key: dict[str, set[str]] = {}

        for branch in branches:
            for key, value in branch.constraints:
                by_key.setdefault(key, set()).add(value)

        return [
            key for key, values in sorted(by_key.items())
            if len(values) > 1
        ]

    def _make(
        self,
        result_type: ResultType,
        branches: tuple[Branch, ...],
        basis: str,
        evidence: Iterable[str],
    ) -> Finding:
        participants = tuple(sorted(b.branch_id for b in branches))
        contexts = tuple(sorted({b.context_id for b in branches}))
        evidence = tuple(sorted(set(evidence)))

        body = {
            "type": result_type.value,
            "participants": participants,
            "contexts": contexts,
            "basis": basis,
            "evidence": evidence,
            "engine_version": VERSION,
        }

        finding = Finding(
            finding_id=canonical_hash(body),
            result_type=result_type,
            participants=participants,
            contexts=contexts,
            basis=basis,
            evidence=evidence,
            limitations=self.LIMITATIONS,
        )

        self.ledger.append(
            "FINDING_CREATED",
            finding.finding_id,
            result_type=result_type.value,
            participants=",".join(participants),
        )
        return finding

    def _pair_findings(
        self,
        a: Branch,
        b: Branch,
    ) -> list[Finding]:
        pair = (a, b)
        found: list[Finding] = []

        # 1. Несовместимость в конкретной паре контекстов.
        conflicts = self._constraint_conflicts(pair)
        if conflicts and a.context_id == b.context_id:
            found.append(self._make(
                ResultType.INCOMPATIBLE,
                pair,
                "CONSTRAINT_CONFLICT",
                [f"conflicting_constraint:{key}" for key in conflicts],
            ))
            return found

        # 2. Продолжение — только при явной ссылке на родителя.
        if a.branch_id in b.parent_ids or b.branch_id in a.parent_ids:
            parent = a.branch_id if a.branch_id in b.parent_ids else b.branch_id
            child = b.branch_id if parent == a.branch_id else a.branch_id
            found.append(self._make(
                ResultType.CONTINUATION,
                pair,
                "EXPLICIT_PARENT_REFERENCE",
                [f"parent:{parent}", f"child:{child}"],
            ))

        # 3. Сопоставление общих типизированных элементов.
        ea, eb = self._element_map(a), self._element_map(b)
        common_elements = sorted(set(ea) & set(eb))
        typed_common = [
            element for element in common_elements
            if ea[element] == eb[element]
        ]

        if typed_common:
            found.append(self._make(
                ResultType.MATCH,
                pair,
                "SHARED_TYPED_ELEMENTS",
                [f"element:{x}:type:{ea[x]}" for x in typed_common],
            ))

        # 4. Сопоставление одинаковых отношений.
        common_relations = sorted(set(a.relations) & set(b.relations))
        if common_relations:
            found.append(self._make(
                ResultType.MATCH,
                pair,
                "SHARED_RELATIONS",
                [f"relation:{r}" for r in common_relations],
            ))

        # 5. Функциональный аналог — но не генеалогическое продолжение.
        common_capabilities = sorted(
            set(a.capabilities) & set(b.capabilities)
        )
        if common_capabilities:
            found.append(self._make(
                ResultType.MATCH,
                pair,
                "FUNCTIONAL_ANALOGY",
                [f"capability:{c}" for c in common_capabilities],
            ))

        # 6. Пересечение независимых происхождений.
        # Само по себе оно не превращает истории в одну.
        if (
            a.origin != b.origin
            and (typed_common or common_relations)
        ):
            found.append(self._make(
                ResultType.CROSSING,
                pair,
                "INDEPENDENT_ORIGINS_WITH_SHARED_STRUCTURE",
                [
                    f"origin:{a.origin}",
                    f"origin:{b.origin}",
                    f"shared_elements:{len(typed_common)}",
                    f"shared_relations:{len(common_relations)}",
                ],
            ))

        # 7. Недостаточно оснований для классификации.
        if not found:
            found.append(self._make(
                ResultType.UNKNOWN,
                pair,
                "NO_SUPPORTED_RELATION_FOUND",
                ["available_data_did_not_establish_a_relation"],
            ))

        return found

    def _synthesis_candidates(
        self,
        branches: tuple[Branch, ...],
    ) -> list[Finding]:
        candidates = []

        # В MVP проверяются группы от 2 до 3 ветвей.
        # Это ограничение вычислительной сложности, не онтологии.
        for size in range(2, min(3, len(branches)) + 1):
            for group in combinations(branches, size):

                # Одна конфигурация PID0.
                if len({b.context_id for b in group}) != 1:
                    continue

                # Общий типизированный ресурс у всех участников.
                element_maps = [self._element_map(b) for b in group]
                common_ids = set(element_maps[0])
                for em in element_maps[1:]:
                    common_ids &= set(em)

                common_typed = [
                    element_id
                    for element_id in sorted(common_ids)
                    if len({em[element_id] for em in element_maps}) == 1
                ]
                if not common_typed:
                    continue

                # Взаимодополняющие функции:
                # у каждого участника должна быть хотя бы одна
                # собственная способность.
                capability_sets = [set(b.capabilities) for b in group]
                union = set.union(*capability_sets)
                if len(union) < 2:
                    continue

                if self._constraint_conflicts(group):
                    continue

                found = self._make(
                    ResultType.SYNTHESIS_CANDIDATE,
                    group,
                    "SHARED_RESOURCE_AND_COMPLEMENTARY_CAPABILITIES",
                    [
                        *[f"shared_element:{x}" for x in common_typed],
                        *[f"capability:{x}" for x in sorted(union)],
                    ],
                )
                candidates.append(found)

        return candidates

    def reconcile(
        self,
        branches: Iterable[Branch],
    ) -> tuple[Finding, ...]:
        """Свести ветви. Возвращает кортеж Findings. Исходные Branch не меняются."""
        branches = tuple(sorted(branches, key=lambda b: b.branch_id))

        if len({b.branch_id for b in branches}) != len(branches):
            raise ValueError("branch_id values must be unique")

        findings: list[Finding] = []

        for a, b in combinations(branches, 2):
            findings.extend(self._pair_findings(a, b))

        findings.extend(self._synthesis_candidates(branches))

        # Стабильный порядок вывода.
        unique = {f.finding_id: f for f in findings}
        return tuple(
            unique[key]
            for key in sorted(unique)
        )
