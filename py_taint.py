"""
Code Cleaner - Python taint tracking (v1.2)
ML Innovations - M. L. McKnight
Co-author: Korg (AI assistant, Grok Bot) - code review, bug fixes, v1.1/v1.2 engineering

Intra-procedural data-flow on the stdlib `ast`: values from untrusted sources (input(),
sys.argv, os.environ, file/socket reads, Flask/Django/FastAPI request data and web-handler
parameters) are followed through assignments, augmented assignments, f-strings, %, .format,
concatenation, containers, attribute/method access, for-loops, `with ... as` and walrus,
to dangerous sinks. Sanitizers (int(), shlex.quote(), html.escape(), ...) stop the flow.
Each function is its own scope; module-level code is one more scope.
"""

import ast
from typing import Dict, List, Optional, Set, Tuple

from .base import Issue, IssueSeverity, IssueCategory
from .ts_engine import TAINT_KINDS, taint_issue, merge_taint

Taint = Tuple[str, int, bool]      # (label, line, local source?)


def dotted(node: ast.AST) -> str:
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return '.'.join(reversed(parts))
    if isinstance(node, ast.Call):
        inner = dotted(node.func)
        if inner:
            parts.append(inner + '()')
            return '.'.join(reversed(parts))
    return ''


# ---- sources -------------------------------------------------------------
REMOTE_CALLS = {'input': 'input()', 'raw_input': 'raw_input()', 'sys.stdin.read': 'sys.stdin',
                'sys.stdin.readline': 'sys.stdin', 'sys.stdin.readlines': 'sys.stdin',
                'request.get_json': 'HTTP request data', 'request.get_data': 'HTTP request data',
                'flask.request.get_json': 'HTTP request data'}
LOCAL_CALLS = {'os.getenv': 'environment', 'os.environ.get': 'environment', 'os.getenvb': 'environment',
               'open': 'file contents', 'io.open': 'file contents', 'codecs.open': 'file contents'}
REMOTE_ATTRS = ('request.args', 'request.form', 'request.values', 'request.json', 'request.data',
                'request.cookies', 'request.headers', 'request.files', 'request.GET', 'request.POST',
                'request.body', 'request.query_params', 'request.path_params', 'request.FILES',
                'request.COOKIES', 'request.META', 'sys.stdin')
LOCAL_ATTRS = ('sys.argv', 'os.environ')
READ_METHODS = {'read', 'readline', 'readlines', 'read_text', 'read_bytes', 'recv', 'recvfrom', 'recv_into'}
REMOTE_METHOD_SUFFIX = {'recv': 'socket data', 'recvfrom': 'socket data'}
ROUTE_DECOS = ('route', 'get', 'post', 'put', 'delete', 'patch', 'api_view', 'websocket', 'api_route')

SANITIZERS = {'int', 'float', 'bool', 'len', 'abs', 'round', 'ord', 'hash', 'id', 'isinstance',
              'shlex.quote', 'pipes.quote', 'html.escape', 'cgi.escape', 'markupsafe.escape', 'escape',
              're.escape', 'urllib.parse.quote', 'urllib.parse.quote_plus', 'quote', 'quote_plus',
              'bleach.clean', 'secure_filename', 'werkzeug.utils.secure_filename', 'os.path.basename',
              'uuid.UUID', 'ipaddress.ip_address', 'json.dumps', 'str.isdigit', 'Decimal',
              'datetime.fromisoformat', 'date.fromisoformat'}

