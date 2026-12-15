# macOS 安装与兼容性

[返回项目说明](../README.md)

macOS 版通过 stdio 提供本地工程工具。它读取你明确选定的一个影刀应用目录，支持明文 `package_version = 2` 工程。Windows 实时桥接适用于影刀 Studio 6.4.14。影刀官方说明 Mac 与 Windows 的应用格式和指令支持范围有差异。 [影刀 macOS 常见问题](https://www.yingdao.com/yddoc/rpa/zh-CN/816204711906156544) · [影刀跨平台界面说明](https://www.yingdao.com/yddoc/rpa/zh-CN/711663683285495808)

## 从 GitHub 安装

需要 Python 3.11 或更新版本，以及适合本机芯片架构的影刀 macOS 版。使用独立虚拟环境，Codex 会通过绝对路径调用该环境里的 Python。

```sh
python3 -m venv "$HOME/.venvs/yingdao-studio-mcp"
MCP_PY="$HOME/.venvs/yingdao-studio-mcp/bin/python"
"$MCP_PY" -m pip install --upgrade "git+https://github.com/cky051225-commits/yingdao-studio-mcp.git@v1.3.0"
```

Git 方式需要系统能运行 Git。也可以把 pip 安装地址换成 `https://github.com/cky051225-commits/yingdao-studio-mcp/archive/refs/tags/v1.3.0.tar.gz`。

在影刀设置中找到用户目录。应用工程通常在 `~/Library/Application Support/Shadowbot/users/<用户目录>/apps/<应用目录>/xbot_robot`，其中 `package.json` 声明项目版本和流程清单。复制实际目录路径，保留引号以处理空格和中文。

```sh
PROJECT="/实际路径/应用目录/xbot_robot"
"$MCP_PY" -m yingdao_studio_mcp install --project "$PROJECT"
"$MCP_PY" -m yingdao_studio_mcp check --project "$PROJECT"
```

注册名为 `yingdao_studio_mac`。重新打开 Codex 后，可以说「查看这个 Mac 工程的流程列表，读取主流程并检查文件」。其他 stdio 客户端可以通过 `install --project "$PROJECT" --preview` 查看对应的 `command`、`args` 配置。切换工程时使用新的绝对路径更新该条目。

## 默认工具

| 工具 | 用途 |
| --- | --- |
| `yd_status`、`yd_flows` | 查看已选工程和流程清单 |
| `yd_read` | 传入 `flow`，分页读取可视化定义或明文 Python。使用 `view=python` 可指定读取生成的 Python |
| `yd_check` | 检查启动流程、项目文件和明文 Python 语法 |
| `yd_preview` | 传入 `flow` 与拟议的完整 `source`，查看差异 |

检查执行在本地文件层，模型可以据此提出修改供用户在设计器中应用。实时写入、编译和逐子流程运行由 Windows 后端的 Studio 接口提供。Mac 上单改可视化 JSON 可能只改动画布；运行还依赖设计器生成的制品。Mac 工程模式保持工程文件只读，PYBX 编译文件会提示缺少明文源文件。 [参考的 Mac 工程与设计器实验记录](https://github.com/Funnys233/yingdao-mcp/blob/main/macos/STUDIO-TEST.md)

## 可选启动已发布应用

如需启动，在首次注册时加 `--allow-run`，并把 `PROJECT` 指向影刀本机 `apps` 下的已发布应用 `*_Release/xbot_robot`。已注册时可用同样参数配合 `--preview` 更新原条目。

```sh
"$MCP_PY" -m yingdao_studio_mcp install --project "$PROJECT" --allow-run
```

`yd_run_app` 需要 `yd_status` 返回的 `app_id`。默认使用 `/Applications/影刀.app`，其他位置通过 `--app-path` 指定。工具返回 `dispatched`，表示系统已收到启动请求；业务结果应从影刀运行记录确认。只读设置 `YINGDAO_STUDIO_READ_ONLY=1` 会禁用启动工具。 [影刀官方 Mac 启动实现](https://github.com/ying-dao/yingdao_mcp_server/blob/main/src/yingdao/localService.ts)

## 常见差异

- Apple Silicon 和 Intel 应使用对应的影刀安装包。官方文档列出了运行旧 x86 组件遇到 Rosetta 错误时的处理方法。
- 工程检查只读取本机文件。如果系统拒绝访问指定目录，请检查客户端对该目录的访问权限。屏幕录制等权限由实际执行自动化的影刀应用处理。
- 当前自动化测试使用合成的明文 v2 工程。GitHub 上的 macOS CI 覆盖安装、注册和文件读取，真实影刀应用启动仍需在有影刀的 Mac 上验收。 [影刀 macOS 常见问题](https://www.yingdao.com/yddoc/rpa/zh-CN/816204711906156544)
