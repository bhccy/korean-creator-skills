# korean-creator-skills

한국어 크리에이터를 위한 오픈소스 AI 스킬 모음 — 유튜브 쇼츠 대본, 릴스 3초 후킹, 공공·생활혜택 카드뉴스 팩트체크, 네이버 블로그 체험단·정보글, 게시 직전 캡션·해시태그 점검.
Open-source AI skills for Korean creators: Shorts scripts, Reels hooks, fact-checked card news, Naver Blog reviews, and pre-publish caption/hashtag checks.

각 스킬은 **Claude Code / Cursor / ChatGPT 등 어떤 AI 도구에서도 그대로 쓸 수 있는 Markdown 한 장**이고, 바로 복사해 채우는 템플릿이 함께 들어 있습니다.
Every skill is a single Markdown file that works in any AI tool, shipped with copy-and-fill templates.

---

## 스킬 목록 (Skills)

| 스킬 | 언제 쓰나 | 산출물 |
|---|---|---|
| [`korean-shorts-script`](skills/korean-shorts-script/SKILL.md) | 1분 쇼츠 내레이션 대본을 쓰거나 다듬을 때 | 시간·내레이션·자막·화면 4열 대본 시트 |
| [`factcheck-cardnews`](skills/factcheck-cardnews/SKILL.md) | 지원금·정책·생활혜택을 카드뉴스로 만들 때 | `.go.kr`/`.or.kr` 원문 대조표, 기준일·출처 줄 |
| [`reels-hook-templates`](skills/reels-hook-templates/SKILL.md) | 첫 3초가 약하거나 같은 주제로 여러 버전을 만들 때 | 5가지 유형 × 5개 후킹 틀, 4단 구성표 |
| [`naver-blog-review`](skills/naver-blog-review/SKILL.md) | 체험단 후기·정보글을 구조화할 때 | 구간별 개요, 대가성 표시 문구, 가독성 규칙 |
| [`caption-hashtag-check`](skills/caption-hashtag-check/SKILL.md) | 게시 직전 캡션·제목·해시태그를 점검할 때 | 플랫폼별 한도표, 3블록 캡션, 5개 태그 조합 |

### 무엇이 들어 있나

- **`korean-shorts-script`** — 담백한 1인칭 호흡(문장 25자, 초당 5–6음절), 자막 한 줄 14–16자의 어절 단위 줄바꿈, 이모지 깨짐 방지 목록(ZWJ·피부색·국기·최신 유니코드 제외), 3초 안에 끝나는 CTA 하나.
- **`factcheck-cardnews`** — 주장을 대상·금액·기간·방법으로 분해하고, 법령 → 부처 → 서비스 원문 → 지자체 `.or.kr` 순으로 대조. 발의·통과·공포·시행·예산 단계를 구분하고, `기준일`과 출처를 마지막 장에 넣습니다. 1080×1350 카드의 프로필 그리드 안전 영역(중앙 1080×1080)까지 지정합니다.
- **`reels-hook-templates`** — 선언형·조건형·공감형·경고형·질문형 5가지 유형과 25개 문장 틀, 4단(훅 → 근거 → 해결 → CTA) 시간 배분, 리텐션 장치.
- **`naver-blog-review`** — 대가성 표시 위치, 제목 틀, 후기·정보글 구간 구조, 문단 2–4줄·소제목 2–3문단 규칙, 표 열 수 제한.
- **`caption-hashtag-check`** — 인스타·유튜브 쇼츠·네이버 클립의 캡션·설명·해시태그 한도를 한 표에 모으고(2026-12-09 확인: 인스타 해시태그 5개, 유튜브 60개 초과 시 전부 무시·표시는 3개, 클립 5개·`#`·`_`만), 첫 줄 40자·3블록 캡션·주제어 2+대상 1+지역 1+표시 1 태그 조합, 대가성·AI 표시 위치와 플랫폼 설정 스위치를 정합니다.

