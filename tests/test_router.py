"""Tests for task router."""

import unittest

from synergon.config import FederationConfig, MachineSpec
from synergon.router import pick_machine, pick_machine_for_task, score_machine


def _make_federation() -> FederationConfig:
    config = FederationConfig(name="test")
    config.machines = [
        MachineSpec(
            name="friday", host="192.168.1.152", user="whaler",
            role="coding", tags=["gpu", "primary"],
            capabilities={"ram_gb": 32.0, "gpu": "apple-metal", "os": "darwin"},
        ),
        MachineSpec(
            name="jarvis", host="jarvis.local", user="ghost",
            role="voice", tags=["research"],
            capabilities={"ram_gb": 16.0, "gpu": "none", "os": "darwin"},
        ),
        MachineSpec(
            name="bastion", host="192.168.1.211", user="ghost",
            role="server", tags=["monitoring", "backup"],
            capabilities={"ram_gb": 15.5, "gpu": "none", "os": "linux"},
        ),
    ]
    return config


class TestPickMachine(unittest.TestCase):
    def setUp(self):
        self.config = _make_federation()

    def test_no_constraints_picks_most_ram(self):
        m = pick_machine(self.config)
        self.assertEqual(m.name, "friday")

    def test_filter_by_tag(self):
        m = pick_machine(self.config, tag="monitoring")
        self.assertEqual(m.name, "bastion")

    def test_filter_by_role(self):
        m = pick_machine(self.config, role="voice")
        self.assertEqual(m.name, "jarvis")

    def test_filter_by_gpu(self):
        m = pick_machine(self.config, gpu=True)
        self.assertEqual(m.name, "friday")

    def test_filter_by_min_ram(self):
        m = pick_machine(self.config, min_ram_gb=20)
        self.assertEqual(m.name, "friday")

    def test_no_match_returns_none(self):
        m = pick_machine(self.config, tag="nonexistent")
        self.assertIsNone(m)

    def test_exclude(self):
        m = pick_machine(self.config, exclude=["friday"])
        self.assertEqual(m.name, "jarvis")

    def test_exclude_all_returns_none(self):
        m = pick_machine(self.config, exclude=["friday", "jarvis", "bastion"])
        self.assertIsNone(m)

    def test_multiple_filters(self):
        m = pick_machine(self.config, role="server", tag="backup")
        self.assertEqual(m.name, "bastion")

    def test_gpu_filter_excludes_non_gpu(self):
        m = pick_machine(self.config, gpu=True, exclude=["friday"])
        self.assertIsNone(m)


class TestPickMachineForTask(unittest.TestCase):
    def setUp(self):
        self.config = _make_federation()

    def test_coding_picks_gpu_machine(self):
        m = pick_machine_for_task(self.config, "coding")
        self.assertEqual(m.name, "friday")

    def test_monitoring_picks_server(self):
        m = pick_machine_for_task(self.config, "monitoring")
        self.assertEqual(m.name, "bastion")

    def test_voice_picks_voice_role(self):
        m = pick_machine_for_task(self.config, "voice")
        self.assertEqual(m.name, "jarvis")

    def test_unknown_type_falls_back(self):
        m = pick_machine_for_task(self.config, "random_thing")
        self.assertIsNotNone(m)

    def test_empty_federation(self):
        empty = FederationConfig()
        m = pick_machine_for_task(empty, "coding")
        self.assertIsNone(m)

    def test_deploy_prefers_linux(self):
        m = pick_machine_for_task(self.config, "deploy")
        self.assertEqual(m.name, "bastion")

    def test_download_picks_server(self):
        m = pick_machine_for_task(self.config, "download")
        self.assertEqual(m.name, "bastion")


class TestScoreMachine(unittest.TestCase):
    def test_more_ram_higher_score(self):
        big = MachineSpec(name="big", host="a", user="u", capabilities={"ram_gb": 32, "cpu_count": 4})
        small = MachineSpec(name="small", host="b", user="u", capabilities={"ram_gb": 8, "cpu_count": 4})
        self.assertGreater(score_machine(big), score_machine(small))

    def test_gpu_bonus(self):
        with_gpu = MachineSpec(name="g", host="a", user="u", capabilities={"ram_gb": 16, "gpu": "apple-metal"})
        no_gpu = MachineSpec(name="n", host="b", user="u", capabilities={"ram_gb": 16, "gpu": "none"})
        self.assertGreater(
            score_machine(with_gpu, prefer_gpu=True),
            score_machine(no_gpu, prefer_gpu=True),
        )
        self.assertAlmostEqual(score_machine(with_gpu), score_machine(no_gpu), places=1)

    def test_os_bonus(self):
        linux = MachineSpec(name="l", host="a", user="u", capabilities={"ram_gb": 16, "os": "linux"})
        darwin = MachineSpec(name="d", host="b", user="u", capabilities={"ram_gb": 16, "os": "darwin"})
        self.assertGreater(
            score_machine(linux, prefer_os="linux"),
            score_machine(darwin, prefer_os="linux"),
        )

    def test_empty_capabilities(self):
        m = MachineSpec(name="bare", host="a", user="u")
        s = score_machine(m)
        self.assertEqual(s, 0.5)


if __name__ == "__main__":
    unittest.main()
