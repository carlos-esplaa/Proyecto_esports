import os

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test.db")
os.environ.setdefault("RIOT_API_KEY", "test-key")
os.environ.setdefault("APP_ENV", "testing")
