from __future__ import annotations

import datetime as dt

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

# JSONB on Postgres, generic JSON on SQLite (tests).
JsonB = JSONB().with_variant(sa.JSON(), "sqlite")

# timezone-aware timestamp on both backends.
TimestampTz = sa.TIMESTAMP(timezone=True)


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.UTC)
