"""Bounded, read-only access to one project's Markdown documentation."""
from __future__ import annotations

import html
import os
import posixpath
import re
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse, quote, unquote

from ..core import project

MAX_FILES = 500
MAX_FILE_BYTES = 1024 * 1024
MAX_INDEX_BYTES = 16 * 1024 * 1024
TITLE_BYTES = 64 * 1024
MAX_RESULTS = 100


def _config() -> tuple[str, list[str]]:
    value = project.CONFIG.get("docs", {})
    if not isinstance(value, dict):
        value = {}
    root = value.get("root", "docs")
    pinned = value.get("pinned", [])
    if not isinstance(root, str) or not root.strip():
        root = "docs"
    if not isinstance(pinned, list):
        pinned = []
    return root.strip().replace("\\", "/"), [p for p in pinned if isinstance(p, str)]


def _safe_relative(value: str) -> PurePosixPath:
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError("Documentation path is invalid")
    path = PurePosixPath(value)
    if path.is_absolute() or any(part in ("", ".", "..") for part in path.parts):
        raise ValueError("Documentation path must stay inside the configured root")
    return path


def _root() -> tuple[str, Path]:
    configured, _ = _config()
    relative = _safe_relative(configured)
    root = (project.ROOT / Path(*relative.parts)).resolve()
    if not root.is_relative_to(project.ROOT.resolve()):
        raise ValueError("Configured documentation root must stay inside the project")
    return relative.as_posix(), root


def _pinned_paths() -> dict[str, Path]:
    _, configured = _config()
    result: dict[str, Path] = {}
    project_root = project.ROOT.resolve()
    for name in configured:
        try:
            relative = _safe_relative(name)
        except ValueError:
            continue
        if len(relative.parts) != 1 or relative.suffix.lower() != ".md":
            continue
        target = (project.ROOT / relative.name).resolve()
        if target.is_relative_to(project_root):
            result[relative.as_posix()] = target
    from ..ai import project_references
    for name in [project_references.INDEX, project_references.TEAM, *project_references.TOPICS.values()]:
        try:
            target=project_references._safe(project_root,name)
        except ValueError:
            continue
        if target.is_file(): result[name]=target
    return result


def _read_prefix(path: Path, limit: int) -> tuple[str, int, bool]:
    size = path.stat().st_size
    with path.open("rb") as fh:
        raw = fh.read(min(limit, size))
    return raw.decode("utf-8", errors="replace"), len(raw), size > len(raw)


def _title(text: str, fallback: str) -> str:
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence:
            match = re.match(r"^\s*#\s+(.+?)\s*#*\s*$", line)
            if match:
                return match.group(1).strip()
    return fallback


def _entry(path: Path, project_path: str, group: str, relative: str,
           title_budget: int) -> tuple[dict, int]:
    text, used, _ = _read_prefix(path, min(TITLE_BYTES, title_budget))
    changed = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
    return ({
        "path": project_path,
        "relative": relative,
        "group": group,
        "title": _title(text, Path(relative).stem),
        "changed": changed.isoformat().replace("+00:00", "Z"),
        "bytes": path.stat().st_size,
    }, used)


def catalogue() -> dict:
    """List at most MAX_FILES safe markdown files, preserving their paths."""
    configured, root = _root()
    entries: list[dict] = []
    indexed = 0
    capped = False

    for project_path, target in sorted(_pinned_paths().items()):
        if len(entries) >= MAX_FILES or indexed >= MAX_INDEX_BYTES:
            capped = True
            break
        if not target.is_file() or target.suffix.lower() != ".md":
            continue
        entry, used = _entry(target, project_path, "pinned", project_path,
                             MAX_INDEX_BYTES - indexed)
        entries.append(entry)
        indexed += used

    exists = root.is_dir()
    if exists and len(entries) < MAX_FILES and indexed < MAX_INDEX_BYTES:
        for current, directories, files in os.walk(root, followlinks=False):
            base = Path(current)
            directories[:] = sorted(d for d in directories
                                     if not (base / d).is_symlink())
            for name in sorted(files):
                if len(entries) >= MAX_FILES or indexed >= MAX_INDEX_BYTES:
                    capped = True
                    break
                path = base / name
                if path.suffix.lower() != ".md":
                    continue
                resolved = path.resolve()
                if (path.is_symlink() or not resolved.is_file()
                        or not resolved.is_relative_to(root)):
                    continue
                relative = resolved.relative_to(root).as_posix()
                project_path = PurePosixPath(configured, relative).as_posix()
                entry, used = _entry(resolved, project_path, "docs", relative,
                                     MAX_INDEX_BYTES - indexed)
                entries.append(entry)
                indexed += used
            if capped:
                break

    entries.sort(key=lambda item: (item["group"] != "pinned", item["relative"].lower()))
    return {
        "root": configured,
        "exists": exists,
        "files": entries,
        "count": len(entries),
        "capped": capped,
        "limits": {
            "files": MAX_FILES,
            "file_bytes": MAX_FILE_BYTES,
            "index_bytes": MAX_INDEX_BYTES,
            "search_results": MAX_RESULTS,
        },
    }


