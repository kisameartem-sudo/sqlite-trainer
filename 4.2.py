import sqlite3
import re

DATASETS = [
    [
        (1, "Australian Grand Prix", 58, "completed"),
        (2, "Bahrain Grand Prix", 0, "scheduled"),
        (3, "Monaco Grand Prix", 78, "finished"),
        (4, "British Grand Prix", 52, "scheduled"),
        (5, "Italian Grand Prix", -3, None),
        (6, "Belgian Grand Prix", 44, "cancelled"),
        (7, "Japanese Grand Prix", 53, "completed"),
        (8, "Brazilian Grand Prix", None, "scheduled")
    ],
    [
        (101, "Grand Prix A", 1, "scheduled"),
        (99, "Grand Prix B", 0, "completed"),
        (105, "Grand Prix C", 67, None),
        (102, "Grand Prix D", None, "cancelled"),
        (103, "Grand Prix E", 30, "scheduled "),
        (106, "Grand Prix F", 30, "cancelled"),
        (104, "Grand Prix G", -1, "completed"),
        (107, "Grand Prix H", 2, "completed")
    ]
]

def check(reply):
    if not isinstance(reply, str) or not reply.strip():
        return False, "Введите SQL-запрос."

    sql = reply.strip()

    if len(sql) > 10000:
        return False, "SQL-запрос слишком длинный."

    if not re.match(
        r"(?is)^\s*(SELECT|WITH)\b", sql
    ):
        return False, "Используйте SELECT."

    for dataset in DATASETS:
        db = sqlite3.connect(":memory:")

        try:
            db.execute("""
                CREATE TABLE races (
                    race_id INTEGER PRIMARY KEY,
                    grand_prix TEXT NOT NULL,
                    laps INTEGER,
                    status TEXT
                )
            """)

            db.executemany("""
                INSERT INTO races
                (race_id, grand_prix, laps, status)
                VALUES (?, ?, ?, ?)
            """, dataset)

            db.commit()
            db.execute("PRAGMA query_only = ON")

            expected = sorted(
                [
                    (race_id, grand_prix)
                    for race_id, grand_prix, laps, status
                    in dataset
                    if (
                        laps is None
                        or laps <= 0
                        or status not in (
                            "scheduled",
                            "completed",
                            "cancelled"
                        )
                    )
                ],
                key=lambda row: row[0]
            )

            actual = db.execute(sql).fetchall()

            if actual != expected:
                return False, (
                    "Неверный результат. Проверьте, "
                    "что учитываются NULL, "
                    "неположительное число кругов "
                    "и недопустимые статусы. "
                    "Выведите race_id и grand_prix "
                    "по возрастанию race_id."
                )

        except sqlite3.Error as error:
            return False, "Ошибка SQLite: " + str(error)

        except Exception as error:
            return False, "Ошибка проверки: " + str(error)

        finally:
            db.close()

    return True, (
        "Верно! Все гонки с некорректными "
        "данными найдены."
    )
