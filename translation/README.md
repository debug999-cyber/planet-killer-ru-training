# Как собран перевод

Всё, что здесь лежит, — рабочие инструменты перевода Planet Killer 1.1.4 на русский.
Игра при этом не нужна: словарь и шаблоны проверяются офлайн.

## Состав

| Файл | Назначение |
|---|---|
| `source-index.jsonl` | поисковый индекс строк из 122 скриптов, 23 сцен и 3 бинарных ресурсов сборки 1.1.4 |
| `candidates.jsonl` | английские строки из локальной копии игры с полем `contexts` |
| `make_queue.py` → `queue.json` | стабильная очередь непереведённых строк; партии ссылаются на её индексы |
| `skipped_candidates.json` | автоматически отброшенные идентификаторы кода |
| `batches/NN_*.json` | партии `[индекс_в_очереди, перевод]` |
| `make_batch.py` | файл `индекс<TAB>перевод` → партия JSON, с выравниванием пробелов и переводов строки |
| `build_catalog.py` | сборка и проверка `planet_killer_ru.tsv` |
| `check_formats.py` | проверка шаблонов конкретными значениями |
| `work/make_todo.py` → `work/todo.txt` | что осталось, сгруппировано по файлам |
| `report.py` → `REPORT.md` | покрытие по ресурсам и причины исключения остатка |

## Проверки

```bash
python3 translation/build_catalog.py --check        # валидация партий и словаря
python3 translation/build_catalog.py --stats        # покрытие индекса
PYTHONPATH=. python3 translation/check_formats.py   # шаблоны с конкретными значениями
PYTHONPATH=. python3 translation/report.py --write  # REPORT.md
```

Проверка без игры из корня репозитория:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
from planet_killer_russian import compile_formats, load_catalog

catalog = load_catalog()
print(len(catalog), "строк;", len(compile_formats(catalog)), "шаблонов")
PY
```

## Что проверяет `build_catalog.py`

Порядок подстановок `%s/%d/%f`, число `%%`, количество переводов строки, BBCode,
пробелы по краям, табуляции, наличие кириллицы и совпадение перевода с оригиналом.
`[locked]` и подобные служебные пометки считаются разметкой, как теги RichTextLabel.

## Как игра применяет словарь

`planet_killer_russian.py` подменяет `TranslationServer`: сначала ищет точное
совпадение строки, затем строку без пробелов по краям, затем — шаблоны `FORMATS`.
Значения подстановок перед вставкой тоже переводятся через словарь
(`PHRASES.get(value, value)`), поэтому «Level: 12 Legendary» и «[b]Mk1 Blaster[/b]»
собираются из переведённых частей.

Для строк с BBCode `_get_message` переводит куски текста между тегами отдельно,
поэтому переводить нужно фрагменты без тегов. Шаблоны пробуются раньше снятия
маркера списка «• » / «— », иначе составные подписи вроде
«• %d Hardpoints • Fleet Capacity %d» не находились.
