import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app import create_app
import pytest

@pytest.fixture
def client(tmp_path):
    app=create_app({'TESTING':True,'DATABASE_PATH':str(tmp_path/'test.db'),'SECRET_KEY':'test-key'})
    return app.test_client()

def login(client,username='admin',password='Admin123!'):
    return client.post('/api/login',json={'username':username,'password':password})

def test_unauthorized_access(client):
    assert client.get('/api/tasks').status_code==401

def test_invalid_login(client):
    assert login(client,'admin','invalid').status_code==401

def test_admin_crud(client):
    assert login(client).status_code==200
    r=client.post('/api/tasks',json={'title':'Тестовая задача','priority':'high'})
    assert r.status_code==201
    task_id=r.json['id']
    assert client.get('/api/tasks').status_code==200
    assert client.patch(f'/api/tasks/{task_id}',json={'status':'done'}).status_code==200
    assert client.delete(f'/api/tasks/{task_id}', headers={'Content-Type': 'application/json'}).status_code==200

def test_manager_permissions(client):
    assert login(client,'manager','Manager123!').status_code==200
    assert client.post('/api/tasks',json={'title':'Создать задачу'}).status_code==201
    assert client.delete('/api/tasks/1', headers={'Content-Type': 'application/json'}).status_code==403

def test_validation(client):
    login(client)
    assert client.post('/api/tasks',json={'title':''}).status_code==400
    assert client.post('/api/tasks',json={'title':'Пример','status':'invalid'}).status_code==400

def test_dashboard_and_clients(client):
    login(client)
    assert client.get('/api/dashboard').status_code==200
    assert client.post('/api/clients',json={'name':'Тестовый клиент'}).status_code==201

def test_reject_cross_origin(client):
    assert login(client).status_code == 200
    response = client.post('/api/tasks', json={'title': 'Запись'},
                           headers={'Origin': 'https://other.example'})
    assert response.status_code == 403

def test_pagination(client):
    assert login(client).status_code == 200
    for number in range(9):
        assert client.post('/api/tasks', json={'title': f'Проверка {number}'}).status_code == 201
    first = client.get('/api/tasks?q=Проверка').json
    second = client.get('/api/tasks?q=Проверка&page=2').json
    assert len(first['items']) == 8 and first['has_next']
    assert len(second['items']) == 1 and not second['has_next']
