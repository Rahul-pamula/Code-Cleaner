# AI fix loop

`code-cleaner fix` (or `code_cleaner.fixloop.run_fix_loop`) asks an LLM to fix the findings in a file,
re-analyzes the answer, and repeats until the file passes or the iteration limit is reached.

```
iteration 0: analyze the original file
loop:
  findings → JSON feedback (rule_id, severity, category, line, message, suggested_fix, cwe, code)
           → prompt (system prompt + user template with the feedback and the full file)
           → provider.complete(system, user)
           → take the largest fenced code block from the reply
           → analyze the new code
until: quality ≥ --min-score and no finding ≥ --fail-on   (pass)
       or --max-iterations rewrites done, or the reply is unchanged, or the provider fails
result: the best version seen (passing first, then fewest blocking findings, then highest score)
```

A worse rewrite never replaces a better one, and the input file is only changed with `--in-place`.

## CLI

```bash
code-cleaner fix FILE [--provider openai|mock] [--model M] [--base-url URL] [--api-key-env VAR]
                      [--timeout SECONDS] [--max-iterations N] [--min-score N] [--fail-on SEV]
                      [-o OUT | --in-place] [--report fix.json]
                      [--mock-fixes-per-call N] [analysis options: --no-taint, --disable-rule ID, ...]
```

| Option | Default |
|---|---|
| `--provider` | `openai` (any OpenAI-compatible endpoint) |
| `--model` | `$CODE_CLEANER_LLM_MODEL`, else `gpt-4o-mini` |
| `--base-url` | `$CODE_CLEANER_LLM_BASE_URL`, else `https://api.openai.com/v1` |
| `--api-key-env` | reads `CODE_CLEANER_LLM_API_KEY`, else `OPENAI_API_KEY` |
| `--max-iterations` | 3 |
| `--min-score` | 90 |
| `--fail-on` | `high` |
| `--timeout` | 120 s per request |
| output | stdout, unless `-o` or `--in-place` |

Exit code 0 when the best version passes, 1 when it does not, 2 on usage errors. Progress goes to
stderr; `--report` writes the per-iteration history as JSON (scores, grades, issue counts, feedback).

## Providers

### OpenAI-compatible (`OpenAICompatibleProvider`)

POSTs `{"model", "temperature": 0, "messages": [system, user]}` to `{base_url}/chat/completions` and reads
`choices[0].message.content`. It uses only the standard library (`urllib`). The API key is read from the
environment **at call time** and sent only as the `Authorization: Bearer` header to the configured base
URL; it is never written to disk or to reports. Without a key, no header is sent (for local servers).

| Service | `--base-url` | Key variable (example) |
|---|---|---|
| OpenAI | `https://api.openai.com/v1` (default) | `OPENAI_API_KEY` |
| xAI | `https://api.x.ai/v1` | `--api-key-env XAI_API_KEY` |
| Groq | `https://api.groq.com/openai/v1` | `--api-key-env GROQ_API_KEY` |
| Ollama (local) | `http://localhost:11434/v1` | none |
| LM Studio (local) | `http://localhost:1234/v1` | none |
| vLLM (local) | `http://localhost:8000/v1` | none |

```bash
export XAI_API_KEY=...
code-cleaner fix app.py --base-url https://api.x.ai/v1 --api-key-env XAI_API_KEY --model <model-name> -o app_fixed.py
```

> `fix` sends the **whole file** and its findings to the endpoint. Use a local model for code you may
> not share. Review every change before committing it.

### Mock (`MockProvider`)

Offline and deterministic. It applies built-in regex rewrites for common Python findings
(parameterized SQL, `eval` → `ast.literal_eval`, `os.system` → `subprocess.run(shlex.split(...))`,
`shell=False`, `yaml.safe_load`, `pickle` → `json`, secrets read from environment variables, removing
debugger calls, debug prints and TODOs, `except Exception`). It is meant for demos and tests, not real fixing.
`--mock-fixes-per-call N` limits how many findings it fixes per round, to show a multi-step loop.
`MockProvider(responses=[...])` returns scripted replies instead.

### Your own provider

```python
from code_cleaner import Language
from code_cleaner.fixloop import LLMProvider, run_fix_loop

class MyProvider(LLMProvider):
    name = 'mine'
    def complete(self, system: str, user: str) -> str:
        return call_my_model(system, user)        # must return text with one fenced code block

res = run_fix_loop(open('app.py').read(), Language.PYTHON, MyProvider(),
                   max_iterations=3, min_score=90, fail_on='high', file_path='app.py')
print(res.passed, res.stopped_reason, res.score_history)
open('app_fixed.py', 'w').write(res.final_code)
```

Raise an exception from `complete()` to stop the loop; it is reported as `provider_error: ...`.

## Prompt

System prompt (from `fixloop.SYSTEM_PROMPT`):

> You are a careful senior engineer fixing code flagged by a static analyzer. Fix every listed finding
> without changing the program's intended behaviour. Do not add placeholders, TODOs, debug prints or new
> dependencies. Return ONLY the complete corrected file inside one fenced code block.

The user message (`fixloop.build_prompt`) contains the iteration number, language, current score and
grade, the findings as JSON (most severe first, at most 50), and the full file in a fenced block.
`fixloop.feedback(result)` returns the same JSON if you want to build your own prompt.

## Demo (real run, mock provider)

```
$ code-cleaner fix examples/fixdemo/app.py --provider mock --mock-fixes-per-call 2 --max-iterations 5 -o fixed.py
iteration 0: quality 21.2, security F (0), 10 issue(s), 5 blocking
iteration 1: quality 41.3, security F (40), 8 issue(s), 3 blocking
iteration 2: quality 68.2, security B (85), 6 issue(s), 1 blocking
iteration 3: quality 87.5, security A (100), 4 issue(s), 0 blocking
iteration 4: quality 93.6, security A (100), 2 issue(s), 0 blocking - PASS
stopped: passed; score history [21.2, 41.3, 68.2, 87.5, 93.6]; best iteration 4
```

Without `--mock-fixes-per-call` the mock fixes everything it can in one round: `[21.2, 93.6]`. The two
findings left are LOW `ai-undeclared-dependency` (flask and yaml are not declared in this repository's
`pyproject.toml`); the fixed file analyzed outside the repository scores 100.0 / A.
