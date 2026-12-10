import sqlite3
import re
SCHEMA = 'PRAGMA foreign_keys = ON;\nCREATE TABLE seasons (season_id INTEGER PRIMARY KEY, year INTEGER NOT NULL UNIQUE);\nCREATE TABLE teams (team_id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);\nCREATE TABLE drivers (driver_id INTEGER PRIMARY KEY, full_name TEXT NOT NULL, team_id INTEGER NOT NULL REFERENCES teams(team_id));\nCREATE TABLE races (race_id INTEGER PRIMARY KEY, season_id INTEGER NOT NULL REFERENCES seasons(season_id), circuit TEXT NOT NULL);\nCREATE TABLE results (result_id INTEGER PRIMARY KEY, race_id INTEGER NOT NULL REFERENCES races(race_id), season_id INTEGER NOT NULL REFERENCES seasons(season_id), driver_id INTEGER NOT NULL REFERENCES drivers(driver_id), position INTEGER NOT NULL CHECK(position > 0), points INTEGER NOT NULL CHECK(points >= 0), UNIQUE(race_id,driver_id));\nCREATE TABLE result_audit (audit_id INTEGER PRIMARY KEY AUTOINCREMENT, result_id INTEGER NOT NULL, old_points INTEGER NOT NULL, new_points INTEGER NOT NULL);\n'
SEEDS = ["INSERT INTO seasons VALUES (1,2024),(2,2025);\nINSERT INTO teams VALUES (1,'Ferrari'),(2,'McLaren'),(3,'Mercedes'),(4,'Williams');\nINSERT INTO drivers VALUES (1,'Charles Leclerc',1),(2,'Lando Norris',2),(3,'George Russell',3),(4,'Lewis Hamilton',1);\nINSERT INTO races VALUES (1,1,'Monaco'),(2,1,'Monza'),(3,2,'Silverstone');\nINSERT INTO results VALUES (1,1,1,1,1,25),(2,1,1,2,2,18),(3,1,1,3,3,15),(4,2,1,1,2,18),(5,2,1,2,1,25),(6,2,1,4,3,15),(7,3,2,1,1,25),(8,3,2,2,2,18),(9,3,2,3,3,15);", "INSERT INTO seasons VALUES (1,2024),(2,2025);\nINSERT INTO teams VALUES (1,'Ferrari'),(2,'McLaren'),(3,'Mercedes'),(4,'Williams');\nINSERT INTO drivers VALUES (1,'Charles Leclerc',1),(2,'Lando Norris',2),(3,'George Russell',3),(4,'Lewis Hamilton',1);\nINSERT INTO races VALUES (1,1,'Monaco'),(2,1,'Monza'),(3,2,'Silverstone'),(4,2,'Spa');\nINSERT INTO results VALUES (1,1,1,3,1,25),(2,1,1,2,2,18),(3,1,1,1,3,15),(4,2,1,3,2,18),(5,2,1,2,1,25),(6,2,1,4,3,15),(7,3,2,2,1,25),(8,3,2,1,2,18),(9,3,2,3,3,15),(10,4,2,4,1,25),(11,4,2,2,2,18);"]
REFERENCE = 'WITH totals AS (\n SELECT season_id, driver_id, SUM(points) AS total_points\n FROM results GROUP BY season_id, driver_id\n)\nSELECT season_id, driver_id, total_points,\n RANK() OVER (PARTITION BY season_id ORDER BY total_points DESC) AS place\nFROM totals ORDER BY season_id, place, driver_id;'
MODE = 'query'
TASK = {'id': '02.1', 'patterns': ['\\bRANK\\s*\\(\\s*\\)', '\\bOVER\\b']}

def _connect(seed):
    db = sqlite3.connect(':memory:')
    db.executescript(SCHEMA)
    db.executescript(seed)
    db.commit()
    return db

