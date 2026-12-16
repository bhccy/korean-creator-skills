"""Tests for scripts/check_caption.py.

Run with:

    python3 -m unittest discover -s tests -v

Every check runs through the script's own CLI, reading the caption from
standard input or a temporary file, so the tests exercise the same path a
creator uses.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "check_caption.py"

CLEAN_CAPTION = (
    "12월 청년 지원금, 서류 3개면 끝납니다\n"
    "\n"
    "대상은 만 19–34세, 소득 하위 70%입니다.\n"
    "신청은 12월 31일까지입니다.\n"
    "\n"
    "신청 링크는 프로필에 있습니다.\n"
    "기준일 2026-12-09 · 출처: 복지로\n"
    "\n"
    "#청년지원금 #신청방법 #사회초년생 #복지로 #2026지원금\n"
)


def run_checker(*args: str, stdin_text: str = "") -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        input=stdin_text,
        capture_output=True,
        text=True,
        cwd=str(tempfile.gettempdir()),
        check=False,
    )


def tags(count: int) -> str:
    return " ".join(f"#태그{i}" for i in range(1, count + 1))


def load_module():
    spec = importlib.util.spec_from_file_location("check_caption_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TestCleanCaptions(unittest.TestCase):
    def test_instagram_clean_caption_passes_strict(self):
        result = run_checker("--platform", "instagram", "--strict", stdin_text=CLEAN_CAPTION)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("OK  0 error(s), 0 warning(s) (strict mode)", result.stdout)
        self.assertIn("Checked Instagram: ", result.stdout)

    def test_youtube_clean_caption_with_title_passes_strict(self):
        result = run_checker(
            "--platform", "youtube", "--title", "12월 청년 지원금 신청 방법", "--strict",
            stdin_text=CLEAN_CAPTION,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Checked YouTube Shorts: ", result.stdout)

    def test_naver_clip_clean_caption_passes_strict(self):
        result = run_checker("--platform", "naver-clip", "--strict", stdin_text=CLEAN_CAPTION)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_json_report_for_clean_caption(self):
        result = run_checker("--platform", "instagram", "--json", stdin_text=CLEAN_CAPTION)
        self.assertEqual(result.returncode, 0, result.stdout)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["errors"], 0)
        self.assertEqual(payload["warnings"], 0)
        self.assertEqual(payload["platform"], "instagram")
        self.assertEqual(payload["stats"]["hashtags"], 5)
        self.assertEqual(payload["stats"]["chars"], len(CLEAN_CAPTION))
        self.assertEqual(payload["issues"], [])


class TestInstagramLimits(unittest.TestCase):
    def test_caption_over_2200_chars_is_an_error(self):
        body = "지원금 1 안내 " + "가" * 2200
        result = run_checker("--platform", "instagram", stdin_text=body)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("한도 2,200자", result.stdout)

    def test_caption_at_2200_chars_is_not_too_long(self):
        body = "1" + "가" * 2199
        result = run_checker("--platform", "instagram", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("한도 2,200자", result.stdout)

    def test_six_hashtags_is_an_error(self):
        body = "12월 지원금 1 안내입니다.\n\n" + tags(6)
        result = run_checker("--platform", "instagram", stdin_text=body)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("해시태그가 6개입니다 (한도 5개)", result.stdout)

    def test_five_hashtags_is_fine(self):
        body = "12월 지원금 1 안내입니다.\n\n" + tags(5)
        result = run_checker("--platform", "instagram", "--strict", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_first_line_over_40_chars_warns(self):
        body = "가" * 41 + " 1 안내\n\n본문입니다."
        result = run_checker("--platform", "instagram", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("첫 줄이", result.stdout)
        self.assertIn("권장 40자 이내", result.stdout)
        strict = run_checker("--platform", "instagram", "--strict", stdin_text=body)
        self.assertEqual(strict.returncode, 1)

    def test_hashtag_in_first_line_warns(self):
        body = "#청년지원금 12월 지원금 안내\n\n본문입니다."
        result = run_checker("--platform", "instagram", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("첫 줄에 해시태그가 있습니다", result.stdout)

    def test_duplicate_hashtag_warns(self):
        body = "12월 지원금 1 안내입니다.\n#지원금 #지원금"
        result = run_checker("--platform", "instagram", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("같은 해시태그를 반복했습니다: #지원금", result.stdout)

    def test_hashtag_with_emoji_warns_but_is_not_an_error(self):
        body = "12월 지원금 1 안내입니다.\n#청년지원금🔥"
        result = run_checker("--platform", "instagram", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("검색에 매칭되지 않을 수 있는 문자", result.stdout)

    def test_no_digit_warns(self):
        body = "지원금 안내입니다.\n\n#지원금"
        result = run_checker("--platform", "instagram", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("캡션에 숫자가 없습니다", result.stdout)

    def test_more_than_three_emoji_warns(self):
        body = "지원금 1 안내 😮😮😮😮"
        result = run_checker("--platform", "instagram", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("이모지가 4개입니다", result.stdout)

    def test_three_emoji_does_not_warn(self):
        body = "지원금 1 안내 😮😮😮"
        result = run_checker("--platform", "instagram", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("이모지가", result.stdout)


class TestYouTubeLimits(unittest.TestCase):
    def test_description_over_5000_bytes_is_an_error(self):
        body = "1" + "가" * 1667  # 1 + 5001 bytes
        result = run_checker("--platform", "youtube", stdin_text=body)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("한도 5,000바이트", result.stdout)

    def test_description_at_5000_bytes_is_not_too_long(self):
        body = "1" + "가" * 1666 + "a"  # 1 + 4998 + 1 = 5000 bytes
        result = run_checker("--platform", "youtube", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("한도 5,000바이트", result.stdout)

    def test_title_over_100_chars_is_an_error(self):
        result = run_checker(
            "--platform", "youtube", "--title", "가" * 101, stdin_text=CLEAN_CAPTION
        )
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("제목이 101자입니다 (한도 100자)", result.stdout)

    def test_title_at_100_chars_is_fine(self):
        result = run_checker(
            "--platform", "youtube", "--title", "가" * 100, "--strict", stdin_text=CLEAN_CAPTION
        )
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_hashtag_in_title_warns(self):
        result = run_checker(
            "--platform", "youtube", "--title", "12월 지원금 #Shorts", stdin_text=CLEAN_CAPTION
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("제목에 해시태그가 있습니다", result.stdout)

    def test_sixty_one_hashtags_is_an_error(self):
        body = "12월 지원금 1 안내입니다.\n\n" + tags(61)
        result = run_checker("--platform", "youtube", stdin_text=body)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("해시태그가 61개입니다 (한도 60개)", result.stdout)
        self.assertIn("전부 무시됩니다", result.stdout)

    def test_six_hashtags_warns_recommendation(self):
        body = "12월 지원금 1 안내입니다.\n\n" + tags(6)
        result = run_checker("--platform", "youtube", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("5개 이하를 권장합니다", result.stdout)

    def test_youtube_has_no_40_char_first_line_rule(self):
        body = "가" * 50 + " 1 안내\n\n본문입니다."
        result = run_checker("--platform", "youtube", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("권장 40자 이내", result.stdout)


class TestNaverClipLimits(unittest.TestCase):
    def test_caption_over_3000_chars_is_an_error(self):
        body = "1" + "가" * 3000
        result = run_checker("--platform", "naver-clip", stdin_text=body)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("한도 3,000자", result.stdout)

    def test_hashtag_emoji_is_an_error_on_clip(self):
        body = "12월 지원금 1 안내입니다.\n#청년지원금🔥"
        result = run_checker("--platform", "naver-clip", stdin_text=body)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("입력해도 잘립니다", result.stdout)

    def test_hashtag_with_hyphen_is_an_error_on_clip(self):
        body = "12월 지원금 1 안내입니다.\n#2026-청년"
        result = run_checker("--platform", "naver-clip", stdin_text=body)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("#2026-청년", result.stdout)
        self.assertIn("입력해도 잘립니다", result.stdout)

    def test_hashtag_with_underscore_is_fine_on_clip(self):
        body = "12월 지원금 1 안내입니다.\n#청년_지원금"
        result = run_checker("--platform", "naver-clip", "--strict", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_six_hashtags_is_an_error_on_clip(self):
        body = "12월 지원금 1 안내입니다.\n\n" + tags(6)
        result = run_checker("--platform", "naver-clip", stdin_text=body)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("한도 5개", result.stdout)


class TestSponsoredDisclosure(unittest.TestCase):
    DISCLOSURE = "이 영상은 ○○에서 제품을 제공받아 만들었습니다."

    def test_disclosure_in_first_line_passes(self):
        body = (
            f"{self.DISCLOSURE}\n\n"
            "제품을 2주 써 본 후기입니다.\n#협찬 #제품후기\n"
        )
        result = run_checker("--platform", "instagram", "--sponsored", "--strict", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_disclosure_in_second_non_empty_line_passes(self):
        body = (
            "제품 후기 1번째 줄입니다.\n\n"
            f"{self.DISCLOSURE}\n\n"
            "본문입니다.\n"
        )
        result = run_checker("--platform", "instagram", "--sponsored", "--strict", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_disclosure_on_third_line_is_an_error(self):
        body = (
            "1번째 줄입니다.\n"
            "2번째 줄입니다.\n"
            f"{self.DISCLOSURE}\n"
            "#협찬\n"
        )
        result = run_checker("--platform", "instagram", "--sponsored", stdin_text=body)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("첫 두 줄 밖에 있습니다", result.stdout)

    def test_hashtag_only_disclosure_is_an_error(self):
        body = "12월 지원금 1 안내입니다.\n#광고\n"
        result = run_checker("--platform", "instagram", "--sponsored", stdin_text=body)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("해시태그만으로는 대가성 표시를 대신할 수 없습니다", result.stdout)

    def test_missing_disclosure_is_an_error(self):
        body = "12월 지원금 1 안내입니다.\n#지원금\n"
        result = run_checker("--platform", "instagram", "--sponsored", stdin_text=body)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("대가성 문구가 없습니다", result.stdout)

    def test_without_flag_no_disclosure_is_not_checked(self):
        body = "12월 지원금 1 안내입니다.\n#지원금\n"
        result = run_checker("--platform", "instagram", "--strict", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("대가성", result.stdout)

    def test_manuscript_fee_wording_passes(self):
        body = "원고료를 받고 만들었습니다.\n\n내용 2가지입니다."
        result = run_checker("--platform", "naver-clip", "--sponsored", "--strict", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)


class TestInformational(unittest.TestCase):
    def test_date_and_source_pass(self):
        result = run_checker(
            "--platform", "instagram", "--informational", "--strict", stdin_text=CLEAN_CAPTION
        )
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_missing_date_and_source_warn(self):
        body = "지원금 1 안내입니다.\n#지원금"
        result = run_checker("--platform", "instagram", "--informational", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("기준일이 보이지 않습니다", result.stdout)
        self.assertIn("출처가 보이지 않습니다", result.stdout)
        strict = run_checker(
            "--platform", "instagram", "--informational", "--strict", stdin_text=body
        )
        self.assertEqual(strict.returncode, 1)

    def test_korean_date_form_is_accepted(self):
        body = "지원금 1 안내입니다.\n2026년 12월 기준 · 출처: 복지로"
        result = run_checker(
            "--platform", "instagram", "--informational", "--strict", stdin_text=body
        )
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_without_flag_date_is_not_checked(self):
        body = "지원금 1 안내입니다.\n#지원금"
        result = run_checker("--platform", "instagram", "--strict", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)


class TestCli(unittest.TestCase):
    def test_json_report_lists_issues(self):
        body = "12월 지원금 1 안내입니다.\n\n" + tags(6)
        result = run_checker("--platform", "instagram", "--json", stdin_text=body)
        self.assertEqual(result.returncode, 1, result.stdout)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["errors"], 1)
        codes = [issue["code"] for issue in payload["issues"]]
        self.assertIn("too-many-hashtags", codes)
        self.assertEqual(payload["stats"]["hashtags"], 6)

    def test_json_with_strict_marks_ok_false_for_warning(self):
        body = "지원금 안내입니다.\n#지원금"
        result = run_checker("--platform", "instagram", "--json", "--strict", stdin_text=body)
        self.assertEqual(result.returncode, 1, result.stdout)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["ok"])
        self.assertTrue(payload["strict"])
        self.assertEqual(payload["errors"], 0)
        self.assertGreaterEqual(payload["warnings"], 1)

    def test_strict_mode_note_is_printed(self):
        body = "지원금 안내입니다.\n#지원금"
        result = run_checker("--platform", "instagram", "--strict", stdin_text=body)
        self.assertEqual(result.returncode, 1)
        self.assertIn("(strict mode)", result.stdout)
        self.assertIn("FAILED", result.stdout)

    def test_empty_caption_is_an_error(self):
        result = run_checker("--platform", "instagram", stdin_text="  \n\n")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("캡션이 비어 있습니다", result.stdout)

    def test_reads_utf8_bom_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "caption.txt"
            path.write_text(CLEAN_CAPTION, encoding="utf-8-sig")
            result = run_checker("--platform", "instagram", "--strict", str(path))
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_missing_file_exits_2(self):
        result = run_checker("--platform", "instagram", "/nonexistent/caption.txt")
        self.assertEqual(result.returncode, 2)
        self.assertIn("FAIL", result.stderr)

    def test_platform_is_required(self):
        result = run_checker(stdin_text=CLEAN_CAPTION)
        self.assertEqual(result.returncode, 2)
        self.assertIn("--platform", result.stderr)

    def test_version_flag(self):
        result = run_checker("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn("check_caption.py 1.0.0", result.stdout)

    def test_url_fragment_is_not_a_hashtag(self):
        body = "12월 지원금 1 안내입니다.\nhttps://example.com/page#section\n#지원금"
        result = run_checker("--platform", "instagram", "--json", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["stats"]["hashtags"], 1)
        self.assertEqual(payload["warnings"], 0)

    def test_crlf_line_endings_are_handled(self):
        body = CLEAN_CAPTION.replace("\n", "\r\n")
        result = run_checker("--platform", "instagram", "--strict", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_trailing_punctuation_is_not_part_of_a_tag(self):
        body = "12월 지원금 1 안내입니다.\n자세한 내용은 (#지원금)."
        result = run_checker("--platform", "naver-clip", "--strict", stdin_text=body)
        self.assertEqual(result.returncode, 0, result.stdout)


class TestHelpers(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.module = load_module()

    def test_extract_hashtags_trims_punctuation(self):
        self.assertEqual(
            self.module.extract_hashtags("글 #하나, #둘! (#셋)"),
            ["하나", "둘", "셋"],
        )

    def test_extract_hashtags_ignores_urls(self):
        self.assertEqual(
            self.module.extract_hashtags("https://x.com/#frag #태그"),
            ["태그"],
        )

    def test_extract_hashtags_keeps_duplicates(self):
        self.assertEqual(self.module.extract_hashtags("#a #a"), ["a", "a"])

    def test_strip_hashtags_removes_tags(self):
        self.assertNotIn("#태그", self.module.strip_hashtags("본문 #태그 입니다"))

    def test_first_line_skips_blank_lines(self):
        self.assertEqual(self.module.first_line("\n\n  첫 줄  \n둘째"), "첫 줄")
        self.assertEqual(self.module.first_line("   \n"), "")

    def test_count_emoji(self):
        self.assertEqual(self.module.count_emoji("✅❌😮"), 3)
        self.assertEqual(self.module.count_emoji("⬇️"), 1)
        self.assertEqual(self.module.count_emoji("가나다 123"), 0)

    def test_offending_chars(self):
        self.assertEqual(self.module.offending_chars("청년_2026"), [])
        self.assertEqual(self.module.offending_chars("청년🔥"), ["🔥"])
        self.assertEqual(self.module.offending_chars("2026-청년"), ["-"])

    def test_unknown_platform_raises(self):
        with self.assertRaises(ValueError):
            self.module.check_caption("tiktok", "본문 1")

    def test_check_caption_returns_report(self):
        report = self.module.check_caption("instagram", "지원금 1 안내입니다.\n#지원금")
        self.assertEqual(report.errors, 0)
        self.assertEqual(report.warnings, 0)
        self.assertEqual(report.stats["hashtags"], 1)


if __name__ == "__main__":
    unittest.main()
