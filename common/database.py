from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker


def make_engine(url: str):
    if url.startswith("sqlite:///"):
        raw_path = url.removeprefix("sqlite:///")
        path = Path(raw_path)
        path.parent.mkdir(parents=True, exist_ok=True)
    kwargs = {"future": True, "pool_pre_ping": not url.startswith("sqlite")}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    return create_engine(url, **kwargs)


def make_session(engine):
    return scoped_session(sessionmaker(bind=engine, autoflush=False, expire_on_commit=False))


def create_schema(base, engine) -> None:
    base.metadata.create_all(engine)
