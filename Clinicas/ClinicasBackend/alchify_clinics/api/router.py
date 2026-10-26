from fastapi import APIRouter
from .routers import auth, billing, economics, notifications, appointments, clinic

api_router = APIRouter(prefix="/api/v1")
for module in (auth, billing, economics, notifications, appointments, clinic):
    api_router.include_router(module.router)
