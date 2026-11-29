"""
Database connection pool using asyncpg.
"""

import asyncpg
from app.core.config import settings

# Global connection pool (set during app startup)
pool: asyncpg.Pool | None = None


async def create_pool():
    """Create the database connection pool."""
    global pool
    if not settings.database_url:
        raise ValueError(
            "DATABASE_URL is not set. Please provide your Supabase PostgreSQL connection string in .env"
        )
    pool = await asyncpg.create_pool(
        dsn=settings.database_url,
        min_size=2,
        max_size=10,
        statement_cache_size=0,
    )
    return pool


async def close_pool():
    """Close the database connection pool."""
    global pool
    if pool:
        await pool.close()
        pool = None


async def get_connection() -> asyncpg.Connection:
    """Get a connection from the pool."""
    if pool is None:
        raise RuntimeError("Database pool not initialized. Call create_pool() first.")
    return await pool.acquire()


def get_pool() -> asyncpg.Pool:
    """Get the connection pool."""
    if pool is None:
        raise RuntimeError("Database pool not initialized. Call create_pool() first.")
    return pool
