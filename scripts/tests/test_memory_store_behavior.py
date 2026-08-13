from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
MEMORY_STORE = ROOT / "scripts" / "memory_store.py"
sys.path.insert(0, str(ROOT / "scripts"))

import memory_store  # noqa: E402


@contextmanager
def open_database(path: Path):
    connection = sqlite3.connect(path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


class MemoryStoreBehaviorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)
        self.db = self.root / "memory.sqlite"

    def run_cli(
        self,
        *arguments: str,
        stdin: str | None = None,
        expected: int | None = 0,
    ) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUTF8"] = "1"
        result = subprocess.run(
            [sys.executable, "-B", str(MEMORY_STORE), *arguments],
            cwd=ROOT,
            env=env,
            input=stdin,
            text=True,
            encoding="utf-8",
            capture_output=True,
            timeout=30,
            check=False,
        )
        if expected is not None:
            self.assertEqual(
                result.returncode,
                expected,
                result.stdout + result.stderr,
            )
        return result

    def initialize(self, db: Path | None = None) -> None:
        target = db or self.db
        self.run_cli("init", "--db-path", str(target), stdin="yes\n")

    def add_object(self, db: Path | None = None, code_name: str = "Synthetic-A") -> str:
        target = db or self.db
        result = self.run_cli(
            "add-object",
            "--db-path",
            str(target),
            "--code-name",
            code_name,
        )
        match = re.search(r"Object created:\s+([0-9a-f-]+)", result.stdout)
        self.assertIsNotNone(match, result.stdout)
        return match.group(1)

    @staticmethod
    def counts(db: Path) -> dict[str, int]:
        with open_database(db) as connection:
            return {
                table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                for table in ("objects", "events", "facts", "hypotheses", "audit_log")
            }

    def add_event(self, object_id: str, expected: int | None = 0) -> subprocess.CompletedProcess[str]:
        return self.run_cli(
            "add-event",
            "--db-path",
            str(self.db),
            "--object-id",
            object_id,
            "--event-type",
            "important_conversation",
            "--summary",
            "synthetic event",
            "--source",
            "observed-event",
            expected=expected,
        )

    def add_fact(self, object_id: str, fact: str = "synthetic fact", expected: int | None = 0) -> subprocess.CompletedProcess[str]:
        return self.run_cli(
            "add-fact",
            "--db-path",
            str(self.db),
            "--object-id",
            object_id,
            "--fact",
            fact,
            "--source-category",
            "user-confirmed",
            expected=expected,
        )

    def add_hypothesis(self, object_id: str, expected: int | None = 0) -> subprocess.CompletedProcess[str]:
        return self.run_cli(
            "add-hypothesis",
            "--db-path",
            str(self.db),
            "--object-id",
            object_id,
            "--hypothesis",
            "synthetic inference",
            "--basis",
            "synthetic basis",
            "--falsification",
            "synthetic counterevidence",
            expected=expected,
        )

    def test_pause_blocks_every_object_data_write_until_resume(self) -> None:
        self.initialize()
        object_id = self.add_object()
        self.run_cli("pause", "--db-path", str(self.db), "--object-id", object_id)

        blocked = (
            self.add_event(object_id, expected=None),
            self.add_fact(object_id, expected=None),
            self.add_hypothesis(object_id, expected=None),
        )
        for result in blocked:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("paused", (result.stdout + result.stderr).lower())
        self.assertEqual(
            self.counts(self.db),
            {"objects": 1, "events": 0, "facts": 0, "hypotheses": 0, "audit_log": 2},
        )

        self.run_cli("resume", "--db-path", str(self.db), "--object-id", object_id)
        self.add_event(object_id)
        self.add_fact(object_id)
        self.add_hypothesis(object_id)
        self.assertEqual(
            self.counts(self.db),
            {"objects": 1, "events": 1, "facts": 1, "hypotheses": 1, "audit_log": 6},
        )

    def test_unknown_provenance_is_rejected_without_writing_data_or_audit(self) -> None:
        self.initialize()
        object_id = self.add_object()
        event = self.run_cli(
            "add-event",
            "--db-path",
            str(self.db),
            "--object-id",
            object_id,
            "--summary",
            "unattributed event",
            "--source",
            "unknown",
            expected=None,
        )
        fact = self.run_cli(
            "add-fact",
            "--db-path",
            str(self.db),
            "--object-id",
            object_id,
            "--fact",
            "unattributed fact",
            "--source-category",
            "unknown",
            expected=None,
        )
        for result in (event, fact):
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("unknown", (result.stdout + result.stderr).lower())
        self.assertEqual(
            self.counts(self.db),
            {"objects": 1, "events": 0, "facts": 0, "hypotheses": 0, "audit_log": 1},
        )

    def test_undo_last_reverses_each_data_write_and_keeps_a_non_sensitive_audit(self) -> None:
        self.initialize()
        object_id = self.add_object()
        self.add_fact(object_id, "private synthetic fact")
        self.add_event(object_id)

        self.run_cli(
            "undo-last",
            "--db-path",
            str(self.db),
            "--object-id",
            object_id,
            stdin="yes\n",
        )
        counts = self.counts(self.db)
        self.assertEqual((counts["events"], counts["facts"]), (0, 1))

        with open_database(self.db) as connection:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                "SELECT action, target_table, target_id, reversible, reversed_at, detail "
                "FROM audit_log WHERE object_id=? ORDER BY rowid",
                (object_id,),
            ).fetchall()
        event_audit = next(row for row in rows if row["action"] == "add-event")
        self.assertEqual(event_audit["target_table"], "events")
        self.assertTrue(event_audit["target_id"])
        self.assertEqual(event_audit["reversible"], 1)
        self.assertTrue(event_audit["reversed_at"])
        self.assertNotIn("synthetic event", event_audit["detail"])
        undo_audit = rows[-1]
        self.assertEqual(undo_audit["action"], "undo")
        self.assertEqual(undo_audit["target_table"], "events")
        self.assertEqual(undo_audit["target_id"], event_audit["target_id"])

        self.run_cli(
            "undo-last",
            "--db-path",
            str(self.db),
            "--object-id",
            object_id,
            stdin="yes\n",
        )
        counts = self.counts(self.db)
        self.assertEqual((counts["events"], counts["facts"]), (0, 0))
        with open_database(self.db) as connection:
            audit_text = "\n".join(
                row[0] or "" for row in connection.execute("SELECT detail FROM audit_log")
            )
        self.assertNotIn("private synthetic fact", audit_text)

        no_more = self.run_cli(
            "undo-last",
            "--db-path",
            str(self.db),
            "--object-id",
            object_id,
            stdin="yes\n",
            expected=None,
        )
        self.assertNotEqual(no_more.returncode, 0)
        self.assertIn("reversible", (no_more.stdout + no_more.stderr).lower())

    def test_legacy_database_migrates_and_new_writes_are_reversible(self) -> None:
        with open_database(self.db) as connection:
            connection.executescript(
                """
                CREATE TABLE objects (
                    id TEXT PRIMARY KEY,
                    code_name TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active'
                );
                CREATE TABLE facts (
                    id TEXT PRIMARY KEY,
                    object_id TEXT NOT NULL REFERENCES objects(id) ON DELETE CASCADE,
                    fact TEXT NOT NULL,
                    source_category TEXT NOT NULL,
                    verified TEXT NOT NULL DEFAULT 'unverified',
                    created_at TEXT NOT NULL,
                    superseded_by TEXT
                );
                CREATE TABLE audit_log (
                    id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    action TEXT NOT NULL,
                    object_id TEXT,
                    detail TEXT
                );
                INSERT INTO objects VALUES ('legacy-object', 'Legacy', '2026-01-01T00:00:00Z', 'active');
                INSERT INTO facts VALUES (
                    'legacy-fact', 'legacy-object', 'legacy data', 'user-confirmed',
                    'unverified', '2026-01-01T00:00:00Z', NULL
                );
                INSERT INTO audit_log VALUES (
                    'legacy-audit', '2026-01-01T00:00:00Z', 'add-fact',
                    'legacy-object', '{"fact":"legacy data"}'
                );
                """
            )
        self.db.with_suffix(".consent.json").write_text(
            json.dumps({"scope": "legacy opt-in"}),
            encoding="utf-8",
        )

        self.add_fact("legacy-object", "new reversible fact")
        self.run_cli(
            "undo-last",
            "--db-path",
            str(self.db),
            "--object-id",
            "legacy-object",
            stdin="yes\n",
        )

        with open_database(self.db) as connection:
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(audit_log)")
            }
            facts = connection.execute(
                "SELECT id, fact FROM facts ORDER BY id"
            ).fetchall()
            legacy_audit = connection.execute(
                "SELECT reversible, target_id, detail FROM audit_log WHERE id='legacy-audit'"
            ).fetchone()
        self.assertTrue(
            {"target_table", "target_id", "reversible", "reversed_at"}.issubset(columns)
        )
        self.assertEqual(facts, [("legacy-fact", "legacy data")])
        self.assertEqual(legacy_audit[0:2], (0, None))
        self.assertNotIn("legacy data", legacy_audit[2])
        self.assertIn("not reversible", legacy_audit[2])

    def test_migration_purges_orphans_left_by_legacy_forget_behavior(self) -> None:
        with open_database(self.db) as connection:
            for statement in memory_store.CREATE_STATEMENTS:
                connection.execute(statement)
            connection.execute(
                "INSERT INTO facts "
                "(id, object_id, fact, source_category, created_at) "
                "VALUES ('orphan-fact', 'forgotten-object', 'private orphan', "
                "'user-confirmed', '2026-01-01T00:00:00Z')"
            )
            connection.execute(
                "INSERT INTO audit_log "
                "(id, timestamp, action, object_id, detail) "
                "VALUES ('orphan-audit', '2026-01-01T00:00:00Z', 'add-fact', "
                "'forgotten-object', '{\"fact\":\"private orphan\"}')"
            )
            connection.execute("PRAGMA user_version=1")

        self.run_cli("status", "--db-path", str(self.db), expected=0)
        self.assertEqual(
            self.counts(self.db),
            {"objects": 0, "events": 0, "facts": 0, "hypotheses": 0, "audit_log": 0},
        )
        with open_database(self.db) as connection:
            self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_forget_object_cascades_after_reopen_and_removes_its_audit(self) -> None:
        self.initialize()
        object_id = self.add_object()
        self.add_event(object_id)
        self.add_fact(object_id)
        self.add_hypothesis(object_id)
        self.run_cli("pause", "--db-path", str(self.db), "--object-id", object_id)

        self.run_cli(
            "forget-object",
            "--db-path",
            str(self.db),
            "--object-id",
            object_id,
            stdin="yes\n",
        )

        self.assertEqual(
            self.counts(self.db),
            {"objects": 0, "events": 0, "facts": 0, "hypotheses": 0, "audit_log": 0},
        )
        with open_database(self.db) as reopened:
            self.assertEqual(reopened.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_forget_object_rolls_back_if_a_cascade_delete_fails(self) -> None:
        self.initialize()
        object_id = self.add_object()
        self.add_fact(object_id)
        before = self.counts(self.db)
        with open_database(self.db) as connection:
            connection.execute(
                "CREATE TRIGGER block_fact_delete BEFORE DELETE ON facts "
                "BEGIN SELECT RAISE(ABORT, 'injected cascade failure'); END"
            )

        failed = self.run_cli(
            "forget-object",
            "--db-path",
            str(self.db),
            "--object-id",
            object_id,
            stdin="yes\n",
            expected=None,
        )
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(self.counts(self.db), before)

    def test_undo_rolls_back_data_delete_if_audit_insert_fails(self) -> None:
        self.initialize()
        object_id = self.add_object()
        self.add_event(object_id)
        with open_database(self.db) as connection:
            connection.execute(
                "CREATE TRIGGER block_undo_audit BEFORE INSERT ON audit_log "
                "WHEN NEW.action='undo' "
                "BEGIN SELECT RAISE(ABORT, 'injected undo audit failure'); END"
            )

        failed = self.run_cli(
            "undo-last",
            "--db-path",
            str(self.db),
            "--object-id",
            object_id,
            stdin="yes\n",
            expected=None,
        )
        self.assertNotEqual(failed.returncode, 0)
        with open_database(self.db) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM events").fetchone()[0], 1)
            audit = connection.execute(
                "SELECT reversed_at FROM audit_log WHERE action='add-event'"
            ).fetchone()
            self.assertIsNotNone(audit)
            self.assertIsNone(audit[0])

    def test_schema_migration_rolls_back_if_an_alter_is_denied(self) -> None:
        with open_database(self.db) as connection:
            connection.executescript(
                """
                CREATE TABLE objects (
                    id TEXT PRIMARY KEY,
                    code_name TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active'
                );
                CREATE TABLE audit_log (
                    id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    action TEXT NOT NULL,
                    object_id TEXT,
                    detail TEXT
                );
                """
            )

        connection = sqlite3.connect(self.db)
        alter_calls = 0

        def deny_second_alter(action, _arg1, _arg2, _database, _trigger):
            nonlocal alter_calls
            if action == sqlite3.SQLITE_ALTER_TABLE:
                alter_calls += 1
                if alter_calls == 2:
                    return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        try:
            connection.set_authorizer(deny_second_alter)
            with self.assertRaises(sqlite3.DatabaseError):
                memory_store.migrate_schema(connection)
            # Python 3.10's sqlite3 wrapper does not reliably clear an
            # authorizer with None on every platform. Install an explicit
            # allow-all callback before inspecting the rolled-back schema.
            connection.set_authorizer(lambda *_args: sqlite3.SQLITE_OK)
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(audit_log)")
            }
            tables = {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
        finally:
            connection.close()
        self.assertGreaterEqual(alter_calls, 2)
        self.assertNotIn("target_table", columns)
        self.assertNotIn("events", tables)
        self.assertNotIn("facts", tables)
        self.assertNotIn("hypotheses", tables)


if __name__ == "__main__":
    unittest.main()
