import json
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


class PluginStandardsTests(unittest.TestCase):
    def test_manifest_schema_and_metadata(self) -> None:
        manifest_path = REPO_ROOT / "manifest.json"
        self.assertTrue(manifest_path.is_file())
        data = json.loads(manifest_path.read_text(encoding="utf-8"))

        self.assertEqual(data.get("schemaVersion"), 1)
        self.assertEqual(data.get("id"), "sumoward.idle-timeouts")
        self.assertEqual(data.get("author"), "sumoward")
        self.assertRegex(data.get("version", ""), r"\A\d+\.\d+\.\d+\Z")
        self.assertIn("bar-widget", data.get("kinds", []))

        entry = data.get("entryPoints", {}).get("barWidget")
        self.assertEqual(entry, "IdleTimeouts.qml")
        self.assertTrue((REPO_ROOT / entry).is_file())

        bw = data.get("barWidget", {})
        self.assertTrue(bw.get("displayName"))
        self.assertTrue(bw.get("category"))
        self.assertIn(bw.get("defaultSection"), ("left", "center", "right"))

    def test_qml_qt612_qualified_commons_only(self) -> None:
        content = (REPO_ROOT / "IdleTimeouts.qml").read_text(encoding="utf-8")
        self.assertIn("import qs.Commons as Commons", content)
        self.assertIn("Commons.Color.", content)
        self.assertIn("Commons.Style.", content)

        for sym in ("Color", "Theme", "Config"):
            unqualified = re.findall(rf"(?<![A-Za-z0-9_.]){sym}\.[A-Za-z_]", content)
            self.assertEqual(unqualified, [], f"Found unqualified {sym}.*: {unqualified}")

    def test_security_baseline_no_shell_injection(self) -> None:
        for rel in ("IdleTimeouts.qml", "omarchy-idle-timeouts"):
            text = (REPO_ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("sh -c", text)
            self.assertNotIn("bash -c", text)
            self.assertNotIn("shell=True", text)

    def test_marketplace_docs_license_and_preview(self) -> None:
        license_text = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", license_text)
        self.assertIn("Brian Ward", license_text)

        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("omarchy plugin add https://github.com/sumoward/omarchy-idle-timeouts", readme)
        self.assertIn("omarchy plugin remove sumoward.idle-timeouts", readme)
        self.assertIn("![Preview](preview.png)", readme)

        preview = REPO_ROOT / "preview.png"
        self.assertTrue(preview.is_file())
        raw = preview.read_bytes()
        self.assertTrue(raw.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertLess(len(raw), 2 * 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
