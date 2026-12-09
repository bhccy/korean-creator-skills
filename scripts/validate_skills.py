#!/usr/bin/env python3
"""Validate the skills and templates in this repository.

Checks
------
1. Every skills/<dir>/SKILL.md has YAML frontmatter with `name` and `description`.
2. `name` is lowercase-hyphen, at most 64 characters, and equals its folder name.
3. `description` is between 10 and 1024 characters.
4. Required `##` sections are present (common ones plus per-skill extras).
5. Every relative Markdown link and image resolves to an existing file.
6. In-file anchor links resolve to a heading (warning only).
7. Every templates/*.json file parses as JSON.
8. README.md mentions every skill name.
9. No e-mail address or Korean mobile number appears in Markdown
   (privacy guard: this is a public repository).

Usage
-----
    python3 scripts/validate_skills.py            # errors fail, warnings do not
    python3 scripts/validate_skills.py --strict   # warnings fail too

Exit code is 0 when no error was found, 1 otherwise.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"
TEMPLATES_DIR = ROOT / "templates"
README = ROOT / "README.md"

COMMON_SECTIONS = ("When to use", "Checklist")

EXTRA_SECTIONS = {
    "korean-shorts-script": ("Script structure", "Subtitle rules", "Emoji safety", "Closing CTA"),
    "factcheck-cardnews": ("Source hierarchy", "Attribution line", "Card news layout"),
    "reels-hook-templates": ("Five hook types", "Four-beat structure"),
    "naver-blog-review": ("Disclosure first", "Readability format"),
    "caption-hashtag-check": ("Caption structure", "Hashtag rules", "Title and first line", "Disclosure"),
}

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)01[016789][-.\s]?\d{3,4}[-.\s]?\d{4}(?!\d)")
LINK_RE = re.compile(r"(!?)\[([^\]]*)\]\(\s*([^)\s]+)(?:\s+\"[^\"]*\")?\s*\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")

SKIP_DIRS = {"node_modules", "venv", "__pycache__"}

errors: list[str] = []
warnings: list[str] = []


def error(where: str, message: str) -> None:
    errors.append(f"{where}: {message}")


def warn(where: str, message: str) -> None:
    warnings.append(f"{where}: {message}")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def markdown_files() -> list[Path]:
    files = []
    for path in sorted(ROOT.rglob("*.md")):
        parts = path.relative_to(ROOT).parts
        if any(part in SKIP_DIRS for part in parts):
            continue
        files.append(path)
    return files


def strip_code(text: str) -> str:
    """Remove fenced blocks and inline code so link/heading scans ignore examples."""
    return INLINE_CODE_RE.sub("", FENCE_RE.sub("", text))


def split_frontmatter(text: str) -> tuple[str | None, str]:
    if not text.startswith("---"):
        return None, text
    lines = text.splitlines()
    if lines[0].strip() != "---":
        return None, text
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return "\n".join(lines[1:index]), "\n".join(lines[index + 1:])
    return None, text


def parse_frontmatter(raw: str) -> dict[str, str]:
    """Parse the small YAML subset a frontmatter block needs: `key: value`, quotes,
    and `>` or `|` block scalars continued by indented lines."""
    data: dict[str, str] = {}
    key: str | None = None
    block = False
    for line in raw.splitlines():
        if not line.strip():
            continue
        if re.match(r"^\s", line):
            if key and block:
                data[key] = (data[key] + " " + line.strip()).strip()
            continue
        match = re.match(r"^([A-Za-z0-9_\-]+)\s*:\s*(.*)$", line)
        if not match:
            raise ValueError(f"cannot parse frontmatter line: {line!r}")
        key = match.group(1)
        value = match.group(2).strip()
        if value in (">", "|", ">-", "|-", ">+", "|+"):
            block = True
            value = ""
        else:
            block = False
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        data[key] = value
    return data


def headings(text: str) -> list[tuple[int, str]]:
    out = []
    for level, title in HEADING_RE.findall(strip_code(text)):
        title = re.sub(r"\s+#+\s*$", "", title).strip()
        out.append((len(level), title))
    return out


def slugify(title: str) -> str:
    title = re.sub(r"`([^`]*)`", r"\1", title)
    title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title)
    title = title.replace("*", "").replace("_", " ")
    title = title.lower()
    title = re.sub(r"[^0-9a-z\uac00-\ud7a3\s\-]", "", title)
    return re.sub(r"\s+", "-", title.strip())


def check_frontmatter(skill_dir: Path, text: str) -> str | None:
    raw, _ = split_frontmatter(text)
    where = str(skill_dir.relative_to(ROOT) / "SKILL.md")
    if raw is None:
        error(where, "missing YAML frontmatter block (--- at the top of the file)")
        return None
    try:
        meta = parse_frontmatter(raw)
    except ValueError as exc:
        error(where, str(exc))
        return None

    for key in ("name", "description"):
        if not meta.get(key):
            error(where, f"frontmatter is missing `{key}`")

    name = meta.get("name", "")
    if name:
        if len(name) > 64:
            error(where, f"`name` is {len(name)} characters (max 64)")
        if not NAME_RE.match(name):
            error(where, f"`name` must be lowercase letters, digits and single hyphens: {name!r}")
        if name != skill_dir.name:
            error(where, f"`name` ({name!r}) does not match its folder ({skill_dir.name!r})")

    description = meta.get("description", "")
    if description and not 10 <= len(description) <= 1024:
        error(where, f"`description` is {len(description)} characters (expected 10-1024)")

    return name or None


def check_sections(where: str, text: str, name: str | None) -> None:
    titles = [title.lower() for _, title in headings(text)]
    required = list(COMMON_SECTIONS)
    if name in EXTRA_SECTIONS:
        required.extend(EXTRA_SECTIONS[name])
    for section in required:
        if not any(section.lower() in title for title in titles):
            error(where, f"missing required section: '## *{section}*'")
    if not any("anti-patterns" in title for title in titles):
        warn(where, "no '## Anti-patterns' section")


def check_privacy(where: str, text: str) -> None:
    body = strip_code(text)
    for match in EMAIL_RE.findall(body):
        error(where, f"e-mail address found (keep contact addresses out of this public repo): {match}")
    for match in PHONE_RE.findall(body):
        error(where, f"mobile number found: {match}")


def check_links(where: str, path: Path, text: str) -> None:
    body = strip_code(text)
    for _, label, dest in LINK_RE.findall(body):
        if dest.startswith(("http://", "https://", "mailto:", "tel:", "data:")):
            continue
        if dest.startswith("<") and dest.endswith(">"):
            dest = dest[1:-1]
        target, _, fragment = dest.partition("#")
        target = unquote(target)
        if not target:
            resolved = path
        else:
            resolved = (path.parent / target).resolve()
            try:
                resolved.relative_to(ROOT)
            except ValueError:
                error(where, f"link escapes the repository: {dest}")
                continue
            if not resolved.exists():
                error(where, f"broken link: {dest} (from {label!r})")
                continue
        if fragment and resolved.suffix == ".md":
            slugs = {slugify(title) for _, title in headings(read(resolved))}
            if unquote(fragment).lower() not in slugs:
                warn(where, f"anchor not found: {dest}")


def check_json_templates() -> int:
    if not TEMPLATES_DIR.is_dir():
        error("templates", "templates/ directory is missing")
        return 0
    count = 0
    for path in sorted(TEMPLATES_DIR.glob("*.json")):
        where = str(path.relative_to(ROOT))
        try:
            json.loads(read(path))
        except json.JSONDecodeError as exc:
            error(where, f"invalid JSON: {exc}")
        count += 1
    if count == 0:
        warn("templates", "no JSON templates found")
    return count


def main() -> int:
    if not SKILLS_DIR.is_dir():
        print("FAIL  skills/ directory is missing")
        return 1

    skill_dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir())
    if not skill_dirs:
        print("FAIL  no skill directories under skills/")
        return 1

    md_files = markdown_files()
    names: list[str] = []

    for skill_dir in skill_dirs:
        skill_file = skill_dir / "SKILL.md"
        where = str(skill_file.relative_to(ROOT))
        if not skill_file.is_file():
            error(where, "SKILL.md is missing")
            continue
        text = read(skill_file)
        name = check_frontmatter(skill_dir, text)
        if name:
            names.append(name)
        check_sections(where, text, name)
        check_privacy(where, text)
        check_links(where, skill_file, text)

    for path in md_files:
        if path.name == "SKILL.md" and path.parent.parent == SKILLS_DIR:
            continue  # already checked with its section rules
        where = str(path.relative_to(ROOT))
        text = read(path)
        check_privacy(where, text)
        check_links(where, path, text)

    json_count = check_json_templates()

    if README.is_file():
        readme = read(README)
        for name in names:
            if name not in readme:
                warn(str(README.relative_to(ROOT)), f"skill not listed in README: {name}")
    else:
        error("README.md", "file is missing")

    md_count = len(md_files)
    print(f"Checked {len(skill_dirs)} skills, {md_count} Markdown files, {json_count} JSON templates.")
    print()
    for where, message in [item.split(": ", 1) for item in errors]:
        print(f"FAIL  {where}: {message}")
    for where, message in [item.split(": ", 1) for item in warnings]:
        print(f"WARN  {where}: {message}")
    if errors or warnings:
        print()

    strict = "--strict" in sys.argv[1:]
    failed = bool(errors) or (strict and bool(warnings))
    print(
        f"{'FAILED' if failed else 'OK'}  "
        f"{len(errors)} error(s), {len(warnings)} warning(s)"
        f"{' (strict mode)' if strict else ''}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
