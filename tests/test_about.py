"""О программе: версия, лицензия и папка проекта."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server
from tools.registry import TOOLS


class AboutTestCase(unittest.TestCase):
    def test_says_what_the_program_is(self):
        info = server.about_info()
        self.assertEqual(info["name"], "Hub")
        self.assertEqual(info["version"], server.VERSION)
        self.assertEqual(info["author"], "devrin")
        self.assertEqual(info["license"], "MIT")
        self.assertEqual(info["tools"], len(TOOLS))
        self.assertTrue(info["python"])

    def test_license_file_is_mit(self):
        info = server.about_info()
        self.assertIn("MIT License", info["license_text"])
        self.assertIn("Copyright (c) 2026 devrin", info["license_text"])
        self.assertIn("WITHOUT WARRANTY", info["license_text"])

    def test_source_folder_and_readme_exist(self):
        info = server.about_info()
        self.assertTrue(Path(info["folder"]).is_dir())
        self.assertTrue(Path(info["readme"]).is_file())
        self.assertEqual(Path(info["readme"]).name, "README.md")

    def test_version_is_exposed_to_the_menu(self):
        self.assertRegex(server.VERSION, r"^\d+(?:\.\d+){2,4}$")

    def test_changelog_starts_with_the_current_version(self):
        info = server.about_info()
        changes = info["changes"]
        self.assertIsInstance(changes, list)
        self.assertGreaterEqual(len(changes), 2)
        self.assertEqual(changes[0]["version"], server.VERSION)

    def test_changelog_entries_are_well_formed(self):
        for release in server.about_info()["changes"]:
            self.assertRegex(release["version"], r"^\d+(?:\.\d+){2,4}$")
            self.assertRegex(release["date"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertIsInstance(release["items"], list)
            self.assertTrue(release["items"])
            for item in release["items"]:
                self.assertIsInstance(item, str)
                self.assertTrue(item.strip())

    def test_changelog_versions_go_newest_first(self):
        versions = [release["version"] for release in server.about_info()["changes"]]
        self.assertEqual(versions, sorted(versions, reverse=True))

    def test_start_bat_has_crlf_and_valid_syntax(self):
        start_bat = Path(__file__).resolve().parent.parent / "start.bat"
        self.assertTrue(start_bat.is_file())
        raw_bytes = start_bat.read_bytes()
        self.assertIn(b"\r\n", raw_bytes)
        self.assertIn(b'"%PY_CMD%" desktop.py', raw_bytes)
        self.assertNotIn(b"server.py", raw_bytes)
        lines_with_bare_lf = [line for line in raw_bytes.split(b"\n")[:-1] if not line.endswith(b"\r")]
        self.assertEqual(lines_with_bare_lf, [], "start.bat must strictly use CRLF line endings for cmd.exe compatibility")


if __name__ == "__main__":
    unittest.main()
