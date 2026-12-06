<!--ФОРЖ:МУЗА:НАЧАЛО-->
<div align="center">
  <img src="https://cdn.jsdelivr.net/gh/rtynbirf/nemoy-svidetel@main/repo-muse.svg" width="100%" alt="Муза nemoy-svidetel: мастерская КУЗНЯ ПОЛИМАТ, кузня ПОЛИМАТ, раунд 12 · REVE=РЕВО" />
  <br/>
  <img src="https://cdn.jsdelivr.net/gh/rtynbirf/nemoy-svidetel@main/forge-divider.svg" width="62%" alt="делитель мастерской КУЗНЯ ПОЛИМАТ" />
</div>
<!--ФОРЖ:МУЗА:КОНЕЦ-->

<!--ФОРЖ:ПАСПОРТ:НАЧАЛО-->
<div align="center">
  <img src="revo-page.svg" width="100%" alt="РЕВО-паспорт страницы nemoy-svidetel в каноне ORNAMENTAL MYTHO-REALISM: орнаментальная решётка, медальон-миф, строение файлов, лексикон — по фактическому контенту" />
</div>

| ФАЙЛОВ | ПАПОК | КОММИТОВ | ОБНОВЛЕНО | РЕЛИЗОВ |
|---:|---:|---:|---|---:|
| 46 | 8 | 94 | 2026-12-04 | 21 |
<!--ФОРЖ:ПАСПОРТ:КОНЕЦ-->

# nemoy-svidetel

<div align="center">

<a href="https://github.com/rtynbirf/nemoy-svidetel"><img src="banner.png" width="100%" alt="nemoy-svidetel — штандарт мастерской в каноне ORNAMENTAL MYTHO-REALISM"></a>

</div>





# nemoy-svidetel

<div align="center">

<a href="https://github.com/rtynbirf/nemoy-svidetel"><img src="banner.png" width="100%" alt="nemoy-svidetel — штандарт мастерской в каноне ORNAMENTAL MYTHO-REALISM"></a>

</div>





# nemoy-svidetel

<p align="center"><img src="https://cdn.jsdelivr.net/gh/rtynbirf/nemoy-svidetel@main/.github/social-preview.png" alt="nemoy-svidetel" width="100%"></p>

<div align="center">

<a href="https://github.com/rtynbirf/nemoy-svidetel"><img src="banner.png" width="100%" alt="nemoy-svidetel — штандарт мастерской в каноне ORNAMENTAL MYTHO-REALISM"></a>

</div>



# НЕМОЙ СВИДЕТЕЛЬ · Genesis Engine v1.1.1

> Свидетель = сведёт. Не наблюдатель, не инспектор, не архивариус, не судья.

**DGF-NCG v1.0.0 (коллега) + HyperRelation + verify_chain (наш v0.8.3) = v1.1.0 мерж.**
Python 3.10+, только стандартная библиотека.

## Работающий механизм пасеки

nemoy-svidetel — не изолированный артефакт. Это работающий орган пасеки `rtynbirf`:

- **`nemoy_witness.py`** — скрипт, который читает состояние трёх органов пасеки
  (factum/meta/noosetka) через GitHub API, производит DGF-NCG Findings, пишет
  их в append-only `WITNESS_LEDGER.jsonl` с sha256-chain.
- **`.github/workflows/nemoy-witness.yml`** — cron `13 3 * * *` (daily 03:13 UTC)
  + workflow_dispatch. Каждый запуск добавляет одну запись в ledger.
- **`WITNESS_LEDGER.jsonl`** — append-only соты. anchor `sha256('NEMOY-WITNESS')[:12]`.
  Каждая запись: `prev_hash = sha256(prev raw line)[:12]`. Доступна другим органам.
- Каждый Finding имеет `detached_statement` + `receipt` (SCITT-inspired, receipt ≠ truth).
  Любой орган может проверить через `IndependentChecker.verify_dossier()`.

### Что свидетельствует

| орган | что читает | что извлекает |
|-------|------------|---------------|
| `factum` | `pulse.json` | pulse_status (LIVE/STALE), chain_ok, beats, last_beat_utc, worlds verdicts |
| `meta` | `map.json` | repos_count, repos_hash, stars, forks, generated_at |
| `noosetka` | `noo/snapshot.json` | home state, counters (READY/LIVE/SEALED) |

