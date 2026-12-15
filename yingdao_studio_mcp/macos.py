"""Local project inspection for the macOS edition of Yingdao Studio."""

import ast
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path
from threading import Thread
from uuid import UUID

from . import server


MAX_FILE_BYTES = 4 * 1024 * 1024
MAX_PAGE_LINES = 300
FLOW_ID = re.compile(r"[\w-]+\Z")
MAC_APP = Path("/Applications/影刀.app")
PROJECT_TOOLS = [
    server.tool("status", "Inspect the selected plaintext Mac project.", {}),
    server.tool("flows", "List flows in the selected Mac project.", {}),
    server.tool("read", "Read the visual flow definition or generated Python without running it.", {
        **server.flow,
        "offset": {"type": "integer", "minimum": 1},
        "view": {"type": "string", "enum": ["visual", "python"]},
    }, "flow"),
    server.tool("check", "Check local project files and Python syntax without Studio.", {}),
    server.tool("preview", "Compare a proposed source with a local flow without modifying it.", {
        **server.flow,
        "source": "Proposed complete source",
        "view": {"type": "string", "enum": ["visual", "python"]},
    }, "flow source"),
]
RUN_TOOL = server.tool(
    "run_app", "Launch the selected published Mac app and report dispatch, not completion.", {}, write=True
)


def project_root(project):
    root = Path(project).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError("请选择包含 package.json 的 xbot_robot 目录或该应用的目录。")
    if root.name == "xbot_robot" or (root / "package.json").is_file():
        return root
    candidate = (root / "xbot_robot").resolve(strict=True)
    if not candidate.is_dir() or not candidate.is_relative_to(root):
        raise ValueError("xbot_robot 目录必须位于选定的应用目录内。")
    return candidate


def add_project_argument(parser):
    parser.add_argument("--project", type=Path, help="Mac 应用目录或 xbot_robot 目录")


def add_run_arguments(parser):
    parser.add_argument("--allow-run", action="store_true", help="启用已发布 Mac 应用的启动工具")
    parser.add_argument("--app-path", type=Path, help="影刀.app 路径，默认 /Applications/影刀.app")


