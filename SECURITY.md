# Security Policy

## Supported versions

| Version | Supported |
| ------- | --------- |
| 1.x (current `main`) | Yes |

## Reporting a vulnerability

AegisBoard executes the eight DFIR engine CLIs server-side via
subprocess, so runner safety is a first-class concern. If you find a
security issue, please report it privately rather than opening a public
issue:

- Use GitHub's private vulnerability reporting on this repository
  (Security tab → Report a vulnerability), or email the author directly
  (see GitHub profile REV3R5ED) with a description, reproduction steps,
  and the version affected.
- Do not include real evidence, real credentials, or live incident data
  in the report. Reproduce with synthetic inputs.
- Allow a reasonable time for a fix before any public disclosure.

## Scope

In scope: the backend runner and tool registry (`backend/runner.py`,
`backend/registry.py`), the API (`backend/app.py`), upload handling,
and the demo deployment configuration (`render.yaml`).

Out of scope: vulnerabilities in the eight engines themselves — report
those in the engine's own repository.

## Security-relevant design

- **No shell, ever**: actions run as `argv` lists only, never
  `shell=True`; no shell interpretation of user-supplied arguments.
- **Isolated temp dirs**: uploads are written to per-run temp
  directories and deleted afterwards; nothing persists on the host.
- **Timeouts**: every execution is bounded (90 s default); a hung tool
  cannot hang the server.
- **Read-only analyses**: all wired actions are read-only analyses of
  user-supplied input; nothing leaves the host.
- **No secrets in the repo**: API keys and deployment secrets live in
  the hosting environment, never in code.
