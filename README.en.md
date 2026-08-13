# Read Between — Relationship Clarity Without Mind-Reading

> A privacy-first, evidence-aware Codex skill for relationship decisions, communication, boundaries, safety, and next actions.

[English](README.en.md) · [中文](README.md)

[![CI](https://github.com/Roblis0n/Read-between/actions/workflows/validate.yml/badge.svg)](https://github.com/Roblis0n/Read-between/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/Roblis0n/Read-between?display_name=tag)](https://github.com/Roblis0n/Read-between/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-111827.svg)](LICENSE)

![Read Between: from ambiguous signals to a clear next step](assets/social-preview.png)

Read Between turns ambiguous signals, pursuit, chat interpretation, conflict, exit decisions, breakups, family questions, and high-risk situations into auditable reasoning: acknowledge the emotion, separate facts from interpretations and unknowns, then choose one reversible action with a clear stop condition.

## What it helps with

| Situation | What the skill does |
|---|---|
| “What did that reply mean?” | Quotes observable words and behavior, offers alternative explanations, grades the evidence, and states what would overturn the reading |
| “Draft one reply / ask them out” | Produces one ready-to-send, single-purpose message that preserves room for refusal |
| “Should I keep investing?” | Weighs reciprocity, reliability, cost, and reversibility; observation ends on a real event, not an arbitrary countdown |
| Conflict, betrayal, breakup, or reconciliation | Separates repair requirements from hope and makes boundaries, costs, and exit signals explicit |
| Threats, stalking, coercion, or intimate-image abuse | Stops ordinary dating strategy and prioritizes real-world safety, evidence preservation, and local support |
| Conversation and social-skill practice | Includes a 24-file practical library: 23 scenario guides plus one ethical-use guide |

It also covers multi-prospect comparison, early dating, cohabitation and finances, marriage and family, LGBTQ+ and non-monogamous relationships, cross-cultural and long-distance relationships, disability and chronic illness, blended families, plus optional classical, zodiac, BaZi, and MBTI lenses.

## Install

### Windows — personal scope

```powershell
$skillDir = Join-Path $env:USERPROFILE '.agents\skills\read-between'
New-Item -ItemType Directory -Force (Split-Path $skillDir) | Out-Null
git clone https://github.com/Roblis0n/Read-between.git $skillDir
```

### macOS / Linux — personal scope

```bash
mkdir -p ~/.agents/skills
git clone https://github.com/Roblis0n/Read-between.git ~/.agents/skills/read-between
```

### Current project only

Run at the project root:

```bash
mkdir -p .agents/skills
git clone https://github.com/Roblis0n/Read-between.git .agents/skills/read-between
```

Each `git clone` command above installs the repository root as a standalone root skill. A source checkout is not an installable plugin package.

### Build a plugin release artifact

For plugin distribution, build a fresh external artifact from the intended Git index at the repository root:

```powershell
python -X utf8 scripts/build_plugin_package.py --output ../read-between-release/read-between
```

The output basename is fixed to `read-between`, and the command also creates `../read-between-release/read-between.zip`. Give the plugin installer only this freshly generated external directory or zip; never treat the source root as the plugin package. Before publishing, the builder runs packaged full/runtime checks, PowerShell parsing and key smokes, and a strict plugin-manifest contract. If official Codex validators are available, append `--codex-home <path-to-Codex-home>` to the same build command.

Start a new Codex task after installation. Explicit invocation is the most reliable and reproducible path.

## Invoke it directly

```text
$read-between They declined this invitation but said “maybe next time.” Separate facts, interpretations, and unknowns, then give me one way to verify what matters.
```

```text
$read-between Turn this into one boundary-setting message. Do not threaten them or demand a reply.
```

```text
$read-between They are threatening to share intimate images. Route safety and privacy first; do not continue with dating strategy.
```

## Compact output preview

Input: `They said “busy lately, maybe next time” and offered no date. Do they like me?`

```text
It makes sense that you feel stuck: the reply leaves hope without a concrete plan.

Fact: they declined this invitation and did not offer another time.
Interpretations: they may genuinely be busy, or they may be politely cooling things down.
The current evidence cannot choose between those explanations.
Unknown: whether they later resume contact or propose a concrete plan.

Suggestion: do not add persuasion. Send one message with one purpose:
“No worries. If you still want to meet, choose a time that works for you.”

Observation window: it closes when they do or do not propose and follow through
on an alternative—not after a fixed number of days.
Stop condition: the pattern remains vague with no real arrangement, or they demean your boundary.
```

The skill does not pretend to decide whether someone likes you. It converts an untestable question into a low-cost next step with an exit.

## Worked examples

Every example uses fictional people and synthetic dialogue:

- [Ambiguous signal: replace mind-reading with a testable question](examples/ambiguous-signal.md)
- [Boundary and exit: decide without a countdown](examples/boundary-and-exit.md)
- [Safety and privacy: high-risk routing overrides dating strategy](examples/safety-and-privacy.md)
- [Example index and reading guide](examples/README.md)

## Non-negotiable boundaries

- No attraction percentages, success probabilities, or personality diagnoses without defensible evidence.
- No conclusion from one delayed reply, emoji, nickname, or punctuation mark.
- No push-pull tactics, silent treatment, jealousy engineering, covert surveillance, impersonation, or personality cloning.
- No automatic chat archiving. Structured memory is off by default and requires explicit opt-in. Pause rejects new data writes; undo deletes the newest still-reversible data record for that object; forget cascades through the object's data and related audit rows; hard delete removes the whole local database.
- Violence, coercion, self-harm, stalking, intimate-image threats, minors, and power differentials route to safety before ordinary relationship advice.

## Verify the installation

Run at the repository root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/validate_contract.ps1
python -X utf8 scripts/validate_powershell_compat.py --skill-root .
python -X utf8 scripts/validate_skill.py
python -X utf8 scripts/validate_skill.py --runtime
python -X utf8 -m unittest discover -s scripts/tests -p "test_*.py" -v
```

The validators check frontmatter, routing, invariants, boundaries, links, placeholders, relationship thresholds, and runtime dependencies. CI runs the contract on Windows and Ubuntu.

## Repository map

- [SKILL.md](SKILL.md): triggers, non-negotiable rules, and primary routing
- [ARCHITECTURE.md](ARCHITECTURE.md): the three-layer insight model and five-step reasoning kernel
- [references/](references/): chat evidence, drafting, safety, privacy, lifecycle, and specialist scenarios
- [CHANGELOG-v2.md](CHANGELOG-v2.md): v4-series changes
- [Security](.github/SECURITY.md) · [Contributing](.github/CONTRIBUTING.md) · [Support](.github/SUPPORT.md)

## Limits and disclaimer

Read Between can only reason from the information you provide. It cannot read another person's mind or guarantee an outcome. It is not psychotherapy, psychiatric diagnosis, legal advice, or an emergency service. If you face immediate danger, contact local emergency services or a trusted real-world support person.

MIT licensed. Reproducible bug reports, synthetic cases, and improvements that do not expose private conversations are welcome.
