"""
Shared FastAPI dependencies used across routes.
"""

from fastapi import Depends
from app.core.security import verify_jwt


def get_user_id(user: dict = Depends(verify_jwt)) -> str:
    """Extract user_id (sub) from the verified JWT."""
    return user["sub"]
