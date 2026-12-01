"""Перевод текста на учебном конфигурационном языке в YAML (вариант 14).

Синтаксический разбор делает библиотека Lark (парсер LALR) по грамматике
из файла grammar.lark. Дерево разбора переводится в значения Python:
числа - в float, строки - в str, массивы - в list, словари - в dict.
Готовое значение превращает в текст YAML библиотека PyYAML.
"""

import copy
import pathlib

import yaml
from lark import Lark, Transformer
from lark.exceptions import (UnexpectedCharacters, UnexpectedInput,
                             VisitError)

GRAMMAR = pathlib.Path(__file__).resolve().parent / "grammar.lark"
PARSER = Lark(GRAMMAR.read_text(encoding="utf-8"), parser="lalr")
END_OF_FILE = "$END"
TERMINAL_NAMES = {
    "GLOBAL": "'global'",
    "NAME": "name",
    "NUMBER": "number",
    "STRING": "string",
    "CONSTANT": "constant",
    END_OF_FILE: "end of file",
}
UNCLOSED = {
    "/#": "comment '/#' is not closed with '#/'",
    '"': "string is not closed with '\"'",
}


class TranslationError(Exception):
    """Ошибка во входном тексте: синтаксическая или в константах."""


def error_at(token, message):
    """Ошибка с номером строки и столбца токена, где она найдена."""
    return TranslationError(
        f"Error at line {token.line}, column {token.column}: {message}")


class ConfigTransformer(Transformer):
    """Переводит дерево разбора в значения Python.

    Lark обходит дерево слева направо, поэтому константы попадают
    в словарь constants в порядке объявления. Константу можно
    использовать только после того, как она объявлена.
    """

    def __init__(self):
        """Создаёт пустую таблицу констант."""
        super().__init__()
        self.constants = {}

    def start(self, items):
        """Результат - значение после всех объявлений констант."""
        return items[-1]

    def global_decl(self, items):
        """global имя = значение: запоминает значение константы."""
        name, value = items[1], items[2]
        if name in self.constants:
            raise error_at(name, f"constant '{name}' is already declared")
        self.constants[str(name)] = value

    def number(self, items):
        """Число вида \\d*\\.\\d+ становится float."""
        return float(items[0])

    def string(self, items):
        """Строка без кавычек по краям."""
        return str(items[0])[1:-1]

    def constant(self, items):
        """$имя$: подставляет копию значения объявленной константы.

        Копия нужна, чтобы одна константа в нескольких местах не стала
        в YAML ссылкой (&id001 и *id001), а была выписана полностью.
        """
        token = items[0]
        name = token[1:-1]
        if name not in self.constants:
            raise error_at(token, f"constant '{name}' is not declared")
        return copy.deepcopy(self.constants[name])

    def array(self, items):
        """Массив становится списком."""
        return list(items)

    def pair(self, items):
        """Пара имя = значение внутри словаря."""
        return items[0], items[1]

    def table(self, items):
        """Словарь table([...]); одно имя дважды - ошибка."""
        result = {}
        for name, value in items:
            if name in result:
                raise error_at(name, f"key '{name}' is repeated")
            result[str(name)] = value
        return result


def describe_terminal(name):
    """Понятное название терминала грамматики для сообщения."""
    if name in TERMINAL_NAMES:
        return TERMINAL_NAMES[name]
    return f"'{PARSER.get_terminal(name).pattern.value}'"


def describe_expected(names):
    """Строка со всем, что могло стоять на месте ошибки."""
    shown = [describe_terminal(name) for name in names
             if name not in PARSER.ignore_tokens]
    return ", ".join(sorted(shown))


def unclosed_problem(error, text):
    """Сообщение о незакрытом комментарии или строке, иначе None."""
    if not isinstance(error, UnexpectedCharacters):
        return None
    for start, problem in UNCLOSED.items():
        if text.startswith(start, error.pos_in_stream):
            return problem
    return None


def unexpected(error):
    """Что встретилось на месте синтаксической ошибки."""
    if isinstance(error, UnexpectedCharacters):
        return f"unexpected character '{error.char}'"
    if error.token.type == END_OF_FILE:
        return "unexpected end of file"
    return f"unexpected '{error.token}'"


def syntax_message(error, text):
    """Текст синтаксической ошибки из исключения Lark."""
    place = f"Syntax error at line {error.line}, column {error.column}: "
    problem = unclosed_problem(error, text)
    if problem is not None:
        return place + problem
    expected = describe_expected(error.interactive_parser.accepts())
    return f"{place}{unexpected(error)}, expected: {expected}"


def parse(text):
    """Разбирает текст на учебном языке и возвращает значение Python."""
    try:
        tree = PARSER.parse(text)
    except UnexpectedInput as error:
        raise TranslationError(syntax_message(error, text)) from None
    try:
        return ConfigTransformer().transform(tree)
    except VisitError as error:
        raise error.orig_exc from None


def to_yaml(value):
    """Текст YAML для значения: ключи в том же порядке, что во входе."""
    return yaml.safe_dump(value, allow_unicode=True, sort_keys=False)


def translate(text):
    """Переводит текст на учебном языке в текст на языке YAML."""
    return to_yaml(parse(text))
