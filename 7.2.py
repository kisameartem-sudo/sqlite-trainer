import sqlite3
import re

BASE_SQL = """
CREATE TABLE houses (
    house_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    motto TEXT,
    region TEXT NOT NULL
);

CREATE TABLE characters (
    character_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    house_id INTEGER
        REFERENCES houses(house_id)
        ON DELETE SET NULL
);

INSERT INTO houses VALUES
    (1, 'Старки', 'Зима близко', 'Север'),
    (2, 'Ланнистеры', 'Услышь мой рёв',
        'Западные земли'),
    (3, 'Таргариены', 'Пламя и кровь',
        'Драконий Камень'),
    (4, 'Грейджои', 'Мы не сеем',
        'Железные острова');

INSERT INTO characters VALUES
    (1, 'Арья Старк', 1),
    (2, 'Санса Старк', 1),
    (3, 'Тирион Ланнистер', 2),
    (4, 'Дейенерис Таргариен', 3),
    (5, 'Джон Сноу', NULL),
    (6, 'Теон Грейджой', 4);
"""

# Допустимые варианты написания
HOUSE_NAME_VARIANTS = {
    'Тиррелы',
    'Тиреллы',
    'Тирреллы'
}

CHARACTER_NAME_VARIANTS = {
    'Маргери Тиррел',
    'Маргери Тирелл',
    'Маргери Тиррелл'
}


def split_sql(sql):
    # Заменяем неразрывные пробелы
    sql = sql.replace('\u00a0', ' ')
    sql = sql.replace('\u202f', ' ')
    sql = sql.strip()

    if sql and not sql.endswith(';'):
        sql += ';'

    statements = []
    buffer = ''

    for ch in sql:
        buffer += ch

        if ch == ';' and sqlite3.complete_statement(buffer):
            statements.append(buffer.strip())
            buffer = ''

    if buffer.strip():
        raise ValueError(
            'Проверьте завершение SQL-команд и кавычки.'
        )

    return statements


def create_db(extra=False):
    db = sqlite3.connect(':memory:')
    db.execute('PRAGMA foreign_keys = ON')
    db.executescript(BASE_SQL)

    if extra:
        db.execute("""
            INSERT INTO houses VALUES
            (20, 'Новый дом', 'Девиз', 'Север')
        """)

    return db


def get_state(db):
    houses = db.execute("""
        SELECT house_id, name, motto, region
        FROM houses
        ORDER BY house_id
    """).fetchall()

    # Нормализация имени дома и девиза
    houses = [
        (
            house_id,
            'Тиреллы'
            if house_id == 5
            and name in HOUSE_NAME_VARIANTS
            else name,
            motto.replace('—', '-').replace('–', '-')
            if motto is not None else None,
            region
        )
        for house_id, name, motto, region in houses
    ]

    characters = db.execute("""
        SELECT character_id, full_name, house_id
        FROM characters
        ORDER BY character_id
    """).fetchall()

    # Нормализация фамилии Маргери
    characters = [
        (
            character_id,
            'Маргери Тирелл'
            if character_id == 7
            and full_name in CHARACTER_NAME_VARIANTS
            else full_name,
            house_id
        )
        for character_id, full_name, house_id
        in characters
    ]

    return houses, characters


def check(reply):
    if not isinstance(reply, str) or not reply.strip():
        return False, 'Введите две SQL-команды INSERT.'

    if len(reply) > 10000:
        return False, 'Слишком длинный ответ.'

    try:
        statements = split_sql(reply)

        if len(statements) != 2:
            return False, (
                'Нужны две команды INSERT: '
                'для houses и characters.'
            )

        for statement in statements:
            if not re.match(
                r'(?is)^INSERT\s+INTO\b',
                statement
            ):
                return False, (
                    'Используйте только команды INSERT INTO.'
                )

        # Проверяем на двух наборах данных
        for extra in (False, True):
            actual_db = create_db(extra)
            expected_db = create_db(extra)

            try:
                # Эталонные изменения
                expected_db.execute("""
                    INSERT INTO houses
                    (house_id, name, motto, region)
                    VALUES (
                        5,
                        'Тиррелы',
                        'Вырастая — крепнем',
                        'Простор'
                    )
                """)

                expected_db.execute("""
                    INSERT INTO characters
                    (character_id, full_name, house_id)
                    VALUES
                        (7, 'Маргери Тиррел', 5),
                        (8, 'Бриенна Тарт', NULL)
                """)

                # Выполняем ответ студента
                for statement in statements:
                    actual_db.execute(statement)

                # Сравниваем итоговые данные
                if get_state(actual_db) != get_state(expected_db):
                    return False, (
                        'Проверьте значения и количество '
                        'добавленных записей.'
                    )

                # Проверяем внешние ключи
                violations = actual_db.execute(
                    'PRAGMA foreign_key_check'
                ).fetchall()

                if violations:
                    return False, (
                        'Нарушена ссылочная целостность.'
                    )

            finally:
                actual_db.close()
                expected_db.close()

        return True, (
            'Верно! Дом и персонажи '
            'добавлены корректно.'
        )

    except (ValueError, sqlite3.Error) as error:
        return False, (
            'Ошибка SQLite/проверки: {}'.format(error)
        )
