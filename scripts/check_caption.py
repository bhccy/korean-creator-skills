#!/usr/bin/env python3
"""Pre-publish check for a Korean caption, title and hashtag set.

Implements the limits and rules of skills/caption-hashtag-check/SKILL.md.
The platform numbers were verified against official documentation on
2026-12-09; when a platform changes them, update LIMITS here and the table
in the skill together.

Checks
------
1. Body length: Instagram 2,200 chars, YouTube Shorts 5,000 bytes (UTF-8,
   a Korean character is 3 bytes), Naver Clip 3,000 chars.
2. Title: YouTube title at most 100 chars (error); a hashtag inside a title
   (warning).
3. Hashtag count: Instagram and Naver Clip at most 5 (error); YouTube over
   60 makes every hashtag ignored (error) and 6-60 is a warning.
4. Hashtag characters: Naver Clip allows only word characters and `_`
   besides `#` (anything else is cut, so it is an error); on the other
   platforms unsearchable characters are a warning. Repeated tags warn.
5. First line: hashtags in the first line warn, and an Instagram first line
   over 40 chars warns.
6. Substance: a caption with no digit, or with more than 3 emoji, warns.
7. `--sponsored`: a sponsored-disclosure sentence must sit in the first two
   non-empty lines (not a hashtag only, not further down).
8. `--informational`: a reference date and the word `출처` should appear.

Usage
-----
    python3 scripts/check_caption.py --platform instagram caption.txt
    python3 scripts/check_caption.py --platform youtube --title "제목" desc.txt
    python3 scripts/check_caption.py --platform naver-clip --sponsored caption.txt
    cat caption.txt | python3 scripts/check_caption.py --platform instagram -
    python3 scripts/check_caption.py --platform instagram --json caption.txt
    python3 scripts/check_caption.py --version

Exit code is 0 when no error was found (warnings fail only with --strict),
1 otherwise, and 2 when the input file cannot be read.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

CHECKER_VERSION = "1.0.0"
SKILL_PATH = "skills/caption-hashtag-check/SKILL.md"

# Limits verified 2026-12-09 against the platforms' official documentation.
LIMITS = {
    "instagram": {
        "label": "Instagram",
        "body_chars": 2200,
        "body_bytes": None,
        "title_chars": None,
        "first_line_chars": 40,
        "hashtag_limit": 5,
        "hashtag_recommended": 5,
        "hashtag_mode": "general",
        "hashtag_overflow": "2025-12-18부터 게시물당 5개만 남고 나머지는 버려집니다(본인 댓글에 쓴 태그도 합산).",
    },
    "youtube": {
        "label": "YouTube Shorts",
        "body_chars": None,
        "body_bytes": 5000,
        "title_chars": 100,
        "first_line_chars": None,
        "hashtag_limit": 60,
        "hashtag_recommended": 5,
        "hashtag_mode": "general",
        "hashtag_overflow": "60개를 넘기면 영상의 해시태그가 전부 무시됩니다. 제목 위에 보이는 것은 3개뿐이므로 3–5개면 충분합니다.",
    },
    "naver-clip": {
        "label": "Naver Clip",
        "body_chars": 3000,
        "body_bytes": None,
        "title_chars": None,
        "first_line_chars": None,
        "hashtag_limit": 5,
        "hashtag_recommended": 5,
        "hashtag_mode": "clip",
        "hashtag_overflow": "클립 해시태그 한도는 5개입니다(노출은 태그 개수와 무관).",
    },
}

URL_RE = re.compile(r"https?://\S+")
HASHTAG_RE = re.compile(r"#([^\s#]+)")
DATE_RE = re.compile(r"\d{4}\s*[-./]\s*\d{1,2}\s*[-./]\s*\d{1,2}|\d{4}년\s*\d{1,2}월")
DISCLOSURE_RE = re.compile(r"(제공\s*받|원고료|협찬|대가성|대가를|대가로|지원\s*받|제공을\s*받|후원\s*받)")
AD_TAG_RE = re.compile(r"광고|협찬|대가|제휴|프로모션")
EMOJI_RANGES = ((0x1F000, 0x1FAFF), (0x2600, 0x27BF), (0x2B00, 0x2BFF))
TAG_TRAILING = ".,!?;:。、…~)]}\"'”’>"


@dataclass
class Issue:
    level: str  # "error" or "warning"
    code: str
    message: str


@dataclass
class Report:
    platform: str
    stats: dict = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)

    def add(self, level: str, code: str, message: str) -> None:
        self.issues.append(Issue(level, code, message))

    @property
    def errors(self) -> int:
        return sum(1 for issue in self.issues if issue.level == "error")

    @property
    def warnings(self) -> int:
        return sum(1 for issue in self.issues if issue.level == "warning")


def extract_hashtags(text: str) -> list[str]:
    """Hashtag bodies without `#`, in order, keeping duplicates.

    URLs are removed first so a URL fragment is not counted, and trailing
    sentence punctuation is trimmed (`#청년지원금,` -> `청년지원금`).
    """
    text = URL_RE.sub(" ", text)
    tags = []
    for raw in HASHTAG_RE.findall(text):
        tag = raw.rstrip(TAG_TRAILING)
        if tag:
            tags.append(tag)
    return tags


def strip_hashtags(text: str) -> str:
    return URL_RE.sub(" ", HASHTAG_RE.sub(" ", text))


def first_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return ""


def count_emoji(text: str) -> int:
    return sum(
        1
        for ch in text
        if any(lo <= ord(ch) <= hi for lo, hi in EMOJI_RANGES)
    )


def is_word_tag_char(ch: str) -> bool:
    code = ord(ch)
    if "a" <= ch <= "z" or "A" <= ch <= "Z" or "0" <= ch <= "9" or ch == "_":
        return True
    # Hangul syllables and jamo.
    return (
        0xAC00 <= code <= 0xD7A3
        or 0x1100 <= code <= 0x11FF
        or 0x3130 <= code <= 0x318F
        or 0xA960 <= code <= 0xA97F
        or 0xD7B0 <= code <= 0xD7FF
    )


def offending_chars(tag: str) -> list[str]:
    """Characters in a hashtag that are neither word characters nor `_`."""
    out: list[str] = []
    for ch in tag:
        if not is_word_tag_char(ch) and ch not in out:
            out.append(ch)
    return out


def check_caption(
    platform: str,
    body: str,
    *,
    title: str | None = None,
    sponsored: bool = False,
    informational: bool = False,
) -> Report:
    if platform not in LIMITS:
        raise ValueError(f"unknown platform: {platform!r}")
    rules = LIMITS[platform]
    report = Report(platform=platform)
    body = body.replace("\r\n", "\n").replace("\r", "\n")

    tags = extract_hashtags(body)
    head = first_line(body)
    stats = {
        "chars": len(body),
        "bytes": len(body.encode("utf-8")),
        "hashtags": len(tags),
        "first_line_chars": len(head),
        "emoji": count_emoji(body),
    }
    if title is not None:
        stats["title_chars"] = len(title.strip())
    report.stats = stats

    if not body.strip():
        report.add("error", "empty-caption", "캡션이 비어 있습니다.")
        return report

    # 1. Body length
    if rules["body_bytes"] is not None and stats["bytes"] > rules["body_bytes"]:
        over = stats["bytes"] - rules["body_bytes"]
        report.add(
            "error",
            "description-too-long",
            f"설명이 {stats['bytes']:,}바이트입니다 (한도 {rules['body_bytes']:,}바이트, "
            f"{over:,}바이트 초과 — 한글 1자 = 3바이트).",
        )
    if rules["body_chars"] is not None and stats["chars"] > rules["body_chars"]:
        over = stats["chars"] - rules["body_chars"]
        report.add(
            "error",
            "caption-too-long",
            f"캡션이 {stats['chars']:,}자입니다 (한도 {rules['body_chars']:,}자, {over:,}자 초과).",
        )

    # 2. Title
    if title is not None:
        clean_title = title.strip()
        if rules["title_chars"] is not None and len(clean_title) > rules["title_chars"]:
            report.add(
                "error",
                "title-too-long",
                f"제목이 {len(clean_title)}자입니다 (한도 {rules['title_chars']}자).",
            )
        if extract_hashtags(clean_title):
            report.add(
                "warning",
                "hashtag-in-title",
                "제목에 해시태그가 있습니다 — 제목의 태그는 설명 태그 자리를 빼앗고, "
                "제목 위에 보이는 태그는 3개뿐입니다.",
            )

    # 3. Hashtag count
    if len(tags) > rules["hashtag_limit"]:
        report.add(
            "error",
            "too-many-hashtags",
            f"해시태그가 {len(tags)}개입니다 (한도 {rules['hashtag_limit']}개). {rules['hashtag_overflow']}",
        )
    elif len(tags) > rules["hashtag_recommended"]:
        report.add(
            "warning",
            "many-hashtags",
            f"해시태그가 {len(tags)}개입니다 — {rules['hashtag_recommended']}개 이하를 권장합니다.",
        )

    # 4. Hashtag characters and repeats
    seen: set[str] = set()
    reported_dupes: set[str] = set()
    for tag in tags:
        key = tag.lower()
        if key in seen and key not in reported_dupes:
            reported_dupes.add(key)
            report.add("warning", "duplicate-hashtag", f"같은 해시태그를 반복했습니다: #{tag}")
        seen.add(key)

        bad = offending_chars(tag)
        if bad:
            shown = " ".join(bad[:5])
            if rules["hashtag_mode"] == "clip":
                report.add(
                    "error",
                    "hashtag-charset",
                    f"#{tag}: 클립 해시태그에는 `#`과 `_` 외의 특수문자·이모지가 들어가지 않습니다 "
                    f"— 입력해도 잘립니다 ({shown}).",
                )
            else:
                report.add(
                    "warning",
                    "hashtag-charset",
                    f"#{tag}: 검색에 매칭되지 않을 수 있는 문자(이모지·특수문자·스타일 문자)가 있습니다 ({shown}).",
                )

    # 5. First line
    if extract_hashtags(head):
        report.add(
            "warning",
            "hashtag-in-first-line",
            "첫 줄에 해시태그가 있습니다 — 첫 줄은 검색어와 결론 자리이고, 태그는 본문 뒤에 모읍니다.",
        )
    if rules["first_line_chars"] is not None and len(head) > rules["first_line_chars"]:
        report.add(
            "warning",
            "first-line-too-long",
            f"첫 줄이 {len(head)}자입니다 (권장 {rules['first_line_chars']}자 이내 — '더 보기' 전에 보이는 첫 줄).",
        )

    # 6. Substance
    if not re.search(r"\d", body):
        report.add(
            "warning",
            "no-number",
            "캡션에 숫자가 없습니다 — 저장을 부르는 것은 구체성입니다 "
            "(`3가지`, `2주`, `25만 원`, `12월 31일까지`).",
        )
    if stats["emoji"] > 3:
        report.add(
            "warning",
            "too-many-emoji",
            f"이모지가 {stats['emoji']}개입니다 (캡션 전체 2–3개 이하 권장).",
        )

    # 7. Sponsored disclosure
    if sponsored:
        lines = [line.strip() for line in body.splitlines() if line.strip()]
        first_two = "\n".join(strip_hashtags(line) for line in lines[:2])
        if not DISCLOSURE_RE.search(first_two):
            if DISCLOSURE_RE.search(strip_hashtags(body)):
                report.add(
                    "error",
                    "disclosure-too-low",
                    "대가성 문구가 첫 두 줄 밖에 있습니다 — 접지 않아도 보이는 첫 두 줄 안에 둡니다.",
                )
            elif any(AD_TAG_RE.search(tag) for tag in tags):
                report.add(
                    "error",
                    "disclosure-hashtag-only",
                    "`#광고` 같은 해시태그만으로는 대가성 표시를 대신할 수 없습니다 "
                    "— 첫 두 줄 안에 문장으로 씁니다.",
                )
            else:
                report.add(
                    "error",
                    "disclosure-missing",
                    "대가성 문구가 없습니다 — 첫 두 줄 안에 "
                    "`이 영상은 ○○에서 제품을 제공받아 만들었습니다.` 같은 문장을 넣습니다.",
                )

    # 8. Informational reference date and source
    if informational:
        plain = strip_hashtags(body)
        if not DATE_RE.search(plain):
            report.add(
                "warning",
                "missing-date",
                "기준일이 보이지 않습니다 — 정보성 캡션은 마지막 줄에 "
                "`기준일 2026-12-09 · 출처: 복지로`처럼 적습니다.",
            )
        if "출처" not in plain:
            report.add(
                "warning",
                "missing-source",
                "출처가 보이지 않습니다 — 마지막 줄에 `출처: 기관명 문서 종류` 형식으로 적습니다.",
            )

    return report


def read_caption(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8-sig")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Pre-publish check for a Korean caption, title and hashtag set.",
    )
    parser.add_argument(
        "caption",
        nargs="?",
        default="-",
        help="caption/description file, or - for standard input (default)",
    )
    parser.add_argument(
        "--platform",
        required=True,
        choices=sorted(LIMITS),
        help="instagram, youtube, or naver-clip",
    )
    parser.add_argument(
        "--title",
        help="title field (YouTube Shorts: 100-char limit; also flags hashtags in the title)",
    )
    parser.add_argument(
        "--sponsored",
        action="store_true",
        help="require a sponsored-disclosure sentence in the first two lines",
    )
    parser.add_argument(
        "--informational",
        action="store_true",
        help="require a reference date and a source (출처) in the caption",
    )
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--json", action="store_true", help="print a machine-readable JSON report")
    parser.add_argument(
        "--version",
        action="version",
        version=f"check_caption.py {CHECKER_VERSION}",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        body = read_caption(args.caption)
    except OSError as exc:
        print(f"FAIL  {args.caption}: {exc.strerror or exc}", file=sys.stderr)
        return 2

    report = check_caption(
        args.platform,
        body,
        title=args.title,
        sponsored=args.sponsored,
        informational=args.informational,
    )
    failed = report.errors > 0 or (args.strict and report.warnings > 0)

    if args.json:
        payload = {
            "platform": args.platform,
            "ok": not failed,
            "strict": args.strict,
            "errors": report.errors,
            "warnings": report.warnings,
            "stats": report.stats,
            "issues": [
                {"level": issue.level, "code": issue.code, "message": issue.message}
                for issue in report.issues
            ],
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1 if failed else 0

    print(
        f"Checked {LIMITS[args.platform]['label']}: "
        f"{report.stats.get('chars', 0):,} chars, {report.stats.get('hashtags', 0)} hashtags."
    )
    print()
    for issue in report.issues:
        prefix = "FAIL" if issue.level == "error" else "WARN"
        print(f"{prefix}  caption: {issue.message}")
    if report.issues:
        print()
    print(
        f"{'FAILED' if failed else 'OK'}  "
        f"{report.errors} error(s), {report.warnings} warning(s)"
        f"{' (strict mode)' if args.strict else ''}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
