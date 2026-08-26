"""Tests for task store."""

import tempfile
import unittest
from pathlib import Path

from synergon.tasks import TaskStore, TaskStatus


class TestTaskStore(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "test.db"
        self.store = TaskStore(db_path=self.db_path)

    def tearDown(self):
        self.store.close()
        self._tmpdir.cleanup()

    def test_create_task(self):
        task = self.store.create("uptime", "bastion")
        self.assertEqual(len(task.id), 12)
        self.assertEqual(task.command, "uptime")
        self.assertEqual(task.target, "bastion")
        self.assertEqual(task.status, TaskStatus.PENDING)
        self.assertTrue(task.created_at)

    def test_get_task(self):
        created = self.store.create("ls", "friday")
        fetched = self.store.get(created.id)
        self.assertIsNotNone(fetched)
        self.assertEqual(fetched.command, "ls")

    def test_get_missing_returns_none(self):
        self.assertIsNone(self.store.get("nonexistent"))

    def test_update_running(self):
        task = self.store.create("cmd", "host")
        self.store.update_status(task.id, TaskStatus.RUNNING)
        updated = self.store.get(task.id)
        self.assertEqual(updated.status, TaskStatus.RUNNING)
        self.assertIsNotNone(updated.started_at)

    def test_update_done(self):
        task = self.store.create("cmd", "host")
        self.store.update_status(task.id, TaskStatus.RUNNING)
        self.store.update_status(
            task.id, TaskStatus.DONE,
            stdout="output here", stderr="", exit_code=0,
        )
        updated = self.store.get(task.id)
        self.assertEqual(updated.status, TaskStatus.DONE)
        self.assertEqual(updated.stdout, "output here")
        self.assertEqual(updated.exit_code, 0)
        self.assertIsNotNone(updated.finished_at)

    def test_update_failed(self):
        task = self.store.create("bad", "host")
        self.store.update_status(
            task.id, TaskStatus.FAILED,
            stderr="connection refused", exit_code=1,
        )
        updated = self.store.get(task.id)
        self.assertEqual(updated.status, TaskStatus.FAILED)
        self.assertEqual(updated.stderr, "connection refused")

    def test_list_recent(self):
        for i in range(5):
            self.store.create(f"cmd{i}", "host")
        tasks = self.store.list_recent(3)
        self.assertEqual(len(tasks), 3)

    def test_list_recent_order(self):
        self.store.create("first", "host")
        self.store.create("second", "host")
        tasks = self.store.list_recent()
        self.assertEqual(tasks[0].command, "second")

    def test_pending(self):
        t1 = self.store.create("a", "host")
        t2 = self.store.create("b", "host")
        self.store.update_status(t1.id, TaskStatus.DONE, exit_code=0)
        pending = self.store.pending()
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0].id, t2.id)

    def test_create_with_task_type(self):
        task = self.store.create("nvidia-smi", "friday", task_type="inference")
        fetched = self.store.get(task.id)
        self.assertEqual(fetched.task_type, "inference")

    def test_empty_store(self):
        self.assertEqual(self.store.list_recent(), [])
        self.assertEqual(self.store.pending(), [])


class TestTaskStoreIsolation(unittest.TestCase):
    def test_two_stores_separate_dbs(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            s1 = TaskStore(db_path=Path(tmpdir) / "a.db")
            s2 = TaskStore(db_path=Path(tmpdir) / "b.db")
            s1.create("cmd1", "host1")
            self.assertEqual(len(s1.list_recent()), 1)
            self.assertEqual(len(s2.list_recent()), 0)
            s1.close()
            s2.close()


if __name__ == "__main__":
    unittest.main()
