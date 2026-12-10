"""Introductory task: execute the same SELECT as the preview."""
import re
import sqlite3


def check(reply):
    if not isinstance(reply, str) or not reply.strip():
        return False, "Введите выражение 2 + 3."
    expr = reply.strip()
    if len(expr) > 100 or not re.fullmatch(r"(?:2\s*\+\s*3|\(\s*2\s*\+\s*3\s*\))", expr):
        return False, "Введите только выражение 2 + 3, без SELECT и точки с запятой."
    try:
        with sqlite3.connect(":memory:") as db:
            result = db.execute("SELECT " + expr + " AS result").fetchall()
        if result == [(5,)]:
            return True, "Верно! Результат равен 5. Скопируйте код подтверждения ниже."
        return False, "Ожидаемый результат — 5."
    except sqlite3.Error as exc:
        return False, "Ошибка SQLite: " + str(exc)
