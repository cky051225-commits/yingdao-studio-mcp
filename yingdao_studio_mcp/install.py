"""Register the local bridge in the current user's Codex configuration."""

import argparse
import copy
import json
import os
import sys
import tempfile
import tomllib
from datetime import datetime
from pathlib import Path
from uuid import uuid4


NAME = "yingdao_studio"
MAC_NAME = "yingdao_studio_mac"


def parse_config(data):
    return tomllib.loads(data.decode("utf-8-sig"))


def registration(port, read_only=False, *, project=None, allow_run=False, app_path=None):
    name = NAME
    if project is None:
        server = Path(__file__).with_name("server.py").resolve(strict=True)
        args = ["-I", str(server)]
    else:
        name = MAC_NAME
        args = ["-I", "-m", "yingdao_studio_mcp", "serve", "--project", str(project)]
        if allow_run:
            args.append("--allow-run")
        if app_path is not None:
            args.extend(["--app-path", str(app_path)])
    entry = {
        "command": str(Path(sys.executable).absolute()),
        "args": args,
        "startup_timeout_sec": 20,
        "tool_timeout_sec": 180,
        "enabled": True,
    }
    lines = [f"[mcp_servers.{name}]"]
    lines.extend(
        f"{key} = {json.dumps(value, ensure_ascii=False)}" for key, value in entry.items()
    )
    env = {}
    if port is not None:
        env["YINGDAO_STUDIO_PORT"] = str(port)
    if read_only:
        env["YINGDAO_STUDIO_READ_ONLY"] = "1"
    if env:
        entry["env"] = env
        lines.extend(["", f"[mcp_servers.{name}.env]"])
        lines.extend(f'{key} = "{value}"' for key, value in env.items())
    return entry, "\n".join(lines) + "\n"


def install(target, entry, snippet, *, name=NAME):
    original = target.read_bytes() if target.exists() else None
    before = parse_config(original or b"")
    servers = before.get("mcp_servers", {})
    if not isinstance(servers, dict):
        raise ValueError("现有 mcp_servers 不是 TOML 表。请在检查配置后用 --preview 查看配置片段。")
    if name in servers:
        if servers[name] == entry:
            print(f"已注册 {name}，无需重复安装。\n{target}")
            return
        raise ValueError(f"{target} 已有其他 {name} 配置。请用 --preview 查看新配置并手动更新。")

    existing = original or b""
    newline = b"\r\n" if b"\r\n" in existing else b"\n"
    separator = newline if existing.endswith(b"\n") else newline * 2
    appended = snippet.encode("utf-8").replace(b"\n", newline)
    updated = existing + (separator if existing else b"") + appended
    expected = copy.deepcopy(before)
    expected.setdefault("mcp_servers", {})[name] = entry
    try:
        parsed = parse_config(updated)
    except tomllib.TOMLDecodeError as error:
        raise ValueError("无法自动合并现有配置，请使用 --preview 手动添加。") from error
    if parsed != expected:
        raise ValueError("无法在保留原配置的情况下自动添加，请使用 --preview 手动添加。")

    target.parent.mkdir(parents=True, exist_ok=True)
    staged = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=target.parent, prefix=".yingdao-", delete=False
        ) as pending:
            staged = Path(pending.name)
            pending.write(updated)
        current = target.read_bytes() if target.exists() else None
        if current != original:
            raise OSError("配置正在被其他程序修改，请重试。")
        if original is not None:
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            backup = target.with_name(f"{target.name}.bak-yingdao-{stamp}-{uuid4().hex[:6]}")
            with backup.open("xb") as file:
                file.write(original)
            print(f"已备份原配置到 {backup}")
        staged.replace(target)
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)
    print(f"已注册 {name}\n{target}\n请重新打开 Codex，或在新会话中使用。")


def add_arguments(parser):
    parser.add_argument("--preview", action="store_true", help="仅打印注册配置片段")
    parser.add_argument("--port", type=int, help="手动指定影刀端口，省略时自动发现")
    parser.add_argument("--read-only", action="store_true", help="仅公开只读工具")


def run(options, parser, *, project=None, allow_run=False, app_path=None):
    if options.port is not None and not 1 <= options.port <= 65535:
        parser.error("--port 必须是 1–65535 的端口号")
    try:
        entry, snippet = registration(
            options.port, options.read_only, project=project, allow_run=allow_run, app_path=app_path
        )
        if options.preview:
            print(snippet, end="")
        else:
            codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser().resolve()
            install(codex_home / "config.toml", entry, snippet, name=MAC_NAME if project is not None else NAME)
    except (OSError, ValueError) as error:
        print(f"安装未完成：{error}", file=sys.stderr)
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
