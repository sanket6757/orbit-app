import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
os.environ.setdefault('SECRET_KEY', 'test')
os.environ.setdefault('DATABASE_URL', 'sqlite://')
os.environ.setdefault('ADMIN_PASSWORD', 'admin-test-pass')

from app import create_app
from models import db, User, Project, Task


@pytest.fixture
def app():
    return create_app({'TESTING': True, 'WTF_CSRF_ENABLED': False,
                       'SQLALCHEMY_DATABASE_URI': 'sqlite://'})


def login(app, name='admin', password='admin-test-pass', query=''):
    client = app.test_client()
    client.response = client.post('/login' + query, data={'username': name, 'password': password})
    return client


def register(app, name):
    app.test_client().post('/register', data={
        'username': name, 'email': f'{name}@x.com', 'password': 'secret1',
        'confirm_password': 'secret1', 'role': 'admin'})
    with app.app_context():
        return User.query.filter_by(username=name).one()


def test_register_cannot_make_admin(app):
    assert register(app, 'bob').role == 'member'


@pytest.mark.parametrize('target', ['https://evil.example', '//evil.example', '/%5Cevil.example'])
def test_login_ignores_external_next(app, target):
    assert login(app, query='?next=' + target).response.location == '/dashboard'


def test_member_cannot_see_other_projects(app):
    admin = login(app)
    pid = admin.post('/api/projects', json={'name': 'P'}).json['id']
    register(app, 'bob')
    bob = login(app, 'bob', 'secret1')
    assert bob.get(f'/api/projects/{pid}').status_code == 403
    assert bob.get(f'/projects/{pid}').status_code == 403


def test_api_rejects_bad_task(app):
    admin = login(app)
    assert admin.post('/api/tasks', json={'title': 't', 'project_id': 99}).status_code == 400
    assert admin.post('/api/tasks', json=['x']).status_code == 400


def test_delete_user_keeps_their_work(app):
    bob = register(app, 'bob')
    with app.app_context():
        project = Project(name='P', created_by=bob.id)
        db.session.add(project)
        db.session.flush()
        db.session.add(Task(title='t', project_id=project.id, assigned_to=bob.id))
        db.session.commit()
    login(app).post(f'/users/{bob.id}/delete')
    with app.app_context():
        assert db.session.get(User, bob.id) is None
        assert Task.query.one().assigned_to is None
        assert Project.query.one().created_by == 1


def test_forms_need_csrf_token(app):
    app.config['WTF_CSRF_ENABLED'] = True
    client = app.test_client()
    data = {'username': 'admin', 'password': 'admin-test-pass'}
    assert client.post('/login', data=data).status_code == 400
    token = re.search(r'name="csrf_token" value="([^"]+)"', client.get('/login').text)[1]
    assert client.post('/login', data={**data, 'csrf_token': token}).status_code == 302


def test_every_page_renders(app):
    admin = login(app)
    pid = admin.post('/api/projects', json={'name': 'P'}).json['id']
    tid = admin.post('/api/tasks', json={'title': 't', 'project_id': pid,
                                         'assigned_to': 1, 'deadline': '2020-01-01'}).json['task']['id']
    for url in ['/dashboard', '/projects/', '/projects/create', f'/projects/{pid}',
                '/tasks/', '/tasks/create', f'/tasks/{tid}/edit', '/users/', '/api/stats']:
        assert admin.get(url).status_code == 200, url
