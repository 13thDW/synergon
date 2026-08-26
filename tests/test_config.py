"""Tests for config module."""

import os
import platform
import tempfile
import unittest
from pathlib import Path

from synergon.config import FederationConfig, MachineSpec, get_local_capabilities


class TestMachineSpec(unittest.TestCase):
    def test_from_dict_minimal(self):
        spec = MachineSpec.from_dict({"name": "box", "host": "10.0.0.1"})
        self.assertEqual(spec.name, "box")
        self.assertEqual(spec.host, "10.0.0.1")
        self.assertEqual(spec.user, "ghost")
        self.assertEqual(spec.port, 22)
        self.assertIsNone(spec.ssh_key)

    def test_from_dict_full(self):
        spec = MachineSpec.from_dict({
            "name": "friday",
            "host": "192.168.1.152",
            "user": "whaler",
            "port": 2222,
            "ssh_key": "~/.ssh/id_rsa",
            "role": "coding",
            "tags": ["gpu", "primary"],
            "capabilities": {"ram_gb": 32, "gpu": "apple-metal"},
        })
        self.assertEqual(spec.user, "whaler")
        self.assertEqual(spec.port, 2222)
        self.assertEqual(spec.role, "coding")
        self.assertIn("gpu", spec.tags)
        self.assertEqual(spec.capabilities["ram_gb"], 32)

    def test_roundtrip(self):
        original = MachineSpec(
            name="test", host="1.2.3.4", user="root", port=22,
            ssh_key="/keys/k", role="server", tags=["a", "b"],
            capabilities={"ram_gb": 8},
        )
        restored = MachineSpec.from_dict(original.to_dict())
        self.assertEqual(original.name, restored.name)
        self.assertEqual(original.host, restored.host)
        self.assertEqual(original.role, restored.role)
        self.assertEqual(original.tags, restored.tags)

    def test_to_dict_omits_defaults(self):
        spec = MachineSpec(name="x", host="y", user="ghost")
        d = spec.to_dict()
        self.assertNotIn("port", d)
        self.assertNotIn("ssh_key", d)
        self.assertNotIn("role", d)
        self.assertNotIn("tags", d)


class TestFederationConfig(unittest.TestCase):
    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            machines_file = Path(tmpdir) / "machines.yaml"
            import synergon.config as cfg_mod
            orig_file = cfg_mod.MACHINES_FILE
            orig_dir = cfg_mod.CONFIG_DIR
            cfg_mod.MACHINES_FILE = machines_file
            cfg_mod.CONFIG_DIR = Path(tmpdir)
            try:
                config = FederationConfig(name="testnet")
                config.machines.append(MachineSpec(name="a", host="10.0.0.1", user="u"))
                config.machines.append(MachineSpec(name="b", host="10.0.0.2", user="v", role="server"))
                config.save()

                loaded = FederationConfig.load()
                self.assertEqual(loaded.name, "testnet")
                self.assertEqual(len(loaded.machines), 2)
                self.assertEqual(loaded.machines[0].name, "a")
                self.assertEqual(loaded.machines[1].role, "server")
            finally:
                cfg_mod.MACHINES_FILE = orig_file
                cfg_mod.CONFIG_DIR = orig_dir

    def test_get_machine(self):
        config = FederationConfig()
        config.machines.append(MachineSpec(name="alpha", host="1.1.1.1", user="u"))
        config.machines.append(MachineSpec(name="beta", host="2.2.2.2", user="u"))
        self.assertEqual(config.get_machine("alpha").host, "1.1.1.1")
        self.assertEqual(config.get_machine("beta").host, "2.2.2.2")
        self.assertIsNone(config.get_machine("gamma"))

    def test_load_missing_file(self):
        import synergon.config as cfg_mod
        orig = cfg_mod.MACHINES_FILE
        cfg_mod.MACHINES_FILE = Path("/nonexistent/path/machines.yaml")
        try:
            config = FederationConfig.load()
            self.assertEqual(config.name, "default")
            self.assertEqual(len(config.machines), 0)
        finally:
            cfg_mod.MACHINES_FILE = orig


class TestLocalCapabilities(unittest.TestCase):
    def test_returns_dict(self):
        caps = get_local_capabilities()
        self.assertIn("os", caps)
        self.assertIn("arch", caps)
        self.assertIn("ram_gb", caps)
        self.assertIn("cpu_count", caps)
        self.assertIn("gpu", caps)
        self.assertIsInstance(caps["ram_gb"], float)
        self.assertGreater(caps["ram_gb"], 0)

    def test_gpu_detection(self):
        caps = get_local_capabilities()
        if platform.system() == "Darwin" and platform.machine() == "arm64":
            self.assertEqual(caps["gpu"], "apple-metal")
        else:
            self.assertEqual(caps["gpu"], "none")


if __name__ == "__main__":
    unittest.main()
