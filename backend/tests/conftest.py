import os

# Must be set before the app (and its engine) is imported.
os.environ.setdefault(
    "TEST_DATABASE_URL", "postgresql+psycopg://localhost:5432/adaptive_study_os_test"
)
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["ENVIRONMENT"] = "test"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["VIDEO_SEARCH_PROVIDER"] = "mock"
os.environ["QUESTION_PROVIDER"] = "seeded"
os.environ["MATERIALS_DIR"] = os.path.join(
    os.environ.get("TMPDIR", "/tmp"), "adaptive-study-os-test-materials"
)

from collections.abc import Iterator  # noqa: E402
from datetime import UTC, datetime  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from alembic import command  # noqa: E402
from app.api.deps import get_auth_rate_limiter  # noqa: E402
from app.core.clock import get_now  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import engine  # noqa: E402
from app.main import app  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Every API test runs at a fixed moment: Monday 2 Nov 2026, 09:00 UTC.
FIXED_NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


def _alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", os.environ["DATABASE_URL"])
    cfg.attributes["skip_logging_config"] = True
    return cfg


@pytest.fixture(scope="session", autouse=True)
def _migrated_database() -> Iterator[None]:
    """Build the schema through migrations (not create_all), so tests exercise them."""
    cfg = _alembic_config()
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def _clean_state() -> Iterator[None]:
    app.dependency_overrides[get_now] = lambda: FIXED_NOW
    yield
    app.dependency_overrides.pop(get_now, None)
    tables = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    get_auth_rate_limiter(get_settings()).reset()


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


@pytest.fixture
def make_client():
    """Factory for independent clients (separate cookie jars), e.g. one per user."""
    clients: list[TestClient] = []

    def _make() -> TestClient:
        c = TestClient(app)
        c.__enter__()
        clients.append(c)
        return c

    yield _make
    for c in clients:
        c.__exit__(None, None, None)


def register(client: TestClient, email: str, password: str = "correct-horse-1", name: str = "Test"):
    res = client.post(
        "/auth/register", json={"email": email, "password": password, "display_name": name}
    )
    assert res.status_code == 201, res.text
    return res.json()


def pytest_collection_modifyitems(config, items):
    """`slow` tests run only with RUN_SLOW=1 or when selected with `-m slow`."""
    if os.environ.get("RUN_SLOW") == "1" or "slow" in (config.option.markexpr or ""):
        return
    skip = pytest.mark.skip(reason="slow: set RUN_SLOW=1 or use -m slow")
    for item in items:
        if "slow" in item.keywords:
            item.add_marker(skip)
