"""Тесты транслятора: все конструкции языка, их вложенность и ошибки."""

import unittest

import yaml

from translator import TranslationError, parse, to_yaml, translate

VALUE_START = "'({', 'table([', constant, number, string"
FILE_START = "'({', 'global', 'table([', constant, number, string"


class TranslatorTestCase(unittest.TestCase):
    """Общие проверки для всех тестов транслятора."""

    def assert_values(self, cases):
        """Каждый текст из словаря разбирается в своё значение."""
        for text, value in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse(text), value)

    def assert_errors(self, texts):
        """Каждый текст из списка вызывает ошибку трансляции."""
        for text in texts:
            with self.subTest(text=text):
                with self.assertRaises(TranslationError):
                    parse(text)

    def assert_message(self, text, message):
        """Текст вызывает ошибку именно с таким сообщением."""
        with self.assertRaises(TranslationError) as caught:
            parse(text)
        self.assertEqual(str(caught.exception), message)


class NumberTest(TranslatorTestCase):
    """Числа вида \\d*\\.\\d+."""

    def test_numbers(self):
        """Число с целой частью, без неё и с нулями."""
        self.assert_values({
            "1.5": 1.5, ".5": 0.5, "0.25": 0.25,
            "100.0": 100.0, "007.10": 7.1, "\n  3.75  \n": 3.75,
        })

    def test_wrong_numbers(self):
        """Целое, без цифр после точки, со знаком, с запятой, с e."""
        self.assert_errors(["5", "1.", "-1.5", "+1.5", "1,5",
                            "1.5.5", "1.5e3", ". 5"])

    def test_integer_message(self):
        """Целое число не подходит: в числе обязательна точка."""
        self.assert_message(
            "8080",
            "Syntax error at line 1, column 1: unexpected character '8', "
            f"expected: {FILE_START}")


class StringTest(TranslatorTestCase):
    """Строки в двойных кавычках."""

    def test_strings(self):
        """Обычная, русская, пустая строка и строка с пробелами."""
        self.assert_values({
            '"text"': "text",
            '"Это строка"': "Это строка",
            '""': "",
            '"  a  b  "': "  a  b  ",
        })

    def test_special_characters(self):
        """Знаки комментариев, $имя$ и скобки в строке - это просто текст."""
        self.assert_values({
            '"a || b"': "a || b",
            '"/# not a comment #/"': "/# not a comment #/",
            '"$name$"': "$name$",
            '"table([ ({ })"': "table([ ({ })",
            '"1.5"': "1.5",
        })

    def test_unclosed_string(self):
        """Строка без закрывающей кавычки."""
        self.assert_message(
            'table([ a = "text ])',
            "Syntax error at line 1, column 13: "
            "string is not closed with '\"'")

    def test_single_quotes(self):
        """Строка в одинарных кавычках не подходит."""
        self.assert_errors(["'text'"])


class CommentTest(TranslatorTestCase):
    """Однострочные || и многострочные /# ... #/ комментарии."""

    def test_single_line(self):
        """Комментарий до, после значения и в конце файла без \\n."""
        self.assert_values({
            "|| comment\n1.5": 1.5,
            "1.5 || comment": 1.5,
            "|| first\n|| second\n.5\n|| last": 0.5,
            "|| Это однострочный комментарий\n2.5": 2.5,
        })

    def test_multi_line(self):
        """Многострочный комментарий на одной и на нескольких строках."""
        self.assert_values({
            "/# comment #/ 1.5": 1.5,
            "/#\nЭто многострочный\nкомментарий\n#/\n1.5": 1.5,
            "1.5 /# end #/": 1.5,
            "/# || \" table([ #/ 1.5": 1.5,
            "/##/ 1.5": 1.5,
        })

    def test_comments_inside_values(self):
        """Комментарии между элементами массива и словаря."""
        text = """table([ || start
            a = 1.5, /# between
            pairs #/ b = ({ .5, || inside array
            /# x #/ 2.5 }),
        ])"""
        self.assertEqual(parse(text), {"a": 1.5, "b": [0.5, 2.5]})

    def test_unclosed_comment(self):
        """Многострочный комментарий без #/."""
        self.assert_message(
            "1.5\n/# no end\n",
            "Syntax error at line 2, column 1: "
            "comment '/#' is not closed with '#/'")

    def test_only_comments(self):
        """Файл из одних комментариев - нет значения."""
        self.assert_errors(["|| only comment", "/# only #/", ""])


