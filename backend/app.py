import os
import sqlite3
from contextlib import contextmanager, closing
from functools import wraps
from pathlib import Path
from flask import Flask, jsonify, request, session, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash
import requests

BASE = Path(__file__).resolve().parent
DB = Path(os.environ.get('DATABASE_PATH', BASE / 'company.db'))
FRONTEND = BASE.parent / 'frontend'


def create_app(config=None):
    app = Flask(__name__, static_folder=str(FRONTEND), static_url_path='')
    app.config.update(SECRET_KEY=os.environ.get('SECRET_KEY') or os.urandom(32), SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')
    app.json.ensure_ascii = False
    if config: app.config.update(config)
    @app.before_request
    def validate_request():
        if request.method not in ('POST', 'PATCH', 'DELETE'):
            return
        if request.headers.get('Sec-Fetch-Site') in ('cross-site', 'same-site'):
            return jsonify(error='Запрос с другого сайта отклонён'), 403
        origin = request.headers.get('Origin')
        if origin and origin != request.host_url.rstrip('/'):
            return jsonify(error='Запрос с другого источника отклонён'), 403
        if not request.is_json:
            return jsonify(error='Ожидается application/json'), 415
        if request.method != 'DELETE' and not isinstance(request.get_json(silent=True), dict):
            return jsonify(error='Ожидается объект JSON'), 400

    @contextmanager

    def connect():
        conn = sqlite3.connect(app.config.get('DATABASE_PATH', DB))
        conn.row_factory = sqlite3.Row
        conn.create_function('casefold', 1, lambda value: (value or '').casefold())
        conn.execute('PRAGMA foreign_keys=ON')
        with closing(conn), conn:
            yield conn

    def init_db():
        with connect() as db:
            db.executescript('''
            CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','manager')));
            CREATE TABLE IF NOT EXISTS clients (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT, phone TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, description TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'new' CHECK(status IN ('new','in_progress','done')), priority TEXT NOT NULL DEFAULT 'medium' CHECK(priority IN ('low','medium','high')), client_id INTEGER, due_date TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY(client_id) REFERENCES clients(id) ON DELETE SET NULL);
            CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
            CREATE INDEX IF NOT EXISTS idx_tasks_client ON tasks(client_id);
            ''')
            if not db.execute('SELECT 1 FROM users LIMIT 1').fetchone():
                db.execute('INSERT INTO users (username, password_hash, role) VALUES (?,?,?)', ('admin',generate_password_hash(os.environ.get('DEMO_ADMIN_PASSWORD','Admin123!')),'admin'))
                db.execute('INSERT INTO users (username, password_hash, role) VALUES (?,?,?)', ('manager',generate_password_hash(os.environ.get('DEMO_MANAGER_PASSWORD','Manager123!')),'manager'))
                seed = (BASE.parent / 'docs' / 'seed.sql').read_text(encoding='utf-8')
                for statement in seed.strip().split(';'):
                    if statement.strip():
                        db.execute(statement)
    init_db()

    def required(role=None):
        def deco(fn):
            @wraps(fn)
            def wrapped(*args,**kwargs):
                if 'user_id' not in session: return jsonify(error='Требуется авторизация'),401
                if role and session.get('role') != role: return jsonify(error='Недостаточно прав'),403
                return fn(*args,**kwargs)
            return wrapped
        return deco

    def rows(sql,args=()):
        with connect() as db: return [dict(x) for x in db.execute(sql,args).fetchall()]

    @app.get('/')
    def index(): return send_from_directory(FRONTEND,'index.html')

    @app.post('/api/login')
    def login():
        data = request.get_json()
        u, p = data.get('username'), data.get('password')
        if not isinstance(u, str) or not isinstance(p, str):
            return jsonify(error='Введите логин и пароль'), 400
        with connect() as db: user=db.execute('SELECT * FROM users WHERE username=?',(u,)).fetchone()
        if not user or not check_password_hash(user['password_hash'],p): return jsonify(error='Неверный логин или пароль'),401
        session.clear(); session.update(user_id=user['id'],username=user['username'],role=user['role'])
        return jsonify(user={'username':user['username'],'role':user['role']})

    @app.get('/api/me')
    @required()
    def me(): return jsonify(user={'username':session['username'],'role':session['role']})

    @app.post('/api/logout')
    def logout(): session.clear(); return jsonify(ok=True)

    @app.get('/api/tasks')
    @required()
    def tasks():
        query="SELECT tasks.*,clients.name AS client_name FROM tasks LEFT JOIN clients ON clients.id=tasks.client_id WHERE 1=1"; p=[]
        if request.args.get('status') in ['new','in_progress','done']:
            query+=' AND tasks.status=?';p.append(request.args['status'])
        if request.args.get('q'):
            query += ' AND (instr(casefold(tasks.title), ?) > 0 OR instr(casefold(tasks.description), ?) > 0)'
            term = request.args['q'].strip().casefold()
            p.extend([term, term])
        page = max(1, min(1_000_000, request.args.get('page', 1, type=int)))
        page_size = 8
        data = rows(query + ' ORDER BY tasks.id DESC LIMIT ? OFFSET ?',
                    [*p, page_size + 1, (page - 1) * page_size])
        return jsonify(items=data[:page_size], page=page, has_next=len(data) > page_size)

    @app.post('/api/tasks')
    @required()
    def create_task():
        d = request.get_json()
        title = d.get('title', '')
        if not isinstance(title, str):
            return jsonify(error='Название должно быть строкой'), 400
        title = title.strip()
        if not title or len(title)>200: return jsonify(error='Название обязательно (до 200 символов)'),400
        if d.get('status','new') not in ('new','in_progress','done') or d.get('priority','medium') not in ('low','medium','high'): return jsonify(error='Недопустимый статус или приоритет'),400
        if 'client_id' in d and d['client_id'] is not None and type(d['client_id']) is not int:
            return jsonify(error='Некорректный идентификатор клиента'), 400
        if any(key in d and d[key] is not None and not isinstance(d[key], str)
               for key in ('description', 'due_date')):
            return jsonify(error='Некорректное описание или срок'), 400
        try:
            with connect() as db:
                c=db.execute('INSERT INTO tasks (title,description,status,priority,client_id,due_date) VALUES (?,?,?,?,?,?)',(title,str(d.get('description',''))[:1000],d.get('status','new'),d.get('priority','medium'),d.get('client_id') or None,d.get('due_date') or None))
                id=c.lastrowid
            return jsonify(id=id),201
        except sqlite3.IntegrityError: return jsonify(error='Некорректный клиент или данные'),400

    @app.patch('/api/tasks/<int:task_id>')
    @required()
    def patch_task(task_id):
        d=request.get_json(silent=True) or {}; allowed={'title','description','status','priority','client_id','due_date'}
        updates={k:v for k,v in d.items() if k in allowed}
        if not updates: return jsonify(error='Нет полей для обновления'),400
        if 'title' in updates:
            title = updates['title']
            if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
                return jsonify(error='Некорректное название'), 400
            updates['title'] = title.strip()
        if 'status' in updates and updates['status'] not in ('new','in_progress','done'): return jsonify(error='Некорректный статус'),400
        if 'priority' in updates and updates['priority'] not in ('low','medium','high'): return jsonify(error='Некорректный приоритет'),400
        if 'client_id' in d and d['client_id'] is not None and type(d['client_id']) is not int:
            return jsonify(error='Некорректный идентификатор клиента'), 400
        if any(key in d and d[key] is not None and not isinstance(d[key], str)
               for key in ('description', 'due_date')):
            return jsonify(error='Некорректное описание или срок'), 400
        try:
            with connect() as db:
                c=db.execute('UPDATE tasks SET '+', '.join(k+'=?' for k in updates)+' WHERE id=?',[*updates.values(),task_id]);changed=c.rowcount
            return (jsonify(ok=True) if changed else (jsonify(error='Задача не найдена'),404))
        except sqlite3.IntegrityError: return jsonify(error='Некорректные данные'),400

    @app.delete('/api/tasks/<int:task_id>')
    @required('admin')
    def delete_task(task_id):
        with connect() as db: c=db.execute('DELETE FROM tasks WHERE id=?',(task_id,));changed=c.rowcount
        return jsonify(ok=True) if changed else (jsonify(error='Задача не найдена'),404)

    @app.get('/api/clients')
    @required()
    def clients():return jsonify(items=rows('SELECT * FROM clients ORDER BY id DESC'))

    @app.post('/api/clients')
    @required()
    def create_client():
        d=request.get_json(silent=True) or {};name=str(d.get('name','')).strip()
        if not name or len(name)>200: return jsonify(error='Укажите название клиента'),400
        with connect() as db:
            c=db.execute('INSERT INTO clients(name,email,phone) VALUES(?,?,?)',(name,str(d.get('email',''))[:200],str(d.get('phone',''))[:40]));id=c.lastrowid
        return jsonify(id=id),201

    @app.delete('/api/clients/<int:client_id>')
    @required('admin')
    def delete_client(client_id):
        with connect() as db: c=db.execute('DELETE FROM clients WHERE id=?',(client_id,));changed=c.rowcount
        return jsonify(ok=True) if changed else (jsonify(error='Клиент не найден'),404)

    @app.get('/api/dashboard')
    @required()
    def dashboard():
        with connect() as db:
            stats={k:db.execute('SELECT COUNT(*) FROM tasks WHERE status=?',(k,)).fetchone()[0] for k in ('new','in_progress','done')}
            stats['clients']=db.execute('SELECT COUNT(*) FROM clients').fetchone()[0]
        return jsonify(stats=stats)

    @app.get('/api/exchange-rates')
    @required()
    def exchange_rates():
        try:
            response=requests.get('https://www.cbr-xml-daily.ru/daily_json.js',timeout=6);response.raise_for_status()
            d=response.json(); rates={k:round(v['Value']/v['Nominal'],4) for k,v in d['Valute'].items() if k in ('USD','EUR','CNY')}
            return jsonify(date=d.get('Date'),rates=rates,source='Данные ЦБ РФ через cbr-xml-daily.ru')
        except (requests.RequestException,ValueError,KeyError,TypeError,ZeroDivisionError,AttributeError):return jsonify(error='Внешний API временно недоступен'),503

    return app

if __name__=='__main__':
    create_app().run(host='127.0.0.1',port=5000,debug=os.environ.get('FLASK_DEBUG')=='1')
