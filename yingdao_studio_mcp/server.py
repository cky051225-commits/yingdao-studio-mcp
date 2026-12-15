import csv
import http.client
import json
import os
import re
import subprocess
import sys
from contextlib import closing
from pathlib import Path

VERSION = "1.3.0"
SUPPORTED_PROTOCOLS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
DEFAULT_PROTOCOL = "2025-06-18"
STUDIO_PATH = "/api/v1/copilot-mcp/mcp"
STUDIO_NAME = "xbot-copilot-mcp"
STUDIO_EXE = "shadowbot.shell.exe"
studio_port = None
headers = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
}


class ProtocolError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def iter_sse_data(response):
    data = []
    for line in response:
        if not line.strip():
            if data:
                yield b"\n".join(data)
                data.clear()
        elif line.startswith(b"data:"):
            data.append(line[5:].lstrip(b" ").rstrip(b"\r\n"))
    if data:
        yield b"\n".join(data)


def upstream_result(message):
    if "error" in message:
        raise ValueError(message["error"])
    return message["result"]


def configured_port():
    value = os.environ.get("YINGDAO_STUDIO_PORT")
    if value is None:
        return None
    try:
        port = int(value)
    except ValueError:
        raise ValueError("YINGDAO_STUDIO_PORT 必须是 1–65535 的端口号") from None
    if not 1 <= port <= 65535:
        raise ValueError("YINGDAO_STUDIO_PORT 必须是 1–65535 的端口号")
    return port


def system_output(name, *args):
    executable = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / name
    return subprocess.run(
        [str(executable), *args],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=5,
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    ).stdout


def studio_listeners(task_output, tcp_output):
    pids = {
        row[1] for row in csv.reader(task_output.splitlines())
        if len(row) >= 2 and row[0].lower() == STUDIO_EXE and row[1].isdigit()
    }
    ports = set()
    for line in tcp_output.splitlines():
        parts = line.split()
        if len(parts) != 5 or parts[0] != "TCP" or parts[4] not in pids:
            continue
        address, _, port = parts[1].rpartition(":")
        if address in {"127.0.0.1", "0.0.0.0"} and parts[2] == "0.0.0.0:0" and port.isdigit():
            ports.add(int(port))
    return sorted(ports)


def discover_ports():
    if sys.platform != "win32":
        raise RuntimeError("影刀 Studio 端口自动发现需要 Windows")
    tasks = system_output("tasklist.exe", "/fi", f"IMAGENAME eq {STUDIO_EXE}", "/fo", "csv", "/nh")
    return studio_listeners(tasks, system_output("netstat.exe", "-ano", "-p", "tcp"))


def rpc(method, params, request_id=1, *, port=None, timeout=145):
    port = studio_port if port is None else port
    data = {"jsonrpc": "2.0", "method": method, "params": params}
    if request_id is not None:
        data["id"] = request_id
    with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)) as connection:
        try:
            connection.request("POST", STUDIO_PATH, json.dumps(data).encode(), headers)
        except ConnectionRefusedError as error:
            raise ConnectionError(
                f"无法连接 127.0.0.1:{port}。请打开影刀应用设计器，并确认 Copilot MCP 端口。"
            ) from error
        with connection.getresponse() as response:
            if response.status >= 400:
                detail = response.read(500).decode("utf-8", errors="replace")
                raise ValueError(f"Studio HTTP {response.status}: {detail}")
            session_id = response.getheader("Mcp-Session-Id")
            if session_id:
                headers["Mcp-Session-Id"] = session_id
            if request_id is None:
                return None
            if response.getheader("Content-Type", "").startswith("text/event-stream"):
                for payload in iter_sse_data(response):
                    event = json.loads(payload)
                    if event.get("id") == request_id:
                        return upstream_result(event)
                raise RuntimeError("Studio SSE stream ended without a matching response")
            payload = response.read()
            if not payload:
                raise RuntimeError("Studio returned an empty response")
            message = json.loads(payload.decode("utf-8-sig"))
            if message.get("id") != request_id:
                raise ValueError("Studio response ID did not match the request")
            return upstream_result(message)


def open_session(port):
    headers.pop("Mcp-Session-Id", None)
    headers.pop("MCP-Protocol-Version", None)
    info = rpc(
        "initialize",
        {
            "protocolVersion": DEFAULT_PROTOCOL,
            "capabilities": {},
            "clientInfo": {"name": "yingdao-bridge", "version": VERSION},
        },
        port=port,
        timeout=2,
    )
    if info["serverInfo"]["name"] != STUDIO_NAME:
        raise ValueError("Unexpected Studio endpoint. Check YINGDAO_STUDIO_PORT.")
    headers["MCP-Protocol-Version"] = info["protocolVersion"]
    rpc("notifications/initialized", {}, None, port=port, timeout=2)


