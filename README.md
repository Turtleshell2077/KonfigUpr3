# Транслятор учебного конфигурационного языка в YAML (вариант 14)

Домашняя работа по дисциплине «Конфигурационное управление», группа ИКБО-10-25, вариант 14.

## 1. Общее описание

Инструмент командной строки переводит текст с учебного конфигурационного языка в язык YAML.
Входной текст берётся из файла, путь к которому задаётся ключом командной строки `-i` (`--input`).
Готовый текст YAML печатается в стандартный вывод. Если во входном тексте есть ошибка, программа
печатает сообщение с номером строки и столбца и ничего не выводит в стандартный вывод.

Программа написана на Python. Для синтаксического разбора используется специализированный
инструмент — библиотека [Lark](https://github.com/lark-parser/lark) (парсер LALR). Грамматика языка
лежит в отдельном файле `src/grammar.lark`. Текст YAML из готовых значений делает библиотека PyYAML.

Как работает программа:

1. Lark по грамматике разбирает входной текст и строит дерево разбора. Комментарии и пробелы
   пропускаются ещё при разборе. Если текст не подходит под грамматику, Lark сообщает,
   где и что не так, а программа превращает это в понятное сообщение.
2. Класс `ConfigTransformer` (наследник `lark.Transformer`) обходит дерево слева направо
   и переводит его в значения Python: число → `float`, строка → `str`, массив → `list`,
   словарь → `dict`. По пути он запоминает константы `global` и подставляет их вместо `$имя$`.
3. Готовое значение превращается в текст YAML функцией `yaml.safe_dump`.

## 2. Описание функций и настроек

### Ключи командной строки

| Ключ | Обязательный | Что задаёт |
|---|---|---|
| `-i ПУТЬ`, `--input ПУТЬ` | да | Путь к входному файлу на учебном языке (кодировка UTF-8) |
| `-h`, `--help` | нет | Краткая справка |

Других настроек у программы нет.

### Синтаксис учебного языка

| Конструкция | Запись | Пример |
|---|---|---|
| Однострочный комментарий | `\|\|` до конца строки | `\|\| Это однострочный комментарий` |
| Многострочный комментарий | от `/#` до `#/` | `/# Это многострочный`<br>`комментарий #/` |
| Число | `\d*\.\d+` | `1.5`, `.5`, `100.0` |
| Строка | текст в двойных кавычках | `"Это строка"` |
| Массив | `({ значение, значение, ... })` | `({ 1.5, "a", ({ }) })` |
| Словарь | `table([ имя = значение, ... ])` | `table([ port = 8080.0, host = "localhost" ])` |
| Имя | `[a-zA-Z][a-zA-Z0-9]*` | `host`, `maxWeight`, `zone2` |
| Объявление константы | `global имя = значение` | `global port = 8080.0` |
| Вычисление константы | `$имя$` | `$port$` |

Значение — это число, строка, массив, словарь или `$имя$` (результат вычисления константы —
значение). Значения можно вкладывать друг в друга на любую глубину: массив в словаре, словарь
в массиве и так далее.

Как устроен входной файл: сначала объявления констант `global` (их может и не быть), затем одно
значение — сама конфигурация. Именно это значение попадает в YAML. Пробелы, переносы строк
и комментарии можно ставить между любыми частями текста.

Подробности, которые следуют из записи в задании:

- Число всегда пишется с точкой: `8080.0`, а не `8080`. Знака минус в записи `\d*\.\d+` нет,
  поэтому отрицательных чисел нет.
- Строка — любой текст между двумя двойными кавычками, без экранирования. Внутри строки знаки
  `||`, `/#` и `$имя$` — обычный текст.
- Комментарии `/# ... #/` не вкладываются друг в друга: комментарий заканчивается на первом `#/`.
- Элементы массива разделяются запятыми, запятая после последнего элемента — ошибка.
- В словаре после каждой пары стоит запятая, как в записи из задания. После последней пары
  запятую можно поставить или не ставить.
- Массив и словарь могут быть пустыми: `({ })`, `table([ ])`.
- `({`, `})`, `table([` и `])` пишутся слитно, без пробелов внутри.
- Константу можно использовать только после её объявления. Значение константы может
  использовать константы, объявленные раньше. Константа объявляется один раз.
- Объявления констант в YAML не попадают, на их место ничего не выводится.
- В одном словаре имя не может повторяться: в YAML ключи словаря должны быть разными.

### Как значения выглядят в YAML

| Учебный язык | YAML |
|---|---|
| `1.5`, `.5`, `100.0` | `1.5`, `0.5`, `100.0` |
| `"Это строка"` | `Это строка` (в кавычках, если без них YAML прочитал бы не строку, например `'1.5'`) |
| `({ 1.5, "a" })` | список с элементами `- 1.5` и `- a` |
| `({ })` | `[]` |
| `table([ a = 1.5 ])` | `a: 1.5` |
| `table([ ])` | `{}` |
| `$имя$` | полная копия значения константы |

Порядок ключей в YAML такой же, как во входном тексте. Если одна константа-словарь подставлена
в несколько мест, в YAML она выписывается в каждом месте полностью (без ссылок `&id001`/`*id001`).

### Сообщения об ошибках

Сообщения печатаются в поток ошибок (stderr), код завершения при ошибке — 1.

| Ошибка | Пример сообщения |
|---|---|
| Неожиданный символ | `Syntax error at line 1, column 9: unexpected character '5', expected: '])', name` |
| Неожиданная часть текста | `Syntax error at line 1, column 8: unexpected '2.5', expected: ',', '})'` |
| Текст закончился раньше времени | `Syntax error at line 4, column 28: unexpected end of file, expected: '])', name` |
| Не закрыт комментарий | `Syntax error at line 2, column 1: comment '/#' is not closed with '#/'` |
| Не закрыта строка | `Syntax error at line 1, column 13: string is not closed with '"'` |
| Константа не объявлена | `Error at line 4, column 12: constant 'host' is not declared` |
| Константа объявлена второй раз | `Error at line 2, column 8: constant 'a' is already declared` |
| Имя повторяется в словаре | `Error at line 4, column 5: key 'price' is repeated` |
| Файл не прочитан | `Cannot read file 'no_such_file.conf': [Errno 2] No such file or directory: 'no_such_file.conf'` |

Если не указать ключ `-i`, библиотека `argparse` печатает подсказку, код завершения — 2.

Коды завершения: 0 — всё хорошо, 1 — ошибка во входном файле или файл не прочитан, 2 — неверные
ключи командной строки.

### Функции

`src/grammar.lark` — грамматика языка для Lark: правила `start`, `global_decl`, `value`, `number`,
`string`, `constant`, `array`, `table`, `pair` и терминалы `GLOBAL`, `NAME`, `NUMBER`, `STRING`,
`CONSTANT`, `COMMENT`, `MULTILINE_COMMENT`.

`src/translator.py` — перевод текста в YAML:

| Функция / класс | Что делает |
|---|---|
| `TranslationError` | Исключение для любой ошибки во входном тексте |
| `error_at(token, message)` | Ошибка с номером строки и столбца токена |
| `ConfigTransformer` | Переводит дерево разбора в значения Python, хранит константы |
| `ConfigTransformer.global_decl` | Запоминает константу, второе объявление — ошибка |
| `ConfigTransformer.constant` | Подставляет копию значения константы вместо `$имя$` |
| `ConfigTransformer.number`, `string`, `array`, `pair`, `table` | Число, строка, список, пара, словарь |
| `describe_terminal(name)`, `describe_expected(names)` | Понятные названия того, что ожидалось на месте ошибки |
| `unclosed_problem(error, text)` | Сообщение о незакрытом комментарии или строке |
| `unexpected(error)` | Что встретилось на месте ошибки |
| `syntax_message(error, text)` | Полный текст синтаксической ошибки |
| `parse(text)` | Текст → значение Python |
| `to_yaml(value)` | Значение Python → текст YAML |
| `translate(text)` | Текст → текст YAML |

`src/main.py` — командная строка:

| Функция | Что делает |
|---|---|
| `parse_args(argv)` | Разбирает ключи командной строки |
| `read_text(path)` | Читает входной файл в UTF-8 |
| `main(argv)` | Читает файл, печатает YAML или сообщение об ошибке, возвращает код завершения |
| `use_utf8()` | Включает вывод в UTF-8, чтобы русский текст не ломался в Windows |

## 3. Сборка, запуск и тесты

Нужен Python 3.9 или новее и библиотеки Lark и PyYAML. Сборка не требуется.

```
pip install -r requirements.txt
```

Запуск на Windows (из папки проекта):

```
.\run.bat -i examples\shop.conf
```

Запуск на Linux/macOS: `sh run.sh -i examples/shop.conf`. Или напрямую: `python src/main.py -i examples/shop.conf`.

Сохранить YAML в файл можно перенаправлением вывода:

```
.\run.bat -i examples\shop.conf > shop.yaml
```

Тесты (из папки проекта):

```
python -m unittest -v
```

| Файл и класс тестов | Что проверяет |
|---|---|
| `tests/test_translator.py`, `NumberTest` | Числа `\d*\.\d+` и неправильные числа (`5`, `1.`, `-1.5`, ...) |
| `StringTest` | Строки: русские, пустые, со знаками комментариев внутри, незакрытые |
| `CommentTest` | Оба вида комментариев: до, после и внутри значений, незакрытый `/#` |
| `ArrayTest` | Массивы: пустые, вложенные, со словарями внутри, ошибки в запятых и скобках |
| `TableTest` | Словари: пары, запятая в конце, имена, вложенность на трёх уровнях, повтор имени |
| `ConstantTest` | `global` и `$имя$`: все типы значений, константа из константы, вложенность, ошибки |
| `SyntaxErrorTest` | Тексты сообщений: строка, столбец, что ожидалось |
| `YamlTest` | Вид YAML: все конструкции вместе, пустые значения, строки-«числа» остаются строками |
| `tests/test_main.py`, `ExamplesTest` | Оба примера конфигураций целиком |
| `ErrorsTest` | Примеры ошибок из `examples/errors`, нет файла, нет ключа `-i`, коды завершения |
| `MainFunctionTest` | Функция `main`: вывод в stdout и stderr |

## 4. Примеры использования

### Пример 1. Интернет-магазин книг

Файл `examples/shop.conf`:

```
|| Пример 1. Настройки интернет-магазина книг.
/#
Цены указаны в рублях, вес - в килограммах.
Числа в учебном языке всегда пишутся с точкой.
#/
global currency = "RUB"
global freeFrom = 3000.0
global courier = table([
    price = 299.0,
    maxWeight = 25.5,
])

table([
    name = "Книжная лавка",
    currency = $currency$,
    discount = .15,
    categories = ({ "Фантастика", "Детективы", "Учебники" }),
    products = ({
        table([
            title = "Солярис",
            price = 549.9,
            weight = 0.35,
            tags = ({ "фантастика", "классика" }),
        ]),
        table([
            title = "Python для начинающих",
            price = 1290.0,
            weight = 0.8,
            tags = ({ }),
        ])
    }),
    delivery = table([
        courier = $courier$,  || доставка курьером
        pickup = table([ price = 0.0, maxWeight = 10.0 ]),
        freeFrom = $freeFrom$,
    ]),
])
```

```
.\run.bat -i examples\shop.conf
```

```yaml
name: Книжная лавка
currency: RUB
discount: 0.15
categories:
- Фантастика
- Детективы
- Учебники
products:
- title: Солярис
  price: 549.9
  weight: 0.35
  tags:
  - фантастика
  - классика
- title: Python для начинающих
  price: 1290.0
  weight: 0.8
  tags: []
delivery:
  courier:
    price: 299.0
    maxWeight: 25.5
  pickup:
    price: 0.0
    maxWeight: 10.0
  freeFrom: 3000.0
```

### Пример 2. Умная теплица

Файл `examples/greenhouse.conf`:

```
|| Пример 2. Умная теплица: климат, зоны и полив.
global minTemp = 18.5
global maxTemp = 27.0
global dayClimate = table([
    temperature = ({ $minTemp$, $maxTemp$ }),
    humidity = .65,
])

/#
Две зоны с разными растениями.
Полив: время включения и литры на квадратный метр.
#/
table([
    greenhouse = "Теплица 1",
    climate = table([
        day = $dayClimate$,
        night = table([ temperature = ({ 15.0, 20.0 }), humidity = .7 ]),
    ]),
    zones = ({
        table([
            plant = "Томаты",
            area = 12.5,
            watering = table([
                times = ({ "06:00", "19:30" }),
                litersPerMeter = 2.5,
            ]),
        ]),
        table([
            plant = "Огурцы",
            area = 8.0,
            watering = table([
                times = ({ "07:00", "13:00", "20:00" }),
                litersPerMeter = 3.2,
            ]),
        ])
    }),
    sensors = ({ "DHT22", "DS18B20", "soil1", "soil2" }),
])
```

```
.\run.bat -i examples\greenhouse.conf
```

```yaml
greenhouse: Теплица 1
climate:
  day:
    temperature:
    - 18.5
    - 27.0
    humidity: 0.65
  night:
    temperature:
    - 15.0
    - 20.0
    humidity: 0.7
zones:
- plant: Томаты
  area: 12.5
  watering:
    times:
    - 06:00
    - '19:30'
    litersPerMeter: 2.5
- plant: Огурцы
  area: 8.0
  watering:
    times:
    - 07:00
    - '13:00'
    - '20:00'
    litersPerMeter: 3.2
sensors:
- DHT22
- DS18B20
- soil1
- soil2
```

Строки `'19:30'`, `'13:00'` и `'20:00'` PyYAML взял в кавычки: без них YAML 1.1 прочитал бы их как
числа в шестидесятеричной записи. `06:00` и `07:00` начинаются с нуля, числом не читаются,
поэтому остались без кавычек. После чтения YAML все пять значений — строки.

### Примеры ошибок

Файлы лежат в `examples/errors`.

```
.\run.bat -i examples\errors\number_without_dot.conf
Syntax error at line 4, column 12: unexpected character '8', expected: '({', 'table([', constant, number, string

.\run.bat -i examples\errors\unclosed_table.conf
Syntax error at line 4, column 28: unexpected end of file, expected: '])', name

.\run.bat -i examples\errors\unclosed_comment.conf
Syntax error at line 2, column 1: comment '/#' is not closed with '#/'

.\run.bat -i examples\errors\undeclared_constant.conf
Error at line 4, column 12: constant 'host' is not declared

.\run.bat -i examples\errors\repeated_key.conf
Error at line 4, column 5: key 'price' is repeated

.\run.bat -i no_such_file.conf
Cannot read file 'no_such_file.conf': [Errno 2] No such file or directory: 'no_such_file.conf'

.\run.bat
usage: main.py [-h] -i INPUT
main.py: error: the following arguments are required: -i/--input
```

## Структура репозитория

```
src/
  grammar.lark       грамматика учебного языка для Lark
  translator.py      разбор, константы, перевод в YAML, сообщения об ошибках
  main.py            командная строка
tests/
  test_translator.py тесты всех конструкций языка
  test_main.py       тесты программы целиком
examples/
  shop.conf          пример 1: интернет-магазин
  greenhouse.conf    пример 2: умная теплица
  errors/            файлы с ошибками
requirements.txt     библиотеки lark и PyYAML
run.bat, run.sh      запуск программы
```
