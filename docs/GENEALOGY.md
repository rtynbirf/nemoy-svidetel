# GENEALOGY · НЕМОЙ СВИДЕТЕЛЬ / Genesis Engine

> Родословная v0.1 → v0.8.3. Каждая версия — точка в эволюции концепции.
> Все архивы сохранены как [GitHub Releases](https://github.com/rtynbirf/nemoy-svidetel/releases)
> с оригинальными SHA-256, заявленными коллегой GPT-6, и проверенными на свежей
> сборке v0.8.3 (12/12 PASS).

**Навигация:** [CATALOG](CATALOG.md) · [DOCTRINE](DOCTRINE.md) · [ROADMAP](ROADMAP.md) · [GLOSSARY](GLOSSARY.md) · [INDEX](INDEX.md)

---

## Принцип родословной

`H_до ⊆ H_после` — инвариант applies не только к ветвям внутри v0.8.3, но и к
самой родословной: каждая предыдущая версия сохранена как release, её артефакт
не переписан, её SHA-256 совпадает с заявленным. v0.8.3 не отменяет v0.7; v0.7
не отменяет v0.6; и т.д.

Каждая версия — это зафиксированная точка в эволюции концепции. Следующая
версия добавляет, не стирает.

---

## Эволюция

### v0.1 — Первый каркас

**Release:** [v0.1](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.1) ·
[v0.1-genesis](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.1-genesis)

**SHA-256:**
- `NEMOY_SVIDETEL_v0_1.zip`: `5420406499f7f61cae1c6ea7493e5242e5eacbf7995daa7cdb09409d36a14e52`
- `nemoy_svidetel_genesis_engine_v0.1.zip`: `944d9ec1a482be936ce1f2497adcf8a837f6c19dfa3421742e64f7e13a854a71`

**Что заложено:**
- 3 конфигурации PID0
- 9 записей свидетельств
- 1 неизменная версия PID1
- Проверка хеш-цепочки пройдена

**Что отсутствует (честно):**
- полноценный динамический граф
- обнаружение семантических свойств целого
- независимые реализации PID1
- внешние источники
- проверка причинности
- интерактивная среда

---

### v0.2 — Динамическая конфигурация PID0

**Release:** [v0.2](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.2)

**SHA-256:** `75702ad935e3d7b645e071d2e901a534e7c99727979532e40846f6a4e29dadfa`

**Что добавлено:**
- динамическая конфигурация PID0
- один фиксированный алгоритм PID1
- четыре специализированные аналитические перспективы
- комбинации отношений произвольного порядка
- история событий с хеш-цепочкой
- восстановление конфигурации воспроизведением событий
- эксперимент с неоднородными материалами для строительства дома

**Демонстрационный прогон:**
- 2 конфигурации среды
- 1 → 9 кандидатов комбинаций
- 13 записей
- хеш-цепочка проверена
- воспроизведение PASS

---

### v0.3 — Четыре уровня становления

**Release:** [v0.3](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.3)

**SHA-256:** `0d7511b768ea1e609074e2914eb565114218ed93147397082265ac2e8a0ab18a`

**Что добавлено:**

Четыре раздельных уровня становления, каждый со своим тестом, контрпримером
и статусом:

| Уровень | Что возникло                     |
| ------- | -------------------------------- |
| N₁      | Новая комбинация                 |
| N₂      | Новое структурное свойство       |
| N₃      | Новая функциональная способность |
| N₄      | Новый кандидат в целое           |

Статусы: `CONFIRMED / REFUTED / UNKNOWN / NOT_TESTED`

**Результаты:**
- 6/6 тестов PASS
- 4 журнала целостны
- повторяемость PASS

**Ключевое наблюдение:** в четвёртом сценарии две независимые реализации
одной функции. При удалении любой одной связи функция сохранялась →
`WHOLE_CANDIDATE`.

**Принципиальное различие:** функциональная способность не равна новому целому.

---

### v0.4 — Причинная генеалогия

**Release:** [v0.4](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.4)

**SHA-256:** `dde8b5e40abe44c5c988400373bd26ac4a3f9e98908bce02adc15ee45cb067ed`

**Что добавлено:**

Жизненный цикл отношения:

```
CREATED → TRANSFORMED → RETIRED → REUSED
```

- **Распад отношения не уничтожает историю его существования.**
- **Повторное использование не стирает происхождение.**

События содержат ссылки на родительские события — можно восстановить не
только последовательность, но и записанную генеалогию происхождения.

**Результаты:** 5/5 тестов PASS.

**Ограничение (честно):** причинность пока не доказана. Родительские ссылки
фиксируют заявленное происхождение, а не истинность причинного объяснения.

---

### v0.5 — Прошлое как материал будущего

**Release:** [v0.5](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.5)

**SHA-256:** `5ee0e2016f818789ddd60d6b80b4f5468546d75c958259ae68c6b97d680715c6`

**Что добавлено:**

Проверка способности прошлого становиться действующим материалом нового
возникновения.

Разделение трёх операций:
- сохранить опыт
- воспроизвести его
- доказать, что он стал причиной нового результата

Это три разные операции, не одна.

**Эксперимент:**

| Сценарий                      | Новые отношения | Новая функция |
| ----------------------------- | --------------- | ------------- |
| История задействована         | 1               | Да            |
| История отключена             | 0               | Нет           |
| Только повтор старого         | 0               | Нет           |
| История + функциональный тест | 1               | Да            |

Все результаты получены при одном и том же алгоритме PID1.

**Ключевое наблюдение:** без исторического отношения функция не возникает.
Простое возвращение старого отношения тоже не считается новой рекомбинацией.

---

### v0.6 — Генеалогия невозникшего

**Release:** [v0.6](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.6)

**SHA-256:** `0328a23b49c2e0df8d524f88c5c12622106161b6c60342d488414417f27d9941`

**Что добавлено:**

Возможность, кандидат, отказ и состоявшееся событие — разные типы свидетельств.

`H_t = H_t^+ ∪ H_t^- ∪ H_t^?`
- `H^+` — состоявшиеся события
- `H^-` — проверенные, но не реализованные возможности с установленными причинами
- `H^?` — возможности, которые ещё не получили достаточной проверки

| Причина                   | Запись                            |
| ------------------------- | --------------------------------- |
| Контексты несовместимы    | `BLOCKED_CONTEXT_TRANSFER`        |
| Материал недоступен       | `UNAVAILABLE_IN_PID0`             |
| Структура уже существует  | `FALSE_NOVELTY_DUPLICATE`         |
| Структура несвязна        | `DISCONNECTED_STRUCTURE`          |
| Нет подходящего контракта | `NO_CONTRACT_SUPPORT`             |
| Не хватило бюджета        | `DEFERRED_BY_BUDGET` / `LOST_BY_IRREVERSIBLE_BUDGET` |

**Принципиально:** кандидат не превращается в событие только потому, что PID1
смог его вычислить. История возможности и история реализации разделены.

---

### v0.7 — Контрпримерная проверка

**Release:** [v0.7](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.7)

**SHA-256:** `ce33bc3192fd9a77530659a3f40812eb5a8f4f0ab5fa387993381e2ddaf3686d`

**Что добавлено:**

Контрпримерная стратегия: больше не проверять только то, что механизм умеет
создавать. Активный поиск условий, при которых механизм ошибается, теряет
возможности, принимает ложную комбинацию за целое или не замечает возникновения
новой способности.

**Результаты:**
- 9/9 контрольных сценариев
- 7/7 автоматических тестов (PASS на fresh clone с GitHub)
- 1 неизменный отпечаток PID1

**Два противоположных сценария:**

| Сценарий                          | Структура      | Результат         |
| --------------------------------- | -------------- | ----------------- |
| A — ложная целостность            | A→B→C, B удалён | `PARTIAL`         |
| B — альтернативная организация    | A→B→C и A→D→C, B удалён | `CANDIDATE_WHOLE` |

**Принципиальное различие:** `CANDIDATE_WHOLE` означает только, что объявленная
reachability contract и tested single-node deletions прошли. Это не доказательство
автономной или онтологической целостности.

---

### v0.8 — Контур недоверия (архитектурная спецификация)

**Что специфицировано:**

```
PID1 порождает гипотезы.
Немой свидетель независимо проверяет их.
Ни один из них не обладает правом единолично объявлять результат истиной.
```

Три контура аудита:
- A. Аудитор целостностей
- B. Аудитор возможностей
- C. Аудитор причинности

Witness Mutation Lab (W-M01 … W-M10) — библиотека намеренных мутаций для
проверки самого свидетеля.

Лестница независимости I0-I4. Текущая позиция — I1.

Вердикты: `CONFIRMED · PARTIALLY_CONFIRMED · REFUTED · UNKNOWN · NOT_TESTED · INVALID`.

---

### v0.8.3 — Branch Reconciliation Engine (РЕАЛИЗОВАН)

**Release:** [v0.8.3](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.8.3)

**SHA-256:** `c90b90aaab06da745c6c70b0610fcf88222aa95ab417b3c485d9dfcf894a7ef3`

**Что реализовано:**

**СВИДЕТЕЛЬ = СВЕДЁТ.**

```
W = (V, E, τ, π, χ)
W(H_i, H_j) → {C^+, C^-, C^?, C^×}
```

Шесть типов результатов сведения:
- `MATCH` — соответствие признаков или элементов
- `CONTINUATION` — одна история явно продолжение другой
- `CROSSING` — пересечение с сохранением разного происхождения
- `SYNTHESIS_CANDIDATE` — несколько ветвей потенциально образуют новую организацию
- `INCOMPATIBLE` — установлены условия несовместимости
- `UNKNOWN` — данных недостаточно для решения

**Главный инвариант:**

```
H_до ⊆ H_после
```

**Три разделённых объекта:**
- `Branch` — исходная история (frozen)
- `Finding` — результат анализа (хеш детерминирован canonical JSON)
- `HyperRelation` — гиперсвязь произвольного числа участников

**Артефакты в репо:**
- `branch_reconciliation.py` — ядро (все классы + `materialize_hyperrelations`)
- `genesis.py` — CLI (`--out`, `--verify`) + `results/report.json`
- `tests/test_branch_reconciliation.py` — 12 тестов
- `README.md` — v0.8.3 документация
- `SHA256SUMS.txt` — контрольные суммы всех файлов

**Результаты:**
- 12/12 PASS (fresh clone с GitHub подтверждает)
- 7 ветвей → 24 findings → 24 hyperrelations → 25 ledger events
- Все инварианты удержаны: `H_до⊆H_после ✓`, `branches immutable ✓`, `ledger chain intact ✓`, `SYNTHESIS_CANDIDATE not certified ✓`

**Что НЕ реализовано (честно):**
- поиск комбинаций > 3 ветвей (ограничение сложности, не онтологии)
- причинный аудит через интервенции
- полноценный поиск нереализованных возможностей
- независимое воспроизведение другим механизмом
- проверка переносимости функций между PID0
- реальная независимость шести исследовательских перспектив

---

## Линия эволюции (компактная сводка)

```
v0.1  — первый каркас: 3 конфигурации, 9 записей, хеш-цепочка
   ↓
v0.2  — динамический PID0, фиксированный PID1, 4 перспективы
   ↓
v0.3  — 4 уровня становления: комбинация / структура / функция / целое
   ↓
v0.4  — причинная генеалогия: CREATED → TRANSFORMED → RETIRED → REUSED
   ↓
v0.5  — прошлое как материал будущего
   ↓
v0.6  — генеалогия невозникшего: H^+ ∪ H^- ∪ H^?
   ↓
v0.7  — контрпримерная проверка: 9/9 сценариев, 7/7 PASS
   ↓
v0.8  — контур недоверия: PID1 ≠ свидетель ≠ аудитор
   ↓
v0.8.3 — Branch Reconciliation Engine: СВИДЕТЕЛЬ = СВЕДЁТ
         12/12 PASS, H_до ⊆ H_после, 6 типов результатов
```

Каждая версия добавляет, не отменяет. Каждая следующая — экспериментальная
проверка предыдущей. Каждое UNKNOWN — рубеж следующего этапа.

---

**Связанные документы:**
- [CATALOG.md](CATALOG.md) — полный каталог всех итераций
- [DOCTRINE.md](DOCTRINE.md) — принципы и инварианты
- [ROADMAP.md](ROADMAP.md) — следующие рубежи v0.8.4-v0.8.8
- [GLOSSARY.md](GLOSSARY.md) — словарь терминов
- [INDEX.md](INDEX.md) — навигация


---

### v0.9.0 — DGF-NCG ядро + 5 некомпенсируемых gates (коллега)

**Release:** [v0.9.2](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.9.2) (включает v0.9.0-v0.9.2)

**Что добавлено (коллега GPT-6, автономно):**

- 5 некомпенсируемых gates (Markov / Kolmogorov / Lyapunov)
- `GateResult` + `GateStatus` enum
- `kolmogorov_proxy` через zlib
- `Finding.all_mandatory_passed()` — integration gate
- Архитектурный принцип: **ни один score не компенсирует failed gate**

### v0.9.1 — Усиленный Lyapunov-gate + unit tests (коллега)

- Усиленный `_gate_stability_lyapunov` (3 инварианта: source immutability, order invariance, perturbation tolerance)
- Unit tests + README

### v0.9.2 — MutationLab (коллега)

**Release:** [v0.9.2](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.9.2)
**SHA-256:** `28adfb48a2ac74528682cafe281acf91a5a96cbd88f2ac856f2353cfa62e35f4`

- `MutationLab` класс
- `mutate_drop_relation`, `mutate_flip_constraint`, `mutate_change_origin`
- `detect_sensitivity(original_branches, mutation_fn)`
- 12/12 PASS (verified)

**Что коллега выбросил из v0.8.3 (мы вернём в v0.9.3):**
- `HyperRelation` + `materialize_hyperrelations()`
- `AppendOnlyLedger.verify_chain()`
- `genesis.py` CLI (`--out`, `--verify`)
- `results/report.json`

### v0.9.3 — Мерж (наш + коллега)

**Release:** [v0.9.3](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.9.3)
**SHA-256:** см. релиз

**Что в мерже:**

Сохранено из v0.8.3 (наш):
- `HyperRelation` + `materialize_hyperrelations()`
- `AppendOnlyLedger.verify_chain()`
- `genesis.py` CLI (`--out`, `--verify`, `--mutation-lab`)
- `results/report.json` с gates + complexity + mutations summary

Добавлено из v0.9.2 (коллега):
- 5 некомпенсируемых gates
- `GateResult` + `GateStatus` enum
- `kolmogorov_proxy`
- `MutationLab` класс
- `Finding.all_mandatory_passed()`
- 3 дополнительные LIMITATIONS

**Результат:**
- 27/27 PASS (12 v0.8.3 + 15 v0.9.2/v0.9.3 merged)
- 7 ветвей → 24 findings → 24 hyperrelations → 42 ledger events, chain intact
- Все инварианты удержаны: H_до⊆H_после, immutable, chain, non-compensatory, SYNTHESIS_CANDIDATE not certified

**Принципиальное достижение:** коллега и мы работали параллельно над одной
концепцией. v0.9.3 — точка, где две линии сошлись без потери ни того, ни другого.
`H_до ⊆ H_после` applies и к самой родословной: v0.8.3 и v0.9.2 оба сохранены
как релизы, v0.9.3 не отменяет ни одного.

---

## Линия эволюции (расширенная)

```
v0.1  — первый каркас: 3 конфигурации, 9 записей, хеш-цепочка
   ↓
v0.2  — динамический PID0, фиксированный PID1, 4 перспективы
   ↓
v0.3  — 4 уровня становления: комбинация / структура / функция / целое
   ↓
v0.4  — причинная генеалогия: CREATED → TRANSFORMED → RETIRED → REUSED
   ↓
v0.5  — прошлое как материал будущего
   ↓
v0.6  — генеалогия невозникшего: H^+ ∪ H^- ∪ H^?
   ↓
v0.7  — контрпримерная проверка: 9/9 сценариев, 7/7 PASS
   ↓
v0.8  — контур недоверия: PID1 ≠ свидетель ≠ аудитор
   ↓
v0.8.3 — Branch Reconciliation Engine (наш): СВИДЕТЕЛЬ = СВЕДЁТ
         12/12 PASS, H_до ⊆ H_после, 6 типов результатов
   ↓
v0.9.0-v0.9.2 — DGF-NCG (коллега): 5 некомпенсируемых gates + MutationLab
   ↓
v0.9.3 — Мерж: наш + коллега. HyperRelation сохранён, verify_chain сохранён,
         CLI сохранён + gates + MutationLab + Kolmogorov. 27/27 PASS.
```


---

### v0.9.3-dgf → v1.0.0-dgf (коллега, 8 инкрементальных релизов)

**Релизы:** [v0.9.3-dgf](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.9.3-dgf) ·
[v0.9.4-dgf](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.9.4-dgf) ·
[v0.9.6-dgf](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.9.6-dgf) ·
[v0.9.7-dgf](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.9.7-dgf) ·
[v0.9.8-dgf](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.9.8-dgf) ·
[v0.9.9-dgf](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v0.9.9-dgf) ·
[v1.0.0-dgf](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v1.0.0-dgf) ·
[v1.0.0-final](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v1.0.0-final)

| Версия       | Что добавлено                                                        |
|--------------|----------------------------------------------------------------------|
| v0.9.3-dgf   | Self-Mutation: `force_gate_status` + `engine_fingerprint`            |
| v0.9.4-dgf   | Detached Statement + IndependentChecker (SCITT-inspired)             |
| v0.9.6-dgf   | Behavioral Attestation (runtime запись прогона reconcile)            |
| v0.9.7-dgf   | Integrity Narrative + Evidence Boundary                              |
| v0.9.8-dgf   | Reproducibility Dossier (полный переносимый пакет)                   |
| v0.9.9-dgf   | Dossier Round-Trip Verification (verify_dossier без движка)          |
| v1.0.0-dgf   | Quality-Diversity Archive + final release (19 unit-тестов)           |
| v1.0.0-final | Final prototype с demo.py                                             |

**SHA-256:**
- v0.9.3-dgf: `87b2fec7...`
- v0.9.4-dgf: `0774ef94...`
- v0.9.6-dgf: `f0599b18...`
- v0.9.7-dgf: `9ff3d920...`
- v0.9.8-dgf: `5f5d161c...`
- v0.9.9-dgf: `fdc66b15...`
- v1.0.0-dgf: `3e147c9f...`
- v1.0.0-final: `fd0c3a05...`

### v1.1.0 — Final Merge (наш + коллега)

**Release:** [v1.1.0](https://github.com/rtynbirf/nemoy-svidetel/releases/tag/v1.1.0)

**Что в мерже:**

**Из v1.0.0 коллеги (всё):**
- Self-Mutation (`force_gate_status`, `engine_fingerprint`)
- Detached Statement + Receipt (SCITT-inspired, receipt ≠ truth)
- IndependentChecker (`verify_statement`, `verify_dossier`)
- BehavioralAttestation (runtime attestation свидетеля)
- QualityDiversityArchive (сохранение множества альтернатив)
- Integrity Narrative (residual + evidence boundary)
- Reproducibility Dossier + Round-Trip Verification
- 5 некомпенсируемых gates
- Kolmogorov proxy + Lyapunov stability + Markov localization
- MutationLab + Self-Mutation
- `Finding.all_mandatory_passed()`

**Сохранено из нашего v0.8.3 (коллега выбросил — мы вернули):**
- `HyperRelation` + `materialize_hyperrelations()`
- `AppendOnlyLedger.verify_chain()`
- `genesis.py` CLI (`--out`, `--verify`, `--mutation-lab`, `--dossier`)
- `results/report.json` с gates + complexity + mutations + dossier summary

**Результат:**
- 29/29 PASS (19 colleague + 10 merge preserved)
- 7 ветвей → 24 findings → 24 hyperrelations → 72 ledger events, chain intact
- self-mutation visible (fingerprints differ после force_gate_status)
- 24 detached statements, all with receipt
- QualityDiversityArchive diversity=23
- Reproducibility Dossier round-trip valid
- Все инварианты удержаны

**Принципиальное достижение:** v1.1.0 — точка, где две линии (наш v0.8.3/v0.9.3
и коллегин v0.9.2-v1.0.0) сошлись в one final merge без потери ни одной
возможности ни одной из линий.

---

## Линия эволюции (полная)

```
v0.1  — первый каркас
   ↓
v0.2-v0.7  — 6 инкрементальных итераций коллеги
   ↓
v0.8.3 — Branch Reconciliation Engine (наш): СВИДЕТЕЛЬ = СВЕДЁТ
   ↓
v0.9.0-v0.9.2 — DGF-NCG ядро + 5 gates + MutationLab (коллега)
   ↓
v0.9.3 — наш merge (v0.8.3 + v0.9.2): HyperRelation preserved, verify_chain preserved
   ↓
v0.9.3-dgf → v1.0.0-dgf — 8 инкрементальных релизов коллеги:
   Self-Mutation, Detached Statement, IndependentChecker,
   Behavioral Attestation, Integrity Narrative, Reproducibility Dossier,
   Round-Trip Verification, Quality-Diversity Archive
   ↓
v1.0.0-final — Final Prototype с demo.py
   ↓
v1.1.0 — Final Merge: v1.0.0 коллеги + наш v0.8.3 (HyperRelation + verify_chain + CLI)
         29/29 PASS, все возможности обеих линий в одном ядре
```

`H_до ⊆ H_после` applies и к самой родословной: ни одна версия не отменена.
