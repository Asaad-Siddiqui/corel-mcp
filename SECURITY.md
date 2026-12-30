# Security and privacy

Only use this project with trusted clients, local files and authorized drawings. The desktop host uses a Windows named pipe scoped to the signed-in user and session. A client runs with that user's file access. MCP tool results can include document paths, text, installed fonts and rendered pixels. The client may send them to its model provider.

- Keep untrusted drawings, macros, SVG files and downloaded fonts away from production documents. Use copies and restrict client permissions.
- Set `COREL_OUTPUT_ROOT` in the host process before starting it to constrain desktop output destinations. This does not restrict reads. Python legacy helpers have different file handling. Do not expose Python HTTP transports to untrusted networks.
- **Pause server** blocks new calls through this desktop host. It cannot cancel work already executing. Separate `--direct` processes and the Python service are independent. Disable the client's server entry to prevent automatic restart.
- Report issues against the current `main` branch with the exact build tested. Older previews do not have a separate maintenance branch.

## Private reporting

Use **Security → Report a vulnerability** on GitHub if enabled. If unavailable, open a public issue containing only a request for a private reporting channel. Wait for the maintainer to arrange one before sharing details. Do not post exploit details, sensitive files, access tokens, account information or logs publicly. In private include affected versions, impact, a minimal synthetic reproduction and any safe workaround.
