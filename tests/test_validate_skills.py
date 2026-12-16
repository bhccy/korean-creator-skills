"""Tests for scripts/validate_skills.py.

Run with:

    python3 -m unittest discover -s tests -v

Every repository check runs through the script's own CLI with `--root`, so the
tests exercise the same code path contributors and CI use.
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
SCRIPT = REPO / "scripts" / "validate_skills.py"

# Assembled at runtime so no address- or number-shaped literal sits in the repo.
DUMMY_EMAIL = "creator" + "@" + "example.com"
DUMMY_MOBILE = "-".join(["010", "1234", "5678"])

FRONTMATTER = """---
name: {name}
description: A test skill that produces a checklist for Korean creators and explains when to reach for it.
---

# Demo

"""

BODY = """## When to use

- Something worth doing.

## Checklist

- [ ] Done.

## Anti-patterns

- Nothing here.

## Related templates

- [sheet](../../templates/demo-sheet.md)
- [sheet json](../../templates/demo-sheet.json)
"""

README_MD = """# fixture

| Skill | Use it when |
|---|---|
| `demo-skill` | testing |

| File | Use |
|---|---|
| `templates/demo-sheet.md` | sheet |
| `templates/demo-sheet.json` | sheet json |
"""


def load_module():
    spec = importlib.util.spec_from_file_location("validate_skills_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class Fixture:
    """A minimal repository that passes validation."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.name = "demo-skill"
        (root / "skills" / self.name).mkdir(parents=True)
        (root / "templates").mkdir()
        self.write_file(f"skills/{self.name}/SKILL.md", self.skill_body())
        self.write_file("templates/demo-sheet.md", "# sheet\n")
        self.write_file("templates/demo-sheet.json", json.dumps({"version": 1}))
        self.write_file("README.md", self.readme_body())

    def skill_body(self, body: str | None = None) -> str:
        return FRONTMATTER.format(name=self.name) + (BODY if body is None else body)

    def readme_body(self, extra: str = "") -> str:
        return README_MD + extra

    def write_file(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def write_skill(self, text: str) -> None:
        self.write_file(f"skills/{self.name}/SKILL.md", text)

    def link_in_body(self, link: str, keep_templates: bool = True) -> str:
        """Skill body with an extra link line under `## Related templates`."""
        if keep_templates:
            body = BODY
        else:
            head, _, _ = BODY.partition("## Related templates")
            body = head + "## Related templates\n\n"
        return body + f"- {link}\n"

    def run(self, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(self.root), *args],
            capture_output=True,
            text=True,
            cwd=str(cwd or tempfile.gettempdir()),
            check=False,
        )

    def assert_ok(self, case: unittest.TestCase) -> None:
        result = self.run()
        case.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        case.assertIn("OK  0 error(s), 0 warning(s)", result.stdout)


class ValidatorTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.repo = Fixture(self.root)

    def tearDown(self) -> None:
        self._tmp.cleanup()


