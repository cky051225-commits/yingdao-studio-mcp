"""Command-line entry point for an installed bridge."""

import argparse
import sys

from . import install, macos, server, smoke


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="yingdao-studio-mcp", description=__doc__)
    parser.add_argument("--version", action="version", version=server.VERSION)
    commands = parser.add_subparsers(dest="command", required=True)

    register = commands.add_parser("install", help="注册到 Codex")
    install.add_arguments(register)
    macos.add_project_argument(register)
    macos.add_run_arguments(register)

    check = commands.add_parser("check", help="检查 MCP 连接")
    smoke.add_arguments(check)
    macos.add_project_argument(check)

    serve = commands.add_parser("serve", help="启动 stdio MCP 服务")
    macos.add_project_argument(serve)
    macos.add_run_arguments(serve)
    options = parser.parse_args()

    project = options.project
    allow_run = getattr(options, "allow_run", False)
    app_path = getattr(options, "app_path", None)
    if project is None and (sys.platform == "darwin" or allow_run or app_path is not None):
        parser.error("Mac 工程模式需要 --project 指定目标应用目录")
    if project is not None and getattr(options, "port", None) is not None:
        parser.error("Mac 工程模式不使用 --port")
    if app_path is not None and not allow_run:
        parser.error("--app-path 需要与 --allow-run 一起使用")
    try:
        if project is not None:
            project = macos.project_root(project)
        if options.command == "install":
            if project is not None:
                macos.Project(project).manifest()
            return install.run(
                options, register, project=project, allow_run=allow_run,
                app_path=app_path.expanduser().resolve() if app_path else None,
            )
        if options.command == "check":
            return smoke.run(options, check, project=project)
        backend = macos.Project(project, allow_run, app_path) if project is not None else None
        return server.main(backend)
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
