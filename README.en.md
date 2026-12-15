# Yingdao Studio MCP

[简体中文](README.md) · [Install from GitHub](#install-from-github) · [MCP interface and architecture (Chinese)](docs/mcp.md) · [Changelog](CHANGELOG.md) · [Releases](https://github.com/cky051225-commits/yingdao-studio-mcp/releases/latest)

A local Model Context Protocol bridge for Yingdao Studio on Windows. It connects stdio clients such as Codex to the designer’s loopback Copilot MCP endpoint. Use it to inspect apps and flows, check diagnostics, look up instruction documentation, and edit or run flows.

## Install from GitHub

Requirements are Windows, Python 3.11 or later, and Git. Open an app in the Yingdao Studio designer before running the connection check. Studio 6.4.14 was tested. The bridge uses the Python standard library.

```powershell
py -3 -m pip install --user --upgrade "git+https://github.com/cky051225-commits/yingdao-studio-mcp.git@v1.2.0"
py -3 -m yingdao_studio_mcp install
py -3 -m yingdao_studio_mcp check
```

Without Git, use `https://github.com/cky051225-commits/yingdao-studio-mcp/archive/refs/tags/v1.2.0.tar.gz` as the pip install URL. Pip handles extraction. Omit `--user` inside a virtual environment. After a successful check, restart Codex and ask it to call `yd_status` and `yd_flows`.

To run from a checkout, clone the repository, then run `install.cmd` and `check.cmd`. To migrate an older portable setup, use `py -3 -m yingdao_studio_mcp install --preview` to get the updated Codex entry and replace the existing `yingdao_studio` entry.

For other stdio clients, use the absolute path to the Python that installed the package, with arguments `-m yingdao_studio_mcp serve`. The bridge discovers the Studio 6.4.14 port and looks it up again after a restart. Set `YINGDAO_STUDIO_PORT` to pin the port, or unset it to resume discovery. Set `YINGDAO_STUDIO_READ_ONLY=1` for the seven read-only tools. For Codex, add `--read-only` to the registration command.

Check the active app with `yd_status` before using a tool that can modify or run flows. The full catalog has 12 tools. The advanced `yd_command` tool delegates to the commands made available by the local Studio designer.

```powershell
py -3 -m yingdao_studio_mcp check --offline   # Stdio handshake and tool discovery
py -3 -m yingdao_studio_mcp --version
py -3 -B -m unittest discover -s tests -v     # From a source checkout
```

To upgrade, reinstall with the same Python and a newer GitHub release tag, then restart the MCP client. This independent bridge is distributed under the [MIT License](LICENSE). Yingdao Studio is distributed separately by its provider.