### Запуск механизма

```bash
python3 nemoy_witness.py --witness          # измерить органы + записать finding
python3 nemoy_witness.py --verify-ledger    # целостность sha256-chain
python3 nemoy_witness.py --last             # показать последний finding
python3 nemoy_witness.py --dossier          # export reproducibility dossier
```

Или через GitHub Actions:
```bash
gh workflow run nemoy-witness.yml --repo rtynbirf/nemoy-svidetel
```

## Что нового в v1.1.1 (относительно v1.1.0)

**v1.1.1 = v1.1.0 + работающий механизм пасеки:**

- **`nemoy_witness.py`** — скрипт свидетельства: читает factum/meta/noosetka через GitHub API, производит DGF-NCG Findings, пишет в `WITNESS_LEDGER.jsonl`
- **`WITNESS_LEDGER.jsonl`** — append-only соты с sha256-chain, anchor `sha256('NEMOY-WITNESS')[:12]`
- **`.github/workflows/nemoy-witness.yml`** — daily cron `13 3 * * *` + dispatch
- CLI modes: `--witness`, `--verify-ledger`, `--last`, `--dossier`
- README обновлён секцией «Работающий механизм пасеки»

## Что нового в v1.1.0 (относительно v0.9.3 merge)

**Добавлено из v1.0.0 коллеги (8 инкрементальных релизов v0.9.3-dgf → v1.0.0-dgf):**

- **Self-Mutation** (v0.9.3-dgf): `force_gate_status()` + `engine_fingerprint()`. Свидетель сам может быть сломан — и это должно быть видно.
- **Detached Statement + Receipt** (v0.9.4-dgf): `Finding.to_detached_statement()` — SCITT-inspired. Receipt ≠ truth.
- **IndependentChecker** (v0.9.4-dgf): `verify_statement()` + `verify_dossier()` без `forced_gates` исходного движка. Лестница I1→I2.
- **Behavioral Attestation** (v0.9.6-dgf): `BehavioralAttestation` — runtime запись каждого прогона reconcile. Фиксирует поведение свидетеля, не истину findings.
- **Integrity Narrative + Evidence Boundary** (v0.9.7-dgf): `Finding.integrity_narrative()` — что проверено / residual / evidence boundary.
- **Reproducibility Dossier** (v0.9.8-dgf): `engine.export_reproducibility_dossier()` — полный переносимый пакет с `dossier_hash`.
- **Dossier Round-Trip Verification** (v0.9.9-dgf): `IndependentChecker.verify_dossier(dossier)` — единый вердикт без исходного движка.
- **Quality-Diversity Archive** (v1.0.0-dgf): `QualityDiversityArchive` — сохранение множества альтернатив (ничего не исключать).

**Сохранено из нашего v0.8.3 (коллега выбросил — мы вернули):**

- `HyperRelation` + `materialize_hyperrelations()` — гиперграф генеалогии
- `AppendOnlyLedger.verify_chain()` — целостность журнала по детерминированному хешу
- `genesis.py` CLI (`--out`, `--verify`, `--mutation-lab`, `--dossier`)
- `results/report.json` с gates + complexity + mutations + dossier summary

## Главный инвариант

```
H_до ⊆ H_после
```

Новые отношения добавляются. Старые истории не переписываются. `H_до ⊆ H_после`
applies и к самой родословной: v0.1, v0.2, ..., v0.8.3, v0.9.2, v0.9.3, v0.9.3-dgf,
v0.9.4-dgf, ..., v1.0.0-dgf, v1.0.0-final, v1.1.0 — все сохранены.

## Архитектурный принцип

```
Порождение ≠ Наблюдение ≠ Подтверждение ≠ Регистрация
Ни один score не компенсирует failed gate.
```

## Запуск

```bash
python3 -m pytest -q tests/             # unit, metamorphic, lineage and calibration checks
python3 genesis.py --out results        # полный отчёт (gates + mutations + dossier)
python3 genesis.py --verify             # целостность журнала, хешей, инвариантов
python3 genesis.py --mutation-lab       # MutationLab + Self-Mutation demo
python3 genesis.py --dossier            # Reproducibility Dossier + Round-Trip
```

## Документация

Полная документация в [`docs/`](docs/) — начало с [INDEX.md](docs/INDEX.md).

