# Publishing Corel MCP for Windows

A GitHub Release gives users a public download, a version and notes about what changed. An Actions artifact is an intermediate file kept for a limited time. Send users to [Releases](https://github.com/Asaad-Siddiqui/corel-mcp/releases) to get the app without an Actions login.

## Normal update

1. Finish the change and test it on a disposable file if it touches CorelDRAW. Use a short commit title describing the improvement. For a technical commit, add an optional line in the commit body giving the user-facing summary.

   ```text
   Normalize Windows short paths in document sessions

   Release-note: Keep the correct drawing attached when Windows shortens its folder name.
   ```

2. Review the diff for private artwork, secrets and machine-specific configuration. Merge the change into `main` when it is ready to ship. Work in a branch for changes that should stay unpublished.
3. Open [Windows checks](https://github.com/Asaad-Siddiqui/corel-mcp/actions/workflows/windows.yml). When the Windows tests and packaging succeed, **Publish Windows preview** creates the public pre-release. Pull requests and manual check runs do not publish. A single push with several commits creates one release.
4. Open the release link in the run summary. Check the notes, download the Windows ZIP and extract it to a clean folder. Verify the hash, version, startup and copied client configuration. The two GitHub source archives are for developers.

No manual tag, version bump, personal access token or asset upload is needed. Each release uses the workflow run number, for example `v1.0.0-preview.12`. Numbers can skip because pull requests, manual checks and failed runs consume numbers. The same version appears in Windows properties, the application, MCP initialization, the tag and the ZIP filename.

## What runs automatically

- The Windows job uses read access. It runs Python, publishing and desktop tests, builds the portable ZIP from the allowlist, extracts that ZIP and retests the executable.
- The first release summarizes the app. Subsequent notes use up to 20 distinct summaries from non-merge commits since the previous preview and link to the full changes. Use informative squash commit titles after a pull request.
- Only the publishing job on this repository's `main` pushes receives `contents: write`. It uses the built-in GitHub token and verifies the archive against the build job's SHA-256 before publishing.
- The tested ZIP and its `.sha256` file go into a draft first. Publication follows both successful uploads. Published files stay unchanged on a rerun.

## If something fails

Open the failed step under **Actions**. A failed test leaves the previous release available. Fix the cause and push the correction. For a temporary upload failure, select **Re-run failed jobs** so the publisher reuses the tested ZIP. If a draft contains an unexpected file or an existing tag points elsewhere, inspect it before proceeding. Never move a published tag or replace a published download. Send fixes in a new preview.

## Local verification

Use a fresh output location with Windows PowerShell or PowerShell 7 and .NET Framework 4.8. These commands build and check a sample preview locally. They make no GitHub changes.

```powershell
.\build.ps1 -Test -Output build -PreviewNumber 12
.\scripts\package.ps1 -BuildDir build -Destination "$PWD\build\Corel-MCP-Windows-1.0.0-preview.12.zip"
python scripts\prepare_release.py build\Corel-MCP-Windows-1.0.0-preview.12.zip 1.0.0-preview.12
node --test tests/publish.test.cjs
```

Omit `-PreviewNumber` for a development build. The desktop base version lives in `build.ps1`. Python has its own version in `pyproject.toml`. Keep README, CHANGELOG, compatibility notes, LICENSE and NOTICE accurate. Use [live desktop checks](desktop-checks.md) and the [Python test plan](MANUAL_TEST_PLAN.md) before claiming support for a new CorelDRAW version. The hosted runner does not have CorelDRAW installed.
