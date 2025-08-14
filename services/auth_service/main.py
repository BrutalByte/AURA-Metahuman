# services/auth_service/main.py

import os
import sys
import logging
import asyncio
from concurrent import futures
import uuid
from typing import Dict

import grpc
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

# Add protos to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'protos')))
import auth_pb2
import auth_pb2_grpc

# --- Configuration ---
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SERVICE_PORT = int(os.environ.get("AUTH_SERVICE_PORT", "8088"))
GRPC_PORT = int(os.environ.get("AUTH_GRPC_PORT", "50056"))

# --- Core Service Logic (Framework-Agnostic) ---
class AuthServiceLogic:
    def __init__(self):
        # WARNING: In-memory stores are for demonstration only. Use a persistent database in production.
        self.users = {
            "testuser": {
                "id": "1",
                "password_hash": "hashed_password_placeholder" # In a real app, use bcrypt.hashpw
            }
        }
        self.tokens: Dict[str, str] = {}

    def login(self, username, password) -> str:
        user = self.users.get(username)
        # In a real app, use bcrypt.checkpw(password.encode(), user['password_hash'].encode())
        if user and password == "password": # Simplified check
            token = str(uuid.uuid4())
            self.tokens[token] = user["id"]
            logger.info(f"User '{username}' logged in successfully. Token: {token}")
            return token
        logger.warning(f"Failed login attempt for user '{username}'")
        raise ValueError("Invalid username or password")

    def logout(self, token: str) -> bool:
        if token in self.tokens:
            user_id = self.tokens.pop(token)
            logger.info(f"User ID '{user_id}' logged out successfully.")
            return True
        return False

    def get_user(self, token: str) -> auth_pb2.User:
        user_id = self.tokens.get(token)
        if not user_id:
            raise ValueError("Invalid or expired token")
        
        for username, user_data in self.users.items():
            if user_data["id"] == user_id:
                return auth_pb2.User(id=user_id, username=username)
        
        raise ValueError("User not found for the given token")

# --- gRPC Servicer ---
class AuthServiceServicer(auth_pb2_grpc.AuthServiceServicer):
    def __init__(self, logic: AuthServiceLogic):
        self.logic = logic

    async def Login(self, request: auth_pb2.LoginRequest, context: grpc.aio.ServicerContext):
        try:
            token = self.logic.login(request.username, request.password)
            return auth_pb2.LoginResponse(token=token, success=True)
        except ValueError as e:
            context.set_code(grpc.StatusCode.UNAUTHENTICATED)
            context.set_details(str(e))
            return auth_pb2.LoginResponse(token="", success=False)

    async def Logout(self, request: auth_pb2.LogoutRequest, context: grpc.aio.ServicerContext):
        success = self.logic.logout(request.token)
        return auth_pb2.LogoutResponse(success=success)

    async def GetUser(self, request: auth_pb2.GetUserRequest, context: grpc.aio.ServicerContext):
        try:
            user = self.logic.get_user(request.token)
            return auth_pb2.GetUserResponse(user=user)
        except ValueError as e:
            context.set_code(grpc.StatusCode.UNAUTHENTICATED)
            context.set_details(str(e))
            return auth_pb2.GetUserResponse()

# --- FastAPI App and Endpoints ---
app = FastAPI(title="AURA Auth Service")

@app.on_event("startup")
async def startup_event():
    logger.info("Starting up Auth service...")
    logic = AuthServiceLogic()
    app.state.logic = logic
    
    server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
    auth_pb2_grpc.add_AuthServiceServicer_to_server(AuthServiceServicer(logic), server)
    server.add_insecure_port(f'[::]:{GRPC_PORT}')
    await server.start()
    logger.info(f"Auth gRPC server started on port {GRPC_PORT}")
    app.state.grpc_server = server

@app.on_event("shutdown")
async def shutdown_event():
    logger.info("Shutting down Auth service...")
    if hasattr(app.state, 'grpc_server'):
        await app.state.grpc_server.stop(0)
        logger.info("Auth gRPC server stopped.")

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

# Example HTTP endpoints (optional)
class LoginPayload(BaseModel):
    username: str
    password: str

@app.post("/login")
async def http_login(payload: LoginPayload, request: Request):
    logic: AuthServiceLogic = request.app.state.logic
    try:
        token = logic.login(payload.username, payload.password)
        return {"token": token, "success": True}
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=SERVICE_PORT)
