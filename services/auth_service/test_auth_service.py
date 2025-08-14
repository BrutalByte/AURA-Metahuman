import pytest
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from .main import AuthServiceLogic

@pytest.fixture
def auth_logic():
    # Reset the in-memory stores for each test
    logic = AuthServiceLogic()
    logic.users = {
        "testuser": {
            "id": "1",
            "password_hash": "hashed_password_placeholder"
        }
    }
    logic.tokens = {}
    return logic

def test_login_success(auth_logic):
    token = auth_logic.login("testuser", "password")
    assert token is not None
    assert len(auth_logic.tokens) == 1

def test_login_failure_invalid_password(auth_logic):
    with pytest.raises(ValueError, match="Invalid username or password"):
        auth_logic.login("testuser", "wrong_password")
    assert len(auth_logic.tokens) == 0

def test_login_failure_invalid_username(auth_logic):
    with pytest.raises(ValueError, match="Invalid username or password"):
        auth_logic.login("nonexistent_user", "password")
    assert len(auth_logic.tokens) == 0

def test_logout_success(auth_logic):
    token = auth_logic.login("testuser", "password")
    assert auth_logic.logout(token) == True
    assert len(auth_logic.tokens) == 0

def test_logout_failure_invalid_token(auth_logic):
    assert auth_logic.logout("invalid_token") == False

def test_get_user_success(auth_logic):
    token = auth_logic.login("testuser", "password")
    user = auth_logic.get_user(token)
    assert user.id == "1"
    assert user.username == "testuser"

def test_get_user_failure_invalid_token(auth_logic):
    with pytest.raises(ValueError, match="Invalid or expired token"):
        auth_logic.get_user("invalid_token")

def test_get_user_failure_user_not_found(auth_logic):
    token = auth_logic.login("testuser", "password")
    # Simulate token being invalidated
    auth_logic.tokens.pop(token)
    with pytest.raises(ValueError, match="Invalid or expired token"):
        auth_logic.get_user(token)