## 템플릿 (Templates)

| 파일 | 쓰임 |
|---|---|
| [`templates/shorts-script-60s.md`](templates/shorts-script-60s.md) | 60초 대본 시트 (시간·내레이션·자막·화면, 음절 계산) |
| [`templates/cardnews-factcheck-checklist.md`](templates/cardnews-factcheck-checklist.md) | 주장 분해표 + 출처 대조표 + 카드 구성표 |
| [`templates/reels-hook-sheet.json`](templates/reels-hook-sheet.json) | 후킹 25개 틀과 4단 구성 계획 시트 (JSON, 자동화용) |
| [`templates/naver-blog-review-outline.md`](templates/naver-blog-review-outline.md) | 체험단 후기·정보글 개요 |
| [`templates/caption-hashtag-worksheet.md`](templates/caption-hashtag-worksheet.md) | 게시 전 캡션 3블록·플랫폼별 태그 조합·표시 설정 시트 |

## 빠른 시작 (Quick start)

### 1. Claude Code

스킬 폴더를 그대로 복사합니다. 프로젝트에서만 쓸 때는 `.claude/skills/`, 어디서나 쓸 때는 `~/.claude/skills/`입니다.

```bash
git clone https://github.com/bhccy/korean-creator-skills.git
mkdir -p .claude/skills
cp -r korean-creator-skills/skills/* .claude/skills/
```

이후 대화에서 그냥 부탁하면 됩니다.

```
이번 주 지원금 카드뉴스 6장 만들어 줘. factcheck-cardnews 규칙대로.
```

### 2. Cursor / Windsurf

같은 내용을 규칙 파일로 저장합니다.

```bash
mkdir -p .cursor/rules
for f in korean-creator-skills/skills/*/SKILL.md; do
  name=$(basename "$(dirname "$f")")
  cp "$f" ".cursor/rules/$name.mdc"
done
```

### 3. 그 밖의 도구 (ChatGPT, Gemini, 웹 UI)

`SKILL.md` 본문을 시스템 프롬프트나 첫 메시지에 붙여 넣고, 이어서 템플릿을 함께 줍니다. frontmatter(`---` 블록)는 지워도 내용은 그대로 동작합니다.

```
아래 규칙에 따라 쇼츠 대본을 써 줘. (SKILL.md 본문 붙여넣기)
주제: 12월 청년 지원금 / 길이: 60초
```

### 4. 자동 검증과 테스트

```bash
python3 scripts/validate_skills.py               # 오류가 있으면 종료 코드 1
python3 scripts/validate_skills.py --strict      # 경고도 실패로 처리
python3 scripts/validate_skills.py --root PATH   # 다른 체크아웃을 검사(테스트용)
python3 -m unittest discover -s tests -v         # 검증 스크립트·캡션 검사 테스트
```

검사 항목은 12가지입니다.

| 검사 | 수준 | 내용 |
|---|---|---|
| frontmatter | 오류 | `name`·`description`이 있는지 |
| `name` | 오류 | 소문자·숫자·하이픈만, 64자 이하, 폴더명과 일치, 중복 없음 |
| `description` | 오류·경고 | 10–1024자(오류), 라틴 문자 포함(경고 — AI 도구가 이 영어 문장으로 스킬을 고름) |
| 필수 섹션 | 오류 | `## When to use`, `## Checklist` + 스킬별 추가 섹션 |
| `## Anti-patterns` | 경고 | 없으면 경고 |
| 체크리스트 항목 | 경고 | `## Checklist` 안에 `- [ ]` 항목이 있는지 |
| 상대 링크 | 오류 | 파일이 있는지, 저장소 밖으로 나가지 않는지 (`<...>` 목적지·퍼센트 인코딩 처리) |
| 앵커 링크 | 경고 | 제목 슬러그와 맞는지 (GitHub과 같은 규칙: 밑줄 유지, 한글 유지, 중복 제목은 `-1` 번호) |
| 템플릿 JSON | 오류 | 파싱되는지 |
| 템플릿 연결 | 경고 | `SKILL.md`에서 링크되고 README에 실렸는지, `## Related templates`가 실제 템플릿을 가리키는지 |
| README 등재 | 경고 | 모든 스킬 이름이 README에 있는지 |
| 개인정보 | 오류 | Markdown·JSON 템플릿에 이메일·휴대폰 번호가 없는지 |