class ArrayTest(TranslatorTestCase):
    """Массивы ({ значение, значение, ... })."""

    def test_arrays(self):
        """Пустой массив, один элемент, несколько, разные типы."""
        self.assert_values({
            "({ })": [],
            "({})": [],
            "({ 1.5 })": [1.5],
            "({ 1.5, 2.5, 3.5 })": [1.5, 2.5, 3.5],
            '({ 1.5, "a", ({ }), table([ ]) })': [1.5, "a", [], {}],
            "({\n  .5,\n  .25\n})": [0.5, 0.25],
        })

    def test_nested_arrays(self):
        """Массив в массиве и словари в массиве."""
        self.assert_values({
            "({ ({ 1.5 }), ({ }) })": [[1.5], []],
            "({ ({ ({ .5 }) }) })": [[[0.5]]],
            "({ table([ a = 1.5 ]), table([ b = ({ 2.5 }) ]) })":
                [{"a": 1.5}, {"b": [2.5]}],
        })

    def test_wrong_arrays(self):
        """Лишняя или пропущенная запятая, нет скобки, пробел в ({."""
        self.assert_errors(["({ 1.5, })", "({ , })", "({ 1.5 2.5 })",
                            "({ 1.5", "( { 1.5 })", "({ 1.5 } )",
                            "[1.5]", "({ 1.5; 2.5 })"])

    def test_missing_comma_message(self):
        """Сообщение показывает место ошибки и что ожидалось."""
        self.assert_message(
            "({ 1.5 2.5 })",
            "Syntax error at line 1, column 8: unexpected '2.5', "
            "expected: ',', '})'")


class TableTest(TranslatorTestCase):
    """Словари table([ имя = значение, ... ])."""

    def test_tables(self):
        """Пустой словарь, пары с запятой в конце и без неё."""
        self.assert_values({
            "table([ ])": {},
            "table([])": {},
            "table([ a = 1.5 ])": {"a": 1.5},
            "table([ a = 1.5, ])": {"a": 1.5},
            'table([\n  a = 1.5,\n  b = "x",\n])': {"a": 1.5, "b": "x"},
            'table([ a = 1.5, b = "x" ])': {"a": 1.5, "b": "x"},
        })

    def test_names(self):
        """Имена [a-zA-Z][a-zA-Z0-9]*, в том числе table и global."""
        self.assert_values({
            "table([ a = .5 ])": {"a": 0.5},
            "table([ Z = .5 ])": {"Z": 0.5},
            "table([ abc123XYZ = .5 ])": {"abc123XYZ": 0.5},
            "table([ table = .5 ])": {"table": 0.5},
            "table([ global = .5 ])": {"global": 0.5},
        })

    def test_wrong_names(self):
        """Имя с цифры, с подчёркиванием, с дефисом, в кавычках."""
        self.assert_errors([
            "table([ 1a = .5 ])", "table([ a_b = .5 ])",
            "table([ a-b = .5 ])", 'table([ "a" = .5 ])',
            "table([ _a = .5 ])", "table([ имя = .5 ])",
        ])

    def test_nested_tables(self):
        """Словарь в словаре и массив в словаре на трёх уровнях."""
        text = """table([
            server = table([
                limits = table([ cpu = .5, memory = 2.0 ]),
                hosts = ({ "a", "b" }),
            ]),
            list = ({ table([ x = 1.5 ]), ({ table([ ]) }) }),
        ])"""
        self.assertEqual(parse(text), {
            "server": {
                "limits": {"cpu": 0.5, "memory": 2.0},
                "hosts": ["a", "b"],
            },
            "list": [{"x": 1.5}, [{}]],
        })

    def test_key_order(self):
        """Порядок ключей в YAML такой же, как во входном тексте."""
        self.assertEqual(translate("table([ b = .5, a = .5, c = .5 ])"),
                         "b: 0.5\na: 0.5\nc: 0.5\n")

    def test_wrong_tables(self):
        """Нет =, нет запятой, две запятые, пробел в table([, нет ])."""
        self.assert_errors([
            "table([ a 1.5 ])", "table([ a = 1.5 b = 2.5 ])",
            "table([ a = 1.5,, ])", "table([ , ])", "table ([ a = .5 ])",
            "table([ a = .5 ] )", "table([ a = .5", "table([ a = ])",
            "Table([ a = .5 ])", "table([ a: .5 ])",
        ])

    def test_repeated_key(self):
        """Одно имя дважды в одном словаре - ошибка с местом."""
        self.assert_message(
            "table([\n  a = 1.5,\n  a = 2.5,\n])",
            "Error at line 3, column 3: key 'a' is repeated")

    def test_same_key_in_different_tables(self):
        """Одинаковые имена в разных словарях - не ошибка."""
        self.assertEqual(
            parse("table([ a = table([ a = .5 ]), b = table([ a = .5 ]) ])"),
            {"a": {"a": 0.5}, "b": {"a": 0.5}})

    def test_unclosed_table_message(self):
        """Файл закончился внутри словаря."""
        self.assert_message(
            "table([\n  a = 1.5,\n",
            "Syntax error at line 2, column 10: unexpected end of file, "
            "expected: '])', name")


