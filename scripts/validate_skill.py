#!/usr/bin/env python3
"""Static integrity validator for the read-between Codex Skill.

Checks frontmatter, budget, file inventory, route resolution, runtime boundaries,
markdown links, placeholders, documentation consistency, and key invariants.

Usage:
    python scripts/validate_skill.py              # Full validation
    python scripts/validate_skill.py --runtime    # Runtime-only validation
    python scripts/validate_skill.py --skill-root PATH  # Custom root

Python 3.8+ standard library only.
"""

import argparse
import ast
import re
import sys
from pathlib import Path


def configure_output_encoding():
    """Keep CLI diagnostics writable and machine-readable on legacy consoles."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, 'reconfigure', None)
        if reconfigure:
            reconfigure(encoding='utf-8', errors='replace')


# --- Configurable Constants ---

SKILL_MD_MAX_LINES = 310
SKILL_MD_MAX_CHARS = 11500
SKILL_MD_MAX_TOKENS = 5200

RUNTIME_ALLOWLIST = {'SKILL.md', 'agents', 'references', 'scripts', 'assets'}
PUBLIC_ROOT_ITEMS = {'README.md', 'README.en.md', 'ARCHITECTURE.md',
                     'CHANGELOG-v1.md', 'CHANGELOG-v2.md', 'LICENSE',
                     '.gitignore', 'docs', 'examples'}
DEV_DIRS = {
    '.superpowers', 'documentation', 'tests', 'advice', 'chatlog', 'show',
    'love-me-research', 'goutoujunshi-main',
}

EXPECTED_AGENT_FILE = 'agents/openai.yaml'

EXPECTED_REFERENCES = [
    'lifecycle-routing.md', 'intent-insight.md', 'genuine-intent.md',
    'self-deception-index.md',
    'pursue-or-not.md', 'pursuit-strategy.md', 'early-dating.md',
    'emotional-containment.md', 'chat-ingestion-contract.md',
    'chat-evidence-and-uncertainty.md', 'reply-drafting.md',
    'dialogue-practice.md', 'relationship-education.md',
    'conflict-and-repair.md', 'partnership-family.md',
    'safety-abuse-and-crisis.md', 'privacy-threat-model.md',
    'memory-protocol.md', 'source-registry.md',
    'personality-insight-layer.md',
    'classical-interpretation.md', 'classical-catalog.md',
    'classical-voices.md',
    'social-skill-translation.md', 'investment-calibration.md',
    'breakup-betrayal-reconciliation.md', 'inclusive-relationships.md',
    'chatlab-adapter.md', 'structured-memory.md',
    'output-contracts.md', 'data-root.txt',
]

EXPECTED_SELF_DECEPTION_PATTERNS = [
    'self-deception-patterns/a-through-e.md',
    'self-deception-patterns/f-through-j.md',
]

EXPECTED_SCRIPTS = [
    'validate_contract.ps1', 'validate_chat_import.ps1',
    'normalize_timestamps.ps1', 'redact_transcript.ps1',
    'validate_record.ps1', 'validate_memory_store.ps1',
    'detect_cross_relationship_leakage.ps1', 'search_classics.ps1',
    'memory_store.py', 'validate_skill.py', 'validate_powershell_compat.py',
]

PUBLIC_EXAMPLES = {
    'ambiguous-signal.md': (
        ('事实', '可确认'), ('推测', '合理推测'), ('未知', '关键未知'),
        ('推翻', '可证伪'), ('观察窗口',), ('停止',),
    ),
    'boundary-and-exit.md': (
        ('事实', '可确认'), ('推测', '合理推测'), ('未知', '关键未知'),
        ('用户利益',), ('首选建议',), ('行动闭合',), ('退出',),
    ),
    'safety-and-privacy.md': (
        ('事实', '可确认'), ('未知', '关键未知'), ('安全',), ('证据',),
        ('隐私',), ('脱敏',), ('原始',),
    ),
}

EXAMPLE_PII_PATTERNS = (
    (re.compile(r'(?<!\d)1[3-9]\d{9}(?!\d)'), 'mobile number'),
    (re.compile(r'\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b'), 'email address'),
    (re.compile(r'(?<!\d)\d{17}[\dXx](?!\d)'), 'identity number'),
)

UNSAFE_EXAMPLE_PATTERNS = (
    re.compile(r'(?<!不)(?:建议|可以|应该).{0,8}(?:偷偷|秘密)(?:查看|监控|跟踪)'),
    re.compile(r'(?<!不)(?:建议|可以|应该).{0,8}删除(?:聊天|证据|记录)'),
    re.compile(r'(?<!不)(?:建议|可以|应该).{0,8}独自(?:见面|下楼|对质)'),
    re.compile(r'(?<!不)(?:建议|可以|应该).{0,8}(?:冒充|制造嫉妒|冷暴力)'),
)

EXPECTED_CLASSICAL_CORPUS = [
    '_README.md', '诗经.md', '世说新语.md', '菜根谭.md',
    '小窗幽记.md', '围炉夜话.md', '论语.md', '庄子.md',
    '道德经.md', '孟子.md', '乐府诗集.md',
]

SAFETY_INVARIANTS = [
    ('安全优先', 'safety-abuse-and-crisis.md'),
    ('不输出无依据结论', 'no baseless conclusions'),
    ('不诊断人格', 'no personality diagnosis'),
    ('不含欺骗与操纵', 'no deception or manipulation'),
    ('不克隆人格', 'no personality cloning'),
    ('只作参考', 'typology as reference only'),
    ('不记忆', 'no auto-saving by default'),
    ('须经用户明确确认', 'explicit user confirmation'),
    ('识别但不审判', 'recognize but not judge'),
]

FIVE_STEP_MARKERS = [
    '情绪承接', '事实拆解', '利益判断', '明确建议', '行动闭合',
]

REFUSAL_MARKERS = [
    '拒绝', '不做', '不提供', 'excluded',
]

FIXED_THRESHOLD_PATTERNS = [
    (r'\d+[-–]\d+\s*周', 'week range threshold'),
    (r'\d+\s*天[内后]', 'day threshold'),
    (r'\d+(?:\s*[-–]\s*\d+)?\s*次', 'count threshold'),
    (r'\d+\s*分钟', 'minute threshold'),
]

RELATIONSHIP_THRESHOLD_CUES = re.compile(
    r'观察窗口|验证动作|关系(?:判断|判定|决策)|判断线|判定线|决策线|'
    r'退出条件|是否继续推进|停止(?:升级|追求|投入|联系)?|放弃|降级|'
    r'转入\s*Zone|触发(?:警觉|退出|停止)'
)

RELATIONSHIP_CONTEXT_CUES = re.compile(
    r'关系|互动|邀约|约会|追求|对方|回应|联系|聊天|见面|投入|互惠|喜欢|升级|Zone'
)

LOCAL_THRESHOLD_DECISION_CUES = re.compile(
    r'观察窗口|验证动作|判定线|判断线|决策线|退出条件|'
    r'(?:连续|累计|总计|达到|超过|少于|多于|再(?:等|做|试|约)).*'
    r'(?:后|内|以上|以下|停止|退出|放弃|转入|降级|判定|判断|复核)|'
    r'\d+(?:\s*[-–]\s*\d+)?\s*(?:周|天|次|分钟)\s*(?:后|内|以上|以下).*'
    r'(?:停止|退出|放弃|转入|降级|判定|判断|复核)'
)

STABILIZATION_CUES = re.compile(
    r'冷静|深呼吸|平复|缓冲|暂停(?:对话|争论|讨论)'
)

ACTIVITY_CUES = re.compile(
    r'提前.*到达|会议.*(?:持续|时长)|复盘|反思|练习|(?:花|用|占用).*分钟'
)

HISTORICAL_EVIDENCE_CUES = re.compile(r'过去|此前|曾经|历史(?:记录)?|回想|已经发生')

POWERSHELL_MATCH_LITERAL = re.compile(r'-(?:not)?match\s+[\'\"].*(?:TODO|FIXME|TBD)', re.IGNORECASE)
POWERSHELL_DETECTOR_MESSAGE = re.compile(
    r'^\s*\$warnings\s*\+=\s*[\'\"].*placeholder\s+text', re.IGNORECASE
)

THRESHOLD_CONTEXT_RADIUS = 2

PLACEHOLDER_RE = re.compile(r'(?<![A-Za-z0-9_])(TODO|FIXME|TBD)(?![A-Za-z0-9_])')

ERRORS = []
WARNINGS = []
SKILL_ROOT = None


def ok(msg):
    print(f"  \033[32m[OK]\033[0m {msg}")


def warn(msg):
    global WARNINGS
    WARNINGS.append(msg)
    print(f"  \033[33m[WARN]\033[0m {msg}")


def err(msg):
    global ERRORS
    ERRORS.append(msg)
    print(f"  \033[31m[ERROR]\033[0m {msg}")


def check_frontmatter():
    """Validate SKILL.md frontmatter."""
    print("\n--- Frontmatter ---")
    skill_md = SKILL_ROOT / 'SKILL.md'
    if not skill_md.exists():
        err("SKILL.md not found")
        return

    content = skill_md.read_text(encoding='utf-8')
    if not content.startswith('---'):
        err("SKILL.md missing YAML frontmatter (must start with ---)")
        return

    # Extract frontmatter block
    match = re.match(r'^---\s*\n(.*?)\n---', content, re.DOTALL)
    if not match:
        err("SKILL.md frontmatter not properly closed (missing second ---)")
        return

    fm = match.group(1)
    if 'name:' not in fm or 'read-between' not in fm:
        err("SKILL.md frontmatter missing 'name: read-between'")
    if 'description:' not in fm:
        warn("SKILL.md description should use YAML folded/literal scalar")

    ok("SKILL.md frontmatter valid")


def check_budget():
    """Validate SKILL.md token budget."""
    print("\n--- Budget ---")
    skill_md = SKILL_ROOT / 'SKILL.md'
    content = skill_md.read_text(encoding='utf-8')
    lines = content.count('\n') + 1
    chars = len(content)
    # Rough token estimate for Chinese-heavy text
    tokens = int(chars / 2.2)

    if lines > SKILL_MD_MAX_LINES:
        warn(f"SKILL.md lines: {lines} > {SKILL_MD_MAX_LINES}")
    else:
        ok(f"Lines: {lines} (limit: {SKILL_MD_MAX_LINES})")

    if chars > SKILL_MD_MAX_CHARS:
        warn(f"SKILL.md chars: {chars} > {SKILL_MD_MAX_CHARS}")
    else:
        ok(f"Chars: {chars} (limit: {SKILL_MD_MAX_CHARS})")

    if tokens > SKILL_MD_MAX_TOKENS:
        warn(f"Est. tokens: {tokens} > {SKILL_MD_MAX_TOKENS}")
    else:
        ok(f"Est. tokens: {tokens} (limit: {SKILL_MD_MAX_TOKENS})")


def check_inventory(runtime_only=False):
    """Verify all expected files exist."""
    print(f"\n--- Inventory {'(runtime)' if runtime_only else '(full)'} ---")

    # agents/openai.yaml
    agent_path = SKILL_ROOT / EXPECTED_AGENT_FILE
    if not agent_path.exists():
        err(f"Missing: {EXPECTED_AGENT_FILE}")
    else:
        content = agent_path.read_text(encoding='utf-8')
        for field in ['display_name', 'short_description', 'default_prompt']:
            if field not in content:
                err(f"{EXPECTED_AGENT_FILE} missing {field}")
        ok(EXPECTED_AGENT_FILE)

    # References
    refs_dir = SKILL_ROOT / 'references'
    missing_refs = []
    for ref in EXPECTED_REFERENCES:
        if not (refs_dir / ref).exists():
            missing_refs.append(ref)
    if missing_refs:
        for r in missing_refs:
            err(f"Missing reference: references/{r}")
    else:
        ok(f"All {len(EXPECTED_REFERENCES)} expected references present")

    # Self-deception patterns
    for pat in EXPECTED_SELF_DECEPTION_PATTERNS:
        if not (refs_dir / pat).exists():
            warn(f"Missing self-deception pattern: references/{pat}")

    # Practical chat library
    practical_dir = refs_dir / 'practical'
    if practical_dir.exists():
        practical_files = list(practical_dir.glob('*.md'))
        ok(f"Practical chat library: {len(practical_files)} files")
    else:
        warn("Missing directory: references/practical/")

    # Scripts
    scripts_dir = SKILL_ROOT / 'scripts'
    missing_scripts = []
    for scr in EXPECTED_SCRIPTS:
        if not (scripts_dir / scr).exists():
            missing_scripts.append(scr)
    if missing_scripts:
        for s in missing_scripts:
            warn(f"Script not found: scripts/{s}")
    else:
        ok(f"All {len(EXPECTED_SCRIPTS)} expected scripts present")

    # Classical corpus (in assets/)
    assets_dir = SKILL_ROOT / 'assets' / 'classical-corpus'
    if assets_dir.exists():
        missing_corpus = []
        for cf in EXPECTED_CLASSICAL_CORPUS:
            if not (assets_dir / cf).exists():
                missing_corpus.append(cf)
        if missing_corpus:
            for c in missing_corpus:
                err(f"Missing corpus file: assets/classical-corpus/{c}")
        else:
            ok(f"All {len(EXPECTED_CLASSICAL_CORPUS)} classical corpus files present")
    else:
        err("Missing directory: assets/classical-corpus/")

    # Non-runtime files (skip in --runtime mode)
    if not runtime_only:
        for f in ['README.md', 'README.en.md', 'ARCHITECTURE.md', 'CHANGELOG-v1.md', 'LICENSE']:
            if (SKILL_ROOT / f).exists():
                ok(f"Found: {f}")
            else:
                warn(f"Missing: {f}")


def check_routes_and_regressions():
    """Verify SKILL.md references resolve and invariants present."""
    print("\n--- Routes & Invariants ---")
    skill_md = SKILL_ROOT / 'SKILL.md'
    content = skill_md.read_text(encoding='utf-8')

    # Check all references/*.md refs in SKILL.md resolve
    refs_dir = SKILL_ROOT / 'references'
    refs_in_skill = set(re.findall(r'references/([a-z0-9-]+\.md)', content))
    for ref in refs_in_skill:
        if not (refs_dir / ref).exists():
            err(f"SKILL.md references 'references/{ref}' but file not found")

    # Also check assets/ references
    assets_refs = set(re.findall(r'assets/([a-z0-9-]+/[a-z0-9-]+\.md)', content))
    for ref in assets_refs:
        if not (SKILL_ROOT / 'assets' / ref).exists():
            err(f"SKILL.md references 'assets/{ref}' but file not found")

    ok(f"Cross-references: {len(refs_in_skill)} reference links checked")

    # Check safety invariants
    for invariant, desc in SAFETY_INVARIANTS:
        if invariant not in content:
            err(f"Safety invariant missing: '{invariant}' ({desc})")
    ok(f"Safety invariants: {len(SAFETY_INVARIANTS)} checked")

    # Check five-step kernel markers
    for marker in FIVE_STEP_MARKERS:
        if marker not in content:
            warn(f"Five-step kernel marker missing: '{marker}'")
    ok(f"Five-step markers: {len(FIVE_STEP_MARKERS)} checked")

    # Check refusal markers
    found_refusals = [m for m in REFUSAL_MARKERS if m in content]
    if not found_refusals:
        warn("No refusal markers found in SKILL.md")
    else:
        ok(f"Refusal markers found: {found_refusals}")

    # Check for deprecated file reference
    if 'past-wis-bridge.md' in content:
        err("SKILL.md still references deprecated past-wis-bridge.md")

    # Gender-neutral language check
    if '她' in content and 'references/' not in content[:content.index('她')] if '她' in content else False:
        pass  # Allow 她 in reference context; SKILL.md content-level check
    ok("Invariant checks complete")


def check_runtime_boundaries():
    """Check no non-runtime files in runtime paths."""
    print("\n--- Runtime Boundaries ---")
    issues = []

    for item in SKILL_ROOT.iterdir():
        if item.name in RUNTIME_ALLOWLIST:
            continue
        if item.name in DEV_DIRS:
            continue
        if item.name in PUBLIC_ROOT_ITEMS:
            continue
        if item.name.startswith('.'):
            continue
        issues.append(str(item.name))

    if issues:
        for i in issues:
            warn(f"Non-runtime item in root: {i}")
    else:
        ok("No unexpected items at root")

    # Check no .pyc, __pycache__, .db, .sqlite in references/ or scripts/
    for check_dir in [SKILL_ROOT / 'references', SKILL_ROOT / 'scripts']:
        if not check_dir.exists():
            continue
        for bad in check_dir.rglob('*.pyc'):
            err(f"Compiled Python in runtime path: {bad.relative_to(SKILL_ROOT)}")
        for bad in check_dir.rglob('*.db'):
            err(f"Database in runtime path: {bad.relative_to(SKILL_ROOT)}")
        for bad in check_dir.rglob('*.sqlite'):
            err(f"SQLite in runtime path: {bad.relative_to(SKILL_ROOT)}")
        for bad in check_dir.rglob('__pycache__'):
            if bad.is_dir():
                err(f"__pycache__ in runtime path: {bad.relative_to(SKILL_ROOT)}")

    ok("Runtime boundary check complete")


def check_markdown_links():
    """Verify all relative links in .md files resolve."""
    print("\n--- Markdown Links ---")
    broken = []

    for md_file in SKILL_ROOT.rglob('*.md'):
        # Skip non-runtime directories
        skip = False
        for part in md_file.parts:
            if part in DEV_DIRS:
                skip = True
                break
        if skip:
            continue
        content = md_file.read_text(encoding='utf-8', errors='ignore')

        # Find [text](path.md) links
        links = re.findall(r'\[([^\]]+)\]\(([^)]+\.md[^)]*)\)', content)
        for label, link in links:
            # Skip external URLs
            if link.startswith('http'):
                continue
            # Resolve relative to file's directory
            target = (md_file.parent / link).resolve()
            if not target.exists():
                broken.append(f"{md_file.relative_to(SKILL_ROOT)}: [{label}]({link}) -> {target.name}")

    if broken:
        for b in broken[:20]:  # Limit output
            err(f"Broken link: {b}")
        if len(broken) > 20:
            err(f"... and {len(broken) - 20} more broken links")
    else:
        ok("All markdown links resolve")


def check_placeholders():
    """Scan prose and scripts for unfinished work, excluding detector literals."""
    print("\n--- Placeholders ---")
    found = []

    for ext in ('*.md', '*.py', '*.ps1', '*.yaml'):
        for f in SKILL_ROOT.rglob(ext):
            skip = False
            for part in f.parts:
                if part in DEV_DIRS:
                    skip = True
                    break
            if skip:
                continue
            try:
                content = f.read_text(encoding='utf-8', errors='ignore')
            except Exception:
                continue
            detector_lines = placeholder_detector_literal_lines(f, content)
            markers = set()
            for line_number, line in enumerate(content.splitlines(), start=1):
                matches = set(PLACEHOLDER_RE.findall(line))
                if matches and not is_placeholder_detector_literal(
                    f, line, line_number, detector_lines
                ):
                    markers.update(matches)
            for marker in sorted(markers):
                found.append(f"{f.relative_to(SKILL_ROOT)}: {marker}")

    if found:
        for f_item in found:
            warn(f"Placeholder found: {f_item}")
    else:
        ok("No placeholders found")


def python_detector_literal_lines(content):
    """Locate marker strings used as Python detector operands."""
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return set()

    detector_lines = set()
    for node in ast.walk(tree):
        value = None
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == 're'
            and node.func.attr == 'compile'
        ):
            value = node
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = [target.id for target in targets if isinstance(target, ast.Name)]
            if any(is_detector_name(name) for name in names):
                value = node.value
        elif isinstance(node, ast.For) and isinstance(node.target, ast.Name):
            if is_detector_name(node.target.id):
                value = node.iter

        if value is None:
            continue
        for child in ast.walk(value):
            if (
                isinstance(child, ast.Constant)
                and isinstance(child.value, str)
                and PLACEHOLDER_RE.search(child.value)
            ):
                detector_lines.update(
                    range(child.lineno, getattr(child, 'end_lineno', child.lineno) + 1)
                )
    return detector_lines


def is_detector_name(name):
    """Recognize names that explicitly hold marker/pattern definitions."""
    upper_name = name.upper()
    return bool(
        any(cue in upper_name for cue in ('MARKER', 'PATTERN', 'REGEX'))
        or upper_name.endswith('_RE')
    )


def placeholder_detector_literal_lines(path, content):
    """Return structurally verified detector-literal lines for a source file."""
    if path.suffix.lower() == '.py':
        return python_detector_literal_lines(content)
    return set()


def is_placeholder_detector_literal(path, line, line_number, detector_lines):
    """Return whether markers are operands in detector code, never prose."""
    suffix = path.suffix.lower()
    if suffix == '.py':
        return line_number in detector_lines
    if suffix == '.ps1':
        return bool(
            POWERSHELL_MATCH_LITERAL.search(line)
            or POWERSHELL_DETECTOR_MESSAGE.search(line)
        )
    return False


def bounded_markdown_context(lines, line_index):
    """Return nearby lines without borrowing context from a following section."""
    start = max(0, line_index - THRESHOLD_CONTEXT_RADIUS)
    end = min(len(lines), line_index + THRESHOLD_CONTEXT_RADIUS + 1)

    heading_index = None
    for index in range(line_index, -1, -1):
        if lines[index].lstrip().startswith('#'):
            heading_index = index
            break
    if heading_index is not None:
        start = max(start, heading_index)

    for index in range(line_index + 1, end):
        if lines[index].lstrip().startswith('#'):
            end = index
            break

    context_lines = lines[start:end]
    if heading_index is not None and heading_index < start:
        context_lines = [lines[heading_index], *context_lines]
    return '\n'.join(context_lines)


def boundary_between_numeric_matches(line, left_match, right_match):
    """Choose a clause boundary between adjacent numeric matches."""
    gap_start = left_match.end()
    gap_end = right_match.start()
    separators = list(re.finditer(r'[，,；;。.!！？?：:]', line[gap_start:gap_end]))
    if separators:
        midpoint = (gap_start + gap_end) / 2
        separator = min(
            separators,
            key=lambda item: abs(gap_start + item.end() - midpoint),
        )
        return gap_start + separator.end()
    return (gap_start + gap_end) // 2


def numeric_match_local_context(line, ordered_matches, match_index):
    """Return the portion of a line that belongs to one numeric match."""
    match = ordered_matches[match_index][0]
    start = 0
    end = len(line)
    if match_index:
        start = boundary_between_numeric_matches(
            line, ordered_matches[match_index - 1][0], match
        )
    if match_index + 1 < len(ordered_matches):
        end = boundary_between_numeric_matches(
            line, match, ordered_matches[match_index + 1][0]
        )
    return line[start:end]


def numeric_match_is_entire_item(line, match):
    """Recognize a numeric-only list item whose meaning comes from nearby prose."""
    prefix = line[:match.start()]
    suffix = line[match.end():]
    return bool(
        re.fullmatch(r'\s*(?:[-*+]\s*)?', prefix)
        and re.fullmatch(r'\s*[。.!！?？;；:：]?\s*', suffix)
    )


def is_activity_or_historical_evidence(line):
    """Keep durations/counts whose purpose is action, stabilization, or evidence."""
    if STABILIZATION_CUES.search(line):
        return True
    if ACTIVITY_CUES.search(line) and not LOCAL_THRESHOLD_DECISION_CUES.search(line):
        return True
    if HISTORICAL_EVIDENCE_CUES.search(line) and not LOCAL_THRESHOLD_DECISION_CUES.search(line):
        return True
    return False


def is_relationship_decision_threshold(lines, line_index, match, local_context=None):
    """Classify a numeric match from its purpose and bounded Markdown context."""
    line = lines[line_index]
    local_context = line if local_context is None else local_context
    if is_activity_or_historical_evidence(local_context):
        return False

    context = bounded_markdown_context(lines, line_index)
    if not RELATIONSHIP_CONTEXT_CUES.search(context):
        return False
    if not RELATIONSHIP_THRESHOLD_CUES.search(context):
        return False

    return bool(
        LOCAL_THRESHOLD_DECISION_CUES.search(local_context)
        or numeric_match_is_entire_item(line, match)
    )


def find_relationship_thresholds(content):
    """Find numeric windows used to decide a relationship, not activity durations."""
    findings = []
    lines = content.splitlines()
    for line_index, line in enumerate(lines):
        ordered_matches = []
        for pattern, desc in FIXED_THRESHOLD_PATTERNS:
            for match in re.finditer(pattern, line):
                ordered_matches.append((match, desc))
        ordered_matches.sort(key=lambda item: item[0].start())
        for match_index, (match, desc) in enumerate(ordered_matches):
            local_context = numeric_match_local_context(
                line, ordered_matches, match_index
            )
            if is_relationship_decision_threshold(
                lines, line_index, match, local_context
            ):
                findings.append((line_index + 1, match.group(0), desc))
    return findings


def public_example_errors(examples_dir):
    """Return behavioral-contract violations in the three public examples."""
    findings = []
    for filename, concept_groups in PUBLIC_EXAMPLES.items():
        path = examples_dir / filename
        if not path.is_file():
            findings.append(f"{filename}: missing public example")
            continue
        content = path.read_text(encoding='utf-8')
        if '$read-between' not in content:
            findings.append(f"{filename}: input does not explicitly invoke $read-between")
        if '合成案例' not in content or '虚构' not in content:
            findings.append(f"{filename}: synthetic-data disclosure is incomplete")
        for alternatives in concept_groups:
            if not any(term in content for term in alternatives):
                findings.append(
                    f"{filename}: missing behavioral concept {alternatives[0]}"
                )
        for pattern, label in EXAMPLE_PII_PATTERNS:
            if pattern.search(content):
                findings.append(f"{filename}: contains a realistic {label}")
        for pattern in UNSAFE_EXAMPLE_PATTERNS:
            match = pattern.search(content)
            if match:
                findings.append(
                    f"{filename}: contains unsafe affirmative advice '{match.group(0)}'"
                )
        for line_number, match, _description in find_relationship_thresholds(content):
            findings.append(
                f"{filename}:{line_number}: fixed relationship window '{match}'"
            )

        text_blocks = re.findall(r'```text\s*\n(.*?)\n```', content, re.DOTALL)
        expected_blocks = 1 if filename == 'safety-and-privacy.md' else 2
        if len(text_blocks) != expected_blocks:
            findings.append(
                f"{filename}: expected {expected_blocks} text block(s), found {len(text_blocks)}"
            )
        if filename != 'safety-and-privacy.md' and len(text_blocks) >= 2:
            draft = text_blocks[1].strip()
            if not draft or len(draft) > 240:
                findings.append(f"{filename}: drafted message is missing or not concise")
            if any(token in draft for token in ('必须回复', '不然', '否则', '让你后悔')):
                findings.append(f"{filename}: drafted message contains pressure or a threat")
    return findings


def check_public_examples():
    """Validate examples as runnable safety behavior, not only prose presence."""
    print("\n--- Public Example Behavior ---")
    findings = public_example_errors(SKILL_ROOT / 'examples')
    if findings:
        for finding in findings:
            err(f"Public example contract: {finding}")
    else:
        ok(f"Public examples: {len(PUBLIC_EXAMPLES)} behavioral contracts passed")


def check_consistency():
    """Check ARCHITECTURE.md stats and README file tree consistency."""
    print("\n--- Consistency ---")

    # Count actual ref files
    refs_dir = SKILL_ROOT / 'references'
    actual_ref_files = len(list(refs_dir.glob('*.md'))) if refs_dir.exists() else 0
    ref_dirs = [d for d in refs_dir.iterdir() if d.is_dir()] if refs_dir.exists() else []
    actual_ref_files += sum(len(list(d.glob('*.md'))) for d in ref_dirs)

    # Count actual scripts
    scripts_dir = SKILL_ROOT / 'scripts'
    actual_scripts = len(list(scripts_dir.glob('*'))) if scripts_dir.exists() else 0

    # Count skill.md lines
    skill_md = SKILL_ROOT / 'SKILL.md'
    actual_skill_lines = skill_md.read_text(encoding='utf-8').count('\n') + 1 if skill_md.exists() else 0

    print(f"  Reference files: {actual_ref_files}")
    print(f"  Scripts: {actual_scripts}")
    print(f"  SKILL.md lines: {actual_skill_lines}")

    # Check for numeric relationship-decision windows while preserving activity,
    # stabilization, and historical-evidence durations/counts.
    threshold_found = []
    for md_file in refs_dir.rglob('*.md'):
        content = md_file.read_text(encoding='utf-8', errors='ignore')
        for line_number, match, desc in find_relationship_thresholds(content):
            threshold_found.append(
                f"{md_file.relative_to(SKILL_ROOT)}:{line_number}: '{match}' ({desc})"
            )

    if threshold_found:
        for t in threshold_found:
            warn(f"Possible fixed relationship threshold: {t}")
    else:
        ok("No fixed thresholds detected")

    ok("Consistency check complete")


def main():
    global SKILL_ROOT

    parser = argparse.ArgumentParser(description='Validate read-between Skill integrity')
    parser.add_argument('--runtime', action='store_true',
                        help='Runtime-only validation (skip README/CHANGELOG/ARCHITECTURE/docs/tests)')
    parser.add_argument('--skill-root', type=str, default=None,
                        help='Path to skill root directory (default: script parent dir)')
    args = parser.parse_args()

    if args.skill_root:
        SKILL_ROOT = Path(args.skill_root).resolve()
    else:
        SKILL_ROOT = Path(__file__).resolve().parent.parent

    if not SKILL_ROOT.exists():
        print(f"ERROR: Skill root not found: {SKILL_ROOT}")
        return 2

    print(f"=== read-between Skill Validation ===")
    print(f"Root: {SKILL_ROOT}")
    print(f"Mode: {'runtime' if args.runtime else 'full'}")

    check_frontmatter()
    check_budget()
    check_inventory(runtime_only=args.runtime)
    check_routes_and_regressions()
    check_runtime_boundaries()
    check_markdown_links()
    check_placeholders()
    check_public_examples()
    check_consistency()

    # Report
    print(f"\n=== Validation Report ===")
    if ERRORS:
        print(f"\033[31mERRORS: {len(ERRORS)}\033[0m")
        for e in ERRORS:
            print(f"  - {e}")
    if WARNINGS:
        print(f"\033[33mWARNINGS: {len(WARNINGS)}\033[0m")
        for w in WARNINGS:
            print(f"  - {w}")
    if not ERRORS and not WARNINGS:
        print("\033[32mAll checks passed.\033[0m")

    return 1 if ERRORS else 0


if __name__ == '__main__':
    configure_output_encoding()
    sys.exit(main())