def init():
    global studio_port
    explicit = configured_port()
    if explicit is not None:
        open_session(explicit)
        studio_port = explicit
        return

    previous, studio_port = studio_port, None
    handshake_errors = (OSError, ValueError, RuntimeError, http.client.HTTPException, KeyError, TypeError)
    if previous is not None:
        try:
            open_session(previous)
        except handshake_errors:
            pass
        else:
            studio_port = previous
            return

    try:
        candidates = discover_ports()
    except (OSError, subprocess.SubprocessError) as error:
        raise RuntimeError("无法读取影刀监听端口，可用 YINGDAO_STUDIO_PORT 手动指定。") from error
    for port in candidates:
        if port != previous:
            try:
                open_session(port)
            except handshake_errors:
                continue
            studio_port = port
            return
    raise ConnectionError("未找到影刀 Studio 6.4.14 的 MCP 接口。请在设计器中打开应用后重试。")


def call(cmd, stdin=None):
    args = {"command": "xbot-bash " + cmd, "explanation": "操作当前影刀流程"}
    if stdin is not None:
        args["stdin"] = stdin
    return rpc("tools/call", {"name": "xbot-bash", "arguments": args})


def unpack(result):
    text = result["content"][0]["text"]
    if result.get("isError"):
        raise ValueError(text)
    return json.loads(text)


def tool(name, desc, fields, required="", write=False):
    props = {
        k: (
            {"type": "string", "minLength": 1, "description": v}
            if isinstance(v, str)
            else v
        )
        for k, v in fields.items()
    }
    if write:
        props["app_id"] = {
            "type": "string",
            "description": "Expected app_id from yd_status",
        }
        required += " app_id"
    return {
        "name": "yd_" + name,
        "description": desc,
        "inputSchema": {
            "type": "object",
            "properties": props,
            "required": required.split(),
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": not write,
            "destructiveHint": write,
            "openWorldHint": True,
        },
    }


flow = {"flow": "Stable flow_id from yd_flows"}
tools = [
    tool(
        "status",
        "Read active Studio application identity, metadata and unsaved state.",
        {},
    ),
    tool("flows", "List visual and code flows in active app.", {}),
    tool(
        "read",
        "Read generated source. Offset is a one-based line number.",
        {**flow, "offset": {"type": "integer", "minimum": 1}},
        "flow",
    ),
    tool(
        "create",
        "Create a new subflow. Defaults to visual.",
        {
            "name": "New subflow name",
            "kind": {"type": "string", "enum": ["visual", "code"]},
        },
        "name",
        True,
    ),
    tool(
        "write",
        "Replace one flow after reading it. For visual submit body only, using xbot_visual. Check ready_to_run and errors.",
        {**flow, "source": "Full body for visual or module for code"},
        "flow source",
        True,
    ),
    tool("check", "Show Studio static diagnostics.", {}),
    tool(
        "save",
        "Save and compile the whole application. May name an unnamed app.",
        {},
        "",
        True,
    ),
    tool(
        "run",
        "Save application and execute selected flow. Check terminal_status. Never restart after timeout or user stop.",
        flow,
        "flow",
        True,
    ),
    tool(
        "api",
        "Look up exact API definitions, e.g. xbot_visual.programing.log.",
        {"names": "Comma separated API names"},
        "names",
    ),
    tool(
        "guide",
        "Read installed Studio authoring guide or API index. Use list first.",
        {"document": "list or relative path from list"},
        "document",
    ),
    tool(
        "help",
        "List commands or get usage of a command such as flow edit.",
        {"command": "Command path without flags"},
    ),
    tool(
        "command",
        "Advanced Studio command including flags, without xbot-bash prefix. Check yd_help first. Can modify or run the app. No OS shell.",
        {"command": "Studio command", "stdin": "Optional payload for --stdin"},
        "command",
        True,
    ),
]
TOOL_BY_NAME = {item["name"]: item for item in tools}


def read_only():
    value = os.environ.get("YINGDAO_STUDIO_READ_ONLY", "").strip().lower()
    return value not in {"", "0", "false", "off", "no"}


def result(x, error=False):
    return {
        "content": [
            {
                "type": "text",
                "text": x if isinstance(x, str) else json.dumps(x, ensure_ascii=False),
            }
        ],
        "isError": error,
    }


def validate_arguments(spec, a):
    if (
        not isinstance(a, dict)
        or set(a) - spec["properties"].keys()
        or set(spec["required"]) - a.keys()
    ):
        raise ValueError("Check tool name and required arguments")
    for k, v in a.items():
        f = spec["properties"][k]
        if f["type"] == "integer":
            if type(v) != int or v < 1:
                raise ValueError(k)
        elif not isinstance(v, str) or not v.strip() or v not in f.get("enum", [v]):
            raise ValueError(k)


