# Read Between GitHub Productization Implementation Plan

> **For Codex:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan.

**Goal:** Repair the Windows CI defect and ship a consistent, demonstrable,
bilingual, plugin-compatible Read Between repository.

**Architecture:** Protect the validator subprocess boundary with UTF-8, test
the original encoding failure, reconcile human guidance to the existing
event-bound contract, and wrap the canonical root skill with public repository
and plugin metadata.

**Tech stack:** Markdown, YAML, JSON, Python standard library/unittest,
PowerShell, SQLite smoke tests, GitHub Actions, PNG/SVG assets.

### Task 1: Reproduce and fix Windows encoding

**Files:**
- Create: `scripts/tests/test_validate_skill_cli.py`
- Modify: `scripts/validate_skill.py`
- Modify: `.github/workflows/validate.yml`

1. Add a subprocess test with `PYTHONIOENCODING=cp1252` and `PYTHONUTF8=0`.
2. Run it and record the expected `UnicodeEncodeError` failure.
3. Reconfigure validator stdout/stderr to UTF-8 with replacement fallback.
4. Run the regression test and full validators.
5. Upgrade official Actions and set UTF-8 explicitly for every job.

### Task 2: Eliminate validation noise and contract drift

**Files:**
- Modify: `scripts/validate_skill.py`
- Modify: relevant files under `references/`
- Modify: validator tests under `scripts/tests/`

1. Add behavior tests for placeholder scanning and threshold classification.
2. Confirm the tests fail for validator self-matches and calendar-only
   relationship windows.
3. Exclude detector literals from self-scanning without hiding real prose
   placeholders.
4. Rewrite relationship-decision thresholds around observable events, evidence
   changes, and stop conditions; keep only defensible activity durations.
5. Re-run full validation and inspect every remaining warning manually.

### Task 3: Synchronize and improve public documentation

**Files:**
- Modify: `README.md`
- Modify: `README.en.md`
- Modify: `CHANGELOG-v2.md`
- Create: `examples/README.md`
- Create: `examples/ambiguous-signal.md`
- Create: `examples/boundary-and-exit.md`
- Create: `examples/safety-and-privacy.md`

1. Align all visible versions to `4.2.0` and describe the practical library as 24 files total: 23 scenario guides plus one ethical-use guide.
2. Add badges, exact install paths, exact invocation, a compact output preview,
   limitations, and example links in both languages.
3. Add the missing v4.2 and repository-productization changelog entries.
4. Write three synthetic examples and check that each follows the five-step
   output and safety/privacy contracts.

### Task 4: Add community health, UI, plugin, and visuals

**Files:**
- Create: `.github/CODE_OF_CONDUCT.md`
- Create: `.github/CONTRIBUTING.md`
- Create: `.github/SECURITY.md`
- Create: `.github/SUPPORT.md`
- Create: `.github/ISSUE_TEMPLATE/bug_report.yml`
- Create: `.github/ISSUE_TEMPLATE/feature_request.yml`
- Create: `.github/pull_request_template.md`
- Modify: `agents/openai.yaml`
- Create: `.codex-plugin/plugin.json`
- Create: `assets/icon-small.png`
- Create: `assets/icon-large.png`
- Create: `assets/social-preview.png`

1. Add project-specific conduct, contribution, support, security, issue, and PR
   guidance.
2. Generate and inspect the conversation-gap visual family.
3. Align concise UI metadata, brand color, icons, and default prompt.
4. Validate the skill and plugin structures.

### Task 5: Forward-test, verify, and publish

1. Run fresh-context synthetic prompts through the installed skill and inspect
   evidence/inference separation, message scope, privacy, and safety routing.
2. Run unit, validator, PowerShell, memory, link, skill, and plugin checks.
3. Commit, push, open a PR, wait for both OS jobs, and merge.
4. Set GitHub description, Topics, Discussions, and custom social preview.
5. Create and verify tag/release `v4.2.0`.
