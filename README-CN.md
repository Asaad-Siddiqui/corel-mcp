# Corel MCP Windows 桌面版

使用支持本地 stdio MCP 的 AI 客户端创建和修改可编辑的 CorelDRAW 文档。桌面版内置设计指南，无需另装 Python 或技能包。

由 [Asaad-Siddiqui](https://github.com/Asaad-Siddiqui) 创建和维护。

1. 从 [Releases](https://github.com/Asaad-Siddiqui/corel-mcp/releases) 下载 Windows 便携版，完整解压后打开 `CorelMcp.exe`。当前预览版未签名。GitHub 的 **Code → Download ZIP** 是源代码。
2. 正常启动已授权的 CorelDRAW，核对版本。在桌面应用中选择客户端，点击 **Copy config**，将新条目合并到原有配置，重新连接。
3. 先让 AI 检查连接、列出已打开的文件。修改前确认文件路径、页码和原文。另存为新文件以保留原稿。
4. 更换字体时，先通过 `list_fonts` 查询 CorelDRAW 可用字体，再用 `text.set_style` 修改。核对字体、字号、换行、文字溢出和实际预览。
5. 发生超时或版本冲突时先检查文档，避免重复创建或保存。暂停服务只能阻止新的请求。

支持检测主版本 17–26。已在 24.5.0.731 实机测试，其他版本仍需验证。仅连接可信客户端，预览和文字可能会传给模型提供方。

[主页与构建](README.md) · [客户端设置](docs/clients.md) · [故障排查](docs/troubleshooting.md) · [Python 兼容服务](docs/legacy-python.md) · [贡献指南](CONTRIBUTING.md)

本项目遵循 [Apache License 2.0](LICENSE)。再分发时请保留 [NOTICE](NOTICE) 中的原有署名。