def _resolve(requested: str) -> Path:
    relative = _safe_relative(requested)
    if relative.suffix.lower() != ".md":
        raise ValueError("Only .md documentation files can be read")
    clean = relative.as_posix()
    pinned = _pinned_paths()
    if clean in pinned:
        target = pinned[clean]
        if target.is_file() and target.is_relative_to(project.ROOT.resolve()):
            return target
        raise ValueError("Documentation file is unavailable")

    configured, root = _root()
    root_parts = PurePosixPath(configured).parts
    if relative.parts[:len(root_parts)] != root_parts:
        raise ValueError("Documentation path must stay inside the configured root")
    target = (project.ROOT / Path(*relative.parts)).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise ValueError("Documentation file is unavailable")
    return target


def _document_links(rendered: str, requested: str) -> str:
    def link(match):
        href = html.unescape(match.group(1))
        url = urlparse(href)
        if url.scheme or url.netloc or not url.path.endswith('.md'):
            return match.group(0)
        target = posixpath.normpath(str(PurePosixPath(requested).parent / unquote(url.path)))
        try:
            _resolve(target)
        except ValueError:
            return match.group(0)
        return 'href="?path=' + quote(target, safe='') + '"'
    return re.sub(r'href="([^"]+)"', link, rendered)


def read(requested: str) -> dict:
    path = _resolve(requested)
    content, used, truncated = _read_prefix(path, MAX_FILE_BYTES)
    return {
        "path": requested,
        "content": content,
        "html": _document_links(render_markdown(content), requested),
        "bytes_read": used,
        "truncated": truncated,
        "limit": MAX_FILE_BYTES,
    }


def search(query: str) -> dict:
    needle = (query or "").strip().casefold()
    if not needle:
        return {"query": "", "results": [], "files_scanned": 0, "bytes_scanned": 0,
                "capped": False}
    results = []
    scanned = 0
    used = 0
    state = catalogue()
    for entry in state["files"]:
        if len(results) >= MAX_RESULTS or used >= MAX_INDEX_BYTES:
            break
        path = _resolve(entry["path"])
        text, count, _ = _read_prefix(path, min(MAX_FILE_BYTES, MAX_INDEX_BYTES - used))
        scanned += 1
        used += count
        name_match = needle in entry["path"].casefold() or needle in entry["title"].casefold()
        matching = next(((number, line.strip()) for number, line in enumerate(text.splitlines(), 1)
                         if needle in line.casefold()), None)
        if name_match or matching:
            line_number, line = matching or (None, entry["title"])
            results.append({**entry, "line": line_number, "match": line[:300]})
    return {
        "query": query,
        "results": results,
        "files_scanned": scanned,
        "bytes_scanned": used,
        "capped": len(results) >= MAX_RESULTS or used >= MAX_INDEX_BYTES or state["capped"],
    }


def _link_allowed(value: str) -> bool:
    decoded = html.unescape(value).strip()
    if not decoded or any(ord(char) < 32 for char in decoded) or decoded.startswith("//"):
        return False
    scheme = urlparse(decoded).scheme.lower()
    return not scheme or scheme in {"http", "https", "mailto"}


