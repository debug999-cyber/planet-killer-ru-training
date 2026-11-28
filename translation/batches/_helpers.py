"""Вспомогательные функции для партий перевода."""

# Существительные в дательном падеже: "бонус к чему".
STAT = {
    "bore": "глубине пробития",
    "heat": "мощности нагрева",
    "expl": "радиусу взрыва",
    "crit": "шансу критического удара",
    "critdmg": "критическому урону",
    "wdmg": "урону оружия",
    "beam": "урону лучевого оружия",
    "missile": "урону ракет",
    "proj": "урону снарядов",
    "projspd": "скорости снарядов",
    "projcount": "числу снарядов за выстрел",
    "hull": "максимальной прочности корпуса",
    "shield": "максимальному щиту",
    "speed": "скорости корабля",
    "maneuver": "манёвренности корабля",
    "fleetdmg": "урону флота",
    "fleetrate": "скорострельности флота",
    "fleethull": "прочности корпуса флота",
    "winghull": "прочности корпуса эскорта",
    "wingmult": "множителю прочности корпуса эскорта",
    "pdscan": "дальности обнаружения ПРО",
    "pdcooldown": "перезарядке ПРО",
    "cooldown": "перезарядке оружия",
    "cdspeed": "скорости перезарядки оружия",
    "critchance": "шансу критического удара",
}


def _join(parts):
    if len(parts) == 1:
        return parts[0]
    if len(parts) == 2:
        return f"{parts[0]} и {parts[1]}"
    return ", ".join(parts[:-1]) + " и " + parts[-1]


def inh(*mods):
    """Врождённый бонус: +10% к урону снарядов и −15% получаемого урона."""
    parts = []
    for value, key in mods:
        if key in ("dr_all", "dr_hull", "dr_shield"):
            layer = {"dr_all": "получаемого урона", "dr_hull": "получаемого корпусом урона",
                     "dr_shield": "получаемого щитами урона"}[key]
            parts.append(f"−{value.lstrip('+')}% {layer}")
        elif key == "flatwing":
            parts.append(f"{value} к прочности корпуса эскорта")
        elif key == "flatwinghull":
            parts.append(f"{value} к прочности корпуса эскорта")
        elif key == "regen":
            parts.append(f"{value} восстановления щита")
        elif key == "regenpct":
            parts.append(f"{value} восстановления щита в секунду")
        elif key == "fastercd":
            parts.append(f"перезарядка оружия на {value.lstrip('+')}% быстрее")
        elif key == "fasterpd":
            parts.append(f"перезарядка ПРО на {value.lstrip('+')}% быстрее")
        elif key == "slowercd":
            parts.append(f"перезарядка оружия на {value.lstrip('+')}% медленнее")
        else:
            parts.append(f"{value} к {STAT[key]}")
    head = "Врождённый бонус: " if len(parts) == 1 else "Врождённые бонусы: "
    return head + _join(parts) + "."
