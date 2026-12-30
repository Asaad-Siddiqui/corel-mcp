# Release checklist

## Prepare

- [ ] Review the staged changes and confirm no private paths, customer designs, downloaded fonts, machine settings, credentials, logs, bytecode or vendor assemblies are included.
- [ ] Update the desktop version in `desktop/Program.cs`, `desktop/Protocol.cs` and `desktop/Desk.xaml`. Update the Python version in `pyproject.toml` when applicable. Update README and CHANGELOG. Increment the pipe identifier if incompatible hosts must be isolated.
- [ ] Confirm LICENSE and NOTICE are present. Preserve upstream credit. Check the [contribution rules](../CONTRIBUTING.md).

## Verify

- [ ] Run `.\build.ps1 -Test` on Windows with .NET Framework 4.8 and `.\tests\desktop.ps1 -Exe .\dist\CorelMcp.exe -ThroughDesktop` using a clean host.
- [ ] Run the Python unit suite and lint checks. Check all changed guides and links. Verify the embedded skill matches the files on disk.
- [ ] Perform [live desktop checks](desktop-checks.md) and the [Python test plan](MANUAL_TEST_PLAN.md) on the builds being claimed. Record any untested versions and operations. Check connection, font choice, original units, dirty state, overflow, page position, failed and successful Save As, reopening and non-overwrite.

## Package

Use a fresh absolute path. The packaging script checks the allowlist and the built guide and notices. The source helper includes tracked source only.

```powershell
.\scripts\package.ps1 -Destination "$PWD\build-preview.zip"
Get-FileHash -LiteralPath .\build-preview.zip -Algorithm SHA256
python scripts\build_release.py --output-dir dist
```

- [ ] Extract the portable archive to a fresh folder, check the license files, launch the executable and verify the copied config, embedded guide and protocol. The public Actions artifact contains the portable files packaged by GitHub.
- [ ] Publish a GitHub pre-release only when authorized. Tag the tested commit, attach the verified ZIP, include its SHA-256, tested versions, unsigned status, upgrade steps and known limitations. Check the public download with a fresh extraction. Never upload an entire working directory.
