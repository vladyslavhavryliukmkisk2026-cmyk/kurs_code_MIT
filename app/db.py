import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from fastapi import Request


SCHEMA = """
CREATE TABLE IF NOT EXISTS workspaces (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pantry_items (
    id INTEGER PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    ingredient TEXT NOT NULL,
    normalized TEXT NOT NULL,
    quantity REAL CHECK(quantity IS NULL OR quantity > 0),
    unit TEXT,
    UNIQUE(workspace_id, normalized)
);

CREATE TABLE IF NOT EXISTS recipes (
    id INTEGER PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    instructions TEXT NOT NULL,
    image TEXT,
    category TEXT,
    area TEXT
);

CREATE TABLE IF NOT EXISTS recipe_ingredients (
    recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    name TEXT NOT NULL,
    measure TEXT NOT NULL,
    PRIMARY KEY(recipe_id, position)
);

CREATE TABLE IF NOT EXISTS favorites (
    id INTEGER PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    source TEXT NOT NULL CHECK(source IN ('external', 'own')),
    recipe_id TEXT NOT NULL,
    title TEXT NOT NULL,
    image TEXT,
    category TEXT,
    area TEXT,
    UNIQUE(workspace_id, source, recipe_id)
);

CREATE TABLE IF NOT EXISTS shopping_items (
    id INTEGER PRIMARY KEY,
    workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    ingredient TEXT NOT NULL,
    normalized TEXT NOT NULL,
    quantity REAL CHECK(quantity IS NULL OR quantity > 0),
    unit TEXT,
    measure TEXT,
    purchased INTEGER NOT NULL DEFAULT 0 CHECK(purchased IN (0, 1)),
    UNIQUE(workspace_id, normalized)
);
"""


class Database:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def connection(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            if write:
                db.execute("BEGIN IMMEDIATE")
            with db:
                yield db
        finally:
            db.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(SCHEMA)
            db.execute("INSERT OR IGNORE INTO workspaces(id) VALUES ('api')")

    def workspace_exists(self, workspace_id: str) -> bool:
        with self.connection() as db:
            return db.execute(
                "SELECT 1 FROM workspaces WHERE id = ?", (workspace_id,)
            ).fetchone() is not None


def database(request: Request) -> Database:
    return request.app.state.db
