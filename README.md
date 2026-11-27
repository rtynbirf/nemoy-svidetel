# НЕМОЙ СВИДЕТЕЛЬ · Genesis Engine v0.9.3

> Свидетель = сведёт. Не наблюдатель, не инспектор, не архивариус, не судья.
> Тот, кто сводит ветвь с ветвью, отношение с отношением, историю с историей,
> возникшее с тем, из чего оно возникло, распавшееся с тем, что сохранилось,
> нереализованное с условиями, при которых оно может стать реализуемым.

**DGF-NCG + HyperRelation + verify_chain** — мерж v0.8.3 (наш) и v0.9.2 (коллега GPT-6).
Python 3.10+, только стандартная библиотека.

## Что нового в v0.9.3 (относительно v0.8.3)

**От коллеги (v0.9.2 DGF-NCG = Detached Genealogical Findings with Non-Compensatory Gates):**

- **5 некомпенсируемых gates** (ни один score не компенсирует failed gate):
  - `integrity` — нет внутренних противоречий constraints
  - `possibility_coverage` — если ничего не найдено → UNKNOWN, не REFUTED (принцип v0.8.4)
  - `causality_local` — Markov-blanket локализация (принцип v0.8.5)
  - `complexity_consistency` — Kolmogorov proxy: очень сложная история + скудный evidence → FAIL
  - `stability_lyapunov` — source immutability + order invariance + perturbation tolerance
- **`GateResult` + `GateStatus`** enum: `PASS / FAIL / UNKNOWN / NOT_TESTED`
- **`kolmogorov_proxy`** через zlib (complexity hint high/medium/low)
- **`MutationLab`** класс (реализует v0.8.6):
  - `mutate_drop_relation` / `mutate_flip_constraint` / `mutate_change_origin`
  - `detect_sensitivity(original_branches, mutation_fn)`
- **`Finding.all_mandatory_passed()`** — integration gate (некомпенсируемое правило)
- **3 дополнительные LIMITATIONS** (честно о прокси-природе Kolmogorov/Lyapunov/Markov)

**Сохранено из v0.8.3 (коллега выбросил в v0.9.2 — мы вернули):**

- `HyperRelation` + `materialize_hyperrelations()` — гиперграф генеалогии становления
- `AppendOnlyLedger.verify_chain()` — целостность журнала по детерминированному хешу
- `genesis.py` CLI (`--out`, `--verify`, `--mutation-lab`)
- `results/report.json` — полный отчёт со всеми gates, complexity, mutations

## Главный инвариант

```
H_до ⊆ H_после
```

Новые отношения добавляются. Старые истории не переписываются.
Опровержение меняет статус утверждения, но не стирает факт его появления.

## Архитектурный принцип (от коллеги)

```
Порождение ≠ Наблюдение ≠ Подтверждение
Ни один score не компенсирует failed gate.
```

## Запуск

```bash
python3 -m pytest -q tests/             # 27 тестов (12 v0.8.3 + 15 v0.9.2/v0.9.3)
python3 genesis.py --out results        # демонстрационный прогон + отчёт
python3 genesis.py --verify             # целостность журнала, хешей, инвариантов
python3 genesis.py --mutation-lab       # демонстрация MutationLab
```

## Документация

Полная документация в [`docs/`](docs/) — начало с [INDEX.md](docs/INDEX.md):

| Документ | Что содержит |
| -------- | ------------ |
| [docs/INDEX.md](docs/INDEX.md) | Навигация по всей документации |
| [docs/DOCTRINE.md](docs/DOCTRINE.md) | Принципы, инварианты, архитектурные обязательства (18 разделов) |
| [docs/CATALOG.md](docs/CATALOG.md) | Полный каталог диалога (6 категорий, ~30 групп, ничего не сжато) |
| [docs/GENEALOGY.md](docs/GENEALOGY.md) | Родословная v0.1 → v0.9.3 со ссылками на релизы и SHA-256 |
| [docs/ROADMAP.md](docs/ROADMAP.md) | Дорожная карта v0.8.4 → v0.8.8 со статусами (v0.8.4/v0.8.5/v0.8.6 частично реализованы в v0.9.3) |
| [docs/GLOSSARY.md](docs/GLOSSARY.md) | Словарь терминов и математических обозначений |
| [docs/dgf_ncg_v092_ref.py](docs/dgf_ncg_v092_ref.py) | Исходник v0.9.2 коллеги (для reference) |
| [docs/test_dgf_ncg_v092_ref.py](docs/test_dgf_ncg_v092_ref.py) | Тесты v0.9.2 коллеги (для reference) |
| [docs/README_v092_ref.md](docs/README_v092_ref.md) | README v0.9.2 коллеги |

## Релизы (genealogy preserved)

