import pytest
from app import create_app
from models import db, User, Word, Game
from werkzeug.security import generate_password_hash


@pytest.fixture()
def app():
    app = create_app({
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': 'sqlite://',
        'SECRET_KEY': 'test'
    })
    with app.app_context():
        db.create_all()
        # Seed minimal words
        for w in ['APPLE','BREAD','CRANE','DRIVE','EPOCH']:
            if not Word.query.filter_by(text=w).first():
                db.session.add(Word(text=w))
        db.session.commit()
    yield app


@pytest.fixture()
def client(app):
    return app.test_client()


def register(client, username='UserOne', password='Pass@1'):
    return client.post('/register', data={'username':username,'password':password})


def login(client, username, password):
    return client.post('/login', data={'username':username,'password':password}, follow_redirects=True)


def test_registration_and_login(client):
    r = register(client, 'LogicMage', 'YashPreet@123')
    assert r.status_code == 302
    r = login(client, 'LogicMage', 'YashPreet@123')
    assert r.status_code == 200
    assert b'Dashboard' in r.data


def test_password_rules(client):
    # Missing digit
    r = register(client, 'AlphaUser', 'NoDigit@')
    assert r.status_code == 400
    # Too short
    r = register(client, 'BravoUser', 'A@1')
    assert r.status_code == 400


def test_start_game_and_limit(client, app):
    register(client, 'GammaUser', 'Abcd@1')
    login(client, 'GammaUser', 'Abcd@1')
    # Start three games OK
    for _ in range(3):
        r = client.get('/start_game', follow_redirects=False)
        assert r.status_code in (302, 200)
        if r.status_code == 302:
            # redirect to game page
            pass
    # Fourth should be blocked (render message page)
    r = client.get('/start_game')
    assert r.status_code == 200
    assert b'3-word limit' in r.data


def test_guess_flow_winning(client):
    register(client, 'DeltaUser', 'Abcd@1')
    login(client, 'DeltaUser', 'Abcd@1')
    # Start a game and force known answer
    from models import Game, Word
    # Create a game manually pointed to APPLE
    with create_app({'SQLALCHEMY_DATABASE_URI':'sqlite://','TESTING':True}).app_context():
        pass
    # Instead, fetch first game after start
    r = client.get('/start_game', follow_redirects=True)
    assert r.status_code == 200
    # Find game id from response path if redirected earlier is tricky;
    # call API directly by reading the last game for this user
    from flask import session
    # Access db context
    from flask import current_app
    app_obj = client.application
    with app_obj.app_context():
        user = User.query.filter_by(username='DeltaUser').first()
        game = Game.query.filter_by(user_id=user.id).order_by(Game.id.desc()).first()
        answer = game.word.text
        # Make a correct guess
        resp = client.post('/api/guess', json={'game_id':game.id,'guess':answer})
        assert resp.status_code == 200
        j = resp.get_json()
        assert j['won'] is True


def test_admin_reports(client, app):
    # create admin
    with app.app_context():
        admin = User(username='AdminUser', password_hash=generate_password_hash('Admin@1'), is_admin=True)
        db.session.add(admin)
        db.session.commit()
    # login admin
    login(client, 'AdminUser', 'Admin@1')
    # day report requires date
    r = client.get('/admin/report/day?date=2099-01-01')
    assert r.status_code == 200
    # user report requires username
    r = client.get('/admin/report/user?username=NoSuch')
    assert r.status_code in (200,404)

