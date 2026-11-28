#!/usr/bin/env python3
"""Одиночный тренировочный режим для Planet Killer 1.1.4 (macOS)."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile


APP = Path("/Applications/PlanetKiller.app")
PACK = Path("Contents/Resources/PlanetKillerPixel.pck")
EXECUTABLE = Path("Contents/MacOS/PlanetKillerPixel")
ORIGINAL_SHA256 = "608740e210511408f37d4ea27a331ecf395733ccd428d15bf4315312b3a9178a"
DATA_NAME = "Planet Killer Offline Training"
MOD_SCRIPT = "pk_offline_training.gd"
SCRIPT = r'''extends Node

const CREDIT_INCREMENT := 100
const PLAYER_SCRIPT := "res://scripts/PlayerShip.gd"
const PLAYER_COMPILED_SCRIPT := "res://scripts/PlayerShip.gdc"
const PLAYER_GROUP := &"pk_offline_player"
const LOADOUT_SCRIPT := "res://inventoryweapons/LoadoutScreen.gd"
const LOADOUT_COMPILED_SCRIPT := "res://inventoryweapons/LoadoutScreen.gdc"
const SHIP_FACTORY = preload("res://inventoryweapons/ShipDataFactory.gd")
const MODULE_INSTANCE = preload("res://inventoryweapons/ModuleInstance.gd")
const MAX_WEAPON_LEVEL := 100
const DAMAGE_PER_LEVEL := 0.10
const WEAPON_NAMES := {
	&"w_starter_blaster": "Бластер",
	&"w_starter_autocannon": "Автопушка",
	&"w_starter_siege_cannon": "Осадная пушка",
	&"w_starter_rocket_pod": "Ракетная установка",
	&"w_starter_seeker": "Самонаводящиеся ракеты",
	&"w_starter_torpedo": "Торпедный аппарат",
	&"w_starter_cutter": "Режущий лазер",
	&"w_starter_split_beam": "Раздвоенный луч",
	&"w_starter_pulse_laser": "Импульсный лазер",
	&"w_starter_scattergun": "Дробовик",
	&"w_starter_flak": "Зенитная пушка",
	&"w_starter_cluster_mortar": "Кассетная мортира",
}

var weapon_dialog: ConfirmationDialog
var weapon_choice: OptionButton
var weapon_level: SpinBox
var slot_choice: OptionButton
var weapon_damage: Label
var weapon_status: Label
var dialog_loadout: Resource


func _ready() -> void:
	get_tree().node_added.connect(_track_player)
	if "--pk-offline-self-test" in OS.get_cmdline_user_args():
		_self_test.call_deferred()


func _is_player(node: Node) -> bool:
	var script = node.get_script()
	return script != null and script.resource_path in [PLAYER_SCRIPT, PLAYER_COMPILED_SCRIPT]


func _track_player(node: Node) -> void:
	if _is_player(node):
		node.add_to_group(PLAYER_GROUP)


func _input(event: InputEvent) -> void:
	if not _training_shortcut(event, KEY_W):
		return
	var run := get_node_or_null("/root/RunStateSingleton")
	if run == null or not _is_offline_run(run) or _loadout_screen() == null:
		return
	var loadout := run.get("current_loadout") as Resource
	if loadout == null:
		return
	_open_armory(loadout)
	get_viewport().set_input_as_handled()


func _training_shortcut(event: InputEvent, key: Key) -> bool:
	return event is InputEventKey and event.pressed and not event.echo \
		and event.ctrl_pressed and event.shift_pressed and not event.alt_pressed \
		and not event.meta_pressed and event.physical_keycode == key


func _unhandled_key_input(event: InputEvent) -> void:
	if not _training_shortcut(event, KEY_C):
		return
	var run := get_node_or_null("/root/RunStateSingleton")
	if run == null or run.get("current_ship") == null:
		return
	var changed := false
	for ship in get_tree().get_nodes_in_group(PLAYER_GROUP):
		if not ship.call("is_dead"):
			changed = _give_credits(run)
			break
	if changed:
		get_viewport().set_input_as_handled()


func _is_offline_run(run: Node) -> bool:
	var peer := multiplayer.multiplayer_peer
	if run.get("is_coop") != false or (peer != null and not peer is OfflineMultiplayerPeer):
		return false
	var steam := Engine.get_singleton("Steam")
	return steam == null or not steam.isSteamRunning()


func _give_credits(run: Node) -> bool:
	if not _is_offline_run(run) or typeof(run.get("credits")) != TYPE_INT:
		return false
	run.set("credits", int(run.get("credits")) + CREDIT_INCREMENT)
	print("PK_OFFLINE: +100 credits (", run.get("credits"), ")")
	return true


func _loadout_screen() -> Node:
	var scene := get_tree().current_scene
	if scene == null or scene.is_queued_for_deletion():
		return null
	var script := scene.get_script() as Script
	while script != null:
		if script.resource_path in [LOADOUT_SCRIPT, LOADOUT_COMPILED_SCRIPT]:
			return scene
		script = script.get_base_script()
	return null


func _make_armory() -> void:
	weapon_dialog = ConfirmationDialog.new()
	weapon_dialog.title = "Тренировка · Оружие"
	weapon_dialog.ok_button_text = "Получить оружие"
	weapon_dialog.cancel_button_text = "Закрыть"
	weapon_dialog.dialog_hide_on_ok = false
	weapon_dialog.exclusive = true
	add_child(weapon_dialog)
	var form := VBoxContainer.new()
	form.add_theme_constant_override("separation", 10)
	weapon_dialog.add_child(form)

	weapon_choice = OptionButton.new()
	_add_armory_field(form, "Оружие", weapon_choice)
	for id in SHIP_FACTORY.get_all_starter_weapon_ids():
		var definition = SHIP_FACTORY.get_starter_weapon_def(id)
		if definition != null:
			weapon_choice.add_item(WEAPON_NAMES.get(id, definition.display_name))
			weapon_choice.set_item_metadata(weapon_choice.item_count - 1, id)
	weapon_choice.item_selected.connect(_refresh_preview.unbind(1))

	weapon_level = SpinBox.new()
	weapon_level.min_value = 1
	weapon_level.max_value = MAX_WEAPON_LEVEL
	weapon_level.step = 1
	weapon_level.value = 1
	_add_armory_field(form, "Уровень", weapon_level)
	weapon_level.value_changed.connect(_refresh_preview.unbind(1))

	slot_choice = OptionButton.new()
	_add_armory_field(form, "Куда", slot_choice)
	weapon_damage = Label.new()
	form.add_child(weapon_damage)
	weapon_status = Label.new()
	weapon_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	form.add_child(weapon_status)

	weapon_dialog.confirmed.connect(_confirm_weapon)
	weapon_dialog.canceled.connect(func(): dialog_loadout = null)


func _add_armory_field(form: VBoxContainer, caption: String, control: Control) -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	form.add_child(row)
	var label := Label.new()
	label.text = caption
	label.custom_minimum_size.x = 85
	row.add_child(label)
	control.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(control)


func _open_armory(loadout: Resource) -> void:
	if weapon_dialog == null:
		_make_armory()
	dialog_loadout = loadout
	_fill_slots(-1)
	weapon_status.text = "При замене оружия предыдущий предмет перейдёт в инвентарь."
	_refresh_preview()
	weapon_dialog.popup_centered(Vector2i(520, 265))
	weapon_choice.grab_focus()


func _fill_slots(preferred_slot: int) -> void:
	slot_choice.clear()
	slot_choice.add_item("Инвентарь")
	slot_choice.set_item_metadata(0, -1)
	slot_choice.select(0)
	for index in range(dialog_loadout.slots.size()):
		var slot = dialog_loadout.slots[index]
		if slot.def == null or not slot.def.allow_weapons:
			continue
		var current: String = "свободен" if slot.equipped == null else slot.equipped.get_display_name()
		slot_choice.add_item("Слот %d · %s" % [index + 1, current])
		var choice_index := slot_choice.item_count - 1
		slot_choice.set_item_metadata(choice_index, index)
		if index == preferred_slot:
			slot_choice.select(choice_index)


func _refresh_preview() -> void:
	var id: StringName = weapon_choice.get_selected_metadata()
	var definition = SHIP_FACTORY.get_starter_weapon_def(id)
	var damage := _training_damage(definition.base_damage, int(weapon_level.value))
	weapon_damage.text = "Базовый урон: %.1f   ·   +10%% за каждый уровень после первого" % damage


func _training_damage(base_damage: float, level: int) -> float:
	return base_damage * (1.0 + (level - 1) * DAMAGE_PER_LEVEL)


func _grant_weapon(run: Node, loadout: Resource, id: StringName, level: int, index: int) -> Resource:
	if not _is_offline_run(run) or run.get("current_loadout") != loadout:
		return null
	if not id in SHIP_FACTORY.get_all_starter_weapon_ids() or level < 1 or level > MAX_WEAPON_LEVEL:
		return null
	if index < -1 or index >= loadout.slots.size():
		return null
	var slot = loadout.slots[index] if index >= 0 else null
	if slot != null and (slot.def == null or not slot.def.allow_weapons):
		return null
	var definition = SHIP_FACTORY.get_starter_weapon_def(id)
	var item := MODULE_INSTANCE.make(definition)
	item.item_level = level
	item.rolled_damage = _training_damage(definition.base_damage, level)
	item.rolled_cooldown = definition.base_cooldown
	if slot == null:
		loadout.inventory.append(item)
	else:
		if slot.equipped != null:
			loadout.inventory.append(slot.equipped)
		slot.equipped = item
	return item


func _confirm_weapon() -> void:
	var run := get_node_or_null("/root/RunStateSingleton")
	var screen := _loadout_screen()
	if run == null or screen == null or dialog_loadout == null:
		weapon_dialog.hide()
		return
	weapon_level.apply()
	var id: StringName = weapon_choice.get_selected_metadata()
	var level := int(weapon_level.value)
	var index: int = slot_choice.get_selected_metadata()
	var item := _grant_weapon(run, dialog_loadout, id, level, index)
	if item == null:
		weapon_status.text = "Оружие не добавлено. Открой меню заново из ангара."
		return
	var destination := "в инвентаре" if index < 0 else "в слоте %d" % (index + 1)
	weapon_status.text = "%s, ур. %d теперь %s." % [weapon_choice.text, level, destination]
	_fill_slots(index)
	screen.call_deferred("rebuild_ui")


func _self_test() -> void:
	var real_run := get_node_or_null("/root/RunStateSingleton")
	if real_run == null or not OS.get_user_data_dir().ends_with("/Planet Killer Offline Training Test"):
		push_error("PK_OFFLINE: isolated game data not loaded")
		get_tree().quit(2)
		return
	var listener := TCPServer.new()
	if listener.listen(0, "127.0.0.1") == OK:
		push_error("PK_OFFLINE: network sandbox permits a local socket")
		get_tree().quit(2)
		return
	var player := (load(PLAYER_SCRIPT) as Script).new() as Node
	if player == null or not _is_player(player) or not player.has_method("is_dead"):
		if player != null:
			player.free()
		push_error("PK_OFFLINE: game ship script did not match")
		get_tree().quit(2)
		return
	player.free()
	real_run.set("is_coop", true)
	if _give_credits(real_run):
		push_error("PK_OFFLINE: co-op check failed")
		get_tree().quit(2)
		return
	real_run.set("is_coop", false)
	real_run.set("credits", 7)
	if not _give_credits(real_run) or real_run.get("credits") != 107:
		push_error("PK_OFFLINE: real run state credit check failed")
		get_tree().quit(2)
		return
	if not _test_armory(real_run):
		push_error("PK_OFFLINE: real weapon selection or save round-trip failed")
		get_tree().quit(2)
		return
	print("PK_OFFLINE_SELF_TEST_OK")
	get_tree().quit()


func _test_armory(run: Node) -> bool:
	var loadout = load("res://inventoryweapons/RunLoadout.gd").new()
	var slot_definition = load("res://inventoryweapons/SlotDef.gd").new()
	slot_definition.allow_weapons = true
	var slot = load("res://inventoryweapons/SlotState.gd").make(slot_definition)
	loadout.slots.append(slot)
	run.set("current_loadout", loadout)
	var old = SHIP_FACTORY.create_starter_weapon(&"w_starter_blaster")
	slot.equipped = old

	var shortcut := InputEventKey.new()
	shortcut.physical_keycode = KEY_W
	shortcut.pressed = true
	shortcut.ctrl_pressed = true
	shortcut.shift_pressed = true
	if not _training_shortcut(shortcut, KEY_W):
		return false
	_open_armory(loadout)
	_fill_slots(0)
	if not weapon_dialog.visible or weapon_choice.item_count != 12 or slot_choice.get_selected_metadata() != 0:
		return false
	weapon_choice.select(5)
	weapon_level.get_line_edit().text = "30"
	weapon_level.apply()
	var id: StringName = weapon_choice.get_selected_metadata()
	var level := int(weapon_level.value)
	if id != &"w_starter_torpedo" or not weapon_damage.text.contains("819.0"):
		return false
	run.set("is_coop", true)
	if _grant_weapon(run, loadout, id, level, 0) != null or slot.equipped != old:
		return false
	run.set("is_coop", false)
	if _grant_weapon(run, loadout, id, 101, 0) != null:
		return false
	var item := _grant_weapon(run, loadout, id, level, 0)
	if item == null or item != slot.equipped or not loadout.inventory.has(old):
		return false
	if item.item_level != 30 or not is_equal_approx(item.rolled_damage, 819.0):
		return false
	var spare := _grant_weapon(run, loadout, &"w_starter_cutter", 100, -1)
	if spare == null or not loadout.inventory.has(spare) or slot.equipped != item:
		return false
	var payload: Dictionary = run.call("_serialize_loadout")
	var restored = run.call("_deserialize_module", payload.inventory.back())
	if restored == null or restored.def.id != &"w_starter_cutter" or restored.item_level != 100:
		return false
	if not is_equal_approx(restored.rolled_damage, spare.rolled_damage):
		return false
	print("PK_OFFLINE_ARMORY_SELF_TEST_OK")
	return true
'''


def godot_string(value):
    data = value.encode("utf-8")
    return struct.pack("<II", 4, len(data)) + data + bytes(-len(data) % 4)


def edit_project(project, updates):
    if project[:4] != b"ECFG":
        raise ValueError("Неизвестный формат настроек Godot.")
    cursor = 8
    entries = {}
    for _ in range(struct.unpack_from("<I", project, 4)[0]):
        size = struct.unpack_from("<I", project, cursor)[0]
        key = project[cursor + 4:cursor + 4 + size].decode()
        cursor += 4 + size
        size = struct.unpack_from("<I", project, cursor)[0]
        entries[key] = project[cursor + 4:cursor + 4 + size]
        cursor += 4 + size
    if cursor != len(project):
        raise ValueError("Не удалось прочитать все настройки Godot.")
    entries.update(updates)
    result = bytearray(b"ECFG" + struct.pack("<I", len(entries)))
    for key, value in entries.items():
        name = key.encode()
        result.extend(struct.pack("<I", len(name)) + name)
        result.extend(struct.pack("<I", len(value)) + value)
    return bytes(result)


def _read_index(file):
    header = file.read(40)
    if header[:4] != b"GDPC" or struct.unpack_from("<I", header, 4)[0] != 3:
        raise ValueError("Поддерживается только PCK формата 3.")
    if struct.unpack_from("<I", header, 20)[0] != 2:
        raise ValueError("Неизвестный режим хранения ресурсов PCK.")
    data_offset, directory_offset = struct.unpack_from("<QQ", header, 24)
    file.seek(directory_offset)
    count = struct.unpack("<I", file.read(4))[0]
    entries = {}
    for _ in range(count):
        size = struct.unpack("<I", file.read(4))[0]
        name = file.read(size).rstrip(b"\0").decode()
        entries[name] = file.read(36)
    return data_offset, entries


def read_resource(pack, name):
    with Path(pack).open("rb") as file:
        data_offset, entries = _read_index(file)
        offset, size = struct.unpack_from("<QQ", entries[name])
        file.seek(data_offset + offset)
        return file.read(size)


def add_to_pack(pack, resources):
    with Path(pack).open("r+b") as file:
        data_offset, entries = _read_index(file)
        file.seek(0, 2)
        for name, data in resources.items():
            file.write(bytes(-file.tell() % 16))
            offset = file.tell() - data_offset
            file.write(data)
            entries[name] = struct.pack("<QQ16sI", offset, len(data), hashlib.md5(data).digest(), 0)
        file.write(bytes(-file.tell() % 16))
        directory_offset = file.tell()
        file.write(struct.pack("<I", len(entries)))
        for name, data in entries.items():
            encoded = name.encode()
            encoded += bytes(-len(encoded) % 4)
            file.write(struct.pack("<I", len(encoded)) + encoded + data)
        file.seek(32)
        file.write(struct.pack("<Q", directory_offset))


def _sandbox_profile():
    godot_data = Path.home() / "Library/Application Support/Godot/app_userdata/PlanetKillerPixel"
    steam_data = Path.home() / "Library/Application Support/Steam"
    return "\n".join((
        "(version 1)",
        "(allow default)",
        "(deny network*)",
        f"(deny file-write* (subpath {json.dumps(str(godot_data), ensure_ascii=False)}))",
        f"(deny file-read* file-write* (subpath {json.dumps(str(steam_data), ensure_ascii=False)}))",
    ))


def _patch(pack, test):
    project = read_resource(pack, "project.binary")
    data_name = DATA_NAME + (" Test" if test else "")
    updates = {
        "application/config/name": godot_string(data_name),
        "application/config/use_custom_user_dir": struct.pack("<II", 1, 0),
        "autoload/OfflineTraining": godot_string(f"*res://{MOD_SCRIPT}"),
    }
    add_to_pack(pack, {
        "project.binary": edit_project(project, updates),
        MOD_SCRIPT: SCRIPT.encode(),
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, default=APP, help="Путь к PlanetKiller.app")
    parser.add_argument("--pack", type=Path, help="Совместимый PCK с переводом")
    parser.add_argument("--self-test", action="store_true", help="Проверка без окна игры")
    opts = parser.parse_args()
    app = opts.app.expanduser().resolve()
    original_pack = app / PACK
    if not original_pack.is_file() or not (app / EXECUTABLE).is_file():
        parser.error(f"Игра не найдена: {app}")
    checksum = hashlib.sha256()
    with original_pack.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            checksum.update(chunk)
    if checksum.hexdigest() != ORIGINAL_SHA256:
        parser.error("Этот скрипт рассчитан на установленную сборку Planet Killer 1.1.4.")
    source = opts.pack.expanduser().resolve() if opts.pack else original_pack
    if not source.is_file():
        parser.error(f"Файл PCK не найден: {source}")
    if not Path("/usr/bin/sandbox-exec").is_file():
        parser.error("В macOS нет sandbox-exec, запуск без блокировки сети отменён.")
    steam_check = subprocess.run(["/usr/bin/pgrep", "-x", "steam_osx"], capture_output=True)
    if steam_check.returncode == 0:
        parser.error("Выйди из Steam через Steam → Выйти, затем запусти тренировку.")
    if steam_check.returncode != 1:
        parser.error("Не удалось проверить, закрыт ли Steam.")
    with tempfile.TemporaryDirectory(prefix="planet-killer-offline-") as tmp:
        clone = Path(tmp) / "PlanetKiller.app"
        subprocess.run(["/bin/cp", "-cR", str(app), str(clone)], check=True)
        pack = clone / PACK
        if source != original_pack:
            pack.unlink()
            subprocess.run(["/bin/cp", "-c", str(source), str(pack)], check=True)
        _patch(pack, opts.self_test)
        args = ["/usr/bin/sandbox-exec", "-p", _sandbox_profile(), str(clone / EXECUTABLE)]
        if opts.self_test:
            args.extend(["--headless", "--quit-after", "360", "--", "--pk-offline-self-test"])
        else:
            print("Тренировка Planet Killer. Ctrl + Shift + W открывает выбор оружия в ангаре.", flush=True)
            print("Ctrl + Shift + C добавляет 100 кредитов во время одиночного боя.", flush=True)
        return subprocess.run(args, cwd=tmp).returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, struct.error, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
