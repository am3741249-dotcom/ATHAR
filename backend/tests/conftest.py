import tempfile
import uuid
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import create_engine_and_sessionmaker, get_db
import app.db.models  # noqa: F401
from app.main import app
from app.modules.auth.models import User


@pytest_asyncio.fixture
async def test_db(tmp_path: Path):
    db_file = tmp_path / f"athar_test_{uuid.uuid4().hex}.db"
    db_url = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    test_engine, test_session_maker = create_engine_and_sessionmaker(db_url)

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def override_get_db():
        async with test_session_maker() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    # Also isolate local upload storage to tmp_path
    old_storage_dir = settings.storage_local_dir
    settings.storage_local_dir = str(tmp_path / "uploads")
    from app.modules.plans import router as plans_router
    plans_router.storage.base_dir = settings.storage_path
    plans_router.storage.base_dir.mkdir(parents=True, exist_ok=True)

    try:
        yield test_session_maker
    finally:
        app.dependency_overrides.clear()
        settings.storage_local_dir = old_storage_dir
        await test_engine.dispose()


@pytest_asyncio.fixture
async def client(test_db):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


@pytest_asyncio.fixture
async def admin_user(test_db):
    async with test_db() as db:
        admin = User(
            email="admin@example.com",
            password_hash=hash_password("StrongAdminPass123!"),
            full_name="مدير الاختبار",
            role="admin",
            is_active=True,
        )
        db.add(admin)
        await db.commit()
        await db.refresh(admin)
        return admin
