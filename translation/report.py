#!/usr/bin/env python3
"""Отчёт покрытия: по каждому ресурсу индекса — сколько строк переведено,
сколько осталось и почему остаток исключён.

    PYTHONPATH=. python3 translation/report.py            # в stdout
    PYTHONPATH=. python3 translation/report.py --write    # translation/REPORT.md
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRANS = ROOT / "translation"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(TRANS / "work"))
from planet_killer_russian import compile_formats, load_catalog  # noqa: E402
from make_todo import is_code  # noqa: E402

# Причины исключения по группам ресурсов.
REASONS = {
    "net/tools/install_netcoop.gdc": "установщик мода и его вставки кода: в игре не отображается",
    "net/net_safety.gdc": "регулярные выражения и имена API GDScript",
    "net/NetCoop.gdc": "идентификаторы узлов, имена файлов и короткие коды протокола",
    "net/discovery.gdc": "названия сторонних программ и шаблоны широковещательных адресов",
    "net/hooks/MainControllerNet.gdc": "пути к узлам сцены",
    "net/steam_lobby.gdc": "ключи запуска Steam",
    "scripts/ShipSelectScreen.gdc": "фрагменты BBCode, разрезанные подстановками",
    "scripts/DynamicMainMenu.gdc": "пути к узлам сцены и имена свойств",
    "scripts/GameGlossary.gdc": "ключевые слова поиска по глоссарию, не отображаются",
    "scripts/TransitionManager.gdc": "отладочный журнал переходов",
    "scripts/SpaceBackground.gdc": "параметры материалов и служебные подписи",
    "scripts/SpaceDustLayer.gdc": "имена слоёв и параметры материалов",
    "addons/godotsteam/godotsteam_plugin.gdc": "интерфейс редактора GodotSteam",
    "addons/godotsteam/editor/updates/updates.gdc": "интерфейс редактора GodotSteam",
    "ui/FPSCounter.gdc": "«FPS» остаётся латиницей как общепринятое обозначение",
    "inventoryweapons/LoadoutScreen.gdc": "фрагменты BBCode",
    "inventoryweapons/RewardCardWidget.gdc": "фрагменты BBCode",
    "inventoryweapons/RewardOverlay.gdc": "имена свойств узлов",
    "ui/PlanetIntegrityHUD.gdc": "пути к узлам сцены",
    "ui/TestMainMenu.gdc": "служебное имя узла",
    "inventoryweapons/ShipDataFactory.gdc": "служебный идентификатор",
    "inventoryweapons/ModuleInstance.gdc": "уже переведено составной строкой",
}


def reason_for(resource):
    if resource in REASONS:
        return REASONS[resource]
    if resource.startswith(".godot/"):
        return "служебные имена узлов и ресурсов внутри сцены"
    if resource.startswith("net/"):
        return "служебные строки сетевого слоя"
    return "служебное, в интерфейсе не отображается"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="записать translation/REPORT.md")
    args = parser.parse_args()

    catalog = load_catalog()
    formats = compile_formats(catalog)
    queue = json.loads((TRANS / "queue.json").read_text(encoding="utf-8"))
    index = {source: number for number, source in enumerate(queue)}

    where = {}
    for name in ("source-index.jsonl", "candidates.jsonl"):
        for line in (TRANS / name).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            keys = record.get("contexts") or [o["resource"] for o in record.get("origins", [])]
            where.setdefault(record["source"], set()).update(keys)

    all_sources = set()
    for name in ("source-index.jsonl", "candidates.jsonl"):
        for line in (TRANS / name).read_text(encoding="utf-8").splitlines():
            if line.strip():
                all_sources.add(json.loads(line)["source"])

    rows = {}
    for source in all_sources:
        resource = sorted(where.get(source, {"?"}))[0]
        entry = rows.setdefault(resource, {"all": 0, "done": 0, "left": [], "code": 0})
        entry["all"] += 1
        if source in catalog or source.strip() in catalog:
            entry["done"] += 1
        elif is_code(source):
            entry["code"] += 1
        else:
            entry["left"].append(source)

    total_all = sum(r["all"] for r in rows.values())
    total_done = sum(r["done"] for r in rows.values())
    total_left = total_all - total_done
    total_text = sum(len(r["left"]) for r in rows.values())

    lines = ["# Покрытие перевода по ресурсам", ""]
    lines.append(
        f"Словарь: **{len(catalog)}** строк, шаблонов с подстановками: **{len(formats)}**."
    )
    lines.append("")
    lines.append(
        f"Строк в индексе и списке кандидатов: **{total_all}**; переведено **{total_done}**; "
        f"без перевода **{total_left}**, из них служебных и идентификаторов **{total_left - total_text}**, "
        f"требуют решения **{total_text}**."
    )
    lines.append("")
    lines.append("## Ресурсы")
    lines.append("")
    lines.append("| Ресурс | Всего | Переведено | Служебные | Осталось текста |")
    lines.append("|---|---:|---:|---:|---:|")
    for resource in sorted(rows):
        row = rows[resource]
        lines.append(
            f"| `{resource}` | {row['all']} | {row['done']} | {row['code']} | {len(row['left'])} |"
        )
    lines.append("")
    leftovers = [(resource, row["left"]) for resource, row in sorted(rows.items()) if row["left"]]
    if leftovers:
        lines.append("## Оставшиеся строки и причина исключения")
        lines.append("")
        for resource, sources in leftovers:
            lines.append(f"### `{resource}`")
            lines.append("")
            lines.append(f"Причина: {reason_for(resource)}.")
            lines.append("")
            for source in sources:
                lines.append(f"- `{source}` (индекс очереди {index.get(source, '—')})")
            lines.append("")
    text = "\n".join(lines)
    if args.write:
        (TRANS / "REPORT.md").write_text(text + "\n", encoding="utf-8")
        print(f"Записано: translation/REPORT.md ({total_text} строк текста без перевода)")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
