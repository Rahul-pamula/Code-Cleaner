## What and why

<!-- What does this change, and why? Link the issue: Fixes #123 -->

## Type

- [ ] Bug fix / false-positive fix
- [ ] New rule or language
- [ ] Fix loop / output / CLI
- [ ] Docs only
- [ ] Other:

## Checklist

- [ ] `python -m unittest discover -s tests -t .` passes (with and without `[all]` if a parser path changed)
- [ ] `python tests/test_all_languages.py` and, for analyzer changes, `python tests/stress_test_suite.py` pass
- [ ] New or changed rules have an explicit `rule_id`, a test, and `docs/rules.md` is regenerated (`python scripts/gen_rules_doc.py`)
- [ ] Public API stays backward compatible
- [ ] `CHANGELOG.md` updated (under "Unreleased")
- [ ] Docs updated; any numbers come from real runs
- [ ] I agree that my contribution is licensed under the Apache License 2.0
