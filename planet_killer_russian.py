#!/usr/bin/env python3
"""Любительский перевод интерфейса Planet Killer 1.1.4 для macOS."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

from planet_killer_offline import (
    APP,
    EXECUTABLE,
    ORIGINAL_SHA256,
    PACK,
    add_to_pack,
    edit_project,
    godot_string,
    read_resource,
)

CATALOG = Path(__file__).with_name("planet_killer_ru.tsv")
SCRIPT_NAME = "pk_russian_ui.gd"
SCRIPT = """extends Node

const PHRASES := %s
const FORMATS := %s

var russian: Translation

class RussianTranslation extends Translation:
	var formats: Array[Array] = []
	var markup := RegEx.new()

	func _init() -> void:
		locale = "ru"
		for entry in FORMATS:
			var expression := RegEx.new()
			if expression.compile(entry[1]) == OK:
				formats.append([entry[0], expression, entry[2]])
		markup.compile("\\\\[/?(?:b|i|u|s|color|center|left|right|fill|font|font_size|rainbow|tornado|wave|pulse|url|outline_size|outline_color)(?:[ =][^\\\\]]*)?\\\\]")

	func _translate_line(source: String) -> String:
		if PHRASES.has(source):
			return PHRASES[source]
		var stripped := source.strip_edges()
		if stripped.is_empty():
			return source
		if PHRASES.has(stripped):
			var start := source.find(stripped)
			return source.substr(0, start) + PHRASES[stripped] + source.substr(start + stripped.length())
		for prefix in PackedStringArray(["• ", "— "]):
			if stripped.begins_with(prefix):
				var start := source.find(stripped) + prefix.length()
				return source.substr(0, start) + _translate_line(source.substr(start))
		for entry in formats:
			if not stripped.begins_with(entry[0]):
				continue
			var matched: RegExMatch = entry[1].search(stripped)
			if matched:
				var values: Array[String] = []
				for index in range(1, matched.get_group_count() + 1):
					var value := matched.get_string(index)
					values.append(PHRASES.get(value, value))
				var start := source.find(stripped)
				var translated: String = entry[2].format(values)
				return source.substr(0, start) + translated + source.substr(start + stripped.length())
		return source

	func _get_message(message: StringName, _context: StringName) -> StringName:
		var source := String(message)
		if PHRASES.has(source):
			return PHRASES[source]
		if source.length() > 16000:
			return &""
		var lines: PackedStringArray = source.split("\\n")
		for index in range(lines.size()):
			var original := lines[index]
			var translated := _translate_line(original)
			if original == translated and "[" in original:
				var cursor := 0
				translated = ""
				for token in markup.search_all(original):
					translated += _translate_line(original.substr(cursor, token.get_start() - cursor))
					translated += token.get_string()
					cursor = token.get_end()
				translated += _translate_line(original.substr(cursor))
			lines[index] = translated
		var result := "\\n".join(lines)
		return result if result != source else &""


func _ready() -> void:
	russian = RussianTranslation.new()
	TranslationServer.add_translation(russian)
	TranslationServer.set_locale("ru")
	if "--pk-russian-self-test" in OS.get_cmdline_user_args():
		_self_test.call_deferred()


func _exit_tree() -> void:
	if russian:
		TranslationServer.remove_translation(russian)
		russian = null


func _self_test() -> void:
	if (TranslationServer.translate("Options") != "Настройки"
			or TranslationServer.translate("Level: 12 Legendary") != "Уровень: 12 · Легендарное"
			or TranslationServer.translate("[b]Mk1 Blaster[/b]") != "[b]Бластер Mk1[/b]"):
		push_error("PK_RUSSIAN: catalogue did not load")
		get_tree().quit(2)
		return
	for frame in range(300):
		for node in get_tree().root.find_children("*", "Button", true, false):
			var button := node as Button
			if button.text == "Options" and button.is_auto_translating():
				var russian_width := button.get_minimum_size().x
				TranslationServer.set_locale("en")
				if russian_width == button.get_minimum_size().x:
					push_error("PK_RUSSIAN: options button was not reshaped")
					get_tree().quit(2)
					return
				TranslationServer.set_locale("ru")
				if not _test_ship_card():
					push_error("PK_RUSSIAN: Apophosis ship card was not translated")
					get_tree().quit(2)
					return
				print("PK_RUSSIAN_SELF_TEST_OK")
				get_tree().quit()
				return
		await get_tree().process_frame
	push_error("PK_RUSSIAN: did not find translatable options button")
	get_tree().quit(2)


func _test_ship_card() -> bool:
	var ship_select := load("res://scenes/ShipSelect.tscn") as PackedScene
	if ship_select == null:
		return false
	var screen := ship_select.instantiate()
	get_tree().root.add_child(screen)
	var translated := false
	for label in screen.find_children("*", "RichTextLabel", true, false):
		if not "Apophosis" in label.text or not "Hardpoints" in label.text:
			continue
		var rendered: String = label.get_parsed_text()
		translated = (
			"Апофозис" in rendered and "Многоцелевой корпус" in rendered
			and "Оружейные слоты: 5" in rendered
			and "Габариты: 7.5 км в ширину × 7.5 км в длину" in rendered
			and "Гибкое снабжение" in rendered and "6 повторных выборов награды вместо 3" in rendered
			and "Размер эскорта: стандартный (75%%)" in rendered
			and "2 × Бластер Mk1" in rendered
		)
		break
	screen.free()
	return translated
