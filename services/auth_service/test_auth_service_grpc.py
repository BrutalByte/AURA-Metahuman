
import pytest
from unittest.mock import patch
from .main import AuthService
from protos import auth_pb2

@pytest.fixture
def auth_service():
    return AuthService()

def test_Login_success(auth_service):
    request = auth_pb2.LoginRequest(username="testuser", password="password")
    context = None  # Mock context if needed
    response = auth_service.Login(request, context)
    assert response.token is not None
    assert len(auth_service.logic.tokens) == 1

def test_Login_failure(auth_service):
    request = auth_pb2.LoginRequest(username="testuser", password="wrong_password")
    context = None
    with pytest.raises(Exception):
        auth_service.Login(request, context)

def test_Logout_success(auth_service):
    login_request = auth_pb2.LoginRequest(username="testuser", password="password")
    login_response = auth_service.Login(login_request, None)
    logout_request = auth_pb2.LogoutRequest(token=login_response.token)
    logout_response = auth_service.Logout(logout_request, None)
    assert logout_response.success is True
    assert len(auth_service.logic.tokens) == 0

def test_Logout_failure(auth_service):
    request = auth_pb2.LogoutRequest(token="invalid_token")
    context = None
    response = auth_service.Logout(request, context)
    assert response.success is False

def test_GetUser_success(auth_service):
    login_request = auth_pb2.LoginRequest(username="testuser", password="password")
    login_response = auth_service.Login(login_request, None)
    get_user_request = auth_pb2.GetUserRequest(token=login_response.token)
    get_user_response = auth_service.GetUser(get_user_request, None)
    assert get_user_response.user.id == "1"
    assert get_user_response.user.username == "testuser"

def test_GetUser_failure(auth_service):
    request = auth_pb2.GetUserRequest(token="invalid_token")
    context = None
    with pytest.raises(Exception):
        auth_service.GetUser(request, context)
