from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


def test_fresh_migration_upgrade_downgrade_and_upgrade(tmp_path, monkeypatch):
    database_url = f"sqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    engine = create_engine(database_url)
    assert {"projects", "documents", "snapshots", "jobs", "findings", "source_references"}.issubset(inspect(engine).get_table_names())
    engine.dispose()
    command.downgrade(config, "base")
    engine = create_engine(database_url)
    assert inspect(engine).get_table_names() == ["alembic_version"]
    engine.dispose()
    command.upgrade(config, "head")
    command.check(config)
