import sqlite3
import re

SCHEMA = """
CREATE TABLE players (
    player_id INTEGER PRIMARY KEY,
    nickname TEXT NOT NULL UNIQUE
);

CREATE TABLE items (
    item_id INTEGER PRIMARY KEY,
    item_code TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    max_stack INTEGER NOT NULL DEFAULT 64
);

CREATE TABLE inventories_draft (
    player_id INTEGER,
    item_id INTEGER,
    quantity INTEGER DEFAULT 1
);

INSERT INTO players VALUES
    (1, 'Steve'), (2, 'Alex'), (3, 'Robin');

INSERT INTO items VALUES
    (1, 'stone', 'Stone', 64),
    (2, 'stick', 'Stick', 64),
    (3, 'diamond', 'Diamond', 64);

INSERT INTO inventories_draft VALUES
    (1, 1, 10),
    (1, 1, 4),
    (2, 2, 0),
    (99, 2, 3),
    (2, 999, 5);
"""

def check(reply):
    if not isinstance(reply, str) or not reply.strip():
        return False, "Введите CREATE TABLE."

    sql = reply.strip()

    if len(sql) > 12000:
        return False, "SQL слишком длинный."

    if not re.match(r"(?is)^CREATE\s+TABLE\b", sql):
        return False, "Начните с CREATE TABLE."

    def fresh_db():
        db = sqlite3.connect(":memory:")
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(SCHEMA)
        db.execute(sql)
        return db

    try:
        # 1. Проверка структуры
        db = fresh_db()
        try:
            columns = {
                row[1].lower(): (
                    row[2].upper(),
                    row[3],
                    row[5]
                )
                for row in db.execute(
                    "PRAGMA table_info(inventories)"
                )
            }

            expected_names = {
                "player_id", "item_id", "quantity"
            }

            if set(columns) != expected_names:
                return False, (
                    "Проверьте три столбца inventories."
                )

            if any(
                columns[c][0] != "INTEGER"
                or columns[c][1] != 1
                for c in columns
            ):
                return False, (
                    "Все три столбца должны быть "
                    "INTEGER NOT NULL."
                )

            pk_columns = {
                c for c in columns
                if columns[c][2]
            }

            if pk_columns != {"player_id", "item_id"}:
                return False, (
                    "Нужен составной PRIMARY KEY "
                    "(player_id, item_id)."
                )

            # 2. Проверка внешних ключей
            fks = list(db.execute(
                "PRAGMA foreign_key_list(inventories)"
            ))

            constraints = {
                (
                    row[3].lower(),
                    row[2].lower(),
                    row[4].lower()
                ): row[6].upper()
                for row in fks
            }

            expected_fks = {
                ("player_id", "players", "player_id"):
                    "CASCADE",
                ("item_id", "items", "item_id"):
                    "RESTRICT"
            }

            if constraints != expected_fks:
                return False, (
                    "Проверьте FOREIGN KEY "
                    "и действия ON DELETE."
                )

            # 3. Проверка DEFAULT
            db.execute("""
                INSERT INTO inventories
                (player_id, item_id)
                VALUES (1, 1)
            """)

            quantity = db.execute("""
                SELECT quantity
                FROM inventories
                WHERE player_id = 1 AND item_id = 1
            """).fetchone()[0]

            if quantity != 1:
                return False, (
                    "DEFAULT quantity должен "
                    "быть равен 1."
                )
        finally:
            db.close()

        # 4. Допустимые и недопустимые значения
        cases = [
            ((1, 1, 1), True),
            ((1, 2, 64), True),
            ((2, 3, 10), True),
            ((2, 1, 0), False),
            ((2, 1, 65), False),
            ((2, 1, -3), False),
            ((2, 1, None), False),
            ((999, 1, 5), False),
            ((1, 999, 5), False),
            ((None, 1, 5), False),
            ((1, None, 5), False)
        ]

        for values, expected_ok in cases:
            db = fresh_db()
            try:
                try:
                    db.execute("""
                        INSERT INTO inventories
                        (player_id, item_id, quantity)
                        VALUES (?, ?, ?)
                    """, values)
                    succeeded = True
                except sqlite3.IntegrityError:
                    succeeded = False

                if succeeded != expected_ok:
                    return False, (
                        "Неверная обработка "
                        "значений {}.".format(values)
                    )
            finally:
                db.close()

        # 5. Проверка составного ключа
        db = fresh_db()
        try:
            db.execute("""
                INSERT INTO inventories
                (player_id, item_id, quantity)
                VALUES (1, 1, 5)
            """)

            try:
                db.execute("""
                    INSERT INTO inventories
                    (player_id, item_id, quantity)
                    VALUES (1, 1, 9)
                """)
                return False, (
                    "Повторная пара игрок-предмет "
                    "должна отклоняться."
                )
            except sqlite3.IntegrityError:
                pass

            # 6. Каскадное удаление игрока
            db.execute("""
                DELETE FROM players
                WHERE player_id = 1
            """)

            remaining = db.execute("""
                SELECT COUNT(*)
                FROM inventories
                WHERE player_id = 1
            """).fetchone()[0]

            if remaining != 0:
                return False, (
                    "Проверьте ON DELETE CASCADE."
                )
        finally:
            db.close()

        # 7. Запрет удаления используемого предмета
        db = fresh_db()
        try:
            db.execute("""
                INSERT INTO inventories
                (player_id, item_id, quantity)
                VALUES (2, 2, 5)
            """)

            try:
                db.execute("""
                    DELETE FROM items
                    WHERE item_id = 2
                """)
                return False, (
                    "Удаление используемого "
                    "предмета нужно запретить."
                )
            except sqlite3.IntegrityError:
                pass
        finally:
            db.close()

        return True, (
            "Верно! Таблица inventories "
            "защищена ограничениями."
        )

    except sqlite3.Error as error:
        return False, "Ошибка SQLite: {}".format(error)

    except Exception as error:
        return False, "Ошибка проверки: {}".format(error)