## Релизы (genealogy preserved)

21 релизов на [GitHub](https://github.com/rtynbirf/nemoy-svidetel/releases):
v0.1, v0.1-genesis, v0.2-v0.7, v0.8.3 (наш), v0.9.2 (коллега), v0.9.3 (наш merge),
v0.9.3-dgf → v1.0.0-dgf (8 инкрементальных коллеги), v1.0.0-final, v1.1.0 (final merge), **v1.1.1 (работающий механизм)**.

## Демонстрационный прогон

```
Genesis Engine v1.1.0-DGF-NCG-MERGE report → results/report.json
  branches:         7
  findings:         24
  hyperrels:        24
  ledger:           72 events, chain ✓
  gates:            83 PASS / 1 FAIL / 36 UNKNOWN
  all-pass:         5/24
  self-mutation:    fingerprints_differ=True
  detached_stmts:   24
  qd_archive:       diversity=23
  dossier:          round_trip_valid=True
  mutations:        2/2 changed
```

## Свидетель не оракул · происхождение ошибок и независимость

В v1.1.2 добавлены два additive-аудита поверх уже имеющихся полей `Branch.parent_ids`
и `Branch.provenance`:

- `audit_branch_lineage(branches)` обнаруживает циклы parent lineage, повторные branch IDs,
  неразрешённые внешние parent IDs и явно общие provenance atoms/предков.
  `NOT_RESOLVED` остаётся UNKNOWN; отсутствие общего узла в неполном снимке не доказывает
  независимость. Ацикличность — структурный результат, не подтверждение содержания.
- `estimate_effective_independence(error_vectors, ...)` оценивает эффективное число свидетелей
  по ковариациям **ошибок** на общей калибровочной выборке с учётом разных маргинальных частот. Точные дубликаты error-векторов
  дают одну эффективную линию; некоррелированные векторы могут сохранить номинальное число.
  Без заранее заданной области, SHA калибровочного набора, определения ошибки, достаточного
  числа случаев или вариации ошибок результат остаётся UNKNOWN.

`n_eff` не является постоянной проекта и не переносится из чужого исследования.
Совпадение имени/вендора не устанавливает независимость, а общий checkpoint/data/prompt
отмечается как shared dependency. Такие метаданные сами по себе не заменяют измерение ошибок.

**Уточнение IndependentChecker:** текущая ступень — `I1_PROCEDURAL_ONLY`.
`hash_ok` / `integrity_pass` подтверждают целостность detached payload в границах алгоритма.
Повторный расчёт чистым экземпляром того же `DGFNCGEngine` — это
`SAME_IMPLEMENTATION_FRESH_INSTANCE`, а не независимая реализация. Поэтому
`independent_pass` больше не поднимается в True только из-за совпадения собственного
пересчёта. `semantic_truth = NOT_ASSESSED`.

## Принципиальные ограничения (в каждом Finding)

- Правила эвристические и ограничены заданной моделью данных.
- **Сходство не доказывает общего происхождения.**
- **Временная последовательность сама по себе не доказывает причинность.**
- **`SYNTHESIS_CANDIDATE` не является подтверждением целостности.**
- Колмогоровский прокси — сжатие, а не точная K-сложность.
- Ляпуновская проверка — численная по конечным возмущениям, не аналитическая.
- Markov-blanket здесь — эвристическая локализация, не полный граф зависимостей.
- Receipt не доказывает истинность содержания, полноту раскрытия, не является разрешением на действие.

## Родословная

EMERGENT_CORE v0.1 → v0.2 → v0.3 → v0.4 → v0.5 → v0.6 → v0.7 → v0.8.3 (наш) →
v0.9.0-v0.9.2 (коллега, DGF-NCG начальный) → v0.9.3 (наш merge) →
v0.9.3-dgf-v1.0.0-dgf (коллега, 8 инкрементальных: Self-Mutation, Detached
Statement, IndependentChecker, Behavioral Attestation, Integrity Narrative,
Reproducibility Dossier, Round-Trip) → v1.1.0 (final merge: всё) →
**v1.1.1 (работающий механизм пасеки: nemoy_witness.py + WITNESS_LEDGER + CI)**.

## Лицензия

MIT — см. [LICENSE](LICENSE).

<!--ФОРЖ:ПОДВАЛ-->
