"""Тесты программы целиком: ключ -i, вывод YAML, ошибки, коды завершения."""

import contextlib
import io
import pathlib
import subprocess
import sys
import tempfile
import unittest

import yaml

import main

ROOT = pathlib.Path(__file__).resolve().parent.parent
PROGRAM = ROOT / "src" / "main.py"
EXAMPLES = ROOT / "examples"
ERRORS = EXAMPLES / "errors"
EXIT_OK = 0
EXIT_ERROR = 1
EXIT_USAGE = 2
SHOP = {
    "name": "Книжная лавка",
    "currency": "RUB",
    "discount": 0.15,
    "categories": ["Фантастика", "Детективы", "Учебники"],
    "products": [
        {"title": "Солярис", "price": 549.9, "weight": 0.35,
         "tags": ["фантастика", "классика"]},
        {"title": "Python для начинающих", "price": 1290.0, "weight": 0.8,
         "tags": []},
    ],
    "delivery": {
        "courier": {"price": 299.0, "maxWeight": 25.5},
        "pickup": {"price": 0.0, "maxWeight": 10.0},
        "freeFrom": 3000.0,
    },
}
GREENHOUSE = {
    "greenhouse": "Теплица 1",
    "climate": {
        "day": {"temperature": [18.5, 27.0], "humidity": 0.65},
        "night": {"temperature": [15.0, 20.0], "humidity": 0.7},
    },
    "zones": [
        {"plant": "Томаты", "area": 12.5,
         "watering": {"times": ["06:00", "19:30"], "litersPerMeter": 2.5}},
        {"plant": "Огурцы", "area": 8.0,
         "watering": {"times": ["07:00", "13:00", "20:00"],
                      "litersPerMeter": 3.2}},
    ],
    "sensors": ["DHT22", "DS18B20", "soil1", "soil2"],
}
ERROR_MESSAGES = {
    "number_without_dot.conf":
        "Syntax error at line 4, column 12: unexpected character '8', "
        "expected: '({', 'table([', constant, number, string",
    "unclosed_table.conf":
        "Syntax error at line 4, column 28: unexpected end of file, "
        "expected: '])', name",
    "unclosed_comment.conf":
        "Syntax error at line 2, column 1: "
        "comment '/#' is not closed with '#/'",
    "undeclared_constant.conf":
        "Error at line 4, column 12: constant 'host' is not declared",
    "repeated_key.conf":
        "Error at line 4, column 5: key 'price' is repeated",
}


def start_program(*args):
    """Запускает src/main.py отдельной программой, вывод в UTF-8."""
    result = subprocess.run(
        [sys.executable, str(PROGRAM), *args],
        capture_output=True, cwd=ROOT, check=False)
    return (result.returncode, result.stdout.decode("utf-8"),
            result.stderr.decode("utf-8"))


class ExamplesTest(unittest.TestCase):
    """Два примера конфигураций из разных предметных областей."""

    def test_shop(self):
        """Интернет-магазин: YAML с теми же данными, что в файле."""
        code, output, errors = start_program("-i", "examples/shop.conf")
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(errors, "")
        self.assertEqual(yaml.safe_load(output), SHOP)
        self.assertIn("name: Книжная лавка", output)

    def test_greenhouse(self):
        """Умная теплица: YAML с теми же данными, что в файле."""
        code, output, errors = start_program(
            "--input", str(EXAMPLES / "greenhouse.conf"))
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(errors, "")
        self.assertEqual(yaml.safe_load(output), GREENHOUSE)


class ErrorsTest(unittest.TestCase):
    """Файлы с ошибками: сообщение в поток ошибок и код 1."""

    def test_error_examples(self):
        """Каждый пример из examples/errors даёт своё сообщение."""
        for name, message in ERROR_MESSAGES.items():
            with self.subTest(name=name):
                code, output, errors = start_program(
                    "-i", str(ERRORS / name))
                self.assertEqual(code, EXIT_ERROR)
                self.assertEqual(output, "")
                self.assertEqual(errors.strip(), message)

    def test_missing_file(self):
        """Входного файла нет."""
        code, output, errors = start_program("-i", "no_such_file.conf")
        self.assertEqual(code, EXIT_ERROR)
        self.assertEqual(output, "")
        self.assertIn("Cannot read file 'no_such_file.conf'", errors)

    def test_not_utf8(self):
        """Файл не в кодировке UTF-8."""
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "cp1251.conf"
            path.write_bytes('"Строка"'.encode("cp1251"))
            code, _, errors = start_program("-i", str(path))
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("Cannot read file", errors)

    def test_no_input_key(self):
        """Без ключа -i программа не запускается."""
        code, output, errors = start_program()
        self.assertEqual(code, EXIT_USAGE)
        self.assertEqual(output, "")
        self.assertIn("-i/--input", errors)

    def test_input_without_path(self):
        """Ключ -i без пути к файлу."""
        code, _, errors = start_program("-i")
        self.assertEqual(code, EXIT_USAGE)
        self.assertIn("expected one argument", errors)


class MainFunctionTest(unittest.TestCase):
    """Функция main без запуска отдельной программы."""

    def run_main(self, text):
        """Пишет текст во временный файл и вызывает main для него."""
        output, errors = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "input.conf"
            path.write_text(text, encoding="utf-8")
            with contextlib.redirect_stdout(output), \
                    contextlib.redirect_stderr(errors):
                code = main.main(["-i", str(path)])
        return code, output.getvalue(), errors.getvalue()

    def test_translation(self):
        """Правильный текст: YAML в стандартный вывод, код 0."""
        code, output, errors = self.run_main(
            "global a = 1.5\ntable([ x = $a$, y = ({ \"b\" }) ])")
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(output, "x: 1.5\ny:\n- b\n")
        self.assertEqual(errors, "")

    def test_syntax_error(self):
        """Ошибка: сообщение в поток ошибок, вывод пустой, код 1."""
        code, output, errors = self.run_main("table([ a = 1 ])")
        self.assertEqual(code, EXIT_ERROR)
        self.assertEqual(output, "")
        self.assertTrue(errors.startswith("Syntax error at line 1"))


if __name__ == "__main__":
    unittest.main()
