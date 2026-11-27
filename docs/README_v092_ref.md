# DGF-NCG v0.9.2
## Detached Genealogical Findings with Non-Compensatory Gates

**Немой свидетель** — механизм сведения историй становления + Mutation Lab.

### Автономно достигнуто

| Версия | Что сделано |
|--------|-------------|
| 0.9.0  | Ядро + 5 некомпенсируемых gates (Марков / Колмогоров / Ляпунов) |
| 0.9.1  | Усиленный Lyapunov-gate + unit tests + README |
| **0.9.2** | **MutationLab** — намеренные мутации + detect_sensitivity |

### MutationLab

- `mutate_drop_relation`
- `mutate_flip_constraint`
- `mutate_change_origin`
- `detect_sensitivity(original_branches, mutation_fn)` → сравнивает findings до/после

Исходные Branch никогда не мутируются. Мутации работают на копиях.

### Запуск

```bash
python3 -m unittest -v test_dgf_ncg.py
python3 dgf_ncg.py
```

### Принцип

```
Порождение ≠ Наблюдение ≠ Подтверждение
Ни один score не компенсирует failed gate.
```

### Ограничения

- Колмогоров = zlib-прокси
- Ляпунов = численные инварианты
- MutationLab пока мутирует данные, а не код самого свидетеля (это следующий рубеж)
- Уровень независимости по-прежнему I1
