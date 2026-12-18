import json
import os
import tempfile
import unittest
from pathlib import Path

from linux_mentor import config


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.brain = self.root / "Brain"
        self.brain.mkdir()
        self.old = {k: os.environ.get(k) for k in ("XDG_CONFIG_HOME", "XDG_STATE_HOME", "HOME")}
        os.environ["XDG_CONFIG_HOME"] = str(self.root / "xdg-config")
        os.environ["XDG_STATE_HOME"] = str(self.root / "xdg-state")
        os.environ["HOME"] = str(self.root)

    def tearDown(self):
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.tmp.cleanup()

    def test_load_raises_not_installed_without_file(self):
        with self.assertRaises(config.NotInstalledError):
            config.load()

    def test_default_config_values(self):
        cfg = config.default_config(self.brain, "serwer")
        self.assertEqual(cfg.model, "opencode-go/deepseek-v4.1-flash")
        self.assertEqual(cfg.agent, "linux-mentor")
        self.assertEqual(cfg.machine, "serwer")
        self.assertEqual(cfg.exercise_dir, self.root / "linux-cwiczenia")

    def test_save_then_load_roundtrip(self):
        cfg = config.default_config(self.brain, "komputer")
        config.save(cfg)
        self.assertEqual(config.load(), cfg)
        self.assertEqual(config.state_dir(), self.root / "xdg-state" / "linux-mentor")

    def test_invalid_machine_raises_config_error(self):
        cfg = config.default_config(self.brain, "komputer")
        config.save(cfg)
        path = config.config_path()
        data = json.loads(path.read_text(encoding="utf-8"))
        data["machine"] = "laptop"
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(config.ConfigError):
            config.load()

    def test_missing_brain_raises_config_error(self):
        cfg = config.default_config(self.brain, "komputer")
        config.save(cfg)
        (self.brain / "Start.md").unlink(missing_ok=True)
        self.brain.rmdir()
        with self.assertRaises(config.ConfigError):
            config.load()
