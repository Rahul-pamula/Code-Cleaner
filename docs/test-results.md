# Test results

Real runs of the test suites and the benchmark. Re-run them yourself with the commands in
[CONTRIBUTING.md](../CONTRIBUTING.md); CI runs the same suites on Python 3.10-3.13
([latest runs](https://github.com/ZodiacDog/Code-Cleaner/actions/workflows/ci.yml)).

## v1.2.1, November 28, 2026

Linux, Python 3.13.5, 8-core Intel Xeon virtual machine.

| Suite | Install | Result |
|---|---|---|
| `python -m unittest discover -s tests -t .` | `.[all]` | 184 tests, OK (1 skipped) |
| `python -m unittest discover -s tests -t .` | bare (`pip install .`) | 184 tests, OK (13 skipped: tests that need an optional parser) |
| `CODE_CLEANER_NO_TREESITTER=1 python -m unittest tests.test_code_cleaner tests.test_v12` | `.[all]` | 177 tests, OK (9 skipped) |
| `python tests/test_all_languages.py` | `.[all]` and bare | 10/10 languages passed |
| `python tests/stress_test_suite.py` | `.[all]` | 240 passed, 0 failed |
| `code-cleaner analyze code_cleaner scripts --fail-on critical` (self-analysis gate) | `.[all]` | passed (exit 0) |
| `code-cleaner fix examples/fixdemo/app.py --provider mock --max-iterations 3` | `.[all]` | passed; score history [21.2, 93.6] |

### Benchmark

`python tests/benchmark.py` (synthetic files, median of 5 runs, `.[all]` install):

```
code_cleaner 1.2.1 from .; Python 3.13.5; repeat=5
python-8000-simple     8000 lines  median  0.284 s  min  0.277 s      28173 lines/s  score   0.3  issues 8000
python-8000-mixed      8000 lines  median  0.760 s  min  0.738 s      10531 lines/s  score  99.9  issues 1
csharp-6000            6000 lines  median  0.468 s  min  0.465 s      12809 lines/s  score  51.3  issues 1200
cpp-6000               6000 lines  median  0.295 s  min  0.291 s      20308 lines/s  score 100.0  issues 0
go-6000                6000 lines  median  0.220 s  min  0.220 s      27223 lines/s  score 100.0  issues 0
ruby-6000              6000 lines  median  0.196 s  min  0.183 s      30633 lines/s  score 100.0  issues 0
rust-6000              6000 lines  median  0.246 s  min  0.235 s      24408 lines/s  score 100.0  issues 0
sql-10000             10000 lines  median  1.153 s  min  0.970 s       8677 lines/s  score 100.0  issues 0
javascript-5000        4998 lines  median  0.438 s  min  0.402 s      11421 lines/s  score  57.4  issues 833
```

"score" and "issues" describe the synthetic input (some generators deliberately repeat a flagged
pattern on every line), not the quality of a real project. Timings depend on the machine.
