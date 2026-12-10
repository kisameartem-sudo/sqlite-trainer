import sqlite3
import re
SCHEMA = 'PRAGMA foreign_keys = ON;\nCREATE TABLE players (player_id INTEGER PRIMARY KEY, nickname TEXT NOT NULL UNIQUE);\nCREATE TABLE items (item_id INTEGER PRIMARY KEY, item_code TEXT NOT NULL UNIQUE, display_name TEXT NOT NULL, category TEXT NOT NULL, max_stack INTEGER NOT NULL CHECK(max_stack > 0));\nCREATE TABLE recipes (recipe_id INTEGER PRIMARY KEY, output_item_id INTEGER NOT NULL UNIQUE REFERENCES items(item_id), output_qty INTEGER NOT NULL CHECK(output_qty > 0));\nCREATE TABLE recipe_ingredients (recipe_id INTEGER NOT NULL REFERENCES recipes(recipe_id), item_id INTEGER NOT NULL REFERENCES items(item_id), qty INTEGER NOT NULL CHECK(qty > 0), PRIMARY KEY(recipe_id,item_id));\nCREATE TABLE inventories (player_id INTEGER NOT NULL REFERENCES players(player_id), item_id INTEGER NOT NULL REFERENCES items(item_id), quantity INTEGER NOT NULL DEFAULT 0 CHECK(quantity >= 0), PRIMARY KEY(player_id,item_id));\nCREATE TABLE gathering (event_id INTEGER PRIMARY KEY, player_id INTEGER NOT NULL REFERENCES players(player_id), item_id INTEGER NOT NULL REFERENCES items(item_id), quantity INTEGER NOT NULL CHECK(quantity > 0), occurred_at TEXT NOT NULL);\nCREATE TABLE trades (trade_id INTEGER PRIMARY KEY, seller_id INTEGER NOT NULL REFERENCES players(player_id), buyer_id INTEGER NOT NULL REFERENCES players(player_id), item_id INTEGER NOT NULL REFERENCES items(item_id), quantity INTEGER NOT NULL CHECK(quantity > 0));\nCREATE TABLE trade_log (log_id INTEGER PRIMARY KEY AUTOINCREMENT, trade_id INTEGER NOT NULL, seller_id INTEGER NOT NULL, buyer_id INTEGER NOT NULL, quantity INTEGER NOT NULL);\n'
SEEDS = ["INSERT INTO players VALUES (1,'Steve'),(2,'Alex'),(3,'Robin');\nINSERT INTO items VALUES (1,'log','Бревно','wood',64),(2,'plank','Доски','wood',64),(3,'stick','Палки','materials',64),(4,'torch','Факел','tools',64),(5,'coal','Уголь','ore',64),(6,'diamond','Алмаз','ore',64);\nINSERT INTO recipes VALUES (1,2,1),(2,3,1),(3,4,1);\nINSERT INTO recipe_ingredients VALUES (1,1,2),(2,2,2),(3,3,2),(3,5,1);\nINSERT INTO inventories VALUES (1,1,12),(1,3,8),(1,5,5),(1,6,2),(2,1,4),(2,3,2),(2,5,3),(3,6,3);\nINSERT INTO gathering VALUES (1,1,1,3,'2025-01-01'),(2,1,1,5,'2025-01-03'),(3,2,5,2,'2025-01-01'),(4,1,5,4,'2025-01-04'),(5,2,5,3,'2025-01-05'),(6,1,1,2,'2025-01-08');\nINSERT INTO trades VALUES (1,1,2,5,1);", "INSERT INTO players VALUES (1,'Steve'),(2,'Alex'),(3,'Robin');\nINSERT INTO items VALUES (1,'log','Бревно','wood',64),(2,'plank','Доски','wood',64),(3,'stick','Палки','materials',64),(4,'torch','Факел','tools',64),(5,'coal','Уголь','ore',64),(6,'diamond','Алмаз','ore',64);\nINSERT INTO recipes VALUES (1,2,1),(2,3,1),(3,4,1);\nINSERT INTO recipe_ingredients VALUES (1,1,2),(2,2,3),(3,3,2),(3,5,1);\nINSERT INTO inventories VALUES (1,1,9),(1,3,5),(1,5,6),(2,1,6),(2,3,1),(2,5,4),(3,6,5);\nINSERT INTO gathering VALUES (1,2,1,1,'2025-01-01'),(2,1,1,4,'2025-01-03'),(3,2,5,3,'2025-01-01'),(4,1,5,1,'2025-01-04'),(5,2,5,2,'2025-01-05'),(6,1,1,6,'2025-01-08');\nINSERT INTO trades VALUES (1,1,2,5,1);"]
REFERENCE = 'WITH RECURSIVE need(item_id, qty, depth) AS (\n  SELECT ri.item_id, ri.qty, 1\n  FROM recipes r JOIN recipe_ingredients ri ON ri.recipe_id=r.recipe_id\n  WHERE r.output_item_id=4\n  UNION ALL\n  SELECT ri.item_id, n.qty*ri.qty, n.depth+1\n  FROM need n JOIN recipes r ON r.output_item_id=n.item_id\n  JOIN recipe_ingredients ri ON ri.recipe_id=r.recipe_id\n  WHERE n.depth<20\n)\nSELECT item_id, SUM(qty) AS total_qty FROM need\nGROUP BY item_id ORDER BY item_id;'
MODE = 'query'
TASK = {'id': '01.3', 'patterns': ['\\bWITH\\s+RECURSIVE\\b']}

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
TEMPLATE_SQL = 'WITH RECURSIVE need(item_id, qty, depth) AS (\n  SELECT ri.item_id, ri.qty, 1\n  FROM recipes r JOIN recipe_ingredients ri ON ri.recipe_id=r.recipe_id\n  WHERE r.output_item_id=4\n  UNION ALL\n  ___1___\n)\nSELECT item_id, SUM(qty) AS total_qty FROM need\nGROUP BY item_id ORDER BY item_id;'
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
