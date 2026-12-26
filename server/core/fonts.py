"""Per-user font installation for Windows, without administrator rights."""

from __future__ import annotations

import filecmp
import os
import shutil
import struct
import sys
from pathlib import Path
from typing import Any

FONT_SUFFIXES = {".ttf", ".otf", ".ttc", ".otc"}
_SFNT_MAGICS = {0x00010000, 0x4F54544F, 0x74727565}  # TrueType, 'OTTO', 'true'
_TTC_MAGIC = 0x74746366  # 'ttcf'
_NOT_A_FONT = "File is not a TrueType, OpenType or collection font"


def _name_records(data: bytes, face_offset: int) -> dict[int, str]:
    """Return {nameID: string} from one face's OpenType ``name`` table."""
    if face_offset + 12 > len(data):
        raise ValueError(_NOT_A_FONT)
    (table_count,) = struct.unpack_from(">H", data, face_offset + 4)
    name_table = None
    for index in range(table_count):
        record = face_offset + 12 + index * 16
        if record + 16 > len(data):
            raise ValueError(_NOT_A_FONT)
        if data[record:record + 4] == b"name":
            name_table = struct.unpack_from(">II", data, record + 8)
            break
    if name_table is None:
        return {}
    table_offset, table_length = name_table
    if table_offset + max(table_length, 6) > len(data):
        raise ValueError(_NOT_A_FONT)
    _, count, strings_offset = struct.unpack_from(">HHH", data, table_offset)
    names: dict[int, str] = {}
    preferred: set[int] = set()
    for index in range(count):
        record = table_offset + 6 + index * 12
        if record + 12 > len(data):
            break
        platform, encoding, language, name_id, length, offset = struct.unpack_from(">HHHHHH", data, record)
        start = table_offset + strings_offset + offset
        raw = data[start:start + length]
        if platform == 3:  # Windows, UTF-16BE
            text = raw.decode("utf-16-be", errors="ignore")
            english = language == 0x0409
        elif platform == 1 and encoding == 0:  # Macintosh Roman
            text = raw.decode("mac_roman", errors="ignore")
            english = False
        else:
            continue
        text = text.strip("\x00 ").strip()
        if not text or name_id in preferred:
            continue
        if english or name_id not in names:
            names[name_id] = text
            if english:
                preferred.add(name_id)
    return names


def read_font_names(path: str | os.PathLike[str]) -> dict[str, Any]:
    """Family and full names of a font file (every face of a collection)."""
    data = Path(path).read_bytes()
    if len(data) < 12:
        raise ValueError(_NOT_A_FONT)
    (magic,) = struct.unpack_from(">I", data, 0)
    if magic == _TTC_MAGIC:
        (face_count,) = struct.unpack_from(">I", data, 8)
        if face_count < 1 or 12 + face_count * 4 > len(data):
            raise ValueError(_NOT_A_FONT)
        offsets = list(struct.unpack_from(f">{face_count}I", data, 12))
    elif magic in _SFNT_MAGICS:
        offsets = [0]
    else:
        raise ValueError(_NOT_A_FONT)

    families: list[str] = []
    full_names: list[str] = []
    for offset in offsets:
        names = _name_records(data, offset)
        family = names.get(16) or names.get(1)
        full = names.get(4) or family
        if family and family not in families:
            families.append(family)
        if full and full not in full_names:
            full_names.append(full)
    opentype = magic == 0x4F54544F or Path(path).suffix.lower() in {".otf", ".otc"}
    return {"families": families, "full_names": full_names, "kind": "OpenType" if opentype else "TrueType"}


def user_fonts_dir() -> Path:
    local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(local) / "Microsoft" / "Windows" / "Fonts"


def install_user_font(file_path: str) -> dict[str, Any]:
    """Install a font for the current Windows user and announce it to running apps."""
    if sys.platform != "win32":
        raise RuntimeError("Font installation is only supported on Windows")
    source = Path(file_path).expanduser()
    if not source.is_absolute():
        raise ValueError("file_path must be absolute")
    if source.suffix.lower() not in FONT_SUFFIXES:
        raise ValueError(f"file_path must end with one of: {', '.join(sorted(FONT_SUFFIXES))}")
    if not source.is_file():
        raise FileNotFoundError(f"Font file not found: {source}")
    names = read_font_names(source)
    if not names["full_names"]:
        raise ValueError("The font file has no readable name")

    destination = user_fonts_dir() / source.name
    already_installed = False
    if destination.exists():
        if not filecmp.cmp(source, destination, shallow=False):
            raise FileExistsError(f"A different font file is already installed as {destination}")
        already_installed = True
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)

    import ctypes
    import winreg

    title = f"{' & '.join(names['full_names'])} ({names['kind']})"
    key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows NT\CurrentVersion\Fonts")
    try:
        winreg.SetValueEx(key, title, 0, winreg.REG_SZ, str(destination))
    finally:
        winreg.CloseKey(key)

    ctypes.windll.gdi32.AddFontResourceW(str(destination))
    # HWND_BROADCAST, WM_FONTCHANGE, SMTO_ABORTIFHUNG; never block on a hung window.
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001D, 0, 0, 0x0002, 1000, None)
    return {
        "installed_path": str(destination),
        "already_installed": already_installed,
        "font_families": names["families"],
        "full_names": names["full_names"],
    }
