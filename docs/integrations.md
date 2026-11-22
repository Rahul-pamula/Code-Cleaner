# CI and editor integrations

Replace `YOUR-GITHUB-USER/code-cleaner` with the repository's real location after publishing it.
The `@v1.2.0` / `rev: v1.2.0` references need a `v1.2.0` git tag on GitHub (the packaged repository
already has it locally; push it with `git push origin v1.2.0`).

## Plain CI step (any CI system)

```bash
python -m pip install "code-cleaner[all] @ git+https://github.com/YOUR-GITHUB-USER/code-cleaner@v1.2.0"
code-cleaner analyze src/ --fail-on high --min-score 70 --format sarif -o code-cleaner.sarif
```

Exit code 0 = passed, 1 = gate failed, 2 = usage error. `--fail-on` accepts
`critical|high|medium|low|info|none`; `analyze` defaults to `none` (report only).

## GitHub Action (`action.yml`)

The repository root is a composite action. Inputs:

| Input | Default | Meaning |
|---|---|---|
| `paths` | `.` | Files or folders, space-separated |
| `format` | `sarif` | `sarif`, `json` or `text` |
| `output` | `code-cleaner.sarif` | Report file |
| `fail-on` | `high` | Severity gate (`none` = never fail on findings) |
| `min-score` | empty | Quality-score gate |
| `extras` | `all` | Optional dependencies: `all`, `treesitter`, `js`, `java`, or empty |
| `python-version` | `3.12` | Python used to run Code Cleaner |
| `args` | empty | Extra `analyze` arguments, split on spaces |

Outputs: `report` (path) and `exit-code`.

```yaml
name: Code Cleaner
on: [push, pull_request]
permissions:
  contents: read
  security-events: write          # needed to upload SARIF
jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: YOUR-GITHUB-USER/code-cleaner@v1.2.0
        with:
          paths: src
          fail-on: high
          args: --exclude tests/*
      - uses: github/codeql-action/upload-sarif@v3
        if: always()              # upload even when the gate failed
        with:
          sarif_file: code-cleaner.sarif
          category: code-cleaner
```

[`.github/workflows/code-cleaner-example.yml`](../.github/workflows/code-cleaner-example.yml) is a
complete version of this that scans this repository itself. Findings then appear under
**Security → Code scanning**, with taint traces shown as code flows. Code scanning is free for public
repositories; private repositories need GitHub Advanced Security.

## pre-commit

`.pre-commit-hooks.yaml` defines two hooks:

| Hook id | Fails on |
|---|---|
| `code-cleaner` | HIGH or worse |
| `code-cleaner-strict` | MEDIUM or worse |

In your project's `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/YOUR-GITHUB-USER/code-cleaner
    rev: v1.2.0
    hooks:
      - id: code-cleaner
        additional_dependencies: ["code-cleaner[all] @ git+https://github.com/YOUR-GITHUB-USER/code-cleaner@v1.2.0"]   # optional: tree-sitter etc.
        args: ["--fail-on", "high", "--no-ai-checks"]                                           # optional: override
```

The hooks run on staged files of the supported types. Without `additional_dependencies` the core
(standard library) analyzers are used.

## SARIF in other tools

The SARIF 2.1.0 output validates against the OASIS schema. It opens in the VS Code
[SARIF Viewer](https://marketplace.visualstudio.com/items?itemName=MS-SarifVSCode.sarif-viewer), and
works with GitLab, Azure DevOps and other SARIF consumers. Paths are relative to the current directory
(use `--absolute-paths` to keep absolute ones).

## JSON for scripts

```bash
code-cleaner analyze src/ --format json | python -c "
import json, sys
d = json.load(sys.stdin)
for f in d['files']:
    print(f['file'], f['quality_score'], f['security_grade'])"
```
