# Yingdao Studio MCP

[简体中文](README.md) · [Windows download](https://github.com/cky051225-commits/yingdao-studio-mcp/releases/latest) · [MCP interface and architecture (Chinese)](docs/mcp.md) · [Changelog](CHANGELOG.md)

A local Model Context Protocol bridge for Yingdao Studio on Windows. It connects stdio clients such as Codex to the designer’s loopback Copilot MCP endpoint. Use it to inspect apps and flows, check diagnostics, look up instruction documentation, and edit or run flows.

## Quick start

Requirements are Windows, Python 3.11 or later, and a running Yingdao Studio designer with an app open. Studio 6.4.14 was tested. The bridge uses the Python standard library.

1. Extract `yingdao-studio-mcp-windows.zip` from [Releases](https://github.com/cky051225-commits/yingdao-studio-mcp/releases/latest).
2. Run `install.cmd` to register `yingdao_studio` in Codex, then run `check.cmd` to verify the connection.
3. Restart Codex and ask it to call `yd_status` and `yd_flows`.

For other stdio clients, set the command to the absolute path to Python and the arguments to `-I` and the absolute path to `server.py`. The bridge finds the local listener of Studio 6.4.14 and discovers the new port on the next call after a restart. Set `YINGDAO_STUDIO_PORT` to pin the port, or unset it to resume automatic discovery. Set `YINGDAO_STUDIO_READ_ONLY=1` for the seven read-only tools. In Codex, `install.cmd --read-only` writes this setting for you.

Check the active app with `yd_status` before using a tool that can modify or run flows. The full catalog has 12 tools. The advanced `yd_command` tool delegates to the commands made available by the local Studio designer.

```powershell
py -3 -I .\smoke.py                  # Live Studio connection
py -3 -I .\smoke.py --offline        # Stdio handshake and tool discovery
py -3 -B -m unittest discover -s tests -v
```

This independent bridge is distributed under the [MIT License](LICENSE). Yingdao Studio is distributed separately by its provider.
