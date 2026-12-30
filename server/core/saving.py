"""Single-attempt CDR saves on the document's COM apartment."""

import os
from pathlib import Path

from core.sdk import CDR_CDR


def save_as_cdr(doc, destination: str | Path, *, overwrite: bool = False) -> Path:
    path = Path(destination).resolve()
    if path.suffix.lower() != ".cdr":
        raise ValueError("Expected a .cdr destination")
    root = os.environ.get("COREL_OUTPUT_ROOT", "").strip()
    if root and not path.is_relative_to(Path(root).expanduser().resolve()):
        raise PermissionError("Destination is outside COREL_OUTPUT_ROOT")
    if path.exists() and not overwrite:
        raise FileExistsError(f"Destination already exists: {path}")
    app = doc.Application
    for i in range(1, int(app.Documents.Count) + 1):
        other = app.Documents(i)
        if other.FilePath and Path(other.FullFileName).resolve() == path:
            raise FileExistsError("Destination is open. Use save_current_document for an intentional in-place save.")
    path.parent.mkdir(parents=True, exist_ok=True)
    options = app.CreateStructSaveAsOptions()
    options.Filter = CDR_CDR
    options.Overwrite = overwrite
    if path.exists() and not overwrite:
        raise FileExistsError(f"Destination already exists: {path}")
    doc.SaveAs(str(path), options)
    if not path.is_file() or path.stat().st_size == 0 or Path(doc.FullFileName).resolve() != path:
        raise OSError("Save As could not be verified. Inspect the open document before continuing.")
    return path