class Project:
    def __init__(self, root, allow_run=False, app_path=None):
        self.root = project_root(root)
        self.allow_run = allow_run
        self.app_path = app_path or MAC_APP

    def text(self, name):
        file = (self.root / name).resolve(strict=True)
        if not file.is_relative_to(self.root) or not file.is_file():
            raise ValueError(f"文件不在选定的影刀工程内或不是普通文件：{name}")
        with file.open("rb") as stream:
            data = stream.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES:
            raise ValueError(f"文件超过 4 MiB 读取上限：{name}")
        if b"\x00" in data:
            raise ValueError(f"文件不是明文 UTF-8 源文件：{name}")
        return data.decode("utf-8-sig")

    def manifest(self):
        data = json.loads(self.text("package.json"))
        if not isinstance(data, dict) or type(data.get("package_version")) is not int or data["package_version"] != 2:
            raise ValueError("Mac 工程模式支持明文 package_version = 2 的工程。")
        if not isinstance(data.get("flows"), list):
            raise ValueError("package.json 缺少有效的 flows 数组。")
        return data

    def entries(self, manifest):
        flows = {}
        seen = set()
        for row in manifest["flows"]:
            key = row.get("filename") if isinstance(row, dict) else None
            if not isinstance(key, str) or not FLOW_ID.fullmatch(key) or key.casefold() in seen:
                raise ValueError("流程清单含无效或重复的 filename。")
            seen.add(key.casefold())
            flows[key] = row
        return flows

    def source(self, flow, row, view=None):
        view = view or ("visual" if str(row.get("kind")).lower() == "visual" else "python")
        name = f".dev/{flow}.flow.json" if view == "visual" else f"{flow}.py"
        try:
            content = self.text(name)
        except FileNotFoundError as error:
            if view == "python" and (self.root / f"{flow}.pybx").exists():
                raise ValueError(f"{flow} 只有 PYBX 编译文件，无法读取明文 Python。") from error
            raise ValueError(f"工程缺少明文文件：{name}") from error
        if view == "visual" and not isinstance(json.loads(content), dict):
            raise ValueError(f"无效的流程定义：{name}")
        return name, content

    def tools(self):
        if self.allow_run and not server.read_only():
            return [*PROJECT_TOOLS, RUN_TOOL]
        return PROJECT_TOOLS

    def call(self, name, args):
        spec = next((t["inputSchema"] for t in self.tools() if t["name"] == name), None)
        if spec is None:
            raise ValueError("这个工具在当前 Mac 模式下未启用。")
        server.validate_arguments(spec, args)
        manifest = self.manifest()
        flows = self.entries(manifest)
        app_id = manifest.get("uuid") or self.root.parent.name
        if name == "yd_status":
            return server.result({
                "backend": "macos-project",
                "app": {"app_id": app_id, "name": manifest.get("name"), "package_version": 2},
                "startup": manifest.get("startup"),
            })
        if name == "yd_flows":
            return server.result({"total": len(flows), "flows": [
                {"flow_id": key, "name": row.get("name", key), "kind": row.get("kind")}
                for key, row in flows.items()
            ]})
        if name == "yd_check":
            return server.result(self.check(manifest, flows))
        if name == "yd_run_app":
            return server.result(self.run_app(manifest, args["app_id"]))
        flow = args["flow"]
        if flow not in flows:
            raise ValueError(f"未找到流程：{flow}。先调用 yd_flows 查看流程 ID。")
        filename, before = self.source(flow, flows[flow], args.get("view"))
        if name == "yd_read":
            offset = args.get("offset", 1)
            lines = before.splitlines(keepends=True)
            page = lines[offset - 1 : offset - 1 + MAX_PAGE_LINES]
            return server.result({
                "flow_id": flow, "file": filename, "offset": offset, "content": "".join(page),
                "total_lines": len(lines),
                "next_offset": offset + len(page) if offset - 1 + len(page) < len(lines) else None,
            })
        proposed = args["source"]
        if len(proposed.encode("utf-8")) > MAX_FILE_BYTES:
            raise ValueError("预览内容超过 4 MiB 上限。")
        if filename.endswith(".json"):
            if not isinstance(json.loads(proposed), dict):
                raise ValueError("拟议的流程定义须为 JSON 对象。")
        else:
            try:
                ast.parse(proposed, filename=filename)
            except SyntaxError as error:
                raise ValueError(f"拟议内容的 Python 语法错误：{error}") from error
        changes = difflib.unified_diff(
            before.splitlines(keepends=True), proposed.splitlines(keepends=True),
            fromfile=filename, tofile=filename + " (proposed)", n=3,
        )
        diff = "".join(line if line.endswith("\n") else line + "\n" for line in changes)
        return server.result({"flow_id": flow, "file": filename, "diff": diff[:100_000],
                              "truncated": len(diff) > 100_000})

    def check(self, manifest, flows):
        errors = []
        if manifest.get("startup") not in flows:
            errors.append({"flow": None, "message": "应用的启动流程在清单中不存在。"})
        for key, row in flows.items():
            views = ("visual", "python") if str(row.get("kind")).lower() == "visual" else ("python",)
            for view in views:
                try:
                    filename, content = self.source(key, row, view)
                    if view == "python":
                        ast.parse(content, filename=filename)
                except (OSError, ValueError, SyntaxError) as error:
                    errors.append({"flow": key, "view": view, "message": str(error)})
        return {"backend": "macos-project", "check": "files_and_python_syntax", "static_errors": errors}

    def run_app(self, manifest, expected_id):
        if sys.platform != "darwin":
            raise ValueError("Mac 应用启动工具需要在 macOS 上运行。")
        if self.root.name != "xbot_robot" or not self.root.parent.name.endswith("_Release") or manifest.get("robot_type") != "app":
            raise ValueError("只能启动所选的已发布应用。请选择影刀 apps 下相应的 _Release 目录。")
        if manifest.get("uuid") != expected_id:
            raise ValueError("应用 ID 已变化。请重新调用 yd_status 核对。")
        app_id = str(UUID(expected_id))
        executable = self.app_path.expanduser().resolve(strict=True) / "Contents/MacOS/影刀"
        process = subprocess.Popen(
            [str(executable), f"shadowbot:Run?robot-uuid={app_id}"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        Thread(target=process.wait, daemon=True).start()
        return {"status": "dispatched", "app_id": app_id}
