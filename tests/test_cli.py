import importlib.machinery
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
CLI_PATH = REPO_ROOT / "omarchy-idle-timeouts"

loader = importlib.machinery.SourceFileLoader("omarchy_idle_timeouts", str(CLI_PATH))
spec = importlib.util.spec_from_loader("omarchy_idle_timeouts", loader)
cli = importlib.util.module_from_spec(spec)
loader.exec_module(cli)


class IdleTimeoutsCliTests(unittest.TestCase):
    def test_parse_timeout_value(self) -> None:
        self.assertEqual(cli.parse_timeout_value("off"), 0)
        self.assertEqual(cli.parse_timeout_value("0"), 0)
        self.assertEqual(cli.parse_timeout_value("150"), 150)
        self.assertEqual(cli.parse_timeout_value("5m"), 300)
        self.assertEqual(cli.parse_timeout_value("1h"), 3600)
        with self.assertRaises(ValueError):
            cli.parse_timeout_value("5")
        with self.assertRaises(ValueError):
            cli.parse_timeout_value("999999")

    def test_update_preserves_existing_shell_json_keys(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg"
            state = Path(tmp) / "state"
            shell_path = cfg / "omarchy" / "shell.json"
            shell_path.parent.mkdir(parents=True)
            shell_path.write_text(
                json.dumps({"version": 1, "bar": {"position": "top"}, "customKey": True}),
                encoding="utf-8",
            )
            env = {"XDG_CONFIG_HOME": str(cfg), "XDG_STATE_HOME": str(state)}
            with mock.patch.dict(os.environ, env):
                cli.update_timeouts(screensaver=300, lock=600)
                updated = json.loads(shell_path.read_text(encoding="utf-8"))
                self.assertEqual(updated["version"], 1)
                self.assertEqual(updated["bar"], {"position": "top"})
                self.assertTrue(updated["customKey"])
                self.assertEqual(updated["idle"], {"screensaver": 300, "lock": 600})

                status = cli.build_status()
                self.assertEqual(status["active_preset"], "relaxed")
                self.assertEqual(status["bar_text"], "Idle 5m/10m")

    def test_stay_awake_toggle_and_cli_commands(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = {"XDG_CONFIG_HOME": f"{tmp}/cfg", "XDG_STATE_HOME": f"{tmp}/state"}
            with mock.patch.dict(os.environ, env):
                self.assertEqual(cli.main(["preset", "presentation"]), 0)
                st = cli.build_status()
                self.assertEqual(st["screensaver"], 900)
                self.assertEqual(st["lock"], 1800)

                self.assertEqual(cli.main(["stay-awake", "toggle"]), 0)
                self.assertTrue(cli.build_status()["stay_awake"])
                self.assertEqual(cli.build_status()["bar_text"], "Awake")

                self.assertEqual(cli.main(["stay-awake", "off"]), 0)
                self.assertFalse(cli.build_status()["stay_awake"])

                self.assertEqual(cli.main(["reset"]), 0)
                st2 = cli.build_status()
                self.assertEqual(st2["screensaver"], 150)
                self.assertEqual(st2["lock"], 300)


if __name__ == "__main__":
    unittest.main()
