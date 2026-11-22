# Adding a language

A language needs a parser, an analyzer, and three registrations. tree-sitter support and taint
tracking are optional extras on top.

## 1. Register the language

`code_cleaner/core/base.py`:

```python
class Language(Enum):
    ...
    KOTLIN = "kotlin"

EXTENSION_MAP = {
    ...
    '.kt': Language.KOTLIN, '.kts': Language.KOTLIN,
}
```

The CLI `--language` choices come from the enum automatically. Also add it to `.pre-commit-hooks.yaml`
`types_or` if pre-commit knows the type.

## 2. Parser (`code_cleaner/languages/kotlin_parser.py`)

Subclass `LanguageParser` and implement:

- `parse(code) -> tree` — any structure your analyzer understands. Pattern-based languages return a
  dict with the original and stripped text (see `core/textutils.py` for comment/string stripping and
  `core/cfamily.py` for brace matching).
- `get_functions(tree) -> list[dict]` with at least `name`, `line`, `end_line`, `params`, `complexity`.
- `get_classes(tree) -> list[dict]`.

It must never raise on bad input; return what you can.

## 3. Analyzer (`code_cleaner/languages/kotlin_analyzer.py`)

Subclass `LanguageAnalyzer` and implement the five tiers. Each returns a list of `Issue`:

```python
class KotlinAnalyzer(LanguageAnalyzer):
    LINE_COMMENT_PREFIXES = ('//',)
    TS_LANG = None                      # or 'kotlin' with step 5

    def __init__(self, config=None):
        super().__init__(Language.KOTLIN, KotlinParser(), config)

    def analyze_syntax(self, code, tree): ...
    def analyze_logic(self, code, tree): ...
    def analyze_performance(self, code, tree): ...
    def analyze_security(self, code, tree):
        return [Issue(severity=IssueSeverity.HIGH, category=IssueCategory.SECURITY, line=n,
                      message="Command execution with dynamic input", cwe_id='CWE-78',
                      suggestion="Pass a fixed argument list", rule_id='kt-command-exec')
                for n, line in ...]
    def analyze_architecture(self, code, tree): ...
```

Guidelines:
- Give new rules an explicit `rule_id` (lower-case, `-`-separated, language prefix).
- Opinion rules: INFO, only when `self.config.style_enabled('kt-rule-id')` is true.
- Pattern-only matches stay below CRITICAL unless anchored to a dangerous call.
- Keep everything linear in file size; bound regexes (no nested unbounded quantifiers).

## 4. Register the analyzer

`code_cleaner/code_cleaner.py`: import it and add `Language.KOTLIN: KotlinAnalyzer` to `_ANALYZERS`.
The AI-mistake checks (`core/ai_checks.py`: placeholders, TODOs, secrets, debug output) then run
automatically through `text_checks`.

## 5. Optional: tree-sitter

1. Add the grammar wheel to the `treesitter` extra in `pyproject.toml` and to `GRAMMAR_MODULES` in
   `core/treesitter.py`.
2. Set `TS_LANG = 'kotlin'` (and `TS_ATTACH = True` if your parser should receive the tree as
   `tree['ts']`) on the analyzer, and add the language to `TS_LANGS` in `core/postprocess.py`.
3. Describe the language for the engine with a `LangSpec` in `core/ts_specs.py` (function, decision,
   call, assignment, identifier and literal node types; sources, sanitizers and sinks) and add it to
   `SPECS`. Add a `REPLACED` regex for the pattern-based messages the AST rules supersede.

The engine then provides function spans, complexity, syntax errors and taint tracking.

## 6. Optional: fallback taint

Add an entry to `CONFIG` in `core/taint_fallback.py` (source, sanitizer and sink regexes) so taint
tracking also works without tree-sitter.

## 7. Tests and docs

- Add a clean and a known-bad sample to `CLEAN` / `BAD` in `tests/test_code_cleaner.py`, and a sample to
  `tests/test_all_languages.py`.
- Add tree-sitter and taint cases to `tests/test_v12.py`, skipped when the grammar is missing.
- Run `python scripts/gen_rules_doc.py` to regenerate `docs/rules.md` (`tests/test_repo.py` fails if it
  is stale), and update the languages table in `README.md`.
