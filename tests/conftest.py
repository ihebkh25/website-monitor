import os
import tempfile

# tests use a sqlite file instead of postgres. set before the app is imported
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
