"""
Code Cleaner - benchmark (v1.2)
ML Innovations - M. L. McKnight
Co-author: Korg (AI assistant, Grok Bot) - code review, bug fixes, v1.1/v1.2 engineering

    python tests/benchmark.py [--root DIR] [--repeat N]

Times CodeCleaner.analyze on generated inputs (median of N runs, after one warm-up):
  * python-8000-simple : "def func():\\n    pass\\n" x 4,000 (8,000 lines, as in the stress suite)
  * python-8000-mixed  : 8,000 lines of varied code (classes, functions, request handlers,
                         SQL, subprocess, comments) - exercises taint and AI checks
  * <lang>-6000        : ~6,000-line C#/C++/Go/Ruby/Rust and 10,000-line SQL files, as in the
                         stress suite's large-file test
--root points at the folder that contains code_cleaner/ (e.g. an older version to compare).
"""

import argparse
import os
import statistics
import sys
import time


def python_mixed(lines: int = 8000) -> str:
    block = [
        'class Service{n}:',
        '    """Service {n}."""',
        '',
        '    def __init__(self, db):',
        '        self.db = db',
        '        self.cache = {{}}',
        '',
        '    def get(self, key):',
        '        """Return a cached row."""',
        '        if key in self.cache:',
        '            return self.cache[key]',
        '        row = self.db.execute("SELECT * FROM t WHERE k = ?", (key,)).fetchone()',
        '        self.cache[key] = row',
        '        return row',
        '',
        '',
        '@app.route("/items/{n}")',
        'def handler_{n}():',
        '    """Handle a request."""',
        '    name = request.args.get("name", "")',
        '    total = 0',
        '    for i in range(10):',
        '        if i % 2 == 0:',
        '            total += i',
        '        else:',
        '            total -= 1',
        '    subprocess.run(["echo", name], check=True)',
        '    return json.dumps({{"name": name, "total": total}})',
        '',
        '',
    ]
    head = ['"""Generated benchmark module."""', 'import json', 'import subprocess',
            'from flask import Flask, request', '', 'app = Flask(__name__)', '', '']
    out = list(head)
    n = 0
    while len(out) < lines:
        out.extend(l.format(n=n) for l in block)
        n += 1
    return '\n'.join(out[:lines]) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
    ap.add_argument('--repeat', type=int, default=5)
    ap.add_argument('--only', default='')
    args = ap.parse_args()
    sys.path.insert(0, args.root)
    from code_cleaner import CodeCleaner, Language, __version__
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

    cases = [
        ('python-8000-simple', Language.PYTHON, "def func():\n    pass\n" * 4000),
        ('python-8000-mixed', Language.PYTHON, python_mixed(8000)),
        ('csharp-6000', Language.CSHARP, "public class C {\n    public void M() {\n        int x = 1;\n    }\n}\n" * 1200),
        ('cpp-6000', Language.CPP, "int f(int a) {\n    if (a > 0) {\n        return a;\n    }\n    return 0;\n}\n" * 1000),
        ('go-6000', Language.GO, "func f(a int) int {\n\tif a > 0 {\n\t\treturn a\n\t}\n\treturn 0\n}\n" * 1000),
        ('ruby-6000', Language.RUBY, "def f(a)\n  if a > 0\n    return a\n  end\n  0\nend\n" * 1000),
        ('rust-6000', Language.RUST, "fn f(a: i32) -> i32 {\n    if a > 0 {\n        return a;\n    }\n    0\n}\n" * 1000),
        ('sql-10000', Language.SQL, "SELECT id, name FROM users WHERE id = 1;\n" * 10000),
        ('javascript-5000', Language.JAVASCRIPT, "function f(a) {\n  if (a > 0) {\n    return a;\n  }\n  return 0;\n}\n" * 833),
    ]
    cc = CodeCleaner()
    print(f"code_cleaner {__version__} from {args.root}; Python {sys.version.split()[0]}; repeat={args.repeat}")
    for name, lang, code in cases:
        if args.only and args.only not in name:
            continue
        cc.analyze(code, lang)                      # warm-up (imports, grammar load)
        times = []
        for _ in range(args.repeat):
            t = time.perf_counter()
            r = cc.analyze(code, lang)
            times.append(time.perf_counter() - t)
        lines = code.count('\n')
        med = statistics.median(times)
        print(f"{name:20} {lines:6} lines  median {med:6.3f} s  min {min(times):6.3f} s  "
              f"{lines / med:9.0f} lines/s  score {r.quality_score:5.1f}  issues {len(r.issues)}")


if __name__ == '__main__':
    main()
