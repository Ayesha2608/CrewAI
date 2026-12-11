import sqlite3
from pathlib import Path

from .models import RunResult


class Store:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute("""CREATE TABLE IF NOT EXISTS runs (
                run_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, order_id TEXT NOT NULL,
                mode TEXT NOT NULL, snapshot TEXT NOT NULL, approved_plan_id TEXT
            )""")

    def _connect(self):
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def save(self, result: RunResult):
        with self._connect() as connection:
            connection.execute("INSERT INTO runs VALUES (?, ?, ?, ?, ?, NULL)",
                               (result.run_id, result.created_at, result.order.order_id, result.mode, result.model_dump_json()))

    def get(self, run_id: str):
        with self._connect() as connection:
            row = connection.execute("SELECT snapshot FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        if row is None:
            raise ValueError("Run not found.")
        return RunResult.model_validate_json(row["snapshot"])

    def approve(self, run_id: str, plan_id: str):
        result = self.get(run_id)
        if not any(p.plan_id == plan_id and p.feasible for p in result.plans):
            raise ValueError("Only a feasible plan from this saved run can be approved.")
        with self._connect() as connection:
            connection.execute("UPDATE runs SET approved_plan_id = ? WHERE run_id = ?", (plan_id, run_id))

    def history(self):
        with self._connect() as connection:
            return [dict(row) for row in connection.execute(
                "SELECT run_id, created_at, order_id, mode, approved_plan_id FROM runs ORDER BY created_at DESC LIMIT 100")]
