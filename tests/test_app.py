import pytest
from app import app, get_db_connection
import sqlite3


@pytest.fixture
def client():
    return app.test_client()


def test_index(client):
    response = client.get('/')
    assert response.status_code == 200


def test_login(client):
    response = client.get('/login')
    assert response.status_code == 200


def test_days(client):
    with client.session_transaction() as sess:
        sess['user_id'] = 1
    response = client.get('/days')
    assert response.status_code == 200


def test_subscription(client):
    with client.session_transaction() as sess:
        sess['user_id'] = 1
    response = client.get('/subscription')
    assert response.status_code == 200


def test_quiz_page(client):
    with client.session_transaction() as sess:
        sess['user_id'] = 1
    response = client.get('/quiz/1')
    assert response.status_code == 200


def test_login_required_decorator(client):
    response = client.get('/days')
    assert response.status_code == 302


def test_subscription_page(client):
    with client.session_transaction() as sess:
        sess['user_id'] = 1
    response = client.get('/subscription')
    assert response.status_code == 200