"""


def load_catalog():
    phrases = {}
    for number, line in enumerate(CATALOG.read_text(encoding="utf-8").splitlines(), 1):
        parts = line.split("\t")
        parts = [part.replace(r"\n", "\n") for part in parts]
        if len(parts) != 2 or not all(parts) or parts[0] in phrases:
            raise ValueError(f"Некорректная запись в словаре на строке {number}.")
        phrases[parts[0]] = parts[1]
    return phrases


PLACEHOLDER = re.compile(r"%(?:%|[-+0-9.]*[sdf])")
NUMBER = r"([+-]?\d+(?:[.,]\d+)?)"


def compile_formats(phrases):
    formats = []
    for source, target in phrases.items():
        source = source.strip()
        fields = [match.group()[-1] for match in PLACEHOLDER.finditer(source) if match.group() != "%%"]
        if not fields or "\n" in source:
            continue
        target_fields = [
            match.group()[-1] for match in PLACEHOLDER.finditer(target) if match.group() != "%%"
        ]
        if target_fields != fields:
            raise ValueError(f"В переводе изменены параметры строки {source!r}")
        start = PLACEHOLDER.search(source).start()
        prefix = source[:start]
        suffix = PLACEHOLDER.sub("", source[start:])
        if not any(character.isalpha() for character in prefix) and (
            fields[0] == "s" or not any(character.isalpha() for character in suffix)
        ):
            continue
        pieces = ["^"]
        cursor = 0
        for match in PLACEHOLDER.finditer(source):
            pieces.append(re.escape(source[cursor:match.start()]))
            field = match.group()
            pieces.append("%" if field == "%%" else (r"(.+?)" if field[-1] == "s" else NUMBER))
            cursor = match.end()
        pieces.extend((re.escape(source[cursor:]), "$"))
        indexes = iter(range(len(fields)))
        rendered = PLACEHOLDER.sub(
            lambda match: "%" if match.group() == "%%" else "{" + str(next(indexes)) + "}",
            target.strip(),
        )
        formats.append([prefix.replace("%%", "%"), "".join(pieces), rendered])
    return sorted(formats, key=lambda entry: len(entry[0]), reverse=True)


def patch(pack, isolated=False):
    project = read_resource(pack, "project.binary")
    updates = {"autoload/RussianInterface": godot_string(f"*res://{SCRIPT_NAME}")}
    if isolated:
        name = "Planet Killer Russian UI" + (" Test" if isolated == "test" else "")
        updates["application/config/name"] = godot_string(name)
        updates["application/config/use_custom_user_dir"] = struct.pack("<II", 1, 0)
    phrases = load_catalog()
    script = SCRIPT % (
        json.dumps(phrases, ensure_ascii=False),
        json.dumps(compile_formats(phrases), ensure_ascii=False),
    )
    add_to_pack(pack, {
        "project.binary": edit_project(project, updates),
        SCRIPT_NAME: script.encode(),
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, default=APP, help="Путь к PlanetKiller.app")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--export-pack", type=Path, help="Собрать PCK для тренировочного режима")
    mode.add_argument("--self-test", action="store_true", help="Проверить главное меню без окна")
    args = parser.parse_args()
    app = args.app.expanduser().resolve()
    pack = app / PACK
    if not pack.is_file() or not (app / EXECUTABLE).is_file():
        parser.error(f"Игра не найдена: {app}")
    with pack.open("rb") as source:
        checksum = hashlib.file_digest(source, "sha256").hexdigest()
    if checksum != ORIGINAL_SHA256:
        parser.error("Сборка игры не совпадает с поддерживаемой версией Planet Killer 1.1.4.")

    if args.export_pack:
        path = args.export_pack.expanduser().resolve()
        with tempfile.TemporaryDirectory(prefix=".pk-ru-", dir=path.parent) as tmp:
            patched = Path(tmp) / pack.name
            shutil.copyfile(pack, patched)
            patch(patched)
            # Link only after a complete patch, and refuse to replace an existing file.
            path.hardlink_to(patched)
        print(f"PCK с переводом: {path}")
        return 0

    with tempfile.TemporaryDirectory(prefix="planet-killer-russian-") as tmp:
        clone = Path(tmp) / app.name
        subprocess.run(["/bin/cp", "-cR", str(app), str(clone)], check=True)
        patch(clone / PACK, isolated="test" if args.self_test else True)
        command = [str(clone / EXECUTABLE)]
        if args.self_test:
            command.extend(["--headless", "--quit-after", "600", "--", "--pk-russian-self-test"])
        else:
            print("Planet Killer запущен с русским интерфейсом и отдельным профилем.", flush=True)
        return subprocess.run(command, cwd=tmp).returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, struct.error, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
