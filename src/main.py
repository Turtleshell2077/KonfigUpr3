"""Инструмент командной строки: учебный конфигурационный язык -> YAML.

Путь к входному файлу задаётся ключом -i (--input). Текст на языке
YAML печатается в стандартный вывод, сообщения об ошибках - в поток
ошибок.
"""

import argparse
import sys

from translator import TranslationError, translate

EXIT_OK = 0
EXIT_ERROR = 1


def parse_args(argv=None):
    """Разбирает командную строку: в ней только путь к входному файлу."""
    parser = argparse.ArgumentParser(
        description="Translator from the educational config language "
                    "(variant 14) to YAML")
    parser.add_argument(
        "-i", "--input", required=True,
        help="path to the input file in the educational config language")
    return parser.parse_args(argv)


def read_text(path):
    """Читает входной файл в кодировке UTF-8."""
    with open(path, encoding="utf-8") as file:
        return file.read()


def main(argv=None):
    """Читает файл, переводит его в YAML и печатает результат."""
    args = parse_args(argv)
    try:
        text = read_text(args.input)
    except (OSError, UnicodeDecodeError) as error:
        print(f"Cannot read file '{args.input}': {error}", file=sys.stderr)
        return EXIT_ERROR
    try:
        result = translate(text)
    except TranslationError as error:
        print(error, file=sys.stderr)
        return EXIT_ERROR
    sys.stdout.write(result)
    return EXIT_OK


def use_utf8():
    """Вывод в UTF-8, чтобы русские строки не ломались в Windows."""
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


if __name__ == "__main__":
    use_utf8()
    sys.exit(main())
