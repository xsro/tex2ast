"""Pack a LaTeX project and all of its dependencies into a zip archive.

Unlike :mod:`tex2ast.build` (which derives the file list from a completed
LaTeX build), this module discovers dependencies statically from the LaTeX
source, so packing works without compiling the document first.

The archive layout mirrors the project: every file is stored with a path
relative to the archive root (normally the entry .tex file's directory), so
unzipping the archive yields a directly compilable project.
"""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from .dependency import GRAPHIC_EXTENSIONS, find_dependencies

#: Encodings tried in order when reading LaTeX sources.
_ENCODINGS = ("utf-8", "utf-8-sig", "gb18030")

#: Commands that reference additional local files.
EXTRA_FILE_PATTERNS = (
    re.compile(r"\\includestandalone(?:\[[^\]]*\])?\s*\{([^}]+)\}"),
    re.compile(r"\\includesvg(?:\[[^\]]*\])?\s*\{([^}]+)\}"),
    re.compile(r"\\lstinputlisting(?:\[[^\]]*\])?\s*\{([^}]+)\}"),
    re.compile(r"\\verbatiminput\s*\{([^}]+)\}"),
    re.compile(r"\\(?:inputminted|mintedinput)(?:\[[^\]]*\])?\s*\{[^}]*\}\s*\{([^}]+)\}"),
)

#: Local packages/classes (resolved only when the file exists in the project).
LOCAL_PACKAGE_PATTERN = re.compile(
    r"\\(?:usepackage|RequirePackage|documentclass)(?:\[[^\]]*\])?\s*\{([^}]+)\}"
)

#: Extensions tried for references written without an extension.
_RESOLVE_EXTS = tuple(sorted(GRAPHIC_EXTENSIONS)) + (".tex", ".bib", ".sty", ".cls")


@dataclass
class PackResult:
    """Outcome of a packing run."""

    root: Path
    files: list[tuple[Path, str]] = field(default_factory=list)
    missing: list[Path] = field(default_factory=list)
    external: list[Path] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.files)


def read_latex_text(path: Path, encoding: Optional[str] = None) -> str:
    """Read a LaTeX source file, trying a few encodings.

    Args:
        path: File to read
        encoding: Explicit encoding; when omitted the file is decoded using a
            small list of common encodings and finally with replacement.

    Returns:
        File content (empty string if unreadable).
    """
    encodings = (encoding,) if encoding else _ENCODINGS
    for enc in encodings:
        try:
            return path.read_text(encoding=enc)
        except (UnicodeDecodeError, LookupError):
            continue
        except OSError:
            return ""
    try:
        return path.read_text(encoding=encoding or "utf-8", errors="replace")
    except OSError:
        return ""


def _resolve_with_extension(path: Path) -> Path:
    """Return the existing file for *path*, trying common extensions."""
    if path.exists() or path.suffix:
        return path
    for ext in _RESOLVE_EXTS:
        candidate = path.with_suffix(ext)
        if candidate.exists():
            return candidate
    return path


def collect_project_files(
    main_file: Path | str,
    root_dir: Path | str | None = None,
    encoding: Optional[str] = None,
) -> PackResult:
    """Walk the LaTeX project and collect every referenced file.

    Dependencies are discovered recursively from ``\\input``, ``\\include``,
    ``\\includeonly``, ``\\includegraphics``, ``\\bibliography``,
    ``\\addbibresource`` and a few asset commands (``\\lstinputlisting``,
    ``\\includestandalone``, ``\\includesvg``, ``\\verbatiminput``,
    ``\\inputminted``). Local ``.sty``/``.cls`` files that exist inside the
    project are packed as well.

    Args:
        main_file: Entry .tex file
        root_dir: Archive root; defaults to the entry file's directory
        encoding: Encoding for reading .tex files (auto-detected when None)

    Returns:
        :class:`PackResult` with the ordered list of ``(path, arcname)`` pairs
        plus warnings for missing and out-of-tree files.
    """
    main = Path(main_file).resolve()
    if not main.is_file():
        raise FileNotFoundError(f"Input file not found: {main}")

    root = Path(root_dir).resolve() if root_dir else main.parent

    result = PackResult(root=root)
    seen: set[Path] = set()
    missing: set[Path] = set()

    def add(path: Path, report_missing: bool = True) -> Optional[Path]:
        """Register an existing file (deduplicated)."""
        path = path if path.is_absolute() else (root / path)
        path = path.resolve()
        if not path.is_file():
            if report_missing:
                missing.add(path)
            return None
        if path in seen:
            return path
        seen.add(path)

        try:
            arcname = path.relative_to(root).as_posix()
        except ValueError:
            # Outside the archive root: flatten to the archive root.
            arcname = path.name
            result.external.append(path)

        result.files.append((path, arcname))
        return path

    add(main)

    walked: set[Path] = set()

    def walk(tex_file: Path) -> None:
        """Recursively register dependencies of *tex_file*."""
        tex_file = tex_file.resolve()
        if tex_file in walked:
            return
        walked.add(tex_file)

        content = read_latex_text(tex_file, encoding)

        # \input, \include, \includeonly, \includegraphics, \bibliography
        deps = find_dependencies(content, root)
        for sub_tex in deps["tex"]:
            if add(sub_tex):
                walk(sub_tex)
        for graphic in deps["graphics"]:
            add(graphic)
        for bib in deps["bib"]:
            add(bib)

        # Additional file-referencing commands
        for pattern in EXTRA_FILE_PATTERNS:
            for match in pattern.finditer(content):
                target = match.group(1).strip()
                if not target:
                    continue
                add(_resolve_with_extension(root / target))

        # Local packages and document classes
        for match in LOCAL_PACKAGE_PATTERN.finditer(content):
            for name in match.group(1).split(","):
                name = name.strip()
                if not name:
                    continue
                for ext in (".sty", ".cls"):
                    candidate = root / name
                    if candidate.suffix != ext:
                        candidate = candidate.with_suffix(ext)
                    if candidate.is_file():
                        add(candidate, report_missing=False)
                        break

    walk(main)
    result.missing = sorted(missing)
    return result


def pack_project(
    input_tex: Path | str,
    output_zip: Path | str,
    root_dir: Path | str | None = None,
    encoding: Optional[str] = None,
) -> PackResult:
    """Pack the entry .tex file and all dependencies into *output_zip*.

    Args:
        input_tex: Entry .tex file
        output_zip: Destination archive (``.zip`` is appended when missing)
        root_dir: Archive root; defaults to the entry file's directory
        encoding: Encoding for reading .tex files (auto-detected when None)

    Returns:
        The :class:`PackResult` describing what was packed.
    """
    result = collect_project_files(input_tex, root_dir=root_dir, encoding=encoding)

    output = Path(output_zip)
    if output.suffix.lower() != ".zip":
        output = output.with_suffix(".zip")
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    entries = sorted(result.files, key=lambda item: item[1])

    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zf:
        for fpath, arcname in entries:
            zf.write(fpath, arcname)

    return result

