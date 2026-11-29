"""
Root-level wrapper to run demo seed script.
Usage: python scripts/seed_demo.py
"""
import sys
from pathlib import Path

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(backend_dir))

from scripts.seed_demo import seed
import asyncio

if __name__ == "__main__":
    asyncio.run(seed())
