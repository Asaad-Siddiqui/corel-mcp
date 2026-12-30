# Modified in 2026 by the Corel MCP contributors. See NOTICE.
"""Build a sanitized release ZIP from the project tree."""

from __future__ import annotations

import argparse
import re
import subprocess
import zipfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DENIED_DIRS = {
    "dist",
    "build",
    ".git",
    ".venv",
    ".harness",
    ".claude",
    ".codex",
    ".cursor",
    ".pytest_cache",
    ".ruff_cache",
    "__pycache__",
    "logs",
    "output",
    "outputs",
    "exports",
}
DENIED_FILES = {
    ".env",
    ".mcp.json",
    ".cursorrules",
    "AGENTS.md",
    "CLAUDE.md",
    "HARNESS_SETUP.md",
    "context.txt",
    "updatedcontext.md",
    "log.md",
}
DENIED_SUFFIXES = {".exe", ".bak", ".pyc", ".pyo", ".log", ".cdr", ".zip"}
DENIED_PATTERNS = (
    re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/]+[\\/]"),
    re.compile(r"python3\.14\.3[\\/]python(?:\.exe)?"),
    re.compile(r"coreldraw-mcp-0\.1\.0[\\/]server"),
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Package tracked Corel MCP source")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    listing = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    files = []
    for item in listing.decode("utf-8").split("\0"):
        if not item:
            continue
        path = ROOT / item
        if (set(Path(item).parts) & DENIED_DIRS or path.name in DENIED_FILES
                or path.suffix.lower() in DENIED_SUFFIXES or path.is_symlink()
                or not path.resolve().is_relative_to(ROOT)):
            raise RuntimeError(f"Unexpected source archive entry: {item}")
        if path.suffix != ".ico":
            contents = path.read_text(encoding="utf-8")
            if any(pattern.search(contents) for pattern in DENIED_PATTERNS):
                raise RuntimeError(f"Machine-specific path in {item}")
        files.append(item)

    if not {"LICENSE", "NOTICE", "server/server.py", "desktop/Program.cs"}.issubset(files):
        raise RuntimeError("Incomplete source tree")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    name = f"coreldraw-mcp-source-{version}"
    archive = args.output_dir / f"{name}.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as bundle:
        for item in files:
            bundle.write(ROOT / item, f"{name}/{item}")
    print(archive)


if __name__ == "__main__":
    main()
