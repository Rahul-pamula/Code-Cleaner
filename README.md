# Code Cleaner

**ML Innovations - M. L. McKnight**  
ml.innovations.research.lab@gmail.com | 662-295-2269  
Pheba, Mississippi  
v1.0 January 16, 2026 · v1.1 fix release · v1.2 November 2026

[![CI](https://github.com/YOUR-GITHUB-USER/code-cleaner/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR-GITHUB-USER/code-cleaner/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
![Python 3.10-3.13](https://img.shields.io/badge/python-3.10--3.13-blue.svg)
![SARIF 2.1.0](https://img.shields.io/badge/output-SARIF_2.1.0-green.svg)

> Code Cleaner was developed and created by ML Innovations Research Lab with the intention of eliminating the woes associated with garbage code.

Code Cleaner is a static analyzer for 10 languages (Python, JavaScript, Java, C#, C++, SQL, Go, Ruby,
Rust, HTML). It finds security holes, logic and performance problems, and the typical mistakes of
AI-generated code. Each finding has a line, a severity, a stable rule id and a suggested fix. Every
file gets a size-adjusted **quality score** (0-100) and a **security grade** (A-F). It can write
SARIF for GitHub code scanning, gate a CI build, and drive an LLM in a loop until the code passes.

The core has **no third-party dependencies**. Real parsers (tree-sitter, esprima, javalang) are
optional extras and add precision when they are installed.

## Why

Linters check style, and big SAST suites are heavy to set up for small projects. A lot of code is now
written or pasted from LLMs, and it fails in its own ways: imports of packages that don't exist,
`# your code here` placeholders, leaked API keys, user input passed straight to `os.system`.
Code Cleaner targets that gap. It installs with `pip`, runs offline, covers 10 languages with one
command, and gives LLMs machine-readable feedback so they can fix their own output.

## Features

- **5-tier analysis** for every language: syntax, logic, performance, security, architecture.
- **Taint tracking**: follows untrusted input (request data, stdin, handler parameters, environment,
  argv, files) through assignments to dangerous sinks (shell, eval, SQL, deserialization, templates,
  file paths, HTML, outgoing URLs, redirects). Tainted flows are CRITICAL/HIGH and come with a
  source→sink trace. See [docs/taint-tracking.md](docs/taint-tracking.md).
- **AI-mistake checks**: hallucinated imports and APIs, placeholders and stubs, TODOs, hardcoded secrets
  and tokens, unused functions, unreachable code, leftover debug output.
- **tree-sitter** (optional) for C#, C++, Go, Ruby, Rust and SQL, with pattern-based analyzers as fallback.
- **AI fix loop**: `code-cleaner fix` sends findings to any OpenAI-compatible LLM (or an offline mock),
  re-analyzes the answer and repeats until a score threshold is met. See [docs/fix-loop.md](docs/fix-loop.md).
- **Output**: text, JSON and SARIF 2.1.0 (validated against the OASIS schema). Exit codes for CI gates.
- **Integrations**: GitHub Action, pre-commit hook, code-scanning workflow. See [docs/integrations.md](docs/integrations.md).
- **Stable rule ids** for every finding; all of them are listed in [docs/rules.md](docs/rules.md).

## Install (from a clone)

Python 3.10 or newer.

```bash
git clone https://github.com/YOUR-GITHUB-USER/code-cleaner.git
cd code-cleaner
python -m venv .venv && . .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install .                  # core only, standard library
pip install ".[all]"           # + tree-sitter grammars, esprima, javalang
pip install -e ".[all]"        # editable install for development
code-cleaner version           # shows which optional components were found
```

Extras: `[treesitter]` tree-sitter + 7 grammars · `[js]` esprima · `[java]` javalang ·
`[llm]` (no dependencies; the LLM client uses the standard library) · `[all]` everything.

On Python 3.9 the `[treesitter]` extra installs older grammar releases that work with tree-sitter 0.23
(the newest grammars need Python 3.10+). `code-cleaner version` lists any installed grammar it cannot use.

Without installing: run `python -m code_cleaner ...` from the repository root.

## Quickstart

```bash
code-cleaner analyze app.py src/                     # text report; folders are walked recursively
code-cleaner analyze src/ --format json -o report.json
code-cleaner analyze src/ --format sarif -o results.sarif
code-cleaner analyze . --exclude 'tests/*' --exclude 'vendor/*'
code-cleaner fix examples/fixdemo/app.py --provider mock -o fixed.py    # offline demo of the fix loop
```

Example (a real run on `examples/fixdemo/app.py`, a deliberately vulnerable Flask app, abbreviated):

```
$ code-cleaner analyze examples/fixdemo/app.py
```

```
examples/fixdemo/app.py [python] quality 21.2/100, security F (0), 10 issue(s)
      8  HIGH     security/hardcoded-token           Hardcoded token
     17  CRITICAL taint-sql-injection                Potential SQL injection - query built from dynamic string [tainted input: HTTP request data on line 14]
     26  CRITICAL taint-code-injection               Dangerous use of eval() [tainted input: HTTP request data on line 24]
     33  CRITICAL taint-command-injection            OS command execution (os.system) [tainted input: HTTP request data on line 32]
     41  HIGH     taint-deserialization              Unsafe YAML loading [tainted input: file contents on line 39]
     42  MEDIUM   logic/bare-clause-catches-all-exceptions Bare 'except' clause catches all exceptions
     ...  (plus 4 LOW: a debug print, a TODO, and flask/yaml not declared as dependencies)
```

### Fix loop

```
$ code-cleaner fix examples/fixdemo/app.py --provider mock --mock-fixes-per-call 2 --max-iterations 5 -o fixed.py
iteration 0: quality 21.2, security F (0), 10 issue(s), 5 blocking
iteration 1: quality 41.3, security F (40), 8 issue(s), 3 blocking
iteration 2: quality 68.2, security B (85), 6 issue(s), 1 blocking
iteration 3: quality 87.5, security A (100), 4 issue(s), 0 blocking
iteration 4: quality 93.6, security A (100), 2 issue(s), 0 blocking - PASS
stopped: passed; score history [21.2, 41.3, 68.2, 87.5, 93.6]; best iteration 4
```

The mock provider is offline and deterministic (it is what the tests use). For a real model:

```bash
export CODE_CLEANER_LLM_API_KEY=...            # or OPENAI_API_KEY; never stored anywhere
code-cleaner fix app.py --model gpt-4o-mini --max-iterations 3 --min-score 90 -o app_fixed.py --report fix.json
code-cleaner fix app.py --base-url http://localhost:11434/v1 --model qwen2.5-coder   # local Ollama
```

Any OpenAI-compatible `/chat/completions` endpoint works (OpenAI, xAI, Groq, Ollama, LM Studio, vLLM).
`fix` sends the whole file to that endpoint, so use a local model for code you may not share.
The input file is only overwritten with `--in-place`. Details: [docs/fix-loop.md](docs/fix-loop.md).

## JSON and SARIF

`--format json` writes `{"tool", "version", "files": [{"file", "language", "quality_score",
"security_grade", "security_score", "issue_counts", "metrics", "issues": [...]}], ...}`. Each issue has
`rule_id`, `severity`, `category`, `line`, `column`, `message`, `cwe`, `suggestion`, `code` and, for taint
findings, a `trace` of source→sink steps.

`--format sarif` writes SARIF 2.1.0: one run with rule metadata (`security-severity` for GitHub),
results with relative paths, and `codeFlows` for taint traces. Upload it to GitHub code scanning
(see [`.github/workflows/code-cleaner-example.yml`](.github/workflows/code-cleaner-example.yml)) or open
it in VS Code with the SARIF Viewer.

## CI gate

| Exit code | Meaning |
|---|---|
| 0 | OK (`fix`: the result passes) |
| 1 | Gate failed: a file scored below `--min-score`, or has a finding at or above `--fail-on` (`fix`: still failing after the last iteration) |
| 2 | Usage or input error (missing path, bad option) |

```bash
code-cleaner analyze src/ --fail-on high --min-score 80
```

`analyze` defaults to `--fail-on none` (report only). `fix` defaults to `--min-score 90 --fail-on high`.

GitHub Action (from this repository):

```yaml
- uses: actions/checkout@v5
- uses: YOUR-GITHUB-USER/code-cleaner@v1.2.0
  with:
    paths: src
    fail-on: high
- uses: github/codeql-action/upload-sarif@v3
  if: always()
  with:
    sarif_file: code-cleaner.sarif
```

pre-commit (`.pre-commit-config.yaml` in your project):

```yaml
repos:
  - repo: https://github.com/YOUR-GITHUB-USER/code-cleaner
    rev: v1.2.0
    hooks:
      - id: code-cleaner          # fails on HIGH or worse; use code-cleaner-strict for MEDIUM
```

More in [docs/integrations.md](docs/integrations.md).

## Python API

```python
from code_cleaner import CodeCleaner, Language

cleaner = CodeCleaner()

code = '''
def example():
    password = "hardcoded123"
    result = eval("1+1")
    return result
'''

result = cleaner.analyze(code, Language.PYTHON)

print(f"Quality Score:  {result.quality_score}/100")
print(f"Security Grade: {result.security_grade} ({result.security_score}/100)")
for issue in result.issues:            # sorted by line, de-duplicated
    print(f"Line {issue.line}: {issue.severity.value} - {issue.message}")

result = cleaner.analyze_file("app/models/user.rb")    # language from the extension
```

Output:

```
Quality Score:  67.0/100
Security Grade: C (70.0/100)
Line 2: low - Function 'example' missing docstring
Line 3: high - Hardcoded password
Line 3: low - Variable 'password' assigned but never used
Line 4: high - Dangerous use of eval()
```

More of the API:

```python
issue.effective_rule_id   # explicit rule_id, or a stable '<category>/<slug>' id for older rules
issue.trace               # taint findings: [{'line': 3, 'note': 'untrusted source: ...'}, ...]

from code_cleaner import output
output.to_json([result]); output.to_sarif([result], base_dir='.')

from code_cleaner.fixloop import run_fix_loop, MockProvider, OpenAICompatibleProvider
res = run_fix_loop(code, Language.PYTHON, OpenAICompatibleProvider(), max_iterations=3, min_score=90)
res.score_history, res.passed, res.final_code
```

The v1.0/v1.1 API (`CodeCleaner`, `analyze`, `analyze_file`, `detect_language`, `security_grade`,
`security_score`, `rule_id`) is unchanged. `issue.rule_id` is `None` for the older rules; use
`effective_rule_id` when you need an id for every finding.

## Configuration

```python
CodeCleaner(config={
    'tree_sitter': True,        # False = pattern-based analyzers only (env: CODE_CLEANER_NO_TREESITTER=1)
    'taint': True,              # data-flow tracking
    'ai_checks': True,          # AI-mistake checks
    'style_rules': False,       # opinion rules (Yoda conditions, ++i, UNION ALL, ...), always INFO
    'enabled_rules': [],        # run only these style rules
    'disabled_rules': ['ai-todo-comment', 'taint-ssrf'],   # any rule id from docs/rules.md
    'known_modules': ['my_internal_pkg'],                  # never reported as hallucinated
    'project_root': '.',        # where requirements.txt / pyproject.toml / package.json live
})
```

The CLI has the same switches: `--no-tree-sitter`, `--no-taint`, `--no-ai-checks`, `--style-rules`,
`--enable-rule ID`, `--disable-rule ID`, `--project-root DIR`, `--language LANG`. `analyze` skips
`.git`, `node_modules`, virtualenvs, `__pycache__`, `build`, `dist` and `target`.

## Supported languages

| Language | Extensions | Parser (if installed) | Without it | Taint tracking |
|---|---|---|---|---|
| Python | `.py` `.pyw` | stdlib `ast` (always) | - | `ast` engine, per function |
| JavaScript | `.js` `.jsx` `.mjs` `.cjs` | esprima (`[js]`, ES2017 syntax) | pattern-based | tree-sitter engine (`[treesitter]`) or line-based |
| Java | `.java` | javalang (`[java]`) | pattern-based | - |
| C# | `.cs` | tree-sitter (`[treesitter]`) | pattern-based | tree-sitter engine or line-based |
| C++ (and C) | `.cpp` `.cc` `.cxx` `.c` `.h` `.hpp` `.hh` `.hxx` | tree-sitter | pattern-based | tree-sitter engine or line-based |
| Go | `.go` | tree-sitter | pattern-based | tree-sitter engine or line-based |
| Ruby | `.rb` | tree-sitter | pattern-based | tree-sitter engine or line-based |
| Rust | `.rs` | tree-sitter | pattern-based | tree-sitter engine or line-based |
| SQL | `.sql` | tree-sitter | statement splitter | n/a |
| HTML | `.html` `.htm` | stdlib `html.parser` (always) | - | - |

"Pattern-based" means stripped text (comments and strings removed), brace/`end` matching and anchored
regexes. It is what v1.1 used and still works with no dependencies, but it is less precise. See
[docs/architecture.md](docs/architecture.md) and [docs/adding-a-language.md](docs/adding-a-language.md).

## Scoring

```
quality_score  = 100 × exp( −P / (600 × max(KLOC, 0.1)) )
  P    = sum of issue weights: CRITICAL 20, HIGH 10, MEDIUM 5, LOW 2, INFO 0.5
  KLOC = code lines (non-blank, non-comment) / 1000, with a floor of 100 lines

security_score = max(0, 100 − (30×CRITICAL + 15×HIGH + 5×MEDIUM + 1×LOW))   # security findings only
security_grade = A ≥ 90, B ≥ 80, C ≥ 70, D ≥ 60, else F;  any CRITICAL → at best D, any HIGH → at best B
```

Worked examples in [docs/scoring.md](docs/scoring.md).

## Limitations

- Static, per-file analysis. Taint tracking follows data inside one function of one file; it does not
  follow calls into other functions or files.
- No taint tracking for Java, HTML or SQL. Without tree-sitter, taint for JS/C#/C++/Go/Ruby/Rust is
  line-based and can miss flows that span several statements in unusual ways.
- The pattern-based analyzers (used when a parser is missing) can miss problems hidden by macros,
  templates, heredocs or unusual formatting, and rarely report a false positive.
- esprima only understands JavaScript up to ES2017; newer syntax falls back to patterns (one LOW note).
- `ai-hallucinated-import` decides from installed packages and the project's dependency files; run it in
  the project's environment or pass `--project-root` / `known_modules` to avoid false reports.
- The OpenAI-compatible provider is tested offline only: unit tests with a stubbed HTTP layer, and an
  end-to-end CLI run against a local fake OpenAI-compatible server. It was not run against a hosted LLM.
  LLM output quality depends on the model; always review fixes.
- Not a replacement for a full SAST suite, a type checker or code review.

## Documentation

| | |
|---|---|
| [docs/architecture.md](docs/architecture.md) | How the analysis pipeline works |
| [docs/rules.md](docs/rules.md) | Every rule id with severity and description (generated from the code) |
| [docs/scoring.md](docs/scoring.md) | Quality score and security grade |
| [docs/taint-tracking.md](docs/taint-tracking.md) | Sources, sinks, sanitizers, severities |
| [docs/fix-loop.md](docs/fix-loop.md) | Fix loop and LLM provider configuration |
| [docs/integrations.md](docs/integrations.md) | CI, GitHub code scanning, GitHub Action, pre-commit |
| [docs/adding-a-language.md](docs/adding-a-language.md) | How to add a language |
| [docs/test-results.md](docs/test-results.md) | Test results and benchmarks from real runs |
| [docs/history/](docs/history/) | v1.0 project logs and the v1.0 review |

## Development

```bash
pip install -e ".[all]"
python -m unittest discover -s tests -t . -v      # unit + repository tests
python tests/test_all_languages.py                # smoke test, 10 languages
python tests/stress_test_suite.py                 # 240 robustness checks
python tests/benchmark.py                         # timings
python scripts/gen_rules_doc.py                   # regenerate docs/rules.md after changing rules
```

See [CONTRIBUTING.md](CONTRIBUTING.md). Security reports: [SECURITY.md](SECURITY.md).

## Credits

- **Michael L. McKnight** (ML Innovations Research Lab): creator and primary author.
- **Korg** (AI assistant, Grok Bot): code review, bug fixes, v1.1/v1.2 engineering.

See [AUTHORS.md](AUTHORS.md). To cite Code Cleaner, use [CITATION.cff](CITATION.cff)
(GitHub shows a "Cite this repository" button for it).

## License

Copyright 2026 Michael L. McKnight / ML Innovations Research Lab.

Licensed under the [Apache License, Version 2.0](LICENSE): anyone may use, modify and redistribute
Code Cleaner, including commercially. Redistributions must keep the copyright and license notices
and the [NOTICE](NOTICE) file, which carries the attribution to ML Innovations Research Lab.
