import errno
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

    def test_update_retries_and_preserves_concurrent_shell_write(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg"
            state = Path(tmp) / "state"
            shell_path = cfg / "omarchy" / "shell.json"
            shell_path.parent.mkdir(parents=True)
            shell_path.write_text(
                json.dumps({"version": 1, "bar": {"position": "top"}}),
                encoding="utf-8",
            )
            env = {"XDG_CONFIG_HOME": str(cfg), "XDG_STATE_HOME": str(state)}

            real_current_fp = cli._current_fingerprint
            injected = {"done": False}

            def racing_current_fp(path: Path):
                if not injected["done"]:
                    injected["done"] = True
                    # Simulate stock shell saving a new setting after snapshot_shell_json()
                    tmp_race = path.parent / ".shell-concurrent.tmp"
                    tmp_race.write_text(
                        json.dumps({"version": 1, "bar": {"position": "bottom"}, "theme": "tokyo"}),
                        encoding="utf-8",
                    )
                    os.replace(tmp_race, path)
                return real_current_fp(path)

            with mock.patch.dict(os.environ, env), mock.patch.object(
                cli, "_current_fingerprint", side_effect=racing_current_fp
            ):
                cli.update_timeouts(screensaver=300, lock=600)
                updated = json.loads(shell_path.read_text(encoding="utf-8"))
                self.assertEqual(updated["bar"], {"position": "bottom"})
                self.assertEqual(updated["theme"], "tokyo")
                self.assertEqual(updated["idle"], {"screensaver": 300, "lock": 600})

    def test_update_aborts_without_overwriting_on_persistent_conflict(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg"
            state = Path(tmp) / "state"
            shell_path = cfg / "omarchy" / "shell.json"
            shell_path.parent.mkdir(parents=True)
            shell_path.write_text(
                json.dumps({"version": 1, "bar": {"position": "top"}}),
                encoding="utf-8",
            )
            env = {"XDG_CONFIG_HOME": str(cfg), "XDG_STATE_HOME": str(state)}

            with mock.patch.dict(os.environ, env), mock.patch.object(
                cli, "_current_fingerprint", return_value=(0, 0, 0, 0, "different")
            ):
                with self.assertRaises(cli.ShellJsonConflictError):
                    cli.update_timeouts(screensaver=300, lock=600, max_retries=2)
                untouched = json.loads(shell_path.read_text(encoding="utf-8"))
                self.assertNotIn("idle", untouched)

    def test_update_handles_dangling_shell_json_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg"
            state = Path(tmp) / "state"
            shell_path = cfg / "omarchy" / "shell.json"
            shell_path.parent.mkdir(parents=True)
            shell_path.symlink_to(Path(tmp) / "nonexistent-target.json")
            env = {"XDG_CONFIG_HOME": str(cfg), "XDG_STATE_HOME": str(state)}
            with mock.patch.dict(os.environ, env):
                cli.update_timeouts(screensaver=300, lock=600)
                updated = json.loads(shell_path.read_text(encoding="utf-8"))
                self.assertEqual(updated["idle"], {"screensaver": 300, "lock": 600})

    def test_update_preserves_concurrent_shell_write_landing_after_fingerprint_check(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg"
            state = Path(tmp) / "state"
            shell_path = cfg / "omarchy" / "shell.json"
            shell_path.parent.mkdir(parents=True)
            shell_path.write_text(
                json.dumps({"version": 1, "bar": {"position": "top"}}),
                encoding="utf-8",
            )
            env = {"XDG_CONFIG_HOME": str(cfg), "XDG_STATE_HOME": str(state)}

            real_exchange = cli._rename_exchange
            injected = {"done": False}

            def racing_exchange(src: Path | str, dst: Path | str) -> None:
                if not injected["done"]:
                    injected["done"] = True
                    # Simulate an independent shell save landing AFTER _current_fingerprint()
                    # and right before the atomic exchange commits.
                    tmp_race = Path(dst).parent / ".shell-late-race.tmp"
                    tmp_race.write_text(
                        json.dumps({"version": 1, "bar": {"position": "left"}, "font": "JetBrains Mono"}),
                        encoding="utf-8",
                    )
                    os.replace(tmp_race, dst)
                real_exchange(src, dst)

            with mock.patch.dict(os.environ, env), mock.patch.object(
                cli, "_rename_exchange", side_effect=racing_exchange
            ):
                cli.update_timeouts(screensaver=420, lock=840)
                updated = json.loads(shell_path.read_text(encoding="utf-8"))
                self.assertEqual(updated["bar"], {"position": "left"})
                self.assertEqual(updated["font"], "JetBrains Mono")
                self.assertEqual(updated["idle"], {"screensaver": 420, "lock": 840})

    def test_update_restores_concurrent_write_if_retries_exhausted_during_exchange(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg"
            state = Path(tmp) / "state"
            shell_path = cfg / "omarchy" / "shell.json"
            shell_path.parent.mkdir(parents=True)
            shell_path.write_text(
                json.dumps({"version": 1, "bar": {"position": "top"}}),
                encoding="utf-8",
            )
            env = {"XDG_CONFIG_HOME": str(cfg), "XDG_STATE_HOME": str(state)}

            real_exchange = cli._rename_exchange
            injected = {"done": False}

            def racing_exchange(src: Path | str, dst: Path | str) -> None:
                if not injected["done"]:
                    injected["done"] = True
                    tmp_race = Path(dst).parent / ".shell-late-race.tmp"
                    tmp_race.write_text(
                        json.dumps({"version": 1, "bar": {"position": "bottom"}, "theme": "nord"}),
                        encoding="utf-8",
                    )
                    os.replace(tmp_race, dst)
                real_exchange(src, dst)

            with mock.patch.dict(os.environ, env), mock.patch.object(
                cli, "_rename_exchange", side_effect=racing_exchange
            ):
                with self.assertRaises(cli.ShellJsonConflictError):
                    cli.update_timeouts(screensaver=420, lock=840, max_retries=1)
                restored = json.loads(shell_path.read_text(encoding="utf-8"))
                self.assertEqual(restored["bar"], {"position": "bottom"})
                self.assertEqual(restored["theme"], "nord")
                self.assertNotIn("idle", restored)

    def test_update_restores_displaced_save_when_merge_retry_write_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg"
            state = Path(tmp) / "state"
            shell_path = cfg / "omarchy" / "shell.json"
            shell_path.parent.mkdir(parents=True, exist_ok=True)
            shell_path.write_text(
                json.dumps({"version": 1, "bar": {"position": "top"}}),
                encoding="utf-8",
            )
            env = {"XDG_CONFIG_HOME": str(cfg), "XDG_STATE_HOME": str(state)}

            real_exchange = cli._rename_exchange
            real_fsync = cli.os.fsync
            calls = {"exchange": 0, "fsync": 0}

            def racing_exchange(src: Path | str, dst: Path | str) -> None:
                calls["exchange"] += 1
                if calls["exchange"] == 1:
                    tmp_race = Path(dst).parent / ".shell-enospc-race.tmp"
                    tmp_race.write_text(
                        json.dumps({"version": 1, "bar": {"position": "bottom"}, "theme": "gruvbox"}),
                        encoding="utf-8",
                    )
                    os.replace(tmp_race, dst)
                real_exchange(src, dst)

            def failing_second_fsync(fd: int) -> None:
                calls["fsync"] += 1
                if calls["fsync"] == 2:
                    raise OSError(errno.ENOSPC, "No space left on device")
                real_fsync(fd)

            with (
                mock.patch.dict(os.environ, env),
                mock.patch.object(cli, "_rename_exchange", side_effect=racing_exchange),
                mock.patch.object(cli.os, "fsync", side_effect=failing_second_fsync),
            ):
                with self.assertRaises(OSError):
                    cli.update_timeouts(screensaver=420, lock=840, max_retries=3)
                restored = json.loads(shell_path.read_text(encoding="utf-8"))
                self.assertEqual(restored["bar"], {"position": "bottom"})
                self.assertEqual(restored["theme"], "gruvbox")
                self.assertNotIn("idle", restored)

    def test_update_restores_invalid_utf8_concurrent_save_without_deleting_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg"
            state = Path(tmp) / "state"
            shell_path = cfg / "omarchy" / "shell.json"
            shell_path.parent.mkdir(parents=True, exist_ok=True)
            shell_path.write_text(
                json.dumps({"version": 1, "bar": {"position": "top"}}),
                encoding="utf-8",
            )
            env = {"XDG_CONFIG_HOME": str(cfg), "XDG_STATE_HOME": str(state)}

            real_exchange = cli._rename_exchange
            injected = {"done": False}
            bad_bytes = b'{"version": 1, "note": "\xff\xfe invalid utf8"}'

            def racing_exchange(src: Path | str, dst: Path | str) -> None:
                if not injected["done"]:
                    injected["done"] = True
                    tmp_race = Path(dst).parent / ".shell-bad-utf8.tmp"
                    tmp_race.write_bytes(bad_bytes)
                    os.replace(tmp_race, dst)
                real_exchange(src, dst)

            with mock.patch.dict(os.environ, env), mock.patch.object(
                cli, "_rename_exchange", side_effect=racing_exchange
            ):
                with self.assertRaises(cli.ShellJsonConflictError):
                    cli.update_timeouts(screensaver=420, lock=840, max_retries=1)
                self.assertEqual(shell_path.read_bytes(), bad_bytes)

    def test_rollback_preserves_newest_save_if_concurrent_save_lands_between_exchanges(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg"
            state = Path(tmp) / "state"
            shell_path = cfg / "omarchy" / "shell.json"
            shell_path.parent.mkdir(parents=True, exist_ok=True)
            shell_path.write_text(
                json.dumps({"version": 1, "bar": {"position": "top"}}),
                encoding="utf-8",
            )
            env = {"XDG_CONFIG_HOME": str(cfg), "XDG_STATE_HOME": str(state)}

            real_exchange = cli._rename_exchange
            step = {"n": 0}

            def racing_exchange(src: Path | str, dst: Path | str) -> None:
                step["n"] += 1
                if step["n"] == 1:
                    # Save A lands before the initial exchange.
                    p = Path(dst).parent / ".save-a.tmp"
                    p.write_text(json.dumps({"version": 1, "save": "A"}), encoding="utf-8")
                    os.replace(p, dst)
                elif step["n"] == 2:
                    # Save B lands before the first rollback exchange.
                    p = Path(dst).parent / ".save-b.tmp"
                    p.write_text(json.dumps({"version": 1, "save": "B"}), encoding="utf-8")
                    os.replace(p, dst)
                elif step["n"] == 3:
                    # Save C lands before the second rollback exchange.
                    p = Path(dst).parent / ".save-c.tmp"
                    p.write_text(json.dumps({"version": 1, "save": "C"}), encoding="utf-8")
                    os.replace(p, dst)
                real_exchange(src, dst)

            with mock.patch.dict(os.environ, env), mock.patch.object(
                cli, "_rename_exchange", side_effect=racing_exchange
            ):
                with self.assertRaises(cli.ShellJsonConflictError) as ctx:
                    cli.update_timeouts(screensaver=420, lock=840, max_retries=1)
                preserved = ctx.exception.preserved_path
                self.assertIsNotNone(preserved)
                self.assertTrue(preserved.is_file())
                # Save C was NOT deleted; it was preserved on disk for recovery.
                self.assertEqual(json.loads(preserved.read_text(encoding="utf-8"))["save"], "C")

    def test_failed_merge_rollback_preserves_same_directory_symlink(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg"
            state = Path(tmp) / "state"
            omarchy_dir = cfg / "omarchy"
            omarchy_dir.mkdir(parents=True, exist_ok=True)
            shared_path = omarchy_dir / "shared.json"
            shared_path.write_text(
                json.dumps({"version": 1, "bar": {"position": "top"}}),
                encoding="utf-8",
            )
            shell_path = omarchy_dir / "shell.json"
            os.symlink("shared.json", shell_path)
            env = {"XDG_CONFIG_HOME": str(cfg), "XDG_STATE_HOME": str(state)}

            real_exchange = cli._rename_exchange
            real_fsync = cli.os.fsync
            calls = {"exchange": 0, "fsync": 0}

            def racing_exchange(src: Path | str, dst: Path | str) -> None:
                calls["exchange"] += 1
                if calls["exchange"] == 1:
                    tmp_race = Path(dst).parent / ".shell-symlink-race.tmp"
                    tmp_race.write_text(
                        json.dumps({"version": 1, "bar": {"position": "bottom"}, "theme": "catppuccin"}),
                        encoding="utf-8",
                    )
                    os.replace(tmp_race, dst)
                real_exchange(src, dst)

            def failing_second_fsync(fd: int) -> None:
                calls["fsync"] += 1
                if calls["fsync"] == 2:
                    raise OSError(errno.ENOSPC, "No space left on device")
                real_fsync(fd)

            with (
                mock.patch.dict(os.environ, env),
                mock.patch.object(cli, "_rename_exchange", side_effect=racing_exchange),
                mock.patch.object(cli.os, "fsync", side_effect=failing_second_fsync),
            ):
                with self.assertRaises(OSError):
                    cli.update_timeouts(screensaver=420, lock=840, max_retries=3)
                # Symlink must remain a symlink to shared.json, and shared.json must hold the displaced save.
                self.assertTrue(os.path.islink(shell_path))
                self.assertEqual(os.readlink(shell_path), "shared.json")
                restored = json.loads(shared_path.read_text(encoding="utf-8"))
                self.assertEqual(restored["bar"], {"position": "bottom"})
                self.assertEqual(restored["theme"], "catppuccin")
                self.assertNotIn("idle", restored)

    def test_rollback_keeps_recovery_file_when_hardlink_backup_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg"
            state = Path(tmp) / "state"
            shell_path = cfg / "omarchy" / "shell.json"
            shell_path.parent.mkdir(parents=True, exist_ok=True)
            shell_path.write_text(
                json.dumps({"version": 1, "bar": {"position": "top"}}),
                encoding="utf-8",
            )
            env = {"XDG_CONFIG_HOME": str(cfg), "XDG_STATE_HOME": str(state)}

            real_exchange = cli._rename_exchange
            step = {"n": 0}

            def racing_exchange(src: Path | str, dst: Path | str) -> None:
                step["n"] += 1
                if step["n"] == 1:
                    p = Path(dst).parent / ".save-a.tmp"
                    p.write_text(json.dumps({"version": 1, "save": "A"}), encoding="utf-8")
                    os.replace(p, dst)
                elif step["n"] == 2:
                    p = Path(dst).parent / ".save-b.tmp"
                    p.write_text(json.dumps({"version": 1, "save": "B"}), encoding="utf-8")
                    os.replace(p, dst)
                elif step["n"] == 3:
                    p = Path(dst).parent / ".save-c.tmp"
                    p.write_text(json.dumps({"version": 1, "save": "C"}), encoding="utf-8")
                    os.replace(p, dst)
                real_exchange(src, dst)

            with (
                mock.patch.dict(os.environ, env),
                mock.patch.object(cli, "_rename_exchange", side_effect=racing_exchange),
                mock.patch.object(cli.os, "link", side_effect=OSError(errno.ENOSPC, "No space left on device")),
            ):
                with self.assertRaises(cli.ShellJsonConflictError) as ctx:
                    cli.update_timeouts(screensaver=420, lock=840, max_retries=1)
                preserved = ctx.exception.preserved_path
                self.assertIsNotNone(preserved)
                self.assertTrue(preserved.is_file())
                self.assertEqual(json.loads(preserved.read_text(encoding="utf-8"))["save"], "C")


if __name__ == "__main__":
    unittest.main()
