"""UI helpers only. The original task checkers are executed unchanged."""
import sqlite3, json, math

def split_statements(sql):
    buf=''
    for c in sql:
        buf+=c
        if c==';' and sqlite3.complete_statement(buf):
            yield buf
            buf=''
    if buf.strip():
        yield buf

def pack(value):
    if isinstance(value,float) and not math.isfinite(value):
        return str(value)
    if isinstance(value,bytes):
        return 'BLOB ('+str(len(value))+' байт)'
    return value

def collect(cursor, limit=100):
    if cursor.description is None:
        return None
    rows=cursor.fetchmany(limit+1)
    return {'columns':[d[0] for d in cursor.description], 'rows':[[pack(v) for v in row] for row in rows[:limit]],'truncated':len(rows)>limit}

def snapshot(db):
    tables=[]
    for name, in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
        quoted='"'+name.replace('"','""')+'"'
        data=collect(db.execute('SELECT * FROM '+quoted))
        data['name']=name
        data['schema']=collect(db.execute('PRAGMA table_info('+quoted+')'))
        tables.append(data)
    return tables

def preview(setup, reply):
    db=sqlite3.connect(':memory:')
    try:
        db.execute('PRAGMA foreign_keys=ON')
        db.executescript(setup)
        db.execute('PRAGMA foreign_keys=ON')
        def auth(action,*args):
            if action in (sqlite3.SQLITE_ATTACH,sqlite3.SQLITE_DETACH):
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK
        db.set_authorizer(auth)
        outputs=[]
        for stmt in split_statements(reply):
            data=collect(db.execute(stmt))
            if data is not None: outputs.append(data)
        return {'tables':snapshot(db),'outputs':outputs}
    finally:
        db.close()

def run_request(payload):
    p=json.loads(payload)
    if p['mode']=='check':
        scope={}
        exec(compile(p['checker'],'<original_checker>','exec'),scope)
        ok,msg=scope['check'](p['reply'])
        result={'ok':bool(ok),'message':str(msg)}
    else:
        result=preview(p['setup'],p.get('reply',''))
    return json.dumps(result,ensure_ascii=False,allow_nan=False)

# Python exercises: stdin/stdout adaptation for the browser worker.
def run_program(code, stdin):
    import sys, io, contextlib
    original_stdin=sys.stdin; out,err=io.StringIO(),io.StringIO(); error=None
    try:
        sys.stdin=io.StringIO(stdin)
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try: exec(compile(code,'<student>','exec'),{'__name__':'__main__','__file__':'student.py'})
            except SystemExit as e:
                if e.code not in (None,0): error='SystemExit: '+str(e.code)
            except BaseException as e: error=type(e).__name__+': '+str(e)
    finally: sys.stdin=original_stdin
    return dict(stdout=out.getvalue(),stderr=err.getvalue(),error=error)
def check_program(code,cases):
    import re
    if not cases or re.search(r'___\d+___',code): return dict(ok=False,message='Заполните все пропуски.')
    for i,c in enumerate(cases,1):
        r=run_program(code,c['stdin'])
        if r['error'] or r['stdout'].strip()!=c['expected_stdout'].strip(): return dict(ok=False,message=f'Тест {i} из {len(cases)} не пройден. '+(r['error'] or 'Вывод не совпадает с ожидаемым.'),passed=i-1,total=len(cases))
    return dict(ok=True,message=f'Верно! Пройдено тестов: {len(cases)} из {len(cases)}.',passed=len(cases),total=len(cases))
_original_run_request=run_request
def run_request(payload):
    import re
    p=json.loads(payload); mode=p['mode']
    if mode=='python_check': result=check_program(p['reply'],p['cases'])
    elif mode=='python_preview': result=run_program(p['reply'],p['stdin'])
    elif mode=='fragment_preview':
        parts=re.split(r'(?m)^\s*===\s*$',p['reply'].strip()); tokens=p['tokens']
        if len(parts)!=len(tokens) or any(not s.strip() for s in parts): raise ValueError('Заполните все пропуски.')
        full=p['template']
        for token,part in zip(tokens,parts): full=full.replace(token,part.strip())
        result=preview(p['setup'],full)
    else: return _original_run_request(payload)
    return json.dumps(result,ensure_ascii=False,allow_nan=False)
