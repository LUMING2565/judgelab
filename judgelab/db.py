import json
import os
from pathlib import Path
from datetime import datetime, timezone
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

DB_PATH = Path(os.environ.get('JUDGELAB_DB_PATH', str(Path(__file__).resolve().parent.parent / 'judgelab.db'))).expanduser().resolve()
engine=create_engine(URL.create('sqlite', database=str(DB_PATH)), connect_args={'check_same_thread':False, 'timeout':30})

def init():
    with engine.begin() as c:
        for sql in [
            'CREATE TABLE IF NOT EXISTS samples (sample_id TEXT PRIMARY KEY, question TEXT NOT NULL, reference_answer TEXT NOT NULL, model_response TEXT NOT NULL, category TEXT NOT NULL, rubrics TEXT NOT NULL, source TEXT NOT NULL)',
            'CREATE TABLE IF NOT EXISTS versions (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, name TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL)',
            'CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY AUTOINCREMENT, sample_id TEXT NOT NULL, rubric_id INTEGER NOT NULL, prompt_id INTEGER NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL, status TEXT NOT NULL, result TEXT, error TEXT, created_at TEXT NOT NULL)',
            'CREATE TABLE IF NOT EXISTS human (id INTEGER PRIMARY KEY AUTOINCREMENT, sample_id TEXT NOT NULL, rubric_id INTEGER NOT NULL, dimension TEXT NOT NULL, reviewer TEXT NOT NULL, role TEXT NOT NULL, score INTEGER, unable INTEGER NOT NULL, comment TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(sample_id,rubric_id,dimension,reviewer,role))',
            'CREATE TABLE IF NOT EXISTS badcases (run_id INTEGER NOT NULL, dimension TEXT NOT NULL, cause TEXT NOT NULL, suggestion TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY(run_id,dimension))']:
            c.execute(text(sql))

def now(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def query(sql, params=None):
    with engine.connect() as c: return [dict(x) for x in c.execute(text(sql),params or {}).mappings().all()]
def execute(sql, params=None):
    with engine.begin() as c: return c.execute(text(sql),params or {}).rowcount
def insert_samples(rows, source):
    added=0
    with engine.begin() as c:
        for row in rows:
            added += c.execute(text('INSERT OR IGNORE INTO samples VALUES (:sample_id,:question,:reference_answer,:model_response,:category,:rubrics,:source)'),{**row,'source':source}).rowcount
    return added
def save_version(kind,name,content):
    execute('INSERT INTO versions(kind,name,content,created_at) VALUES (:k,:n,:c,:t)',{'k':kind,'n':name,'c':content,'t':now()})
def seed_version(kind,name,content):
    execute('INSERT INTO versions(kind,name,content,created_at) SELECT :k,:n,:c,:t WHERE NOT EXISTS (SELECT 1 FROM versions WHERE kind=:k)',{'k':kind,'n':name,'c':content,'t':now()})
def record_run(sample_id,rubric_id,prompt_id,provider,model,result=None,error=None):
    execute('INSERT INTO runs(sample_id,rubric_id,prompt_id,provider,model,status,result,error,created_at) VALUES (:s,:r,:p,:v,:m,:status,:result,:error,:t)',{'s':sample_id,'r':rubric_id,'p':prompt_id,'v':provider,'m':model,'status':'error' if error else 'success','result':json.dumps(result,ensure_ascii=False) if result else None,'error':str(error)[:1000] if error else None,'t':now()})
