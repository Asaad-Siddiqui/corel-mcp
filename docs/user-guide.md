# Using Corel MCP on Windows

Created and maintained by [Asaad-Siddiqui](https://github.com/Asaad-Siddiqui) · [Downloads and updates](https://github.com/Asaad-Siddiqui/corel-mcp/releases)

## First connection

1. Extract the portable package to a normal folder. Keep all its files together. Moving it later changes the command your AI client will use.
2. Open **CorelMcp.exe**. **Server online** means the app can accept an AI connection. The separate CorelDRAW status tells you whether a drawing session is available.
3. Open CorelDRAW normally or choose **Open CorelDRAW**. Finish any startup prompts yourself. Choose **Auto** for a single installation or select the required major version and refresh. If different versions are installed, check the actual connected version.
4. Choose your client and use **Copy config**. Follow [client setup](clients.md). After the client reconnects, the app reports connected clients.
5. Try “Check CorelDRAW and list my open files. Don't change anything.” With the welcome screen open, zero drawings is a valid result.

No machine-wide service, network listener, new account, API key or additional skill installation is required by Corel MCP. Your AI client controls its own permissions.

## Make a first proof

Ask for a new document with dimensions, units, exact wording and an intended audience. Specify the pages, what must remain editable, and where to save. Ask to see a preview before saving. Without an image, you can work from the brief alone, supply one later, or authorize a search for visual direction. Your private material should stay out of online searches.

You can also open **Build from file** and choose `example.corel.json` in the portable folder to test two editable pages without an AI client. This creates an unsaved drawing. Use the page tabs to check both sides. Close the test document when done.

## Change a font safely

1. Open a copy of your CDR. Identify the page, exact wording and the one item you want changed.
2. Ask the agent to search **CorelDRAW's font list** and show a shortlist. It can use installed families directly. Windows specimens may differ from the Corel render, especially for families managed by Corel Font Manager.
3. Specify which family to apply and whether to keep the size and weight. A story may continue into several linked frames. Ask to check the whole story and render all affected pages.
4. Check copy, punctuation, line breaks, accents, script shaping and clipping. Text previously converted to curves has no font to switch. Rebuilding it creates new editable type.

Downloads and installation need separate permission. The app does not install fonts, change the default font or control licensing dialogs.

## Update the app

1. Visit [Releases](https://github.com/Asaad-Siddiqui/corel-mcp/releases) and read **What's new** in the newest preview. Download the Windows ZIP. The checksum file is optional.
2. Save your drawings, finish pending batches, disconnect the AI client and close Corel MCP. Extract the new package into a fresh folder.
3. Open the new app and update the existing client's command path using **Copy config**. Reconnect, check the displayed version and confirm the expected drawing before making changes. Keep your old folder until the new build works.

## Protect originals

- For an existing file, ask the agent to bind by exact path. Save a new copy with a unique name before changing anything. Save As makes that new file the active working path. The copy includes any unsaved changes visible in CorelDRAW.
- Keep one writer per drawing. If you make a manual edit, ask for fresh inspection before continuing. After a timeout check the page first. Retrying a creation can duplicate objects.
- For large books, start with a representative page, use smaller batches, check the page count and save checkpoints. Pending steps are lost when the host closes.
- Inspect each changed page at intended size. Confirm trim, bleed, safe margins and color requirements with the printer. PDF uses the document's current PDF settings. A preview cannot certify print output.
- **Pause server** blocks new AI tool calls through that host. A command already running may finish. Closing the app ends its sessions. An enabled client may start it again. To disconnect permanently, disable that MCP entry in the client. The optional `--direct` developer mode runs independently.

[Fix connection, typography or save issues](troubleshooting.md) · [AI workflows](agent-guide.md)
