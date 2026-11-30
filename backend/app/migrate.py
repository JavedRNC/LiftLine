"""Idempotent startup migrations.

create_all() makes any missing tables. Changes to EXISTING tables go in MIGRATIONS as
(id, sql) pairs; each runs once and is recorded in schema_migrations. Never edit an applied one.
"""
from sqlalchemy import text
from sqlalchemy.engine import Engine

from . import models  # noqa: F401  (register tables)
from .db import Base

MIGRATIONS: list[tuple[str, str]] = [
    # ("0001_example", "ALTER TABLE members ADD COLUMN IF NOT EXISTS blood_group VARCHAR(4)"),
]


def migrate(engine: Engine) -> None:
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            " id VARCHAR(100) PRIMARY KEY, applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
        ))
        done = {r[0] for r in conn.execute(text("SELECT id FROM schema_migrations"))}
        for mig_id, sql in MIGRATIONS:
            if mig_id in done:
                continue
            conn.execute(text(sql))
            conn.execute(text("INSERT INTO schema_migrations (id) VALUES (:id)"), {"id": mig_id})
