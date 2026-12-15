import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from yingdao_studio_mcp import install, macos, server


APP_ID = "12345678-1234-4234-8234-123456789abc"


def create_fixture(parent):
    root = Path(parent) / "示例_Release" / "xbot_robot"
    (root / ".dev").mkdir(parents=True)
    (root / "package.json").write_text(json.dumps({
        "package_version": 2, "uuid": APP_ID, "robot_type": "app", "name": "macOS fixture",
        "startup": "main", "flows": [{"filename": "main", "name": "main", "kind": "Visual"}],
    }), encoding="utf-8")
    (root / ".dev/main.flow.json").write_text('{"name":"main","kind":"visual"}\n', encoding="utf-8")
    (root / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    return root


def tool(backend, name, **args):
    reply = server.handle({"method": "tools/call", "params": {"name": name, "arguments": args}}, backend)
    return reply.get("isError", False), reply["content"][0]["text"]


class MacProjectTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = create_fixture(temp)
        self.project = macos.Project(self.root.parent)

    def test_inspection_and_preview_do_not_modify_project(self):
        failure, status = tool(self.project, "yd_status")
        self.assertFalse(failure)
        self.assertEqual(json.loads(status)["app"]["app_id"], APP_ID)
        failure, flows = tool(self.project, "yd_flows")
        self.assertFalse(failure)
        self.assertEqual(json.loads(flows)["flows"][0]["flow_id"], "main")
        failure, read = tool(self.project, "yd_read", flow="main")
        self.assertFalse(failure)
        self.assertEqual(json.loads(read)["file"], ".dev/main.flow.json")
        failure, preview = tool(self.project, "yd_preview", flow="main", view="python",
                                source="def main():\n    return 1\n")
        self.assertFalse(failure)
        self.assertIn("+    return 1", json.loads(preview)["diff"])
        self.assertEqual((self.root / "main.py").read_text(encoding="utf-8"), "def main():\n    pass\n")
        self.assertEqual(json.loads(tool(self.project, "yd_check")[1])["static_errors"], [])

    def test_invalid_source_and_flow_are_rejected(self):
        self.assertTrue(tool(self.project, "yd_read", flow="../other")[0])
        self.assertTrue(tool(self.project, "yd_preview", flow="main", view="python", source="def")[0])
        (self.root / "main.py").write_text("def", encoding="utf-8")
        self.assertTrue(json.loads(tool(self.project, "yd_check")[1])["static_errors"])

    def test_version_guard(self):
        path = self.root / "package.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        manifest["package_version"] = 3
        path.write_text(json.dumps(manifest), encoding="utf-8")
        self.assertTrue(tool(self.project, "yd_status")[0])

    @unittest.skipIf(os.name == "nt", "Creating symlinks may require elevated Windows privileges")
    def test_source_symlink_cannot_leave_project(self):
        source = self.root / "main.py"
        outside = self.root.parent / "outside.py"
        outside.write_text("private_data = 1\n", encoding="utf-8")
        source.unlink()
        source.symlink_to(outside)
        failure, result = tool(self.project, "yd_read", flow="main", view="python")
        self.assertTrue(failure)
        self.assertNotIn("private_data", result)

    @patch.dict(os.environ, {"YINGDAO_STUDIO_READ_ONLY": "0"})
    def test_launch_is_explicit_and_targets_release_id(self):
        self.assertTrue(tool(self.project, "yd_run_app", app_id=APP_ID)[0])
        app = self.root.parent / "影刀.app"
        app.mkdir()
        launchable = macos.Project(self.root, allow_run=True, app_path=app)
        with patch.object(macos.sys, "platform", "darwin"), patch.object(macos.subprocess, "Popen") as launch:
            self.assertTrue(tool(launchable, "yd_run_app", app_id="another-app")[0])
            launch.assert_not_called()
            failure, result = tool(launchable, "yd_run_app", app_id=APP_ID)
            self.assertFalse(failure, result)
            self.assertEqual(json.loads(result)["status"], "dispatched")
            self.assertEqual(launch.call_args.args[0], [
                str(app.resolve() / "Contents/MacOS/影刀"), f"shadowbot:Run?robot-uuid={APP_ID}"
            ])

    def test_registration_uses_separate_name_and_quoted_project(self):
        entry, snippet = install.registration(None, project=self.root)
        registered = install.parse_config(snippet.encode())["mcp_servers"]
        self.assertEqual(list(registered), ["yingdao_studio_mac"])
        self.assertEqual(entry["args"][-2:], ["--project", str(self.root)])


if __name__ == "__main__":
    unittest.main()
