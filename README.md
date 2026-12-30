# Corel MCP for Windows

Control CorelDRAW from an AI client that supports local MCP tools. Create editable text and vector artwork, revise an existing CDR, build multiple pages, and inspect a Corel-rendered proof before saving.

**[Download the Windows app](https://github.com/Asaad-Siddiqui/corel-mcp/releases)** · [What's new](CHANGELOG.md) · [中文说明](README-CN.md)

Created and maintained by [Asaad-Siddiqui](https://github.com/Asaad-Siddiqui).

## Start here

1. Open [Releases](https://github.com/Asaad-Siddiqui/corel-mcp/releases) and choose **Download Corel MCP for Windows** in the newest preview. Under **Assets**, the file you want starts with `Corel-MCP-Windows-` and ends with `.zip`. No GitHub sign-in is needed. GitHub's **Source code** archives are for developers.
2. Extract the whole folder to a location you will keep. Open `CorelMcp.exe`. The preview is unsigned. Use only a build you trust.
3. Start CorelDRAW and check the connected version. In Corel MCP choose your AI client, click **Copy config**, merge that entry into the client's MCP settings and reconnect once.
4. Ask your agent to check the connection and list the open drawings. Verify the intended drawing before allowing edits. The desktop app includes the design skill.

[Windows walkthrough](docs/user-guide.md) · [Connect an AI client](docs/clients.md) · [Fix a problem](docs/troubleshooting.md) · [Agent guide](docs/agent-guide.md)

## What you can do

| Task | How it works |
| --- | --- |
| Change lettering | Search CorelDRAW's available font families, apply one to live text, then inspect the actual family, size, line wrapping and overflow. |
| Build a layout | Create named layers, curves, shapes, native gradient stops, transparency, PowerClips and editable stories. |
| Work across pages | Inspect page names and sizes, target pages by index and split long builds into resumable batches. |
| Revise a form | Find text by ID, inspect aligned rectangle grids and edit outlines. Native table cells have limited automation support. |
| Proof and save | Render PNG previews, compare aligned images locally, save a new CDR or export PDF, PNG, JPEG, SVG, EPS, AI or DXF. Filter support varies. |

The desktop server exposes 30 tools and 55 drawing operations. Its built-in guide is available as the `design_guide` tool, the `coreldraw-design` prompt and nine MCP resources. No Python installation or separate skill setup is needed for the desktop build. A flattened image may need manual reconstruction. Ask for a proof before accepting a match.

## Requirements and boundaries

- Windows x64, .NET Framework 4.8 and a licensed CorelDRAW installation with COM automation. Discovery checks registered majors 17–26. Live checks used **24.5.0.731**. CorelDRAW 2025 **26.0.0.101** still needs verification with this build.
- A desktop or CLI AI client that can launch local stdio tools. The AI provider may have its own account requirements and receive tool results such as page previews.
- A trusted client can read local artwork and modify drawings as your Windows user. Keep backups. Use the desktop pause control to block new calls. See [security and privacy](SECURITY.md).
- Existing Python users can keep their current entry point. See [Python setup and migration](docs/legacy-python.md) before changing clients. The two servers have different schemas and independent sessions.

## Build from source

Open PowerShell at the root of this checkout on Windows and run

```powershell
.\build.ps1 -Test
.\dist\CorelMcp.exe
```

The build uses the .NET Framework compiler on Windows. If the executable is already open, build with `-Output build` and use the resulting `build\CorelMcp.exe`. See [contributing](CONTRIBUTING.md) for verification and [release checks](docs/RELEASE_CHECKLIST.md) for packaging.

## Repository map

| Location | Purpose |
| --- | --- |
| [desktop](desktop/) | WPF application, local transport, MCP catalog, CorelDRAW automation and proofing |
| [coreldraw-design](coreldraw-design/SKILL.md) | Canonical design instructions compiled into the executable |
| [docs](docs/) | User, AI, compatibility, testing and maintenance guides |
| [server](server/) | Python compatibility server and optional older tools |
| [tests](tests/) | Desktop contract checks, Python regressions and opt-in Windows tests |
| [scripts](scripts/) | Packaging tools for portable builds and tracked source |

[Changes](CHANGELOG.md) · [Contribute](CONTRIBUTING.md) · [Maintainer guide](docs/maintenance.md) · [Report a bug](https://github.com/Asaad-Siddiqui/corel-mcp/issues/new/choose)

## License and credits

Copyright © 2026 [Asaad-Siddiqui](https://github.com/Asaad-Siddiqui). Corel MCP for Windows is distributed under the [Apache License 2.0](LICENSE). Keep the license and [NOTICE](NOTICE) with redistributions. The repository retains the [earlier Python license text](server/ORIGINAL-LICENSE.txt) alongside the compatibility code.

CorelDRAW belongs to its respective owner. This project is independent and includes no Corel software, fonts or customer artwork.