### 5. 게시 직전 캡션 검사

`caption-hashtag-check`의 플랫폼 한도와 규칙을 게시 전에 로컬에서 검사합니다. Python 표준 라이브러리만 쓰고, 캡션 파일이나 표준 입력(`-`)을 받습니다.

```bash
python3 scripts/check_caption.py --platform instagram caption.txt
python3 scripts/check_caption.py --platform youtube --title "제목" description.txt
python3 scripts/check_caption.py --platform naver-clip --sponsored caption.txt --strict
cat caption.txt | python3 scripts/check_caption.py --platform instagram -
python3 scripts/check_caption.py --platform instagram --json caption.txt   # 기계용 JSON 보고서
```

| 검사 | 수준 | 내용 |
|---|---|---|
| 본문 한도 | 오류 | Instagram 2,200자 · YouTube Shorts 5,000바이트(UTF-8, 한글 1자 = 3바이트) · Naver Clip 3,000자 |
| 제목 | 오류·경고 | YouTube 제목 100자 초과(오류), 제목 안 해시태그(경고) |
| 해시태그 수 | 오류·경고 | Instagram·Clip 5개 초과(오류), YouTube 60개 초과는 전부 무시(오류)·6–60개는 경고 |
| 해시태그 문자 | 오류·경고 | Clip은 `#`·`_` 외 이모지·특수문자(오류 — 입력해도 잘림) · 그 밖은 검색되지 않는 문자(경고), 같은 태그 반복(경고) |
| 첫 줄 | 경고 | 첫 줄의 해시태그, Instagram 첫 줄 40자 초과 |
| 구체성 | 경고 | 숫자 없음, 이모지 4개 이상 |
| `--sponsored` | 오류 | 첫 두 줄 안에 대가성 문구가 문장으로 있는지 (`#광고` 태그만·뒤쪽 배치·누락) |
| `--informational` | 경고 | 기준일(날짜)과 `출처` 표기가 있는지 |

종료 코드는 `0` 정상, `1` 오류(또는 `--strict`에서 경고), `2` 입력 파일을 읽을 수 없음입니다. 플랫폼 수치는 2026-12-09에 공식 문서에서 확인한 값이므로, 플랫폼이 한도를 바꾸면 `scripts/check_caption.py`의 `LIMITS`와 스킬 표를 함께 고칩니다. 테스트는 `python3 -m unittest discover -s tests`에 함께 들어 있습니다.

## 저장소 구조 (Layout)

```text
korean-creator-skills/
├── skills/
│   ├── korean-shorts-script/SKILL.md
│   ├── factcheck-cardnews/SKILL.md
│   ├── reels-hook-templates/SKILL.md
│   ├── naver-blog-review/SKILL.md
│   └── caption-hashtag-check/SKILL.md
├── templates/
│   ├── shorts-script-60s.md
│   ├── cardnews-factcheck-checklist.md
│   ├── reels-hook-sheet.json
│   ├── naver-blog-review-outline.md
│   └── caption-hashtag-worksheet.md
├── scripts/
│   ├── validate_skills.py
│   └── check_caption.py
├── tests/
│   ├── test_validate_skills.py
│   └── test_check_caption.py
├── CONTRIBUTING.md
├── LICENSE
└── README.md
```

## 기여 가이드 (Contributing)

이슈·PR 모두 환영합니다. 자세한 규칙은 [CONTRIBUTING.md](CONTRIBUTING.md)에 있습니다.

