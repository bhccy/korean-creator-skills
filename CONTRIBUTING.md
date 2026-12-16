# 기여 가이드 (Contributing)

## 무엇을 환영하나

- 한국어 크리에이터(쇼츠·릴스·카드뉴스·블로그·뉴스레터)를 위한 새 스킬
- 기존 스킬의 규칙 보강: 실제로 검증한 수치, 실패한 사례, 예외 조건
- 템플릿과 검증 스크립트 개선
- 오탈자·깨진 링크 수정

환영하지 않는 것: 특정 제품·서비스의 광고, 검증되지 않은 수치, 개인정보가 들어간 예시.

## 스킬 추가 절차

1. `skills/<name>/SKILL.md`를 만든다. `<name>`은 소문자·숫자·하이픈만 쓴다(폴더명과 frontmatter의 `name`이 같아야 한다).
2. frontmatter를 채운다.

   ```yaml
   ---
   name: my-skill-name
   description: What this skill produces and when to use it. One or two sentences in English, because AI tools pick skills from this line.
   ---
   ```

3. 본문 구조를 맞춘다.

   - `## When to use` — 어떤 상황에서 쓰는지 (필수)
   - 본문 규칙 2–5개 — 표·수치·예시를 함께
   - `## Checklist` — 실행 전 확인 목록 (필수)
   - `## Anti-patterns` — 하면 안 되는 것 (권장)
   - `## Related templates` — 템플릿 상대 링크 (권장)

4. 템플릿이 필요하면 `templates/`에 추가하고 스킬에서 상대 링크로 건다.
5. `README.md`의 스킬 표에 한 줄 추가한다.
6. 검증과 테스트를 통과시킨다.

   ```bash
   python3 scripts/validate_skills.py
   python3 -m unittest discover -s tests      # 검증 스크립트·캡션 검사 테스트
   ```

## 규칙

- 사실에 근거해 쓴다. 수치에는 단위와 기준(연도·대상·측정 조건)을 붙인다.
- 개인정보를 넣지 않는다: 이메일, 휴대폰 번호, 실명, 계정·비밀번호, 주소. 검증 스크립트가 Markdown과 템플릿 JSON에서 이메일과 휴대폰 번호를 막는다.
- 저작권: 다른 사람의 글·이미지를 그대로 옮기지 않는다. 인용하면 출처를 적는다.
- 한 스킬은 한 가지 일만 한다. 규칙이 늘어나면 스킬을 나눈다.
- 플랫폼 정책·법령을 인용할 때는 문서 이름과 연도를 적는다. 바뀌면 갱신한다.
- 캡션 스킬의 플랫폼 한도를 바꾸면 `scripts/check_caption.py`의 `LIMITS`와 `tests/test_check_caption.py`도 같은 값으로 고친다.

## PR

- 제목: `feat: add <name> skill` / `fix: <무엇>` / `docs: <무엇>`
- 본문: 무엇을 바꿨는지, 근거(출처·실험), 검증 결과(`OK  0 error(s)` 출력 붙여넣기, 스크립트를 고쳤다면 `Ran N tests` 결과도)
- 한 PR에 한 가지 변경.

## 라이선스

기여한 내용은 [MIT 라이선스](LICENSE)로 배포되는 데 동의하는 것으로 봅니다.
