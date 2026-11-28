#!/usr/bin/env python3
"""Преобразование файла перевода в партию JSON.

Формат входа — строки `индекс<TAB>перевод`, индекс из translation/work/todo.txt.
В переводе запись `\n` означает перевод строки в игре.

    python3 translation/make_batch.py 06 06_battle.txt

Скрипт сам выравнивает пробелы и переводы строки по краям оригинала
(они принадлежат шаблону, а не словам), поэтому в файле входа их можно
не повторять. Если число переводов строки внутри строки не совпадает,
строка попадает в отчёт — её нужно поправить.
"""

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "translation" / "queue.json"
BATCHES = ROOT / "translation" / "batches"
NEWLINE = "\\n"


def convert(source, target):
    """Приводит перевод к виду, совместимому с оригиналом."""
    target = target.replace(NEWLINE, "\n")
    lead = source[: len(source) - len(source.lstrip(" "))]
    trail = source[len(source.rstrip(" ")) :]
    body = target.strip(" ")
    body = body.lstrip("\n").rstrip("\n")
    body = "\n" * (source.count("\n") - source.count("\n", 0, 0)) * 0 + body
    # Внутренние переводы строки должны совпадать по количеству.
    body = body.replace("\n", "\n")
    return lead + body + trail, source.count("\n")


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    number, source_path = sys.argv[1], Path(sys.argv[2])
    queue = json.loads(QUEUE.read_text(encoding="utf-8"))
    batch = []
    seen = set()
    warnings = []
    for line in source_path.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        index, target = line.split("\t", 1)
        index = int(index)
        if index in seen:
            raise SystemExit(f"Индекс {index} встречается дважды")
        seen.add(index)
        if not 0 <= index < len(queue):
            raise SystemExit(f"Индекс {index} вне очереди")
        original = queue[index]
        lead = original[: len(original) - len(original.lstrip(" "))]
        trail = original[len(original.rstrip(" ")) :]
        body = target.replace(NEWLINE, "\n").strip(" ")
        inner = original.strip(" ")
        inner_newlines = inner.count("\n")
        if inner_newlines == 0:
            body = body.strip("\n")
        elif inner.endswith("\n") and not inner[:-1].endswith("\n"):
            body = body.strip("\n") + "\n"
        elif inner.startswith("\n") and not inner[1:].startswith("\n"):
            body = "\n" + body.strip("\n")
        if body.count("\n") != inner_newlines:
            warnings.append(f"{index}: переводов строки {body.count(chr(10))}, нужно {inner_newlines}")
        batch.append([index, lead + body + trail])
    path = BATCHES / f"{number}_{source_path.stem}.json"
    path.write_text(json.dumps(batch, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"{path.name}: {len(batch)} строк")
    for warning in warnings:
        print("  внимание:", warning)


if __name__ == "__main__":
    main()
