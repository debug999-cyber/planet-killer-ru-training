#!/usr/bin/env python3
"""Создание очереди перевода: все строки индекса и кандидатов без перевода.

Очередь фиксируется в translation/queue.json — индексы стабильны.
Партии перевода ссылаются на индексы очереди, поэтому английские ключи
никогда не набираются вручную.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "translation" / "queue.json"


def sources():
    keys = set()
    for name in ("source-index.jsonl", "candidates.jsonl"):
        path = ROOT / "translation" / name
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                keys.add(json.loads(line)["source"])
    return keys


def main():
    catalog = {}
    for line in (ROOT / "planet_killer_ru.tsv").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        source, target = line.split("\t")
        catalog[source.replace(r"\n", "\n")] = target.replace(r"\n", "\n")

    all_sources = sources()
    missing = sorted(
        source for source in all_sources
        if source not in catalog and source.strip() not in catalog
    )
    previous = []
    if QUEUE.exists():
        previous = json.loads(QUEUE.read_text(encoding="utf-8"))
    known = set(previous)
    queue = previous + [source for source in missing if source not in known]
    # Удаляем строки, которые уже переведены (на случай повторного запуска).
    queue = [source for source in queue if source not in catalog]
    QUEUE.write_text(json.dumps(queue, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"Очередь: {len(queue)} строк (было {len(previous)}, добавлено {len(queue) - len(previous)}).")


if __name__ == "__main__":
    main()
