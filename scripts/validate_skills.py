#!/usr/bin/env python3
"""Validate the skills and templates in this repository.

Checks
------
1. Every skills/<dir>/SKILL.md has YAML frontmatter with `name` and `description`.
2. `name` is lowercase-hyphen, at most 64 characters, equals its folder name, and is unique.
3. `description` is between 10 and 1024 characters and contains Latin letters
   (AI tools pick a skill from this English line).
4. Required `##` sections are present (common ones plus per-skill extras), and
   `## Checklist` contains at least one checkbox item (warning only).
5. Every relative Markdown link and image resolves to an existing file
   (`<angle-bracket>` destinations and percent-encoded paths are handled).
6. In-file anchor links resolve to a heading, counting duplicate headings the
   way GitHub does (`title`, `title-1`, ...) (warning only).
7. Every templates/*.json file parses as JSON.
8. Every template file is linked from at least one SKILL.md, and listed in README.md
   (warnings only).
9. Every skill links at least one template from `## Related templates` (warning only).
10. README.md mentions every skill name.
11. No e-mail address or Korean mobile number appears in Markdown or JSON
    (privacy guard: this is a public repository).

Usage
-----
    python3 scripts/validate_skills.py                  # errors fail, warnings do not
    python3 scripts/validate_skills.py --strict         # warnings fail too
    python3 scripts/validate_skills.py --root PATH      # validate another checkout
    python3 scripts/validate_skills.py --version

Exit code is 0 when no error was found, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

VALIDATOR_VERSION = "1.2.0"

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
ROOT = DEFAULT_ROOT

COMMON_SECTIONS = ("When to use", "Checklist")

EXTRA_SECTIONS = {
    "korean-shorts-script": ("Script structure", "Subtitle rules", "Emoji safety", "Closing CTA"),
    "factcheck-cardnews": ("Source hierarchy", "Attribution line", "Card news layout"),
    "reels-hook-templates": ("Five hook types", "Four-beat structure"),
    "naver-blog-review": ("Disclosure first", "Readability format"),
    "caption-hashtag-check": ("Caption structure", "Hashtag rules", "Title and first line", "Disclosure"),
}

SKIP_SCHEMES = ("http://", "https://", "mailto:", "tel:", "data:")
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)01[016789][-.\s]?\d{3,4}[-.\s]?\d{4}(?!\d)")
LINK_RE = re.compile(r"(!?)\[([^\]]*)\]\(\s*(<[^>]*>|[^)\s]+)(?:\s+\"[^\"]*\")?\s*\)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
LATIN_RE = re.compile(r"[A-Za-z]")

SKIP_DIRS = {".git", ".venv", "node_modules", "venv", "__pycache__"}

errors: list[str] = []
warnings: list[str] = []


def skills_dir() -> Path:
    return ROOT / "skills"


def templates_dir() -> Path:
    return ROOT / "templates"


def readme_path() -> Path:
    return ROOT / "README.md"


def error(where: str, message: str) -> None:
    errors.append(f"{where}: {message}")


def warn(where: str, message: str) -> None:
    warnings.append(f"{where}: {message}")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def relative(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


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
    title = title.replace("*", "")
    title = title.lower()
    title = re.sub(r"[^0-9a-z\uac00-\ud7a3\s_\-]", "", title)
    return re.sub(r"\s+", "-", title.strip())


def heading_slugs(text: str) -> set[str]:
    """Anchor slugs for every heading, numbering duplicates like GitHub (`a`, `a-1`)."""
    slugs: set[str] = set()
    counts: dict[str, int] = {}
    for _, title in headings(text):
        base = slugify(title)
        count = counts.get(base, 0)
        counts[base] = count + 1
        slugs.add(base if count == 0 else f"{base}-{count}")
    return slugs


def section_text(text: str, section: str) -> str | None:
    """Body under the first `##` heading whose title contains `section` (case-insensitive)."""
    lines = strip_code(text).splitlines()
    collected: list[str] = []
    found = False
    for line in lines:
        match = HEADING_RE.match(line)
        if match:
            level = len(match.group(1))
            title = re.sub(r"\s+#+\s*$", "", match.group(2)).strip()
            if found and level <= 2:
                break
            if not found and level == 2 and section.lower() in title.lower():
                found = True
                continue
        if found:
            collected.append(line)
    return "\n".join(collected) if found else None


def link_targets(text: str) -> list[tuple[str, str]]:
    """Return (label, destination) for every Markdown link outside code.

    Destinations wrapped in angle brackets (`[x](<path with space>)`) lose the
    brackets here so the scheme and path checks see the real target.
    """
    out = []
    for _, label, dest in LINK_RE.findall(strip_code(text)):
        dest = dest.strip()
        if dest.startswith("<") and dest.endswith(">"):
            dest = dest[1:-1].strip()
        out.append((label, dest))
    return out


def check_frontmatter(skill_dir: Path, text: str) -> str | None:
    raw, _ = split_frontmatter(text)
    where = relative(skill_dir / "SKILL.md")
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
    if description:
        if not 10 <= len(description) <= 1024:
            error(where, f"`description` is {len(description)} characters (expected 10-1024)")
        elif not LATIN_RE.search(description):
            warn(
                where,
                "`description` has no Latin letters; AI tools pick a skill from this "
                "English line (see CONTRIBUTING.md)",
            )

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
    checklist = section_text(text, "Checklist")
    if checklist is not None and not re.search(r"^\s*[-*+]\s+\[[ xX]\]", checklist, re.MULTILINE):
        warn(where, "'## Checklist' has no checkbox items (`- [ ]`)")


def check_privacy(where: str, text: str) -> None:
    body = strip_code(text)
    for match in EMAIL_RE.findall(body):
        error(where, f"e-mail address found (keep contact addresses out of this public repo): {match}")
    for match in PHONE_RE.findall(body):
        error(where, f"mobile number found: {match}")


def check_links(where: str, path: Path, text: str) -> None:
    for label, dest in link_targets(text):
        if dest.startswith(SKIP_SCHEMES):
            continue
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
            slugs = heading_slugs(read(resolved))
            if unquote(fragment).lower() not in slugs:
                warn(where, f"anchor not found: {dest}")


def resolve_link(path: Path, dest: str) -> Path | None:
    """Resolve a repository-relative link to the file it points at, or None."""
    if dest.startswith(SKIP_SCHEMES):
        return None
    target = unquote(dest.partition("#")[0])
    if not target:
        return path
    return (path.parent / target).resolve()


def check_json_templates() -> int:
    tdir = templates_dir()
    if not tdir.is_dir():
        error("templates", "templates/ directory is missing")
        return 0
    count = 0
    for path in sorted(tdir.glob("*.json")):
        where = relative(path)
        text = read(path)
        try:
            json.loads(text)
        except json.JSONDecodeError as exc:
            error(where, f"invalid JSON: {exc}")
        check_privacy(where, text)
        count += 1
    if count == 0:
        warn("templates", "no JSON templates found")
    return count


def check_template_usage(skill_files: list[Path]) -> None:
    """Templates should be reachable from a skill and listed in the README."""
    tdir = templates_dir()
    if not tdir.is_dir():
        return
    referenced: set[Path] = set()
    for path in skill_files:
        for _, dest in link_targets(read(path)):
            resolved = resolve_link(path, dest)
            if resolved is not None:
                referenced.add(resolved)
    templates = [p for p in sorted(tdir.iterdir()) if p.is_file() and p.name != ".gitkeep"]
    readme = read(readme_path()) if readme_path().is_file() else ""
    for tpl in templates:
        if tpl.resolve() not in referenced:
            warn(relative(tpl), "template is not linked from any SKILL.md")
        if tpl.name not in readme:
            warn(relative(tpl), "template is not listed in README.md")


def check_template_links(where: str, path: Path, text: str) -> None:
    if not any("related templates" in title.lower() for _, title in headings(text)):
        return
    for _, dest in link_targets(text):
        resolved = resolve_link(path, dest)
        if resolved is not None and templates_dir().resolve() in resolved.parents:
            return
    warn(where, "'## Related templates' links no file under templates/")


def check_readme(names: list[str]) -> None:
    if readme_path().is_file():
        readme = read(readme_path())
        for name in names:
            if name not in readme:
                warn(relative(readme_path()), f"skill not listed in README: {name}")
    else:
        error("README.md", "file is missing")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate the skills and templates in this repository.",
    )
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="repository root to validate (default: the checkout this script sits in)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"validate_skills.py {VALIDATOR_VERSION}",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    global ROOT
    args = parse_args(argv)
    ROOT = Path(args.root).resolve()
    errors.clear()
    warnings.clear()

    if not skills_dir().is_dir():
        print("FAIL  skills/ directory is missing")
        return 1

    skill_dirs = sorted(p for p in skills_dir().iterdir() if p.is_dir())
    if not skill_dirs:
        print("FAIL  no skill directories under skills/")
        return 1

    md_files = markdown_files()
    names: list[str] = []
    skill_files: list[Path] = []

    for skill_dir in skill_dirs:
        skill_file = skill_dir / "SKILL.md"
        where = relative(skill_file)
        if not skill_file.is_file():
            error(where, "SKILL.md is missing")
            continue
        skill_files.append(skill_file)
        text = read(skill_file)
        name = check_frontmatter(skill_dir, text)
        if name:
            if name in names:
                error(where, f"duplicate skill name: {name}")
            names.append(name)
        check_sections(where, text, name)
        check_privacy(where, text)
        check_links(where, skill_file, text)
        check_template_links(where, skill_file, text)

    for path in md_files:
        if path.name == "SKILL.md" and path.parent.parent == skills_dir():
            continue  # already checked with its section rules
        where = relative(path)
        text = read(path)
        check_privacy(where, text)
        check_links(where, path, text)

    json_count = check_json_templates()
    check_template_usage(skill_files)
    check_readme(names)

    md_count = len(md_files)
    print(f"Checked {len(skill_dirs)} skills, {md_count} Markdown files, {json_count} JSON templates.")
    print()
    for item in errors:
        where, _, message = item.partition(": ")
        print(f"FAIL  {where}: {message}")
    for item in warnings:
        where, _, message = item.partition(": ")
        print(f"WARN  {where}: {message}")
    if errors or warnings:
        print()

    failed = bool(errors) or (args.strict and bool(warnings))
    print(
        f"{'FAILED' if failed else 'OK'}  "
        f"{len(errors)} error(s), {len(warnings)} warning(s)"
        f"{' (strict mode)' if args.strict else ''}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
