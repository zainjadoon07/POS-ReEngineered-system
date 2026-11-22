"""Database connection (Data Access layer).

One Database object is created per application (Singleton per app). It owns
the SQLAlchemy engine and hands out sessions. A session is our "unit of work":
everything in one checkout is saved together, or nothing is saved.

Legacy problem (DS-13): every manager rewrote its own text file, so a crash
could save the stock change but lose the loyalty point change.
"""
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.models import Base


class Database:
    def __init__(self, url: str):
        kwargs = {}
        if url == "sqlite://":
            # in-memory DB: share one connection so every session sees the data
            kwargs = {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool}
        self.engine = create_engine(url, future=True, **kwargs)

        if url.startswith("sqlite"):
            # SQLite does not check foreign keys unless we ask it to
            @event.listens_for(self.engine, "connect")
            def _enable_foreign_keys(dbapi_connection, _record):
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

        self._session_factory = sessionmaker(bind=self.engine, expire_on_commit=False)

    def create_schema(self):
        Base.metadata.create_all(self.engine)

    def drop_schema(self):
        Base.metadata.drop_all(self.engine)

    def new_session(self):
        return self._session_factory()

    @contextmanager
    def session_scope(self):
        """Commit if everything worked, roll back if anything failed."""
        session = self.new_session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
