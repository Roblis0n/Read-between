# Contributing to Read Between

Contributions should make relationship guidance clearer, safer, more evidence-aware, or easier to verify.

## Before opening a pull request

1. Use a synthetic case. Never commit raw private chats, real names, addresses, contact details, intimate media, credentials, or memory databases.
2. Preserve the five-step kernel: emotional acknowledgement, facts/interpretations/unknowns, user-interest judgment, a clear recommendation with costs, and one event-bound next action.
3. Preserve safety routing, consent, privacy, uncertainty labels, and the user's ability to exit.
4. Add a real behavior regression test for validator or runtime changes.
5. Run:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File scripts/validate_contract.ps1
   python -X utf8 scripts/validate_skill.py
   python -X utf8 scripts/validate_skill.py --runtime
   python -X utf8 -m unittest discover -s scripts/tests -p "test_*.py" -v
   ```

## Review checklist

- Facts, interpretations, and unknowns remain visibly distinct.
- Relationship decisions use observable events and stop conditions, not universal day or attempt quotas.
- Drafted messages serve one honest purpose and preserve refusal space.
- High-risk situations override ordinary dating strategy.
- No personal data, copyrighted chat dump, manipulation tactic, personality diagnosis, or fabricated precision was added.
