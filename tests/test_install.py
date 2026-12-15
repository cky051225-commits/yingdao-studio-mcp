import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from yingdao_studio_mcp import install


class InstallerTests(unittest.TestCase):
    def test_port_and_read_only_options_are_rendered(self):
        entry, snippet = install.registration(42600, read_only=True)
        config = install.parse_config(snippet.encode("utf-8"))
        self.assertEqual(config["mcp_servers"][install.NAME], entry)
        self.assertEqual(entry["env"], {
            "YINGDAO_STUDIO_PORT": "42600",
            "YINGDAO_STUDIO_READ_ONLY": "1",
        })

    def test_preserves_and_backs_up_existing_config(self):
        entry, snippet = install.registration(None)
        first = '# 中文注释\r\n[mcp_servers.other]\r\ncommand = "other"\r\n'.encode("utf-8-sig")
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            config = Path(folder) / "config.toml"
            config.write_bytes(first)
            install.install(config, entry, snippet)
            combined = config.read_bytes()
            self.assertTrue(combined.startswith(first))
            backups = list(config.parent.glob("config.toml.bak-yingdao-*"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_bytes(), first)

            install.install(config, entry, snippet)
            self.assertEqual(config.read_bytes(), combined)
            self.assertEqual(len(list(config.parent.glob("config.toml.bak-yingdao-*"))), 1)

            other_entry, other_snippet = install.registration(42600)
            with self.assertRaises(ValueError):
                install.install(config, other_entry, other_snippet)
            self.assertEqual(config.read_bytes(), combined)

    def test_creates_config_in_new_home(self):
        entry, snippet = install.registration(None)
        self.assertNotIn("env", entry)
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            config = Path(folder) / "codex" / "config.toml"
            install.install(config, entry, snippet)
            self.assertEqual(install.parse_config(config.read_bytes())["mcp_servers"][install.NAME], entry)


if __name__ == "__main__":
    unittest.main()