class ConstantTest(TranslatorTestCase):
    """global имя = значение и подстановка $имя$."""

    def test_constants(self):
        """Константа каждого типа, подставленная в словарь."""
        self.assert_values({
            "global a = 1.5 table([ x = $a$ ])": {"x": 1.5},
            'global a = "s" table([ x = $a$ ])': {"x": "s"},
            "global a = ({ .5 }) table([ x = $a$ ])": {"x": [0.5]},
            "global a = table([ b = .5 ]) table([ x = $a$ ])":
                {"x": {"b": 0.5}},
        })

    def test_constant_as_whole_value(self):
        """Результат вычисления константы - значение, в том числе весь файл."""
        self.assert_values({
            "global a = 1.5 $a$": 1.5,
            "global a = table([ b = .5 ]) $a$": {"b": 0.5},
        })

    def test_constant_from_constant(self):
        """Значение константы может использовать другие константы."""
        text = """global a = 1.5
        global b = ({ $a$, 2.5 })
        global c = table([ list = $b$, first = $a$ ])
        table([ result = $c$ ])"""
        self.assertEqual(parse(text), {
            "result": {"list": [1.5, 2.5], "first": 1.5}})

    def test_constant_in_nested_values(self):
        """Подстановка глубоко внутри массивов и словарей."""
        text = """global x = .5
        table([ a = ({ table([ b = ({ $x$, ({ $x$ }) }) ]) }) ])"""
        self.assertEqual(parse(text), {"a": [{"b": [0.5, [0.5]]}]})

    def test_constant_names(self):
        """Имя константы с цифрами и большими буквами."""
        self.assert_values({"global aB12 = .5 $aB12$": 0.5,
                            "global global = .5 $global$": 0.5})

    def test_constants_are_not_in_output(self):
        """Объявления констант не попадают в YAML."""
        self.assertEqual(translate("global a = 1.5\ntable([ b = 2.5 ])"),
                         "b: 2.5\n")

    def test_same_constant_twice(self):
        """Константа в двух местах выписана полностью, без ссылок YAML."""
        text = """global point = table([ x = 1.5, y = 2.5 ])
        table([ first = $point$, second = $point$ ])"""
        output = translate(text)
        self.assertNotIn("&", output)
        self.assertNotIn("*", output)
        self.assertEqual(yaml.safe_load(output), {
            "first": {"x": 1.5, "y": 2.5},
            "second": {"x": 1.5, "y": 2.5}})

    def test_not_declared(self):
        """Константа не объявлена - ошибка с местом подстановки."""
        self.assert_message(
            "global a = .5\ntable([ x = $b$ ])",
            "Error at line 2, column 13: constant 'b' is not declared")

    def test_used_before_declaration(self):
        """Константу нельзя использовать раньше объявления и в себе."""
        self.assert_errors(["global a = $b$ global b = .5 $a$",
                            "global a = $a$ $a$"])

    def test_declared_twice(self):
        """Повторное объявление константы - ошибка."""
        self.assert_message(
            "global a = 1.5\nglobal a = 2.5\n$a$",
            "Error at line 2, column 8: constant 'a' is already declared")

    def test_wrong_constants(self):
        """Ошибки синтаксиса в объявлении и в подстановке."""
        self.assert_errors([
            "globala = .5 $a$", "global 1a = .5 .5", "global a .5 .5",
            "global a = .5", "global = .5 .5", "global a = 1.5 $ a $",
            "global a = 1.5 $a", "global a = 1.5 a",
            "table([ global a = .5 ]) .5", ".5 global a = .5",
            "global a = 1.5 $1a$", "GLOBAL a = .5 .5",
        ])

    def test_declaration_after_value(self):
        """Объявление после значения - синтаксическая ошибка."""
        self.assert_message(
            "1.5\nglobal a = .5",
            "Syntax error at line 2, column 1: unexpected 'global', "
            "expected: end of file")


