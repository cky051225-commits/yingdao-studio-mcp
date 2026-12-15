# MCP 接口说明与工作原理

[返回项目说明](../README.md)

本项目连接 MCP 客户端与本机影刀 Studio 6.4.14。客户端负责发现并调用工具，桥接服务负责连接与转发，影刀设计器负责读取、创建、编译和执行当前应用里的流程。

本文描述 Windows 实时桥接。macOS 使用独立的本地工程接口，工具参数和平台限制见 [macOS 安装与兼容性](macos.md)。

## 两侧的接口

| 接口 | 传输 | 用途 |
| --- | --- | --- |
| Codex → 本项目 | `stdio`，每行一条 UTF-8 JSON-RPC 消息 | 客户端启动桥接进程，通过 `initialize` 协商，随后发现并调用 `yd_*` 工具 |
| 本项目 → 影刀 Studio | 本机回环 HTTP，`POST /api/v1/copilot-mcp/mcp` | 握手确认服务名为 `xbot-copilot-mcp`，然后调用影刀的 `xbot-bash` 并接收 JSON 或 SSE 响应 |

这里的 Copilot MCP 指影刀设计器本机提供的接口。端口发现以 Windows 上的 `ShadowBot.Shell.exe` 进程及其监听端口为依据。 [影刀开发者社区的 6.4.14 接口说明](https://www.yingdao.com/community/detaildiscuss?id=1019898659614580736) · [MCP 生命周期](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle) · [MCP 传输规范](https://modelcontextprotocol.io/specification/2025-06-18/basic/transports)

从 GitHub 安装后，通用客户端可用 `python -m yingdao_studio_mcp serve` 启动。Codex 注册命令会使用当前解释器和桥接脚本的绝对路径，通过 `-I` 启动脚本。 [安装方法](../README.md#windows-从-github-安装)

## 一次调用是怎么完成的

```mermaid
sequenceDiagram
    participant C as Codex
    participant B as 影刀 MCP 桥接
    participant Y as 影刀 Studio
    C->>B: initialize
    B-->>C: 协议版本和工具能力
    C->>B: notifications/initialized
    C->>B: tools/list
    B-->>C: 工具列表和参数定义
    C->>B: tools/call · yd_status
    B->>Y: initialize · 确认本机端点
    Y-->>B: 服务信息和会话头
    B->>Y: notifications/initialized
    B->>Y: tools/call · xbot-bash app info
    Y-->>B: 当前应用信息
    B-->>C: MCP 工具结果
```

桥接在转发每次 Studio 工具调用前建立上游会话，使用 Studio 返回的 `Mcp-Session-Id` 和协商的协议版本发送后续请求。平时先尝试上次成功的端口，握手失败后重新查找影刀进程的监听端口。显式设置 `YINGDAO_STUDIO_PORT` 会固定使用该端口。

工具列表和本机指令指南（`yd_guide`）由桥接直接提供。应用查询、静态检查以及流程编写和执行则调用当前打开的 Studio。对于会修改或运行流程的工具，桥接先核对传入的 `app_id` 与 Studio 当前应用的 ID。

## 工具与参数

| 工具 | 必填参数 | 可选参数 | 作用 |
| --- | --- | --- | --- |
| `yd_status` | — | — | 查询当前应用和 `app_id` |
| `yd_flows` | — | — | 列出当前应用的流程及 `flow_id` |
| `yd_read` | `flow` | `offset`，从 1 开始 | 分页读取流程源表示 |
| `yd_check` | — | — | 查询当前应用的静态诊断 |
| `yd_api` | `names`，逗号分隔的准确 API 名称 | — | 查询指令签名与参数 |
| `yd_guide` | `document`，先用 `list` 列出文档 | — | 读取本机影刀的指令指南 |
| `yd_help` | — | `command`，例如 `flow edit` | 查看高级命令的用法 |
| `yd_create` | `app_id`、`name` | `kind`，默认 `visual`，也支持 `code` | 新建子流程 |
| `yd_write` | `app_id`、`flow`、`source` | — | 替换指定流程内容 |
| `yd_save` | `app_id` | — | 保存并编译当前应用 |
| `yd_run` | `app_id`、`flow` | — | 保存应用并执行指定流程 |
| `yd_command` | `app_id`、`command` | `stdin` | 转发高级命令，`command` 省去 `xbot-bash` 前缀 |

工具参数以运行时返回的 `tools/list` 定义为准。设置 `YINGDAO_STUDIO_READ_ONLY=1` 时只公开表中的前 7 个工具，直接调用其余工具也会被拒绝。 [MCP 工具规范](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)

## 请求示例

初始化完成后，可以用以下 JSON-RPC 请求读取主流程。其他流程使用 `yd_flows` 返回的 `flow_id` 作为 `flow` 的值。

```json
{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"yd_read","arguments":{"flow":"main","offset":1}}}
```

在 Codex 对话里可以直接说「查看当前影刀应用，然后读取主流程」，由客户端组装请求。修改可视化流程时，先读取现有流程，再给 `yd_write` 提交用 `xbot_visual` 描述的流程函数体。影刀编译后会把它显示为设计器中的可视化模块。

工具执行失败时，查看结果中的 `isError` 和提示。影刀重启后需要重新打开目标应用，下次调用会重新握手。保存或运行途中连接中断时，先核对应用状态，或用已取得的 `run_id` 查询原运行结果，再决定是否发起新操作。桥接不会自动重放已发送的写入或运行命令。
