# Contributing to Code Cleaner

Thanks for helping! Bug reports, false-positive/false-negative reports, new rules, new languages and
documentation fixes are all welcome. By taking part you agree to follow the
[Code of Conduct](CODE_OF_CONDUCT.md).

## Where to start

- Issues labeled [`good first issue`](https://github.com/ZodiacDog/Code-Cleaner/labels/good%20first%20issue)
  are small and well scoped; [`help wanted`](https://github.com/ZodiacDog/Code-Cleaner/labels/help%20wanted)
  issues are bigger pieces of the [roadmap](README.md#roadmap). Comment on an issue before starting so
  work is not duplicated.
- Questions and ideas go to [Discussions](https://github.com/ZodiacDog/Code-Cleaner/discussions).

## Reporting

- **Bugs:** open an issue with the bug template. **False positives and missed findings:** use the
  "False positive or missed finding" form. Include the
  smallest input that shows the problem, the command you ran, and `code-cleaner version` output.
- **Security vulnerabilities in Code Cleaner itself:** do not open an issue; see [SECURITY.md](SECURITY.md).
- **Ideas:** open an issue with the feature template before writing a large change.

## Development setup

```bash
git clone https://github.com/ZodiacDog/Code-Cleaner.git
cd Code-Cleaner
python -m venv .venv && . .venv/bin/activate
pip install -e ".[all]"
```

Python 3.10 is the oldest supported version; do not use syntax or stdlib features newer than 3.10
(for example `match`, `X | Y` type unions at runtime, or `tomllib` without a fallback).

## Running the tests

```bash
python -m unittest discover -s tests -t .          # unit, v1.2 and repository tests
python tests/test_all_languages.py                 # smoke test, all languages
python tests/stress_test_suite.py                  # 240 robustness checks (about 30 s)
CODE_CLEANER_NO_TREESITTER=1 python -m unittest tests.test_v12   # fallback path
code-cleaner analyze code_cleaner scripts --fail-on critical    # self-analysis gate used by CI
```

Run the unit tests both with and without the extras when you touch a parser path
(`pip install .` in a second virtualenv gives the stdlib-only setup). CI runs Python 3.10-3.13, each
with a bare and an `[all]` install.

## Making changes

- **Every new rule needs an explicit `rule_id`**, a severity that follows the policy below, a
  suggestion, a CWE for security rules, and a test (a positive and, where false positives are
  plausible, a negative case).
- After adding or changing rules, run `python scripts/gen_rules_doc.py` and commit the updated
  `docs/rules.md`. `tests/test_repo.py` fails when it is stale.
- Severity policy: CRITICAL only for exploitable flaws anchored to a real dangerous call or a tainted
  flow; opinion/style rules are INFO and off by default; pattern-only matches stay below CRITICAL.
- Keep analysis linear in file size. Avoid nested unbounded regex quantifiers; add an edge input to the
  tests if you touch a hot path.
- Keep the core free of third-party dependencies. New parsers go into an optional extra, with a fallback.
- Keep the public API backward compatible (`CodeCleaner`, `analyze`, `analyze_file`, `detect_language`,
  `Issue`, `AnalysisResult`, scores and grades).
- Update `CHANGELOG.md` under an "Unreleased" heading, and the docs if behaviour changes. Only quote
  numbers from real runs.

See [docs/architecture.md](docs/architecture.md) and [docs/adding-a-language.md](docs/adding-a-language.md).

## File headers

Existing source files start with a header naming the author(s). Keep those headers as they are. New
files carry the project name line only, for example:

```python
"""
Short description of the module.
ML Innovations - M. L. McKnight
"""
```

Do not copy personal contact details into new files.

## Pull requests

1. Fork, create a branch, make focused commits.
2. Make sure the tests pass locally and CI is green.
3. Fill in the pull-request template.

## License

Code Cleaner is licensed under the [Apache License 2.0](LICENSE). By submitting a contribution you agree
that it is licensed under the same terms (section 5 of the license). Keep the [NOTICE](NOTICE) file intact.