class SyntaxErrorTest(TranslatorTestCase):
    """Общие правила сообщений о синтаксических ошибках."""

    def test_empty_text(self):
        """Пустой файл: значение не найдено."""
        self.assert_message(
            "",
            "Syntax error at line 1, column 1: unexpected end of file, "
            f"expected: {FILE_START}")

    def test_two_values(self):
        """В файле только одно значение."""
        self.assert_message(
            "1.5 2.5",
            "Syntax error at line 1, column 5: unexpected '2.5', "
            "expected: end of file")

    def test_wrong_value(self):
        """Имя на месте значения."""
        self.assert_message(
            "table([ a = b ])",
            "Syntax error at line 1, column 13: unexpected 'b', "
            f"expected: {VALUE_START}")

    def test_line_and_column(self):
        """Номер строки и столбца считается с учётом комментариев."""
        text = "|| comment\n/# long\ncomment #/\ntable([\n    a = 5\n])"
        self.assert_message(
            text,
            "Syntax error at line 5, column 9: unexpected character '5', "
            f"expected: {VALUE_START}")


class YamlTest(unittest.TestCase):
    """Вывод на языке YAML."""

    def test_all_constructs(self):
        """Все конструкции вместе в одном тексте."""
        text = """|| Пример из всех конструкций
        /#
        Константы и вложенные значения
        #/
        global name = "Сервер"
        table([
            title = $name$,
            version = 2.10,
            ports = ({ 80.0, 443.0 }),
            options = table([ debug = ({ }), ratio = .75 ]),
        ])"""
        self.assertEqual(translate(text), (
            "title: Сервер\n"
            "version: 2.1\n"
            "ports:\n"
            "- 80.0\n"
            "- 443.0\n"
            "options:\n"
            "  debug: []\n"
            "  ratio: 0.75\n"))

    def test_empty_values(self):
        """Пустые массив и словарь в YAML."""
        self.assertEqual(to_yaml({"a": [], "b": {}}), "a: []\nb: {}\n")

    def test_strings_stay_strings(self):
        """Строки, похожие на числа и логические значения, остаются строками."""
        text = ('table([ a = "1.5", b = "yes", c = "null", d = "", '
                'e = "a: b", f = "- x", g = "#x" ])')
        self.assertEqual(yaml.safe_load(translate(text)), parse(text))

    def test_names_like_yaml_words(self):
        """Имена yes, no, null, on остаются строками-ключами в YAML."""
        text = "table([ yes = .5, no = .5, null = .5, on = .5 ])"
        self.assertEqual(yaml.safe_load(translate(text)),
                         {"yes": 0.5, "no": 0.5, "null": 0.5, "on": 0.5})

    def test_round_trip(self):
        """YAML читается обратно в то же значение."""
        text = """table([
            a = ({ 1.5, "два", ({ table([ b = .25 ]) }) }),
            c = table([ d = table([ ]), e = ({ }) ]),
        ])"""
        self.assertEqual(yaml.safe_load(translate(text)), parse(text))


if __name__ == "__main__":
    unittest.main()
