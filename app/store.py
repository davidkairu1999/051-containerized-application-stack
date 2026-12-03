"""Short-lived, parameterized PostgreSQL transactions for a small local lab."""

import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


class Store:
    def connect(self):
        # A Compose secret file avoids placing credentials in command-line arguments.
        return psycopg.connect(
            host=os.environ.get("DB_HOST", "db"),
            dbname="tasks",
            user="tasks",
            password=Path(os.environ["DB_PASSWORD_FILE"]).read_text().strip(),
            connect_timeout=3,
            options="-c statement_timeout=3000 -c lock_timeout=2000",
            row_factory=dict_row,
        )

    def initialize(self):
        with self.connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS tasks ("
                "id integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY, "
                "title text NOT NULL CHECK (length(title) BETWEEN 1 AND 120), "
                "done boolean NOT NULL DEFAULT false)"
            )

    def ready(self):
        with self.connect() as connection:
            connection.execute("SELECT 1 FROM tasks LIMIT 1")

    def list(self):
        with self.connect() as connection:
            return connection.execute(
                "SELECT id, title, done FROM tasks ORDER BY id LIMIT 100"
            ).fetchall()

    def create(self, title):
        with self.connect() as connection:
            return connection.execute(
                "INSERT INTO tasks(title) VALUES (%s) RETURNING id, title, done", (title,)
            ).fetchone()

    def update(self, task_id, title, done):
        with self.connect() as connection:
            return connection.execute(
                "UPDATE tasks SET title=%s, done=%s WHERE id=%s RETURNING id, title, done",
                (title, done, task_id),
            ).fetchone()

    def delete(self, task_id):
        with self.connect() as connection:
            return connection.execute(
                "DELETE FROM tasks WHERE id=%s RETURNING id", (task_id,)
            ).fetchone()
