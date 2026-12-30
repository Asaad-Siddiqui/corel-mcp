# Contributing to Corel MCP

You can help without writing code. A short reproduction on a different CorelDRAW build, a corrected translation or a clearer setup step is valuable.

## Report a problem

Search [existing issues](https://github.com/Asaad-Siddiqui/corel-mcp/issues) before opening a new one. Use a blank drawing or a synthetic file. Include the Windows build, CorelDRAW version and edition, server version, client, exact actions, expected result and the first error. Separate what you observed from a suspected cause. For Python add the interpreter, FastMCP version, tool profile and attach policy. Never include a customer's CDR, font files, usernames, full paths, license information, secrets or raw logs. Use [private reporting](SECURITY.md) for security concerns.

## Send a change

1. Fork this repository. Clone your fork and create a focused branch from `main`. Keep the Python entry point and desktop tool names compatible where possible.
2. Change one behavior at a time. For a bug include a regression test. For an MCP tool update its schema, input validation, implementation, agent guidance and tests together. For a design instruction edit the source under `coreldraw-design/` and rebuild.
3. Run the relevant checks below. Use disposable artwork for live testing. State what you tested and what you could not verify. Contributions without a CorelDRAW installation are welcome.
4. Review `git diff --check` and `git status --short`. Keep executables, archives, caches, local configuration, artwork and credentials out of commits. Open a pull request explaining the user impact, the fix, tested versions and any migration or data-loss risk.

### Windows desktop

```powershell
.\build.ps1 -Test
.\tests\desktop.ps1 -Exe .\dist\CorelMcp.exe -ThroughDesktop
```

The first command tests the standalone protocol. The second starts or connects to the desktop host. Close older hosts before testing a new build. Use [desktop checks](docs/desktop-checks.md) for the opt-in live suite. Avoid modifying document units, global preferences or the user's active drawing just to inspect it. Never retry a timed-out edit automatically.

### Python server

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt ruff
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m ruff check server tests
```

The unit suite uses test doubles. Run the [Python manual checks](docs/MANUAL_TEST_PLAN.md) when making COM changes. Use only the owning STA thread for live COM calls. Keep protocol stdout free of logs and banners.

## Describe the update

A successful push to the main branch publishes a new Windows preview. Use a commit or squash title that tells a user what changed. A `Release-note:` line in the commit body overrides the title. Keep private names and paths out of both. See [automatic releases](docs/RELEASE_CHECKLIST.md) for the local packaging and publishing tests.

## Conduct and licensing

Be respectful, give actionable feedback and leave room for first-time contributors. Explain technical decisions without personal criticism. Report harassment through GitHub's reporting tools.

Submit only work you have the right to contribute. Unless explicitly stated otherwise, intentional contributions are offered under the project's Apache License 2.0 terms, consistent with section 5. Contributors retain their copyrights. Preserve existing notices, identify modified upstream files and document third-party material and its license. Review any AI-assisted changes and verify their behavior. Do not include proprietary SDK assemblies or customer assets. See [LICENSE](LICENSE), [NOTICE](NOTICE) and the [maintainer guide](docs/maintenance.md).
