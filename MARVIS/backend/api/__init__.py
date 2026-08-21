"""MARVIS API Routes"""
from backend.api.auth import router as auth_router
from backend.api.chat import router as chat_router
from backend.api.developer import router as developer_router
from backend.api.system import router as system_router

__all__ = [
    "auth_router",
    "chat_router",
    "developer_router",
    "system_router",
]
