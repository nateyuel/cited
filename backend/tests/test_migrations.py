from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from cited.db import get_engine
from cited.models import Base


def test_migrations_match_the_models() -> None:
    with get_engine().connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)

    assert diff == []
