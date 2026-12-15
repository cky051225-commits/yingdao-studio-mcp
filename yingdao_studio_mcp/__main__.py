"""Command-line entry point for an installed bridge."""

import argparse
import sys

from . import install, server, smoke


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="yingdao-studio-mcp", description=__doc__)
    parser.add_argument("--version", action="version", version=server.VERSION)
    commands = parser.add_subparsers(dest="command", required=True)

    register = commands.add_parser("install", help="注册到 Codex")
    install.add_arguments(register)
    register.set_defaults(handler=install.run, command_parser=register)

    check = commands.add_parser("check", help="检查 MCP 连接")
    smoke.add_arguments(check)
    check.set_defaults(handler=smoke.run, command_parser=check)

    serve = commands.add_parser("serve", help="启动 stdio MCP 服务")
    serve.set_defaults(handler=lambda _options, _parser: server.main(), command_parser=serve)
    options = parser.parse_args()
    return options.handler(options, options.command_parser)


if __name__ == "__main__":
    raise SystemExit(main())
