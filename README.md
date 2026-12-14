# 影刀 Studio MCP

影刀 Studio MCP 是面向 Windows 的本地桥接服务。Codex 等 MCP 客户端可以通过它查看影刀应用和流程、查询指令文档、运行静态检查，以及编辑、保存和运行流程。

[English](README.en.md) · [下载便携版](https://github.com/cky051225-commits/yingdao-studio-mcp/releases/latest) · [接口说明与工作原理](docs/mcp.md) · [更新记录](CHANGELOG.md)

```text
Codex / MCP 客户端 ── stdio ── 影刀 Studio MCP ── 本机 HTTP ── 影刀应用设计器
```

## 快速开始

需要 Windows、Python 3.11 或更高版本，以及提供 Copilot MCP 本地端点的影刀应用设计器。已在影刀 Studio 6.4.14 实测。项目使用 Python 标准库。

1. 从 [Releases](https://github.com/cky051225-commits/yingdao-studio-mcp/releases/latest) 下载 `yingdao-studio-mcp-windows.zip` 并解压。
2. 在影刀应用设计器打开要操作的应用。
3. 双击 `install.cmd` 注册到 Codex。双击 `check.cmd` 检查连接，然后重新打开 Codex。
4. 在 Codex 中试用「调用 `yd_status` 和 `yd_flows`，查看当前影刀应用与流程」。

安装器使用 `py` 启动器，或使用 `PATH` 中的 `python`。它写入当前用户的 `%USERPROFILE%\.codex\config.toml`，并识别 `CODEX_HOME`。合并前会备份已有配置。同名条目不一致时，安装器会提示使用 `--preview` 手动更新。

## 配置

```powershell
# 查看基于当前安装位置生成的 Codex 配置
.\install.cmd --preview

# 只读注册
.\install.cmd --read-only

# 为实际使用其他 Copilot MCP 端口的机器设置端口
.\install.cmd --port 42600
py -3 -I .\smoke.py --port 42600
```

其他支持 stdio 的客户端可以用本机 Python 绝对路径作为启动命令，参数设为 `-I` 和 `server.py` 的绝对路径。示例使用 JSON 配置，路径需要换成实际安装位置。

```json
{
  "mcpServers": {
    "yingdao_studio": {
      "command": "C:\\Python311\\python.exe",
      "args": ["-I", "C:\\Tools\\yingdao-studio-mcp\\server.py"]
    }
  }
}
```

| 环境变量 | 默认值 | 作用 |
| --- | --- | --- |
| `YINGDAO_STUDIO_PORT` | 自动发现 | 手动指定本机端口，使用 `127.0.0.1` |
| `YINGDAO_STUDIO_READ_ONLY` | `0` | 设置为 `1` 时，仅列出并允许调用 7 个只读工具 |

## 工具

| 工具 | 用途 |
| --- | --- |
| `yd_status`、`yd_flows`、`yd_read` | 查看当前应用、列出流程、读取流程内容 |
| `yd_check`、`yd_api`、`yd_guide`、`yd_help` | 静态诊断、查询指令签名、本机文档和命令帮助 |
| `yd_create`、`yd_write`、`yd_save` | 新建子流程、写入流程和保存应用 |
| `yd_run` | 保存并运行指定流程，返回执行结果 |
| `yd_command` | 转发影刀高级命令，可编辑或运行流程 |

修改前先用 `yd_status` 确认目标应用，用 `yd_flows` 获取流程 ID。可视化流程用 `xbot_visual` 指令描述，影刀编译后在设计器中呈现为可视化模块。操作共享应用或生产流程时，建议先在只读模式中核对目标。`yd_command` 的能力以本机影刀提供的命令为准。运行超时后，应先按 `run_id` 查询既有运行状态。

## MCP 工作原理

Codex 通过 `stdio` 启动本项目，使用 `tools/list` 获取工具与参数定义，再通过 `tools/call` 调用工具。桥接服务将流程操作转换成影刀 Studio 的 `xbot-bash` 命令，经本机 HTTP 发送到 6.4.14 的 `/api/v1/copilot-mcp/mcp`。流程的编译、保存和执行由影刀 Studio 完成。 [MCP 工具规范](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) · [MCP 传输规范](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports)

默认自动发现影刀进程的本机监听端口，并通过握手确认服务身份。影刀重启并重新打开应用后，下次调用会重新定位端点。完整工具参数、请求示例、会话头和重连行为见[接口说明与工作原理](docs/mcp.md)。

## 检测和卸载

```powershell
# 仅验证 stdio 握手和只读工具列表，可在未启动影刀时运行
py -3 -I .\smoke.py --offline --read-only

# 验证影刀连接和当前应用
py -3 -I .\smoke.py

# 运行本地单元测试
py -3 -B -m unittest discover -s tests -v

# 从 Codex 移除注册
codex mcp remove yingdao_studio
```

默认通过 Windows 上的影刀 Studio 进程查找 6.4.14 的本地 MCP 监听端口，用握手确认端点。影刀重启并重新打开应用后，下一次调用会自动找到新端口。已有配置如果明确设置了 `YINGDAO_STUDIO_PORT`，可删除该项以启用自动发现。提交 Issue 时可附上影刀版本、失败指令和脱敏后的报错。

本项目是独立的社区桥接服务。项目源码使用 [MIT 许可证](LICENSE)。影刀应用设计器由其提供方单独分发。 [Codex 配置参考](https://learn.chatgpt.com/docs/config-file/config-reference) · [MCP 传输规范](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports)
