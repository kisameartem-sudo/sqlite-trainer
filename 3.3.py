import sqlite3
import re
SCHEMA = "PRAGMA foreign_keys = ON;\nCREATE TABLE episodes (episode_id INTEGER PRIMARY KEY, season_num INTEGER NOT NULL, episode_num INTEGER NOT NULL, title TEXT NOT NULL, duration_min INTEGER NOT NULL CHECK(duration_min > 0), UNIQUE(season_num, episode_num));\nCREATE TABLE investigations (investigation_id INTEGER PRIMARY KEY, title TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('open','paused','closed')));\nCREATE TABLE events (event_id INTEGER PRIMARY KEY, investigation_id INTEGER NOT NULL REFERENCES investigations(investigation_id), title TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('open','closed')), occurred_at TEXT NOT NULL);\n"
SEEDS = ["INSERT INTO episodes VALUES (1,1,1,'Исчезновение',48),(2,1,2,'Глава о странностях',55),(3,1,3,'Лес',47),(4,2,1,'Возвращение',51),(5,2,2,'Тень',60);\nINSERT INTO investigations VALUES (1,'Исчезновение Уилла','open'),(2,'Сигналы в лесу','paused');\nINSERT INTO events VALUES (1,1,'Первый сигнал','open','2025-01-01'),(2,1,'Следы','closed','2025-01-03'),(3,2,'Новый сигнал','open','2025-01-04');", "INSERT INTO episodes VALUES (1,1,1,'Исчезновение',50),(2,1,2,'Ночная встреча',45),(3,1,3,'Лес',61),(4,2,1,'Возвращение',42),(5,2,2,'Тень',66),(6,2,3,'Портал',59);\nINSERT INTO investigations VALUES (1,'Исчезновение Уилла','paused'),(2,'Сигналы в лесу','open');\nINSERT INTO events VALUES (1,1,'Первый сигнал','closed','2025-01-05'),(2,1,'Следы','open','2025-01-06'),(3,2,'Новый сигнал','open','2025-01-07'),(4,2,'Знак','closed','2025-01-08');"]
REFERENCE = "BEGIN;\nINSERT INTO investigations(investigation_id,title,status) VALUES (10,'Лабораторный сигнал','open');\nSAVEPOINT event_probe;\nINSERT INTO events(event_id,investigation_id,title,status,occurred_at) VALUES (999,10,'Черновой сигнал','open','2025-02-01');\nROLLBACK TO event_probe;\nRELEASE event_probe;\nCOMMIT;"
MODE = 'transaction'
TASK = {'id': '03.3', 'patterns': [], 'needs_savepoint': True}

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
TEMPLATE_SQL = "BEGIN;\nINSERT INTO investigations(investigation_id,title,status) VALUES (10,'Лабораторный сигнал','open');\nSAVEPOINT event_probe;\nINSERT INTO events(event_id,investigation_id,title,status,occurred_at) VALUES (999,10,'Черновой сигнал','open','2025-02-01');\n___1___\n___2___\nCOMMIT;"
GAP_COUNT = 2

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