# ---- sinks: dotted call name -> (kind, dangerous arg positions or None=all) ----
SINKS: Dict[str, Tuple[str, Optional[Tuple[int, ...]]]] = {
    'eval': ('code-injection', (0,)), 'exec': ('code-injection', (0,)), 'compile': ('code-injection', (0,)),
    '__import__': ('code-injection', (0,)), 'importlib.import_module': ('code-injection', (0,)),
    'os.system': ('command-injection', (0,)), 'os.popen': ('command-injection', (0,)),
    'commands.getoutput': ('command-injection', (0,)), 'subprocess.getoutput': ('command-injection', (0,)),
    'subprocess.getstatusoutput': ('command-injection', (0,)),
    'pickle.loads': ('deserialization', (0,)), 'pickle.load': ('deserialization', (0,)),
    'cPickle.loads': ('deserialization', (0,)), 'marshal.loads': ('deserialization', (0,)),
    'dill.loads': ('deserialization', (0,)), 'jsonpickle.decode': ('deserialization', (0,)),
    'yaml.load': ('deserialization', (0,)), 'yaml.unsafe_load': ('deserialization', (0,)),
    'shelve.open': ('deserialization', (0,)),
    'open': ('path-traversal', (0,)), 'io.open': ('path-traversal', (0,)), 'os.remove': ('path-traversal', (0,)),
    'os.unlink': ('path-traversal', (0,)), 'os.rmdir': ('path-traversal', (0,)),
    'os.makedirs': ('path-traversal', (0,)), 'os.listdir': ('path-traversal', (0,)),
    'os.rename': ('path-traversal', (0, 1)), 'shutil.rmtree': ('path-traversal', (0,)),
    'shutil.copy': ('path-traversal', (0, 1)), 'shutil.copyfile': ('path-traversal', (0, 1)),
    'shutil.move': ('path-traversal', (0, 1)), 'pathlib.Path': ('path-traversal', (0,)), 'Path': ('path-traversal', (0,)),
    'send_file': ('path-traversal', (0,)), 'flask.send_file': ('path-traversal', (0,)),
    'send_from_directory': ('path-traversal', (1,)), 'FileResponse': ('path-traversal', (0,)),
    'requests.get': ('ssrf', (0,)), 'requests.post': ('ssrf', (0,)), 'requests.put': ('ssrf', (0,)),
    'requests.delete': ('ssrf', (0,)), 'requests.head': ('ssrf', (0,)), 'requests.request': ('ssrf', (1,)),
    'urllib.request.urlopen': ('ssrf', (0,)), 'urlopen': ('ssrf', (0,)), 'httpx.get': ('ssrf', (0,)),
    'httpx.post': ('ssrf', (0,)), 'urllib.request.Request': ('ssrf', (0,)),
    'render_template_string': ('template-injection', (0,)), 'flask.render_template_string': ('template-injection', (0,)),
    'jinja2.Template': ('template-injection', (0,)), 'Template': ('template-injection', (0,)),
    'Markup': ('xss', (0,)), 'markupsafe.Markup': ('xss', (0,)), 'mark_safe': ('xss', (0,)),
    'HttpResponse': ('xss', (0,)), 'make_response': ('xss', (0,)),
    'redirect': ('open-redirect', (0,)), 'flask.redirect': ('open-redirect', (0,)),
    'HttpResponseRedirect': ('open-redirect', (0,)),
    'getattr': ('dynamic-dispatch', (1,)),
}
REMOTE_ONLY = {'path-traversal', 'ssrf', 'xss', 'open-redirect', 'dynamic-dispatch', 'template-injection'}
SUBPROCESS = {'call', 'run', 'Popen', 'check_call', 'check_output'}
SQL_METHODS = {'execute', 'executemany', 'executescript', 'raw', 'extra', 'mogrify'}
SPAWN = ('os.execl', 'os.execlp', 'os.execv', 'os.execvp', 'os.execve', 'os.spawnl', 'os.spawnv', 'os.spawnlp')


class _Scope:
    def __init__(self, env: Dict[str, Taint]):
        self.env = dict(env)


def _name_key(node: ast.AST) -> Optional[str]:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        d = dotted(node)
        return d or None
    return None


