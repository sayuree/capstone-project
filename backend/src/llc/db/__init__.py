from sqlmodel import SQLModel, create_engine

from llc.config import settings


def make_engine(url: str | None = None):
    db_url = url or f"sqlite:///{settings.sqlite_path}"
    return create_engine(
        db_url,
        echo=False,
        connect_args={"check_same_thread": False},
    )


def init_db(engine) -> None:
    from llc.db import models  # noqa: F401  ← registers tables

    SQLModel.metadata.create_all(engine)


_engine = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = make_engine()
        init_db(_engine)
    return _engine
