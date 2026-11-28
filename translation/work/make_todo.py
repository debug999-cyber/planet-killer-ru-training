#!/usr/bin/env python3
"""Сборка списка непереведённых строк по файлам.

Строки, состоящие только из разметки, идентификаторов и форматирования,
отбрасываются: их нельзя переводить по отдельности.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
TRANS = ROOT / "translation"
sys.path.insert(0, str(ROOT))
from planet_killer_russian import load_catalog  # noqa: E402

TAG = re.compile(r"\[/?(?:b|i|u|s|color|center|left|right|fill|font|font_size|rainbow|tornado|wave|pulse|url|outline_size|outline_color|shake|cell|table|right|bgcolor|img|code|indent|ol|ul|fgcolor)(?:[ =][^\]]*)?\]")
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)*$")


def is_code(source):
    text = source.strip()
    if not text:
        return True
    if HEX.fullmatch(text):
        return True
    if IDENT.fullmatch(text) and not re.fullmatch(r"[A-Z][a-z]+", text):
        return True
    if re.fullmatch(r"[a-z_][a-z0-9_./]*", text):
        return True
    if text.startswith(("res://", "uid://", "local://", "/root/", "user://", "file://")):
        return True
    # Только разметка и «мусор» формата: буквы есть лишь внутри тегов.
    plain = TAG.sub("", source)
    plain = HEX.sub("", plain)
    plain = re.sub(r"%[-+0-9.]*[sdf]", "", plain)
    if not re.search(r"[A-Za-zА-Яа-я]", plain):
        return True
    return False


def main():
    catalog = load_catalog()
    queue = json.loads((TRANS / "queue.json").read_text(encoding="utf-8"))
    where = {}
    for name in ("source-index.jsonl", "candidates.jsonl"):
        for line in (TRANS / name).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            keys = record.get("contexts") or [o["resource"] for o in record.get("origins", [])]
            where.setdefault(record["source"], set()).update(keys)
    left = [
        source for source in queue
        if source not in catalog and source.strip() not in catalog and not is_code(source)
    ]
    groups = {}
    for source in left:
        groups.setdefault(sorted(where.get(source, {"?"}))[0], []).append(source)
    index = {source: number for number, source in enumerate(queue)}
    lines = []
    for resource in sorted(groups):
        lines.append(f"===== {resource} ({len(groups[resource])}) =====")
        for source in sorted(groups[resource]):
            lines.append(f"{index[source]}\t" + source.replace("\n", "\\n"))
    (TRANS / "work" / "todo.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"Осталось: {len(left)}")


if __name__ == "__main__":
    main()
