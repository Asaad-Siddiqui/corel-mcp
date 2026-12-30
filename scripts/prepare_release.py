"""Prepare the exact tested Windows ZIP for a GitHub preview. No network access."""

import argparse
import hashlib
import re
import subprocess
from pathlib import Path

REPO = "https://github.com/Asaad-Siddiqui/corel-mcp"
PREVIEW = re.compile(r"\d+\.\d+\.\d+-preview\.[1-9]\d*")
FIRST_CHANGES = [
    "Open the Windows app and connect your AI client using Copy config. The CorelDRAW design guide is built in.",
    "Create editable text, curves, layers and multi-page layouts. Preview each page before saving a CDR.",
    "Choose fonts directly from CorelDRAW and check the applied family, size, wrapping and overflow.",
    "Inspect forms drawn with rectangular cells and change borders without flattening the artwork.",
    "Python users can update from source for fixes to shape identification, page coordinates and Save As handling.",
]


def git(*args):
    return subprocess.check_output(["git", *args], encoding="utf-8").strip()


def changes(messages):
    """Prefer a user-facing Release-note trailer to a technical commit subject."""
    result = []
    for message in messages:
        message = message.strip()
        if not message:
            continue
        trailer = re.search(r"^Release-note:[ \t]*(.+)$", message, re.MULTILINE | re.IGNORECASE)
        summary = (trailer[1] if trailer else message.splitlines()[0]).strip()
        # Treat commit messages as text. Avoid accidental mentions and embedded images.
        summary = re.sub(r"([\\`*_[\]<>])", r"\\\1", summary.replace("@", "@\u200b"))
        if summary and summary not in result:
            result.append(summary[:300])
    return result[:20]


def notes(version, filename, digest, previous, messages):
    tag = "v" + version
    link = f"{REPO}/releases/download/{tag}/{filename}"
    updates = changes(messages) if previous else FIRST_CHANGES
    if not updates:
        updates = ["Updated the Windows package. See the full changes below."]
    bullets = "\n".join("- " + update for update in updates)
    history = f"[Full changes since {previous}]({REPO}/compare/{previous}...{tag})" if previous else (
        f"[Project changelog]({REPO}/blob/{tag}/CHANGELOG.md)"
    )
    return f"""**[Download Corel MCP for Windows]({link})** · Portable ZIP · Windows x64

## What's new

{bullets}

## Install or update

1. Download **{filename}** under Assets. The two **Source code** archives are for developers.
2. Extract the full ZIP. To upgrade, finish pending work, close the previous MCP app and use a fresh folder.
3. Open `CorelMcp.exe`, check the CorelDRAW version and choose **Copy config** for your client. Update the existing entry if the path changed, then reconnect.

Requires .NET Framework 4.8 and a licensed CorelDRAW installation with COM support. No Python or separate skill installation is needed for the app.

**Preview** · The executable is unsigned. Use copies of important drawings. Windows automation has been exercised on CorelDRAW 24.5.0.731. Detection of other versions does not guarantee compatibility.

[Setup guide]({REPO}/blob/{tag}/docs/user-guide.md) · [Troubleshooting]({REPO}/blob/{tag}/docs/troubleshooting.md) · {history}

**ZIP SHA-256** `{digest}`

Created and maintained by [Asaad-Siddiqui](https://github.com/Asaad-Siddiqui) · [Apache 2.0]({REPO}/blob/{tag}/LICENSE)
"""


def prepare(archive, version):
    if not PREVIEW.fullmatch(version) or archive.name != f"Corel-MCP-Windows-{version}.zip":
        raise ValueError("Expected a versioned Corel MCP preview ZIP")
    tags = git("tag", "--merged", "HEAD", "--sort=-version:refname", "--list", "v*-preview.*")
    previous = next((tag for tag in tags.splitlines()
                     if tag != "v" + version and PREVIEW.fullmatch(tag[1:])), None)
    messages = git("log", "--no-merges", "--format=%B%x00", f"{previous}..HEAD").split("\0") if previous else []
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(
        f"{digest}  {archive.name}\n", encoding="ascii", newline="\n"
    )
    (archive.parent / "notes.md").write_text(
        notes(version, archive.name, digest, previous, messages), encoding="utf-8", newline="\n"
    )
    return digest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("version")
    args = parser.parse_args()
    print(prepare(args.archive, args.version))
