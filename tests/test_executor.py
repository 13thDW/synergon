"""Tests for executor module."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from synergon.config import FederationConfig, MachineSpec
from synergon.executor import execute_task
from synergon.ssh import ExecResult
from synergon.tasks import TaskStore, TaskStatus


class TestExecuteTask(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.store = TaskStore(db_path=Path(self._tmpdir.name) / "test.db")
        self.config = FederationConfig(name="test")
        self.config.machines.append(
            MachineSpec(name="box", host="10.0.0.1", user="u",
                        capabilities={"ram_gb": 16, "gpu": "none"})
        )

    def tearDown(self):
        self.store.close()
        self._tmpdir.cleanup()

    @patch("synergon.executor.run_sync")
    def test_execute_success(self, mock_run):
        mock_run.return_value = ExecResult(
            machine="box", command="uptime", stdout="up 5 days", stderr="", exit_code=0,
        )
        result = execute_task(self.config, self.store, "uptime", target="box")
        self.assertTrue(result.ok)
        self.assertEqual(result.stdout, "up 5 days")
        tasks = self.store.list_recent()
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].status, TaskStatus.DONE)

    @patch("synergon.executor.run_sync")
    def test_execute_failure(self, mock_run):
        mock_run.return_value = ExecResult(
            machine="box", command="bad", stdout="", stderr="not found", exit_code=127,
        )
        result = execute_task(self.config, self.store, "bad", target="box")
        self.assertFalse(result.ok)
        tasks = self.store.list_recent()
        self.assertEqual(tasks[0].status, TaskStatus.FAILED)

    @patch("synergon.executor.run_sync")
    def test_execute_ssh_exception(self, mock_run):
        mock_run.side_effect = ConnectionRefusedError("refused")
        with self.assertRaises(ConnectionRefusedError):
            execute_task(self.config, self.store, "cmd", target="box")
        tasks = self.store.list_recent()
        self.assertEqual(tasks[0].status, TaskStatus.FAILED)
        self.assertIn("refused", tasks[0].stderr)

    def test_unknown_target_raises(self):
        with self.assertRaises(ValueError):
            execute_task(self.config, self.store, "cmd", target="nosuch")

    def test_empty_federation_raises(self):
        empty = FederationConfig()
        with self.assertRaises(ValueError):
            execute_task(empty, self.store, "cmd")

    @patch("synergon.executor.run_sync")
    def test_auto_route(self, mock_run):
        mock_run.return_value = ExecResult(
            machine="box", command="ls", stdout="file.txt", stderr="", exit_code=0,
        )
        result = execute_task(self.config, self.store, "ls")
        self.assertTrue(result.ok)
        tasks = self.store.list_recent()
        self.assertEqual(tasks[0].target, "box")


class TestExecResult(unittest.TestCase):
    def test_ok_property(self):
        r = ExecResult(machine="m", command="c", stdout="out", stderr="", exit_code=0)
        self.assertTrue(r.ok)

    def test_not_ok(self):
        r = ExecResult(machine="m", command="c", stdout="", stderr="err", exit_code=1)
        self.assertFalse(r.ok)

    def test_output_on_success(self):
        r = ExecResult(machine="m", command="c", stdout="  hello  \n", stderr="", exit_code=0)
        self.assertEqual(r.output, "hello")

    def test_output_on_failure(self):
        r = ExecResult(machine="m", command="c", stdout="", stderr="  oops  \n", exit_code=1)
        self.assertEqual(r.output, "oops")


if __name__ == "__main__":
    unittest.main()