class PyTaint:
    def __init__(self, tree: ast.AST):
        self.tree = tree
        self.findings: List[Tuple[str, str, int, Taint]] = []    # (kind, sink name, line, taint)
        self._seen = set()

    # ---- expression taint ----
    def source_of(self, node: ast.AST) -> Optional[Taint]:
        line = getattr(node, 'lineno', 1)
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            if name in REMOTE_CALLS:
                return (REMOTE_CALLS[name], line, False)
            if name in LOCAL_CALLS:
                return (LOCAL_CALLS[name], line, True)
            if isinstance(node.func, ast.Attribute):
                attr = node.func.attr
                if attr in REMOTE_METHOD_SUFFIX:
                    return (REMOTE_METHOD_SUFFIX[attr], line, False)
                if attr in READ_METHODS and isinstance(node.func.value, ast.Call):
                    inner = dotted(node.func.value.func)
                    if inner in ('open', 'io.open', 'codecs.open') or inner.endswith('Path'):
                        return ('file contents', line, True)
                    if inner.endswith('urlopen'):
                        return ('network response', line, False)
                if attr == 'parse_args':
                    return ('command-line arguments', line, True)
        if isinstance(node, (ast.Attribute, ast.Subscript)):
            d = dotted(node if isinstance(node, ast.Attribute) else node.value)
            for a in REMOTE_ATTRS:
                if d == a or d.startswith(a + '.'):
                    return ('HTTP request data' if a.startswith('request') else a, line, False)
            for a in LOCAL_ATTRS:
                if d == a or d.startswith(a + '.'):
                    return (a, line, True)
        return None

    def taint_of(self, node: Optional[ast.AST], env: Dict[str, Taint]) -> Optional[Taint]:
        if node is None:
            return None
        stack = [node]
        count = 0
        while stack:
            n = stack.pop()
            count += 1
            if count > 50000:
                return None
            if isinstance(n, (ast.Lambda, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if isinstance(n, ast.Call):
                name = dotted(n.func)
                if name in SANITIZERS or (isinstance(n.func, ast.Attribute) and n.func.attr in (
                        'isdigit', 'isnumeric', 'isalnum', 'count', 'startswith', 'endswith')):
                    continue
            src = self.source_of(n)
            if src:
                return src
            if isinstance(n, (ast.Name, ast.Attribute)) and isinstance(getattr(n, 'ctx', None), ast.Load):
                k = _name_key(n)
                if k and k in env:
                    return env[k]
                if isinstance(n, ast.Name):
                    continue
            stack.extend(ast.iter_child_nodes(n))
        return None

    # ---- binding ----
    @staticmethod
    def targets(node: ast.AST) -> List[str]:
        out = []
        stack = [node]
        while stack:
            n = stack.pop()
            if isinstance(n, (ast.Tuple, ast.List)):
                stack.extend(n.elts)
            elif isinstance(n, ast.Starred):
                stack.append(n.value)
            elif isinstance(n, ast.Subscript):
                k = _name_key(n.value)
                if k:
                    out.append(k)      # d[k] = tainted -> d tainted
            else:
                k = _name_key(n)
                if k:
                    out.append(k)
        return out

    def bind(self, targets: List[str], t: Optional[Taint], env: Dict[str, Taint], kill: bool = True):
        for k in targets:
            if t is not None:
                env[k] = t
            elif kill:
                env.pop(k, None)

    # ---- scopes ----
    def handler_params(self, fn) -> Dict[str, Taint]:
        out: Dict[str, Taint] = {}
        is_route = False
        for d in fn.decorator_list:
            target = d.func if isinstance(d, ast.Call) else d
            name = dotted(target)
            if name.split('.')[-1] in ROUTE_DECOS and '.' in name or name in ('api_view',):
                is_route = True
        args = [a.arg for a in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs]
        if is_route:
            for a in args:
                if a not in ('self', 'cls'):
                    out[a] = (f"web handler parameter '{a}'", fn.lineno, False)
        for a in args:
            if a in ('request', 'req'):
                out[a] = (f"request parameter '{a}'", fn.lineno, False)
        return out

    def run(self) -> None:
        scopes = [(self.tree, {})]
        # module scope first, then every function with the module's final env as closure env
        module_env = self._run_scope(self.tree, {})
        stack = [(self.tree, module_env)]
        while stack:
            parent, env = stack.pop()
            for node in ast.iter_child_nodes(parent):
                self._collect_functions(node, env, stack)

    def _collect_functions(self, node, env, stack):
        todo = [node]
        while todo:
            n = todo.pop()
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                start = dict(env)
                start.update(self.handler_params(n))
                fenv = self._run_scope(n, start)
                stack.append((n, fenv))
                continue
            if isinstance(n, ast.Lambda):
                continue
            todo.extend(ast.iter_child_nodes(n))

    def _own(self, scope):
        """Statements/expressions of a scope, not descending into nested functions/classes' bodies."""
        out = []
        stack = list(ast.iter_child_nodes(scope)) if not isinstance(scope, ast.Module) else list(scope.body)
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
            stack = list(scope.body)
        while stack:
            n = stack.pop()
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                continue
            out.append(n)
            stack.extend(ast.iter_child_nodes(n))
        out.sort(key=lambda n: (getattr(n, 'lineno', 0), getattr(n, 'col_offset', 0)))
        return out

    def _run_scope(self, scope, env: Dict[str, Taint]) -> Dict[str, Taint]:
        nodes = self._own(scope)
        env = dict(env)
        for rnd in (0, 1):
            record = rnd == 1
            for n in nodes:
                if isinstance(n, ast.Assign):
                    t = self.taint_of(n.value, env)
                    for tg in n.targets:
                        self.bind(self.targets(tg), t, env, kill=not any(isinstance(x, ast.Subscript) for x in ast.walk(tg)))
                elif isinstance(n, ast.AnnAssign) and n.value is not None:
                    self.bind(self.targets(n.target), self.taint_of(n.value, env), env)
                elif isinstance(n, ast.AugAssign):
                    t = self.taint_of(n.value, env)
                    if t:
                        self.bind(self.targets(n.target), t, env, kill=False)
                elif isinstance(n, ast.NamedExpr):
                    self.bind(self.targets(n.target), self.taint_of(n.value, env), env)
                elif isinstance(n, (ast.For, ast.AsyncFor, ast.comprehension)):
                    t = self.taint_of(n.iter, env)
                    if t:
                        self.bind(self.targets(n.target), t, env, kill=False)
                elif isinstance(n, ast.withitem) and n.optional_vars is not None:
                    t = self.taint_of(n.context_expr, env)
                    if t is None and isinstance(n.context_expr, ast.Call) and dotted(n.context_expr.func) in ('open', 'io.open'):
                        t = ('file contents', n.context_expr.lineno, True)
                    self.bind(self.targets(n.optional_vars), t, env)
                elif isinstance(n, ast.Call):
                    # container mutation: lst.append(tainted), d.update(tainted)
                    if isinstance(n.func, ast.Attribute) and n.func.attr in ('append', 'extend', 'insert', 'update', 'add', 'setdefault'):
                        t = None
                        for a in n.args:
                            t = t or self.taint_of(a, env)
                        k = _name_key(n.func.value)
                        if t and k:
                            env[k] = t
                    if record:
                        self._check_sink(n, env)
        return env

    # ---- sinks ----
    def _check_sink(self, call: ast.Call, env: Dict[str, Taint]) -> None:
        name = dotted(call.func)
        line = call.lineno
        kind = None
        positions: Optional[Tuple[int, ...]] = None
        if name in SINKS:
            kind, positions = SINKS[name]
            if name in ('yaml.load',):
                loader = [k for k in call.keywords if k.arg == 'Loader']
                if loader and ('Safe' in dotted(loader[0].value) or 'Base' in dotted(loader[0].value)):
                    return
        elif name.startswith('subprocess.') and name.split('.')[-1] in SUBPROCESS:
            shell = any(k.arg == 'shell' and isinstance(k.value, ast.Constant) and k.value.value is True
                        for k in call.keywords)
            kind, positions = 'command-injection', (0,)
            if not shell and call.args and isinstance(call.args[0], (ast.List, ast.Tuple)):
                # argument list without a shell: only a tainted program name is injection
                elts = call.args[0].elts
                t = self.taint_of(elts[0], env) if elts else None
                if t:
                    self._add('command-injection', name, line, t)
                return
            if not shell and call.args and _fixed_program(call.args[0]):
                # shlex.split("prog --flag " + x): the program is a literal, no shell is
                # involved, so input can only add arguments (not reported as injection)
                return
        elif name in SPAWN:
            kind, positions = 'command-injection', (0, 1)
        elif isinstance(call.func, ast.Attribute) and call.func.attr in SQL_METHODS:
            kind, positions = 'sql-injection', (0,)
            # execute("... %s", (param,)) is parameterized: only arg 0 matters, and a bare
            # tainted name passed as the whole query still counts
        if kind is None:
            return
        args = list(call.args)
        cands = args if positions is None else [args[i] for i in positions if i < len(args)]
        if kind == 'ssrf':
            cands += [k.value for k in call.keywords if k.arg in ('url',)]
        if kind == 'path-traversal':
            cands += [k.value for k in call.keywords if k.arg in ('file', 'path', 'filename', 'path_or_file')]
        for a in cands:
            t = self.taint_of(a, env)
            if t is not None:
                if kind in REMOTE_ONLY and t[2]:
                    continue
                if kind == 'path-traversal' and name in ('open', 'io.open') and isinstance(a, ast.Constant):
                    continue
                self._add(kind, name, line, t)
                return

    def _add(self, kind, name, line, t):
        key = (kind, line)
        if key in self._seen:
            return
        self._seen.add(key)
        self.findings.append((kind, name, line, t))


def python_taint(tree: ast.AST, code: str, issues: List[Issue]) -> List[Issue]:
    eng = PyTaint(tree)
    eng.run()
    lines = code.split('\n')
    for kind, name, line, t in eng.findings:
        src = lines[line - 1].strip() if 0 < line <= len(lines) else ''
        merge_taint(issues, taint_issue(kind, f"{name}()", line, t, src))
    return issues


def _fixed_program(arg: ast.AST) -> bool:
    """True for shlex.split(<expr>) whose text starts with a literal 'program ' prefix."""
    if not (isinstance(arg, ast.Call) and dotted(arg.func) in ('shlex.split', 'split') and arg.args):
        return False
    e = arg.args[0]
    while isinstance(e, ast.BinOp) and isinstance(e.op, ast.Add):
        e = e.left
    if isinstance(e, ast.JoinedStr) and e.values:
        e = e.values[0]
    return (isinstance(e, ast.Constant) and isinstance(e.value, str)
            and bool(e.value.strip()) and ' ' in e.value.lstrip())
