# Read Between GitHub Productization Design

## Objective

Make Read Between a trustworthy, bilingual, privacy-aware Codex relationship
skill that installs cleanly, invokes predictably, demonstrates safe behavior,
and maintains a green cross-platform CI signal.

## Approved scope

- Fix the confirmed Windows `cp1252` `UnicodeEncodeError` at its source and in
  CI, with a regression test that reproduces the original failure.
- Remove validator self-noise and reconcile fixed-window guidance with the
  advertised event-bound observation contract.
- Synchronize version `4.2.0`, the 24-file practical-library count (23 scenario guides plus one ethical-use guide), changelog, both READMEs, and UI
  metadata.
- Add exact install and `$read-between` invocation instructions.
- Add synthetic, privacy-safe examples for ambiguous signals, boundaries, and
  safety escalation.
- Add complete community-health files, plugin packaging, icons, social
  preview, repository metadata, Topics, Discussions, tag, and release.

## Safety and privacy boundaries

The productization pass must not turn the project into a claim of therapy,
diagnosis, mind-reading, prediction, or manipulation. Examples must be
synthetic, contain no real identifiers, distinguish observation from
inference, and show how safety triage overrides ordinary dating advice.
Structured memory stays opt-in, local, inspectable, revocable, and deletable.

## Architecture decisions

- Repair output encoding inside `validate_skill.py`; workflow UTF-8 settings
  are defense in depth, not the only fix.
- Test the validator as a subprocess under forced `cp1252`, because the bug is
  process-boundary behavior rather than an internal constant.
- Keep the repository root as the canonical skill/plugin root.
- Keep Chinese as the default README and English as a complete concise entry.
- Preserve useful duration guidance only where it describes an activity or
  safety stabilization; relationship judgments use observable events and stop
  conditions instead of calendar-only thresholds.

## Visual direction

Use a warm charcoal background, a clean two-line conversation motif, and one
clear gap transformed into a path forward. Coral and soft amber carry warmth;
teal marks boundaries and safety. No hearts-as-decoration, stock couples,
small copy, or clinical imagery.

## Acceptance criteria

- The new encoding regression test fails before the fix and passes after it.
- Runtime/full validation, PowerShell contract validation, memory lifecycle,
  and all unit tests pass on Windows locally and in GitHub Actions.
- Validator output contains no false placeholder-detector self-warning.
- README versions and guide counts are consistent everywhere.
- Exact installation and `$read-between` prompts work from documented paths.
- Three synthetic examples demonstrate evidence, boundaries, privacy, and
  safety behavior without personal data.
- Skill/plugin validation, links, metadata, social preview, tag, and release
  all verify successfully.

## Baseline evidence

On 2026-08-13, UTF-8 runtime/full validators, the PowerShell contract, and the
memory init/status/destroy lifecycle passed. The validator emitted 13 warnings.
The public Windows workflow failure was reproduced as a `UnicodeEncodeError`
when the Python process printed Chinese refusal markers through `cp1252`.
