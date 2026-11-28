#!/usr/bin/env python3
"""Сборка и проверка словаря planet_killer_ru.tsv из партий перевода.

Партии лежат в translation/batches/: файлы NN_*.json со списком пар
[индекс_в_очереди, перевод] и файлы NN_*.py со списком ADD из пар
(оригинал, перевод). Очередь (translation/queue.json) фиксирует английские
строки, поэтому в JSON-партиях оригинал набирать не нужно.

    python3 translation/build_catalog.py           # собрать словарь
    python3 translation/build_catalog.py --check   # только проверить
    python3 translation/build_catalog.py --stats   # покрытие индекса
"""

import argparse
import importlib.util
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "planet_killer_ru.tsv"
BATCHES = ROOT / "translation" / "batches"
QUEUE = ROOT / "translation" / "queue.json"

# Теги RichTextLabel; служебные пометки вроде [locked] тоже считаются разметкой.
TAG = re.compile(r"\[(/?)([a-z_]+)((?:[ =][^\]]*)?)\]")
PLACEHOLDER = re.compile(r"%(?:%|[-+0-9.]*[sdf])")
CYRILLIC = re.compile(r"[А-Яа-яЁё]")
LATIN_WORD = re.compile(r"[A-Za-z]{3,}")
# Строки, которым не нужна кириллица: обозначения, коды, единицы.
ALLOW_LATIN = re.compile(
    r"^(?:[\s\d%.,:×·/()+\-—–]|Mk\d|LVL|CR\b|DPS\b|PD\b|FPS\b|P\d\b|HP\b|"
    r"BBCode|Steam|Discord|YouTube|Hamachi|Radmin|LAN|IP|OS|ESC|TAB|SHIFT|CTRL|ALT|"
    r"Draw|Calls|FPS|RAM|MB|GPU|CPU|V-Sync|Options|"
    r"WASD|[A-Z]{2,5}-\d+|[A-Z]\d+)+$"
)


def parse_tsv(text):
    entries = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) != 2:
            raise SystemExit(f"Ошибка: строка {number}: не два поля")
        source, target = (part.replace(r"\n", "\n") for part in parts)
        entries.append((source, target))
    return entries


def escape(value):
    return value.replace("\\", "\\\\").replace("\t", " ").replace("\n", r"\n")


def load_batches(queue):
    entries = []
    for path in sorted(BATCHES.glob("[0-9][0-9]_*.json")):
        for index, target in json.loads(path.read_text(encoding="utf-8")):
            entries.append((queue[index], target, path.name))
    for path in sorted(BATCHES.glob("[0-9][0-9]_*.py")):
        spec = importlib.util.spec_from_file_location(path.stem, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for source, target in module.ADD:
            entries.append((source, target, path.name))
    return entries


def signature(text):
    return [match.group()[-1] for match in PLACEHOLDER.finditer(text) if match.group() != "%%"]


def tags(text):
    return [(close, name) for close, name, _ in TAG.findall(text)]


def check_entry(source, target, origin, problems):
    def bad(message):
        problems.append(f"{origin}: {message}: {source!r} -> {target!r}")
        return False

    if not source or not target:
        return bad("пустая строка")
    if "\t" in target:
        return bad("табуляция в переводе")
    if source[0].isspace() != target[0].isspace() or source[-1].isspace() != target[-1].isspace():
        return bad("не совпадают пробелы по краям")
    if signature(source) != signature(target):
        return bad(f"подстановки {signature(source)} != {signature(target)}")
    if source.count("%%") != target.count("%%"):
        return bad("разное число %%")
    if source.count("\n") != target.count("\n"):
        return bad("разное число переводов строки")
    if tags(source) != tags(target):
        return bad(f"BBCode {tags(source)} != {tags(target)}")
    visible = LATIN_WORD.findall(TAG.sub("", source))
    if target == source and visible:
        return bad("перевод совпадает с оригиналом")
    if visible and not CYRILLIC.search(target) and not ALLOW_LATIN.search(source.strip()):
        return bad("в переводе нет кириллицы")
    return True


def build(strict=True):
    base = parse_tsv(CATALOG.read_text(encoding="utf-8"))
    base_keys = {source for source, _ in base}
    base_dict = dict(base)
    queue = json.loads(QUEUE.read_text(encoding="utf-8"))
    problems = []
    added = []
    seen_extra = {}
    for source, target, origin in load_batches(queue):
        if source in base_keys:
            if base_dict[source] != target:
                problems.append(
                    f"{origin}: ключ уже есть в базовом словаре с другим переводом: {source!r}")
            continue
        if source in seen_extra:
            problems.append(f"{origin}: дубликат ключа (уже в {seen_extra[source]}): {source!r}")
            continue
        seen_extra[source] = origin
        check_entry(source, target, origin, problems)
        added.append((source, target))
    if problems and strict:
        print("\n".join(problems[:80]))
        raise SystemExit(f"Проверка не пройдена: {len(problems)} проблем")
    return base, added


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="не перезаписывать словарь")
    parser.add_argument("--stats", action="store_true", help="показать покрытие индекса")
    parser.add_argument("--lenient", action="store_true", help="не падать на ошибках")
    args = parser.parse_args()
    base, added = build(strict=not args.lenient)
    merged = dict(base)
    for source, target in added:
        merged[source] = target
    if not args.check:
        lines = [f"{escape(source)}\t{escape(target)}" for source, target in merged.items()]
        CATALOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Словарь: {len(merged)} строк (добавлено {len(added)}).")
    if args.stats:
        sources = set()
        for name in ("source-index.jsonl", "candidates.jsonl"):
            for line in (ROOT / "translation" / name).read_text(encoding="utf-8").splitlines():
                if line.strip():
                    sources.add(json.loads(line)["source"])
        missing = sorted(source for source in sources
                         if source not in merged and source.strip() not in merged)
        tagged = [source for source in missing
                  if re.search(r"[A-Za-z]{2}", TAG.sub("", source).strip())]
        print(f"Индекс и кандидаты: {len(sources)} строк, переведено "
              f"{len(sources) - len(missing)}, без перевода {len(missing)} "
              f"(из них с текстом {len(tagged)}).")
        work = ROOT / "translation" / "work"
        work.mkdir(exist_ok=True)
        (work / "missing.json").write_text(
            json.dumps(missing, ensure_ascii=False, indent=0), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
