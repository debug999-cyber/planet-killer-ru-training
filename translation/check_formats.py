#!/usr/bin/env python3
"""Проверка шаблонов словаря конкретными значениями.

Повторяет логику `_translate_line`/`_get_message` из planet_killer_russian.py
на Python: точное совпадение, совпадение без пробелов по краям, снятие
префиксов «• » и «— », затем шаблоны FORMATS с подстановкой значений через
словарь (как `PHRASES.get(value, value)` в игре).

Каждая запись словаря с подстановками переводится примером с конкретными
значениями. Проверяется, что:

* строка переводится (иначе это пропуск пользовательской строки);
* значения подстановок попадают в перевод в прежнем порядке;
* в результате есть кириллица;
* число переводов строки не меняется.

    PYTHONPATH=. python3 translation/check_formats.py
    PYTHONPATH=. python3 translation/check_formats.py --verbose
"""

import argparse
import re
import sys

from planet_killer_russian import compile_formats, load_catalog

PLACEHOLDER = re.compile(r"%(?:%|[-+0-9.]*[sdf])")
TAG = re.compile(
    r"\[/?(?:b|i|u|s|color|center|left|right|fill|font|font_size|rainbow|tornado|wave"
    r"|pulse|url|outline_size|outline_color|cell|table)(?:[ =][^\]]*)?\]"
)
CYRILLIC = re.compile(r"[А-Яа-яЁё×]")
LATIN_WORD = re.compile(r"[A-Za-z]{3,}")

VALUES = {"s": "Игрок", "d": "7", "f": "2.5"}


def sample(source):
    """Исходная строка с подставленными конкретными значениями."""
    out, cursor = [], 0
    for match in PLACEHOLDER.finditer(source):
        out.append(source[cursor:match.start()])
        token = match.group()
        out.append("%" if token == "%%" else VALUES[token[-1]])
        cursor = match.end()
    out.append(source[cursor:])
    return "".join(out)


class Translator:
    def __init__(self, catalog):
        self.phrases = catalog
        self.formats = [(prefix, re.compile(pattern), target)
                        for prefix, pattern, target in compile_formats(catalog)]

    def line(self, source):
        if source in self.phrases:
            return self.phrases[source]
        stripped = source.strip()
        if not stripped:
            return source
        if stripped in self.phrases:
            start = source.find(stripped)
            return source[:start] + self.phrases[stripped] + source[start + len(stripped):]
        for prefix, pattern, target in self.formats:
            if not stripped.startswith(prefix):
                continue
            match = pattern.search(stripped)
            if match:
                values = [self.phrases.get(match.group(i), match.group(i))
                          for i in range(1, len(match.groups()) + 1)]
                start = source.find(stripped)
                return source[:start] + target.format(*values) + source[start + len(stripped):]
        for prefix in ("• ", "— "):
            if stripped.startswith(prefix):
                start = source.find(stripped) + len(prefix)
                return source[:start] + self.line(source[start:])
        return source

    def message(self, source):
        if source in self.phrases:
            return self.phrases[source]
        lines = []
        for original in source.split("\n"):
            translated = self.line(original)
            if translated == original and "[" in original:
                translated, cursor = "", 0
                for token in TAG.finditer(original):
                    translated += self.line(original[cursor:token.start()])
                    translated += token.group()
                    cursor = token.end()
                translated += self.line(original[cursor:])
            lines.append(translated)
        return "\n".join(lines)


def placeholders(text):
    return [match.group()[-1] for match in PLACEHOLDER.finditer(text) if match.group() != "%%"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verbose", action="store_true", help="печатать каждый пропуск")
    args = parser.parse_args()

    catalog = load_catalog()
    translator = Translator(catalog)
    checked = skipped = 0
    problems = []
    for source, target in catalog.items():
        if "\n" in source or not PLACEHOLDER.search(source):
            skipped += 1
            continue
        probe = sample(source.strip())
        result = translator.message(probe)
        checked += 1
        if result == probe:
            if LATIN_WORD.search(TAG.sub("", source)):
                problems.append(("не переводится", source, probe))
            continue
        if placeholders(target) != placeholders(source):
            problems.append(("порядок подстановок", source, target))
        if not CYRILLIC.search(result):
            problems.append(("нет кириллицы", source, result))
        if result.count("\n") != probe.count("\n"):
            problems.append(("число строк", source, result))

    print(f"Шаблонов: {len(translator.formats)}; проверено с примерами: {checked}; "
          f"без подстановок (пропущено): {skipped}; проблем: {len(problems)}")
    limit = len(problems) if args.verbose else 20
    for kind, source, detail in problems[:limit]:
        print(f"  {kind}: {source!r} → {detail!r}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