def _split(text):
    text = text.replace('\u00a0', ' ').replace('\u202f', ' ').strip()
    if text and not text.endswith(';'):
        text += ';'
    parts, fragment = [], ''
    for char in text:
        fragment += char
        if char == ';' and sqlite3.complete_statement(fragment):
            if fragment.strip():
                parts.append(fragment.strip())
            fragment = ''
    if fragment.strip():
        raise ValueError('Незавершённая команда SQL.')
    return parts

def _state(db):
    result = {}
    tables = [r[0] for r in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    for table in tables:
        columns = [r[1] for r in db.execute('PRAGMA table_info("' + table + '")')]
        rows = db.execute('SELECT * FROM "' + table + '"').fetchall()
        result[table] = sorted(rows, key=repr)
    return result

def _run(db, text, mode):
    parts = _split(text)
    if mode == 'query':
        if len(parts) != 1 or not re.match(r'(?is)^\s*(WITH|SELECT)\b', parts[0]):
            raise ValueError('Введите один запрос SELECT или WITH ... SELECT.')
        db.execute('PRAGMA query_only = ON')
        cur = db.execute(parts[0])
        return [col[0].lower() for col in cur.description], cur.fetchall()
    allowed = {'transaction': ('BEGIN','COMMIT','UPDATE','INSERT','DELETE','SAVEPOINT','ROLLBACK','RELEASE'),
               'index': ('CREATE',), 'trigger': ('CREATE',)}[mode]
    for part in parts:
        first = re.match(r'(?is)^\s*(\w+)\b',part)
        if not first or first.group(1).upper() not in allowed:
            raise ValueError('Недопустимый тип SQL-команды.')
        if mode == 'index' and not re.match(r'(?is)^\s*CREATE\s+(UNIQUE\s+)?INDEX\b',part):
            raise ValueError('Используйте CREATE INDEX.')
        if mode == 'trigger' and not re.match(r'(?is)^\s*CREATE\s+(TEMP\s+)?TRIGGER\b',part):
            raise ValueError('Используйте CREATE TRIGGER.')
        db.execute(part)
    if mode == 'transaction':
        words = [re.match(r'\s*(\w+)',p,re.I).group(1).upper() for p in parts]
        if 'BEGIN' not in words or 'COMMIT' not in words or db.in_transaction:
            raise ValueError('Необходимо завершить транзакцию BEGIN ... COMMIT.')
        if TASK.get('needs_savepoint') and ('SAVEPOINT' not in words or 'ROLLBACK' not in words):
            raise ValueError('Требуется SAVEPOINT и ROLLBACK TO.')
    if mode == 'index' and len(parts) != 1:
        raise ValueError('Создайте один индекс.')
    if mode == 'trigger' and len(parts) != TASK['trigger_count']:
        raise ValueError('Неверное количество триггеров.')

def _index_properties(db):
    table = TASK['index_table']; name = TASK['index_name']
    found = [r for r in db.execute('PRAGMA index_list("'+table+'")') if r[1]==name]
    if len(found)!=1: return None
    idx = found[0]
    cols = [r[2] for r in db.execute('PRAGMA index_info("'+name+'")')]
    sqlrow=db.execute("SELECT sql FROM sqlite_master WHERE type='index' AND name=?",(name,)).fetchone()
    sql=(sqlrow[0] or '') if sqlrow else ''
    partial_correct=True
    if TASK.get('partial'):
        partial_correct=bool(re.search(r"(?is)\bWHERE\s+\(?\s*status\s*=\s*'open'\s*\)?\s*$", sql))
    return (cols, bool(idx[2]), bool(idx[4]), partial_correct)

def _trigger_probe(db):
    if TASK['id']=='05.1':
        db.execute("INSERT INTO trades VALUES (52,1,2,1,2)")
        db.execute("INSERT INTO trades VALUES (53,2,1,5,1)")
        db.execute("UPDATE trades SET quantity=4 WHERE trade_id=52")
    elif TASK['id']=='05.2':
        db.execute("INSERT INTO alliances VALUES (7,3,305)")
        db.execute("DELETE FROM alliances WHERE character_id=1 AND house_id=2")
        db.execute("UPDATE alliances SET joined_year=310 WHERE character_id=7 AND house_id=3")
    else:
        db.execute("UPDATE results SET points=points+2 WHERE result_id=1")
        db.execute("UPDATE results SET points=points WHERE result_id=2")
        db.execute("UPDATE results SET position=position+1 WHERE result_id=3")

def _check_full(reply):
    if not isinstance(reply,str) or not reply.strip():
        return False,'Введите SQL-код.'
    if re.search(r'___\d+___', reply):
        return False, 'Замените все пропуски ___1___, ___2___ и т. д. в готовом SQL-коде.'
    if len(reply)>16000:
        return False,'Слишком длинный ответ.'
    try:
        for required in TASK.get('patterns',[]):
            if not re.search(required,reply,flags=re.I):
                return False,'Используйте конструкцию, указанную в условии задания.'
        for seed in SEEDS:
            a=_connect(seed); b=_connect(seed)
            try:
                reference_result=_run(a,REFERENCE,MODE)
                actual_result=_run(b,reply,MODE)
                if MODE=='query':
                    if reference_result!=actual_result:
                        return False,'Проверьте столбцы, значения и порядок строк.'
                elif MODE=='index':
                    if _index_properties(a)!=_index_properties(b):
                        return False,'Проверьте имя, порядок столбцов, UNIQUE и WHERE у индекса.'
                    if _state(a)!=_state(b):
                        return False,'Нельзя изменять исходные данные.'
                elif MODE=='trigger':
                    expected_count=a.execute("SELECT count(*) FROM sqlite_master WHERE type='trigger'").fetchone()[0]
                    actual_count=b.execute("SELECT count(*) FROM sqlite_master WHERE type='trigger'").fetchone()[0]
                    if actual_count!=expected_count:
                        return False,'Проверьте количество триггеров.'
                    _trigger_probe(a);_trigger_probe(b)
                    if _state(a)!=_state(b):
                        return False,'Проверьте события триггера и значения NEW/OLD.'
                elif _state(a)!=_state(b):
                    return False,'Проверьте итоговое состояние всех таблиц.'
                if b.execute('PRAGMA foreign_key_check').fetchall():
                    return False,'Нарушена ссылочная целостность.'
            finally:
                a.close();b.close()
        return True,'Верно! Решение прошло проверки на двух наборах данных.'
    except (sqlite3.Error,ValueError) as e:
        return False,'Ошибка SQLite/условий: '+str(e)
    except Exception as e:
        return False,'Ошибка проверки: '+str(e)

# Проверка только содержимого пропусков. Полный SQL студент не вводит.
TEMPLATE_SQL = 'WITH totals AS (\n SELECT season_id, driver_id, SUM(points) AS total_points\n FROM results GROUP BY season_id, driver_id\n)\nSELECT season_id, driver_id, total_points,\n RANK() OVER (___1___) AS place\nFROM totals ORDER BY season_id, place, driver_id;'
GAP_COUNT = 1

def check(reply):
    if not isinstance(reply, str) or not reply.strip():
        return False, 'Введите SQL-фрагмент для пропуска.'
    if len(reply) > 12000:
        return False, 'Слишком длинный ответ.'
    reply = reply.replace('\u00a0', ' ').replace('\u202f', ' ').strip()
    if re.search(r'___\d+___', reply):
        return False, 'Введите содержимое пропусков без маркеров ___1___ и т. д.'
    parts = re.split(r'(?m)^\s*===\s*$', reply)
    if len(parts) != GAP_COUNT or any(not part.strip() for part in parts):
        if GAP_COUNT == 1:
            return False, 'Введите только код одного пропуска (без полного шаблона).'
        return False, ('Ожидаются ' + str(GAP_COUNT) +
                       ' SQL-фрагмента, разделённые отдельной строкой ===.')
    full_sql = TEMPLATE_SQL
    for i, fragment in enumerate(parts, 1):
        full_sql = full_sql.replace('___' + str(i) + '___', fragment.strip())
    return _check_full(full_sql)
