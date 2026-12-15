"""Check the packaged stdio server and the active Studio app without editing it."""

import argparse
import json
import os
import subprocess
import sys
from itertools import count
from pathlib import Path
from threading import Timer


def check(port, offline=False, read_only=False, *, project=None):
    if project is None:
        entry = ["-I", str(Path(__file__).with_name("server.py").resolve(strict=True))]
    else:
        entry = ["-I", "-m", "yingdao_studio_mcp", "serve", "--project", str(project)]
    env = dict(os.environ)
    if port is not None:
        env["YINGDAO_STUDIO_PORT"] = str(port)
    if read_only:
        env["YINGDAO_STUDIO_READ_ONLY"] = "1"
    with subprocess.Popen(
        [sys.executable, *entry],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        encoding="utf-8",
        env=env,
    ) as bridge:
        ids = count(1)
        timer = Timer(30, bridge.kill)
        timer.start()

        def send(method, params, notification=False):
            message = {"jsonrpc": "2.0", "method": method, "params": params}
            if not notification:
                message["id"] = next(ids)
            bridge.stdin.write(json.dumps(message) + "\n")
            bridge.stdin.flush()
            if notification:
                return None
            line = bridge.stdout.readline()
            if not line:
                raise RuntimeError("MCP 无响应或已退出")
            reply = json.loads(line)
            if reply.get("id") != message["id"] or "error" in reply:
                raise RuntimeError(str(reply.get("error", "MCP 响应编号不匹配")))
            return reply["result"]

        def call(name):
            reply = send("tools/call", {"name": name, "arguments": {}})
            content = reply["content"][0]["text"]
            if reply.get("isError"):
                try:
                    error = json.loads(content)
                except json.JSONDecodeError:
                    error = None
                message = error.get("message") if isinstance(error, dict) else None
                if message == "studio is not open":
                    raise RuntimeError("请在影刀应用设计器中打开目标应用，再运行检查。")
                raise RuntimeError(message or content)
            return json.loads(content)

        try:
            info = send("initialize", {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "yingdao-check", "version": "1.0"},
            })
            send("notifications/initialized", {}, notification=True)
            tools = {tool["name"] for tool in send("tools/list", {})["tools"]}
            if info["serverInfo"]["name"] != "yingdao-studio" or not {"yd_status", "yd_flows"} <= tools:
                raise RuntimeError("未发现预期的影刀 MCP 服务或工具")
            if read_only and {"yd_command", "yd_write", "yd_run", "yd_save", "yd_create", "yd_run_app"} & tools:
                raise RuntimeError("只读模式公开了可修改工具")
            if offline:
                print(f"本地 MCP 握手成功。发现 {len(tools)} 个工具。")
            else:
                status = call("yd_status")
                flows = call("yd_flows")
                if project is None and (not status["app"]["app_id"] or flows["total"] < 1):
                    raise RuntimeError("请先在影刀应用设计器中打开一个应用")
                message = "连接成功" if project is None else "Mac 工程读取成功"
                print(f"{message}。发现 {len(tools)} 个工具，当前应用有 {flows['total']} 个流程。")
        finally:
            timer.cancel()
            bridge.stdin.close()
            try:
                bridge.wait(timeout=3)
            except subprocess.TimeoutExpired:
                bridge.kill()


def add_arguments(parser):
    parser.add_argument("--port", type=int, help="手动指定影刀端口，省略时自动发现")
    parser.add_argument("--offline", action="store_true", help="只检测 stdio 握手与工具列表")
    parser.add_argument("--read-only", action="store_true", help="使用只读模式启动检测服务")


def run(options, parser, *, project=None):
    if options.port is not None and not 1 <= options.port <= 65535:
        parser.error("--port 必须是 1–65535 的端口号")
    try:
        check(options.port, options.offline, options.read_only, project=project)
    except (KeyError, OSError, RuntimeError, ValueError) as error:
        print(f"连接检测失败：{error}", file=sys.stderr)
        return 1
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser)
    return run(parser.parse_args(), parser)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
