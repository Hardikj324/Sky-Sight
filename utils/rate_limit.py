from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address
import asyncio
from backend.utils.security import decode_token
from backend.config import settings

def get_user_or_ip(request: Request) -> str:
    """Get user ID if authenticated, otherwise fall back to IP address"""
    auth_header = request.headers.get("Authorization")
    
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ")[1]
        payload = decode_token(token)
        if payload:
            user_id = payload.get("user_id")
            return f"user_{user_id}"
    return get_remote_address(request)

limiter = Limiter(key_func=get_user_or_ip,storage_uri=settings.REDIS_URL)