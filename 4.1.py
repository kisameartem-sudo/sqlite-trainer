import sqlite3
import re

def check(reply):
    if not isinstance(reply, str) or not reply.strip():
        return False, "Введите SQL-запрос CREATE TABLE."

    sql = reply.strip()

    if len(sql) > 10000:
        return False, "Ответ слишком длинный."

    if not re.match(r"(?is)^CREATE\s+TABLE\b", sql):
        return False, "Ответ должен начинаться с CREATE TABLE."

    def new_db():
        db = sqlite3.connect(":memory:")
        db.execute(sql)
        return db

    try:
        # Проверяем структуру таблицы
        db = new_db()
        try:
            info = db.execute(
                "PRAGMA table_info(episodes)"
            ).fetchall()

            expected = {
                "episode_id": ("INTEGER", False, True),
                "season_num": ("INTEGER", True, False),
                "episode_num": ("INTEGER", True, False),
                "title": ("TEXT", True, False),
                "duration_min": ("INTEGER", True, False)
            }

            actual = {
                row[1].lower(): (
                    row[2].upper(),
                    bool(row[3]),
                    bool(row[5])
                )
                for row in info
            }

            if actual != expected:
                return False, (
                    "Проверьте названия и типы столбцов, "
                    "NOT NULL и PRIMARY KEY."
                )
        finally:
            db.close()

        # Проверяем ограничения на разных данных
        trials = [
            ("Продолжительность 1",
             (1, 1, 1, "Pilot", 1), True),
            ("Продолжительность 180",
             (2, 1, 2, "Second", 180), True),
            ("Обычный эпизод",
             (3, 2, 1, "Third", 45), True),
            ("Номер сезона 0",
             (4, 0, 1, "Test", 45), False),
            ("Отрицательный номер сезона",
             (5, -1, 1, "Test", 45), False),
            ("Номер эпизода 0",
             (6, 1, 0, "Test", 45), False),
            ("Отрицательный номер эпизода",
             (7, 1, -1, "Test", 45), False),
            ("Продолжительность 0",
             (8, 1, 1, "Test", 0), False),
            ("Продолжительность 181",
             (9, 1, 1, "Test", 181), False),
            ("NULL в названии",
             (10, 1, 1, None, 45), False),
            ("NULL в сезоне",
             (11, None, 1, "Test", 45), False),
            ("NULL в номере эпизода",
             (12, 1, None, "Test", 45), False),
            ("NULL в продолжительности",
             (13, 1, 1, "Test", None), False)
        ]

        for title, values, allowed in trials:
            db = new_db()
            try:
                try:
                    db.execute(
                        "INSERT INTO episodes "
                        "(episode_id, season_num, episode_num, "
                        "title, duration_min) "
                        "VALUES (?, ?, ?, ?, ?)",
                        values
                    )
                    succeeded = True
                except sqlite3.IntegrityError:
                    succeeded = False

                if succeeded != allowed:
                    return False, (
                        "Не пройдена проверка: " + title
                    )
            finally:
                db.close()

        # Отдельно проверяем значение DEFAULT
        db = new_db()
        try:
            db.execute(
                "INSERT INTO episodes "
                "(episode_id, season_num, episode_num, title) "
                "VALUES (20, 1, 3, 'Default test')"
            )

            value = db.execute(
                "SELECT duration_min FROM episodes "
                "WHERE episode_id = 20"
            ).fetchone()

            if value is None or value[0] != 45:
                return False, (
                    "DEFAULT для duration_min "
                    "должен быть равен 45."
                )
        finally:
            db.close()

        return True, (
            "Верно! CHECK, DEFAULT и NOT NULL "
            "работают корректно."
        )

    except sqlite3.Error as e:
        return False, "Ошибка SQLite: {}".format(e)

    except Exception as e:
        return False, "Ошибка проверки: {}".format(e)
