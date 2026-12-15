# 影刀 Studio MCP

影刀 Studio MCP 为 Codex 等客户端提供本机影刀工具。Windows 版接入运行中的 Studio，支持编排、保存和运行流程。macOS 版提供本地工程模式，支持查看、检查和预览流程，并可选择启用已发布应用的启动工具。

[English](README.en.md) · [Windows 安装](#windows-从-github-安装) · [macOS 安装与兼容性](docs/macos.md) · [接口说明与工作原理](docs/mcp.md) · [更新记录](CHANGELOG.md) · [版本发布](https://github.com/cky051225-commits/yingdao-studio-mcp/releases/latest)

```text
Windows: MCP 客户端 ── stdio ── 本项目 ── 本机 HTTP ── 影刀设计器
macOS:   MCP 客户端 ── stdio ── 本项目 ── 指定的本地影刀工程
```

| 平台 | 连接对象 | 支持的能力 |
| --- | --- | --- |
| Windows | 影刀 Studio 6.4.14 正在打开的应用 | 读取、编辑、检查、保存、运行流程 |
| macOS 预览 | 选定的明文 v2 工程 | 查看流程、检查项目文件、生成修改差异。可选启动已发布应用 |

## Windows 从 GitHub 安装

需要 Windows、Python 3.11 或更高版本、Git，以及提供 Copilot MCP 本地端点的影刀应用设计器。当前实测版本为影刀 Studio 6.4.14。本项目运行时只使用 Python 标准库。

在 PowerShell 执行下面三条命令。运行第三条前，在影刀应用设计器打开目标应用。

```powershell
py -3 -m pip install --user --upgrade "git+https://github.com/cky051225-commits/yingdao-studio-mcp.git@v1.3.0"
py -3 -m yingdao_studio_mcp install
py -3 -m yingdao_studio_mcp check
```

没有安装 Git 时，可让 pip 直接安装 GitHub 上的标签源码。pip 会自动获取并解包，之后执行上面的注册和检查命令。

```powershell
py -3 -m pip install --user --upgrade "https://github.com/cky051225-commits/yingdao-studio-mcp/archive/refs/tags/v1.3.0.tar.gz"
```

只有 `python` 命令时，把 `py -3` 换成 `python`。在虚拟环境中安装时省略 `--user`。连接成功后重新打开 Codex，发送「调用 `yd_status` 和 `yd_flows`，查看当前影刀应用与流程」。

注册命令使用当前用户的 `%USERPROFILE%\.codex\config.toml`，并识别 `CODEX_HOME`。添加新条目前会备份已有配置。用旧便携包安装过的用户，可运行 `py -3 -m yingdao_studio_mcp install --preview` 获取新配置，替换原有的 `yingdao_studio` 条目。已有自定义端口或只读选项时，可在预览时加上对应参数。

### 从克隆的仓库运行

想直接查看或修改源码时，也可以克隆仓库并运行现有批处理。

```powershell
git clone https://github.com/cky051225-commits/yingdao-studio-mcp.git
cd yingdao-studio-mcp
.\install.cmd
.\check.cmd
```

## 配置

```powershell
# 查看基于当前安装位置生成的 Codex 配置
py -3 -m yingdao_studio_mcp install --preview

# 只读注册
py -3 -m yingdao_studio_mcp install --read-only

# 为实际使用其他 Copilot MCP 端口的机器设置端口
py -3 -m yingdao_studio_mcp install --port 42600
py -3 -m yingdao_studio_mcp check --port 42600
```

其他支持 stdio 的客户端可以用安装此包的 Python 绝对路径作为启动命令。使用下面的 JSON 示例时，将命令中的路径换成自己的 Python 路径。也可以复制 `install --preview` 输出的 `command` 和 `args`。

```json
{
  "mcpServers": {
    "yingdao_studio": {
      "command": "C:\\Python311\\python.exe",
      "args": ["-m", "yingdao_studio_mcp", "serve"]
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

macOS 从显式指定的项目读取已保存的流程数据。安装方式、工程格式和运行能力见 [macOS 文档](docs/macos.md)。

## 检测、升级和卸载

```powershell
# 仅验证 stdio 握手和只读工具列表，可在未启动影刀时运行
py -3 -m yingdao_studio_mcp check --offline --read-only

# 验证影刀连接和当前应用
py -3 -m yingdao_studio_mcp check

# 在源码仓库运行单元测试
py -3 -B -m unittest discover -s tests -v

# 从 Codex 移除注册
codex mcp remove yingdao_studio
py -3 -m pip uninstall yingdao-studio-mcp
```

升级时，使用同一个 Python 重新执行安装命令，将标签替换为[发布页](https://github.com/cky051225-commits/yingdao-studio-mcp/releases)上的目标版本，然后重新打开 MCP 客户端。

默认通过 Windows 上的影刀 Studio 进程查找 6.4.14 的本地 MCP 监听端口，用握手确认端点。影刀重启并重新打开应用后，下一次调用会自动找到新端口。已有配置如果明确设置了 `YINGDAO_STUDIO_PORT`，可删除该项以启用自动发现。提交 Issue 时可附上影刀版本、失败指令和脱敏后的报错。

本项目是独立的社区桥接服务。项目源码使用 [MIT 许可证](LICENSE)。影刀应用设计器由其提供方单独分发。 [Codex 配置参考](https://learn.chatgpt.com/docs/config-file/config-reference) · [MCP 传输规范](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports)