Все версии от v0.1 до v0.9.3 сохранены как [GitHub Releases](https://github.com/rtynbirf/nemoy-svidetel/releases)
с оригинальными SHA-256. Принцип родословной: `H_до ⊆ H_после` applies и к самой
родословной.

## Архитектура

Различаем **четыре** объекта:

1. **`Branch`** — исходная история становления. `frozen=True`, неизменяема.
2. **`Finding`** — результат анализа и его основание. Хеш детерминирован каноническим JSON. Содержит `gates` и `complexity`.
3. **`GateResult`** — результат одного некомпенсируемого gate. `name / status / detail / evidence`.
4. **`HyperRelation`** — отдельная гиперсвязь между участниками с сохранённым происхождением.

```
Истории ≠ Результаты сведения ≠ Гиперсвязи
Порождение ≠ Наблюдение ≠ Подтверждение
```

Шесть результатов сведения (`ResultType`):
- `MATCH` · `CONTINUATION` · `CROSSING` · `SYNTHESIS_CANDIDATE` · `INCOMPATIBLE` · `UNKNOWN`

Пять некомпенсируемых gates (`MANDATORY_GATES`):
- `integrity` · `possibility_coverage` · `causality_local` · `complexity_consistency` · `stability_lyapunov`

`SYNTHESIS_CANDIDATE` никогда автоматически не превращается в доказанное целое.
В `ResultType` нет `CERTIFIED` и нет `PROVEN_WHOLE`.

## Демонстрационный прогон

```
Genesis Engine v0.9.3-DGF-NCG report → results/report.json
  branches:    7
  findings:    24
  hyperrels:   24
  ledger:      42 events, chain ✓
  gates:       83 PASS / 1 FAIL / 36 UNKNOWN / 0 NOT_TESTED
  all-pass:    5/24 findings
  mutations:   3/3 changed (witness is sensitive)
  invariants:  H_до⊆H_после=True, non_compensatory=True, hyperrel_preserved=True
```

7 синтетических ветвей покрывают все шесть типов результатов + демонстрацию
опровержения + три мутации MutationLab.

## PID0 / PID1

- **PID1** — постоянный алгоритм интеграции. Один `fingerprint` во всех конфигурациях.
- **PID0** — изменяющаяся конфигурация среды. Меняется материал, ограничения, контексты — меняется комбинаторика, но не алгоритм.

## Что реализовано

- 6 типов результатов сведения (v0.8.3)
- 5 некомпенсируемых gates (v0.9.2)
- `GateResult` + `GateStatus` enum (v0.9.2)
- `kolmogorov_proxy` через zlib (v0.9.2)
- `MutationLab` + 3 мутации + `detect_sensitivity` (v0.9.2)
- `Finding.all_mandatory_passed()` (v0.9.2)
- `HyperRelation` + `materialize_hyperrelations()` (v0.8.3, сохранено)
- `AppendOnlyLedger.verify_chain()` (v0.8.3, сохранено)
- `genesis.py` CLI (`--out`, `--verify`, `--mutation-lab`) (v0.8.3, расширено)
- `results/report.json` с gates + complexity + mutations summary (v0.8.3, расширено)
- Неизменяемые исходные ветви (`frozen=True`)
- Детерминированные идентификаторы (canonical JSON + SHA-256)
- Append-only журнал + опровержения без удаления
- Контроль порядка входных данных
- 27 тестов (12 v0.8.3 + 15 v0.9.2/v0.9.3 merged)

## Что НЕ реализовано и НЕ подтверждено

- Автоматический поиск всех возможных комбинаций без ограничения размера группы (>3 ветвей)
- Полноценный причинный аудит через интервенции (`causality_local` — только Markov-blanket локализация)
- Полноценный поиск нереализованных возможностей (`possibility_coverage` — только UNKNOWN, не REFUTED)
- Независимое воспроизведение результатов другим механизмом
- Проверка переносимости функций между разными PID0
- Реальная независимость шести исследовательских перспектив (текущий уровень I1)
- Аналитический Ляпунов (используется численный прокси по конечным возмущениям)
- Точная колмогоровская сложность (используется zlib-прокси)
- MutationLab пока мутирует данные, а не код самого свидетеля

## Принципиальные ограничения (в каждом Finding)

- Правила эвристические и ограничены заданной моделью данных.
- **Сходство не доказывает общего происхождения.**
- **Временная последовательность сама по себе не доказывает причинность.**
- **`SYNTHESIS_CANDIDATE` не является подтверждением целостности.**
- Колмогоровский прокси — сжатие, а не точная K-сложность.
- Ляпуновская проверка — численная по конечным возмущениям, не аналитическая.
- Markov-blanket здесь — эвристическая локализация, не полный граф зависимостей.

## Родословная

EMERGENT_CORE v0.1 → Nemoy Svidetel v0.1 → Genesis Engine v0.2 → v0.3 → v0.4 →
v0.5 (история как материал) → v0.6 (генeалогия невозникшего) → v0.7 (контрпримерная
проверка) → v0.8.3 (Branch Reconciliation Engine, наш) → **v0.9.2 (DGF-NCG, коллега)** →
**v0.9.3 (мерж)**.

## Лицензия

MIT — см. [LICENSE](LICENSE).