def dispatch(name, a):
    entry = TOOL_BY_NAME.get(name)
    if entry is None:
        raise ValueError("Unknown Studio tool")
    if read_only() and not entry["annotations"]["readOnlyHint"]:
        raise ValueError("This tool is disabled by YINGDAO_STUDIO_READ_ONLY")
    validate_arguments(entry["inputSchema"], a)
    if name == "yd_guide":
        local_app_data = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
        root = local_app_data / "ShadowBot/opencode/runtime/shared/skills"
        docs = {
            p.relative_to(root).as_posix(): p
            for p in root.glob("xbot-*/**/*.md")
            if p.resolve().is_relative_to(root.resolve())
        }
        if a["document"] == "list":
            return result(sorted(docs))
        return result(docs[a["document"]].read_text(encoding="utf-8-sig"))
    init()
    if "app_id" in a:
        current = unpack(call("app info"))["app"]["app_id"]
        if not current or current != a["app_id"]:
            raise ValueError("Application changed. Check yd_status.")
    if "flow" in a and not re.fullmatch(r"[\w.-]+", a["flow"]):
        raise ValueError("Use flow_id")
    if name == "yd_create":
        if not re.fullmatch(r"[\w\u4e00-\u9fff][\w .-]{0,79}", a["name"]):
            raise ValueError("Use letters, numbers, spaces or underscores")
        return call(
            "flow create --kind "
            + a.get("kind", "visual")
            + ' --name "'
            + a["name"]
            + '"'
        )
    if name == "yd_help":
        cmd = a.get("command", "")
        if cmd and not re.fullmatch("[a-z]+( [a-z]+)*", cmd):
            raise ValueError("Command path only")
        return call((cmd + " --help").strip())
    if name == "yd_command":
        return call(a["command"], a.get("stdin"))
    if name == "yd_api":
        if not re.fullmatch(r"[\w.,]+", a["names"]):
            raise ValueError("Only exact names")
        return call("api get --names " + a["names"])
    if name == "yd_write":
        return call("flow write --flow " + a["flow"] + " --stdin", a["source"])
    if name == "yd_read":
        return call(
            "flow read --flow " + a["flow"] + " --offset " + str(a.get("offset", 1))
        )
    if name == "yd_run":
        return call(
            "run start --flow " + a["flow"] + " --timeout 90 --suppress-error-dialogs"
        )
    return call(
        {
            "yd_status": "app info",
            "yd_flows": "flow list",
            "yd_check": "diagnostics snapshot",
            "yd_save": "app save",
        }[name]
    )


def handle(req, backend=None):
    m = req["method"]
    p = req.get("params", {})
    if m == "initialize":
        ver = p.get("protocolVersion")
        return {
            "protocolVersion": ver
            if ver in SUPPORTED_PROTOCOLS
            else DEFAULT_PROTOCOL,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "yingdao-studio", "version": VERSION},
        }
    if m == "ping":
        return {}
    if m == "tools/list":
        if backend is not None:
            return {"tools": backend.tools()}
        if read_only():
            return {"tools": [item for item in tools if item["annotations"]["readOnlyHint"]]}
        return {"tools": tools}
    if m == "tools/call":
        try:
            call_tool = dispatch if backend is None else backend.call
            response = call_tool(p["name"], p.get("arguments", {}))
            try:
                if unpack(response).get("success") is False:
                    response["isError"] = True
            except (ValueError, AttributeError, KeyError, IndexError):
                pass
            return response
        except (
            ValueError,
            TypeError,
            LookupError,
            RuntimeError,
            OSError,
            http.client.HTTPException,
            AttributeError,
        ) as e:
            return result(
                str(e) + " | Check Studio state before retrying any change.", True
            )
    raise ProtocolError(-32601, "Method not found")


def process_request(line, backend=None):
    response = {"jsonrpc": "2.0", "id": None}
    try:
        req = json.loads(line)
        valid_id = isinstance(req, dict) and type(req.get("id")) in (str, int)
        if valid_id:
            response["id"] = req["id"]
        if (
            not isinstance(req, dict)
            or req.get("jsonrpc") != "2.0"
            or not isinstance(req.get("method"), str)
        ):
            raise ProtocolError(-32600, "Invalid request")
        if "id" not in req:
            return None
        if not valid_id:
            raise ProtocolError(-32600, "Invalid request ID")
        if "params" in req and not isinstance(req["params"], dict):
            raise ProtocolError(-32602, "Parameters must be an object")
        response["result"] = handle(req, backend)
    except (json.JSONDecodeError, UnicodeDecodeError):
        response["error"] = {"code": -32700, "message": "Parse error"}
    except ProtocolError as error:
        response["error"] = {"code": error.code, "message": str(error)}
    return response


def main(backend=None):
    sys.stdout.reconfigure(encoding="utf-8")
    for line in sys.stdin.buffer:
        out = process_request(line, backend)
        if out is not None:
            print(json.dumps(out, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