class TestCleanRepository(ValidatorTestCase):
    def test_fixture_passes(self):
        self.repo.assert_ok(self)

    def test_fixture_passes_in_strict_mode(self):
        result = self.repo.run("--strict")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("(strict mode)", result.stdout)

    def test_repository_itself_passes(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(REPO)],
            capture_output=True,
            text=True,
            cwd=str(tempfile.gettempdir()),
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_default_root_is_the_checkout_not_the_cwd(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT)],
            capture_output=True,
            text=True,
            cwd=str(tempfile.gettempdir()),
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("Checked 5 skills", result.stdout)

    def test_version_flag(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--version"], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("validate_skills.py", result.stdout)


class TestFrontmatter(ValidatorTestCase):
    def test_missing_frontmatter(self):
        self.repo.write_skill("# Demo\n\n## When to use\n\n- x\n\n## Checklist\n\n- [ ] y\n")
        result = self.repo.run()
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing YAML frontmatter", result.stdout)

    def test_name_must_match_folder(self):
        self.repo.write_skill(FRONTMATTER.format(name="other-skill") + BODY)
        result = self.repo.run()
        self.assertEqual(result.returncode, 1)
        self.assertIn("does not match its folder", result.stdout)

    def test_name_must_be_lowercase_hyphen(self):
        (self.root / "skills" / "Demo_Skill").mkdir()
        (self.root / "skills" / "Demo_Skill" / "SKILL.md").write_text(
            FRONTMATTER.format(name="Demo_Skill") + BODY, encoding="utf-8"
        )
        result = self.repo.run()
        self.assertEqual(result.returncode, 1)
        self.assertIn("lowercase letters, digits and single hyphens", result.stdout)

    def test_description_too_short(self):
        self.repo.write_skill(
            "---\nname: demo-skill\ndescription: short\n---\n\n" + BODY
        )
        result = self.repo.run()
        self.assertEqual(result.returncode, 1)
        self.assertIn("`description` is 5 characters", result.stdout)

    def test_description_without_latin_letters_warns(self):
        self.repo.write_skill(
            "---\nname: demo-skill\ndescription: 한국어 크리에이터를 위한 테스트 스킬입니다.\n---\n\n" + BODY
        )
        result = self.repo.run()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("no Latin letters", result.stdout)


class TestSections(ValidatorTestCase):
    def test_missing_required_section(self):
        self.repo.write_skill(
            "---\nname: demo-skill\ndescription: A test skill with enough characters here.\n---\n\n"
            "## Checklist\n\n- [ ] y\n\n## Anti-patterns\n\n- z\n\n"
            "## Related templates\n\n- [sheet](../../templates/demo-sheet.md)\n"
        )
        result = self.repo.run()
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing required section", result.stdout)

    def test_missing_anti_patterns_is_a_warning_that_strict_fails(self):
        self.repo.write_skill(
            "---\nname: demo-skill\ndescription: A test skill with enough characters here.\n---\n\n"
            "## When to use\n\n- x\n\n## Checklist\n\n- [ ] y\n\n"
            "## Related templates\n\n- [sheet](../../templates/demo-sheet.md)\n"
        )
        lenient = self.repo.run()
        self.assertEqual(lenient.returncode, 0, lenient.stdout)
        self.assertIn("no '## Anti-patterns' section", lenient.stdout)
        strict = self.repo.run("--strict")
        self.assertEqual(strict.returncode, 1)
        self.assertIn("FAILED", strict.stdout)

    def test_checklist_without_checkbox_warns(self):
        body = (
            "## When to use\n\n- x\n\n## Checklist\n\n- plain bullet, no box\n\n"
            "## Anti-patterns\n\n- z\n\n"
            "## Related templates\n\n- [sheet](../../templates/demo-sheet.md)\n"
            "- [sheet json](../../templates/demo-sheet.json)\n"
        )
        self.repo.write_skill(self.repo.skill_body(body))
        lenient = self.repo.run()
        self.assertEqual(lenient.returncode, 0, lenient.stdout)
        self.assertIn("'## Checklist' has no checkbox items", lenient.stdout)
        strict = self.repo.run("--strict")
        self.assertEqual(strict.returncode, 1)

    def test_checkbox_in_the_body_but_not_in_checklist_warns(self):
        body = (
            "## When to use\n\n- [ ] box outside the checklist\n\n"
            "## Checklist\n\n- plain bullet\n\n"
            "## Anti-patterns\n\n- z\n\n"
            "## Related templates\n\n- [sheet](../../templates/demo-sheet.md)\n"
            "- [sheet json](../../templates/demo-sheet.json)\n"
        )
        self.repo.write_skill(self.repo.skill_body(body))
        result = self.repo.run()
        self.assertIn("'## Checklist' has no checkbox items", result.stdout)

    def test_checklist_with_checkbox_does_not_warn(self):
        result = self.repo.run()
        self.assertNotIn("has no checkbox items", result.stdout)


class TestLinks(ValidatorTestCase):
    def test_broken_relative_link(self):
        self.repo.write_skill(self.repo.skill_body(self.repo.link_in_body("[x](../missing.md)")))
        result = self.repo.run()
        self.assertEqual(result.returncode, 1)
        self.assertIn("broken link: ../missing.md", result.stdout)

    def test_link_escaping_the_repository(self):
        self.repo.write_skill(
            self.repo.skill_body(self.repo.link_in_body("[x](../../../../etc/passwd)"))
        )
        result = self.repo.run()
        self.assertEqual(result.returncode, 1)
        self.assertIn("link escapes the repository", result.stdout)

    def test_angle_bracket_absolute_url_is_not_a_broken_link(self):
        self.repo.write_skill(
            self.repo.skill_body(self.repo.link_in_body("[docs](<https://example.com/a b>)"))
        )
        self.repo.assert_ok(self)

    def test_angle_bracket_url_without_spaces_is_not_a_broken_link(self):
        self.repo.write_skill(
            self.repo.skill_body(self.repo.link_in_body("[docs](<https://example.com/ab>)"))
        )
        self.repo.assert_ok(self)

    def test_angle_bracket_relative_path_resolves(self):
        self.repo.write_skill(
            self.repo.skill_body(self.repo.link_in_body("[sheet](<../../templates/demo-sheet.md>)"))
        )
        self.repo.assert_ok(self)

    def test_anchor_that_exists(self):
        self.repo.write_file("docs/page.md", "# Top heading\n\n## Second step\n")
        self.repo.write_skill(
            self.repo.skill_body(self.repo.link_in_body("[page](../../docs/page.md#second-step)"))
        )
        self.repo.assert_ok(self)

    def test_missing_anchor_warns(self):
        self.repo.write_file("docs/page.md", "# Top heading\n")
        self.repo.write_skill(
            self.repo.skill_body(self.repo.link_in_body("[page](../../docs/page.md#nope)"))
        )
        result = self.repo.run()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("anchor not found", result.stdout)

    def test_duplicate_heading_anchor_is_numbered_like_github(self):
        self.repo.write_file("docs/page.md", "# Top heading\n\n## 예시\n\n## 예시\n")
        self.repo.write_skill(
            self.repo.skill_body(self.repo.link_in_body("[page](../../docs/page.md#예시-1)"))
        )
        self.repo.assert_ok(self)

    def test_first_duplicate_heading_keeps_the_plain_anchor(self):
        self.repo.write_file("docs/page.md", "# Top heading\n\n## 예시\n\n## 예시\n")
        self.repo.write_skill(
            self.repo.skill_body(self.repo.link_in_body("[page](../../docs/page.md#예시)"))
        )
        self.repo.assert_ok(self)

    def test_second_duplicate_beyond_the_count_warns(self):
        self.repo.write_file("docs/page.md", "# Top heading\n\n## 예시\n\n## 예시\n")
        self.repo.write_skill(
            self.repo.skill_body(self.repo.link_in_body("[page](../../docs/page.md#예시-2)"))
        )
        result = self.repo.run()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("anchor not found", result.stdout)

    def test_heading_with_underscore_matches_github_anchor(self):
        self.repo.write_file("docs/page.md", "# my_skill heading\n")
        self.repo.write_skill(
            self.repo.skill_body(self.repo.link_in_body("[page](../../docs/page.md#my_skill-heading)"))
        )
        self.repo.assert_ok(self)

    def test_links_inside_code_fences_are_ignored(self):
        body = (
            "## When to use\n\n```\n[x](../nowhere.md)\n```\n\n## Checklist\n\n- [ ] y\n\n"
            "## Anti-patterns\n\n- z\n\n"
            "## Related templates\n\n- [sheet](../../templates/demo-sheet.md)\n"
            "- [sheet json](../../templates/demo-sheet.json)\n"
        )
        self.repo.write_skill(self.repo.skill_body(body))
        self.repo.assert_ok(self)

    def test_related_templates_must_link_a_template(self):
        body = self.repo.link_in_body("[readme](../../README.md)", keep_templates=False)
        self.repo.write_skill(self.repo.skill_body(body))
        result = self.repo.run()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("links no file under templates/", result.stdout)


class TestPrivacy(ValidatorTestCase):
    def test_email_in_markdown_fails(self):
        self.repo.write_file("docs/contact.md", f"Write to {DUMMY_EMAIL} for details.\n")
        result = self.repo.run()
        self.assertEqual(result.returncode, 1)
        self.assertIn("e-mail address found", result.stdout)

    def test_mobile_number_in_markdown_fails(self):
        self.repo.write_file("docs/contact.md", f"문의 {DUMMY_MOBILE}\n")
        result = self.repo.run()
        self.assertEqual(result.returncode, 1)
        self.assertIn("mobile number found", result.stdout)

    def test_email_in_fenced_code_is_ignored(self):
        self.repo.write_file("docs/sample.md", f"```\n{DUMMY_EMAIL}\n```\n")
        self.repo.assert_ok(self)

    def test_email_in_json_template_fails(self):
        self.repo.write_file(
            "templates/contact.json", json.dumps({"contact": DUMMY_EMAIL})
        )
        result = self.repo.run()
        self.assertEqual(result.returncode, 1)
        self.assertIn("templates/contact.json: e-mail address found", result.stdout)


class TestTemplates(ValidatorTestCase):
    def test_invalid_json_template(self):
        self.repo.write_file("templates/broken.json", "{ not json")
        result = self.repo.run()
        self.assertEqual(result.returncode, 1)
        self.assertIn("invalid JSON", result.stdout)

    def test_orphan_template_warns(self):
        self.repo.write_file("templates/unused-sheet.md", "# unused\n")
        self.repo.write_file("README.md", self.repo.readme_body("| `templates/unused-sheet.md` | x |\n"))
        result = self.repo.run()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("template is not linked from any SKILL.md", result.stdout)

    def test_template_missing_from_readme_warns(self):
        self.repo.write_file("README.md", "# fixture\n\n| `demo-skill` | testing |\n")
        result = self.repo.run()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("template is not listed in README.md", result.stdout)

    def test_skill_missing_from_readme_warns(self):
        self.repo.write_file("README.md", "# fixture\n\n| `templates/demo-sheet.md` | sheet |\n")
        result = self.repo.run()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("skill not listed in README", result.stdout)


class TestScanScope(ValidatorTestCase):
    def test_git_directory_is_skipped(self):
        self.repo.write_file(".git/hooks/note.md", "[x](../missing.md)\n")
        self.repo.assert_ok(self)

    def test_missing_skills_directory(self):
        empty = self.root / "empty"
        empty.mkdir()
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(empty)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("skills/ directory is missing", result.stdout)


class TestHelpers(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.module = load_module()

    def test_split_frontmatter(self):
        raw, body = self.module.split_frontmatter("---\nname: a\n---\nbody\n")
        self.assertEqual(raw, "name: a")
        self.assertEqual(body, "body")

    def test_split_frontmatter_without_block(self):
        raw, body = self.module.split_frontmatter("# title\n")
        self.assertIsNone(raw)
        self.assertEqual(body, "# title\n")

    def test_parse_frontmatter_quotes_and_block_scalar(self):
        meta = self.module.parse_frontmatter(
            'name: demo\ndescription: "quoted value"\nnotes: >\n  first line\n  second line\n'
        )
        self.assertEqual(meta["name"], "demo")
        self.assertEqual(meta["description"], "quoted value")
        self.assertEqual(meta["notes"], "first line second line")

    def test_parse_frontmatter_rejects_garbage(self):
        with self.assertRaises(ValueError):
            self.module.parse_frontmatter("- just a list item\n")

    def test_slugify_keeps_underscores_and_korean(self):
        self.assertEqual(self.module.slugify("my_skill heading"), "my_skill-heading")
        self.assertEqual(self.module.slugify("자막 규칙 (Subtitle)"), "자막-규칙-subtitle")

    def test_slugify_strips_markup(self):
        self.assertEqual(self.module.slugify("`code` and **bold**"), "code-and-bold")

    def test_link_targets_unwraps_angle_brackets(self):
        self.assertEqual(self.module.link_targets("[a](<b c.md>)"), [("a", "b c.md")])

    def test_link_targets_keeps_title_syntax_out_of_the_path(self):
        self.assertEqual(self.module.link_targets('[a](b.md "title")'), [("a", "b.md")])

    def test_link_targets_ignores_inline_code(self):
        self.assertEqual(self.module.link_targets("`[a](b.md)`"), [])

    def test_heading_slugs_numbers_duplicates(self):
        slugs = self.module.heading_slugs("# 제목\n\n## 예시\n\n## 예시\n")
        self.assertEqual(slugs, {"제목", "예시", "예시-1"})

    def test_section_text_stops_at_the_next_h2(self):
        text = (
            "## When to use\n\n- x\n\n## Checklist\n\n- [ ] y\n\n"
            "## Anti-patterns\n\n- z\n"
        )
        body = self.module.section_text(text, "Checklist")
        self.assertIsNotNone(body)
        self.assertIn("- [ ] y", body)
        self.assertNotIn("Anti-patterns", body)
        self.assertNotIn("- x", body)

    def test_section_text_returns_none_when_missing(self):
        self.assertIsNone(self.module.section_text("## When to use\n\n- x\n", "Checklist"))


if __name__ == "__main__":
    unittest.main()