1. 새 스킬은 `skills/<name>/SKILL.md` 한 파일로 추가합니다. `<name>`은 소문자·하이픈만 씁니다.
2. frontmatter에 `name`과 `description`을 넣습니다. `description`은 "언제 이 스킬을 쓰는지"를 영어로 1–2문장에 담습니다(AI 도구가 이 문장으로 스킬을 고릅니다).
3. 본문에는 최소 `## When to use`, `## Checklist` 섹션이 있어야 합니다. 가능하면 `## Anti-patterns`도 넣습니다.
4. 상대 링크로 템플릿을 연결합니다.
5. `python3 scripts/validate_skills.py`를 통과해야 병합됩니다.
6. 검증 스크립트를 고쳤다면 `python3 -m unittest discover -s tests`도 통과해야 합니다.
7. 캡션 스킬의 플랫폼 한도를 바꿨다면 `scripts/check_caption.py`의 `LIMITS`와 테스트도 함께 고칩니다.
8. 개인정보(이메일, 휴대폰 번호, 실명, 계정 비밀번호)를 넣지 않습니다. 검증 스크립트가 막습니다.

## English

### Skills

| Skill | Use it when | Output |
|---|---|---|
| [`korean-shorts-script`](skills/korean-shorts-script/SKILL.md) | Writing or tightening a 60-second Korean Shorts narration | Four-column script sheet (time, narration, subtitle, visual) |
| [`factcheck-cardnews`](skills/factcheck-cardnews/SKILL.md) | Turning Korean policy, subsidy, or benefit claims into card news | Primary-source table from `.go.kr`/`.or.kr`, reference-date line |
| [`reels-hook-templates`](skills/reels-hook-templates/SKILL.md) | The first three seconds feel weak, or you need variants | 5 hook types × 5 formulas, four-beat structure |
| [`naver-blog-review`](skills/naver-blog-review/SKILL.md) | Structuring a Korean blog review or information post | Section outline, disclosure wording, readability rules |
| [`caption-hashtag-check`](skills/caption-hashtag-check/SKILL.md) | Checking a caption, title, and hashtag set before publishing | Per-platform limit table, three-block caption, five-tag mix |

### Install

```bash
git clone https://github.com/bhccy/korean-creator-skills.git
mkdir -p .claude/skills && cp -r korean-creator-skills/skills/* .claude/skills/
```

For other tools, paste a `SKILL.md` into the system prompt; the frontmatter block can be dropped.

### Validate

```bash
python3 scripts/validate_skills.py               # add --strict to fail on warnings
python3 scripts/validate_skills.py --root PATH   # validate another checkout
python3 -m unittest discover -s tests -v         # tests for the validator and caption checker
```

It checks frontmatter (`name`, `description`, uniqueness), required sections and a checkbox
item in `## Checklist`, relative links and anchors (duplicate headings numbered like GitHub),
JSON templates, template cross-references into `SKILL.md` and `README.md`, and privacy
(e-mail addresses and Korean mobile numbers in Markdown and JSON). Errors exit 1;
warnings only fail under `--strict`.

### Caption check

```bash
python3 scripts/check_caption.py --platform instagram caption.txt
python3 scripts/check_caption.py --platform youtube --title "제목" description.txt
python3 scripts/check_caption.py --platform naver-clip --sponsored caption.txt --strict
```

`scripts/check_caption.py` applies the `caption-hashtag-check` limits locally: body length,
title, hashtag count and characters, first line, missing digits and emoji count, plus optional
`--sponsored` (disclosure sentence in the first two lines) and `--informational` (reference
date and source) checks. Add `--json` for a machine-readable report; `--strict` makes warnings
fail; exit code 2 means the input file could not be read.

### Scope and limits

These skills describe **editorial and formatting rules**, not guarantees of reach, ranking, or approval. Fact-checking rules help you cite primary sources; they do not replace reading the original notice. Policy conditions change — always verify against the official announcement before publishing.

### License

MIT. See [LICENSE](LICENSE).
