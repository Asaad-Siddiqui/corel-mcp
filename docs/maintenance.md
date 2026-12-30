# Maintaining Corel MCP

## Triage a report

1. Thank the reporter and summarize the user-visible failure. Ask for a minimal synthetic reproduction only if needed. Remove personal information from shared notes. A workaround can be useful before the cause is known.
2. Identify the server. `CorelMcp.exe` is Windows desktop. `server/server.py` is Python. Capture the exact build, transport, CorelDRAW version, edition and client. Split unrelated failures into independently testable items.
3. Prioritize data loss, wrong-document edits, unsafe overwrites and privacy issues. Use [private reporting](../SECURITY.md) for security concerns. Reproduce on a disposable file. Record observed and expected states.
4. Add a failing test where practical, implement the smallest reliable fix, and rerun adjacent checks. Use “reported”, “reproduced”, “fixed locally” and “verified on version …” precisely. A simulated COM object does not verify a release.
5. Link the relevant commit or pull request. Leave a compatibility report open while the affected build needs confirmation. Ask for a retest with the new version and a clean file. Explain any remaining limitations when closing it.

## Review a contribution

- Read the diff and verify the author has the right to contribute. Keep original credit and notices. Reject credentials, real client files, font binaries, copied SDK assemblies and machine-specific configuration.
- Run [the checks](../CONTRIBUTING.md). Inspect changes to file paths, COM thread ownership, transport and write operations carefully. Require a clear migration note for renamed tools or changed schemas.
- Review from a branch. For changes by others, use GitHub's review controls and keep discussion specific. Wait for required checks. A squash merge works for a single focused change. Preserve contributor credit.
- Consider enabling GitHub private vulnerability reporting and branch protection with a required Windows check. Verify the check has run before making it mandatory. Repository settings remain a maintainer decision.

## Ship a preview

Each successful push to `main` publishes one Windows preview after the tests pass. Use a branch while developing and merge when ready to ship. Write a clear commit title or add a `Release-note:` line in the commit body. The [automatic release guide](RELEASE_CHECKLIST.md) explains version numbers, generated notes, checksums and recovery. Confirm the public download under [Releases](https://github.com/Asaad-Siddiqui/corel-mcp/releases). Fix a bad release with a new commit and preview.

## License stewardship

Keep the Apache 2.0 terms and existing copyright and attribution intact. Add credits only for work actually contributed. Mark edited upstream files and document substantive changes. Include readable LICENSE and NOTICE files in source and binary packages. Third-party art, fonts, client documents, trademarks and the CorelDRAW application have separate terms. Review each dependency's redistribution requirements before bundling it. A maintainer cannot unilaterally relicense other contributors' work.