def _inline(escaped: str) -> str:
    code: list[str] = []

    def keep_code(match):
        code.append("<code>%s</code>" % match.group(1))
        return "\x00CODE%d\x00" % (len(code) - 1)

    value = re.sub(r"`([^`\n]+)`", keep_code, escaped)

    def link(match):
        label, href = match.group(1), match.group(2)
        if not _link_allowed(href):
            return match.group(0)
        return '<a href="%s">%s</a>' % (href, label)

    value = re.sub(r"(?<!!)\[([^\]\n]+)\]\(([^)\n]+)\)", link, value)
    value = re.sub(r"\*\*([^*\n]+)\*\*", r"<strong>\1</strong>", value)
    value = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", value)
    for index, replacement in enumerate(code):
        value = value.replace("\x00CODE%d\x00" % index, replacement)
    return value


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def render_markdown(source: str) -> str:
    """Render the small Markdown subset used by technical project docs.

    HTML is escaped as the first transformation. Block and inline markup below
    is therefore generated only by this renderer, never supplied by a document.
    """
    escaped = html.escape(source or "", quote=True).replace("\r\n", "\n").replace("\r", "\n")
    lines = escaped.split("\n")
    out: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
            continue
        fence = re.match(r"^\s{0,3}(`{3,}|~{3,})(.*)$", line)
        if fence:
            marker = fence.group(1)
            info = fence.group(2).strip()
            # CommonMark treats the first word as the language. Remaining
            # words are attributes outside this renderer's supported subset.
            language = info.split(None, 1)[0] if info else ""
            body = []
            index += 1
            closing = r"^\s{0,3}%s{%d,}\s*$" % (re.escape(marker[0]), len(marker))
            while index < len(lines) and not re.match(closing, lines[index]):
                body.append(lines[index])
                index += 1
            if index < len(lines):
                index += 1
            attr = ' data-language="%s"' % language if language else ""
            out.append("<pre%s><code>%s</code></pre>" % (attr, "\n".join(body)))
            continue
        heading = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if heading:
            level = len(heading.group(1))
            out.append("<h%d>%s</h%d>" % (level, _inline(heading.group(2)), level))
            index += 1
            continue
        if re.match(r"^\s{0,3}((\*\s*){3,}|(-\s*){3,}|(_\s*){3,})$", line):
            out.append("<hr>")
            index += 1
            continue
        if line.lstrip().startswith("&gt;"):
            quote = []
            while index < len(lines) and lines[index].lstrip().startswith("&gt;"):
                quote.append(re.sub(r"^\s*&gt;\s?", "", lines[index]))
                index += 1
            out.append("<blockquote>%s</blockquote>" % "<br>".join(_inline(x) for x in quote))
            continue
        unordered = re.match(r"^\s*[-+*]\s+(.+)$", line)
        ordered = re.match(r"^\s*\d+[.)]\s+(.+)$", line)
        if unordered or ordered:
            tag = "ul" if unordered else "ol"
            items = []
            pattern = r"^\s*[-+*]\s+(.+)$" if unordered else r"^\s*\d+[.)]\s+(.+)$"
            while index < len(lines):
                item = re.match(pattern, lines[index])
                if not item:
                    break
                items.append("<li>%s</li>" % _inline(item.group(1)))
                index += 1
            out.append("<%s>%s</%s>" % (tag, "".join(items), tag))
            continue
        if index + 1 < len(lines) and "|" in line:
            separators = _cells(lines[index + 1])
            if separators and all(re.match(r"^:?-{3,}:?$", cell) for cell in separators):
                headers = _cells(line)
                index += 2
                rows = []
                while index < len(lines) and "|" in lines[index] and lines[index].strip():
                    rows.append(_cells(lines[index]))
                    index += 1
                head = "".join("<th>%s</th>" % _inline(cell) for cell in headers)
                body = "".join("<tr>%s</tr>" % "".join(
                    "<td>%s</td>" % _inline(cell) for cell in row) for row in rows)
                out.append("<table><thead><tr>%s</tr></thead><tbody>%s</tbody></table>" % (head, body))
                continue
        paragraph = [line]
        index += 1
        while index < len(lines) and lines[index].strip():
            candidate = lines[index]
            if (re.match(r"^(#{1,6})\s+", candidate)
                    or re.match(r"^\s*(```+|~~~+)", candidate)
                    or candidate.lstrip().startswith("&gt;")
                    or re.match(r"^\s*([-+*]\s+|\d+[.)]\s+)", candidate)):
                break
            paragraph.append(candidate)
            index += 1
        out.append("<p>%s</p>" % _inline(" ".join(part.strip() for part in paragraph)))
    return "\n".join(out)
