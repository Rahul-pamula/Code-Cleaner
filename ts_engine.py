"""
Code Cleaner - generic tree-sitter engine (v1.2)
ML Innovations - M. L. McKnight
Co-author: Korg (AI assistant, Grok Bot) - code review, bug fixes, v1.1/v1.2 engineering

Language-independent pieces driven by a per-language LangSpec (see ts_specs.py):
  * function extraction (name, lines, body, AST cyclomatic complexity)
  * sink matching on real call nodes (never on comments, strings or declarations)
  * intra-procedural taint tracking: untrusted sources -> assignments -> dangerous sinks
"""

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Pattern, Sequence, Set, Tuple

from .base import Issue, IssueSeverity, IssueCategory
from .treesitter import TSTree, walk

SQL_WORDS = re.compile(r'\b(?:SELECT\s+[\s\S]+?\s+FROM|INSERT\s+INTO|UPDATE\s+\S+\s+SET|DELETE\s+FROM|'
                       r'DROP\s+TABLE|WHERE\s+\w+\s*(?:=|<|>|LIKE|IN)|MERGE\s+INTO|REPLACE\s+INTO)', re.I)
_WS = re.compile(r'\s+')

SEV_RANK = {IssueSeverity.CRITICAL: 0, IssueSeverity.HIGH: 1, IssueSeverity.MEDIUM: 2,
            IssueSeverity.LOW: 3, IssueSeverity.INFO: 4}

# Default severity / CWE / advice per taint kind
TAINT_KINDS = {
    'code-injection':    ('CWE-95',  IssueSeverity.CRITICAL, 'Never evaluate untrusted input; parse it instead'),
    'command-injection': ('CWE-78',  IssueSeverity.CRITICAL, 'Pass an argument list without a shell and validate input'),
    'sql-injection':     ('CWE-89',  IssueSeverity.CRITICAL, 'Use parameterized queries / bind variables'),
    'deserialization':   ('CWE-502', IssueSeverity.HIGH, 'Never deserialize untrusted data with this API'),
    'template-injection': ('CWE-1336', IssueSeverity.CRITICAL, 'Render a fixed template and pass data as context'),
    'path-traversal':    ('CWE-22',  IssueSeverity.HIGH, 'Normalise the path and check it stays inside an allowed folder'),
    'xss':               ('CWE-79',  IssueSeverity.HIGH, 'Escape/encode output or use textContent'),
    'ssrf':              ('CWE-918', IssueSeverity.HIGH, 'Validate the URL against an allow-list of hosts'),
    'open-redirect':     ('CWE-601', IssueSeverity.MEDIUM, 'Only redirect to relative paths or allow-listed hosts'),
    'format-string':     ('CWE-134', IssueSeverity.HIGH, 'Use a constant format string, e.g. printf("%s", value)'),
    'dynamic-dispatch':  ('CWE-470', IssueSeverity.HIGH, 'Map input to an allow-list of methods/classes'),
}
KIND_TITLES = {k: k.replace('-', ' ') for k in TAINT_KINDS}
KIND_TITLES['xss'] = 'cross-site scripting'
KIND_TITLES['ssrf'] = 'server-side request forgery'


def squeeze(s: str) -> str:
    return _WS.sub('', s)


@dataclass
class Sink:
    kind: str                         # key of TAINT_KINDS
    callee: Pattern                   # fullmatch against whitespace-free callee text
    args: Optional[Tuple[int, ...]] = None   # dangerous argument positions (None = all)
    name: Optional[str] = None        # display name (default: callee text)
    # v1.1-equivalent reporting for the tree-sitter path. Called with a CallInfo; returns
    # (severity, message, suggestion) or None. Used when the regex rule it replaces is dropped.
    report: Optional[Callable[['CallInfo'], Optional[Tuple[IssueSeverity, str, Optional[str]]]]] = None
    report_cwe: Optional[str] = None
    only_if: Optional[Callable[['CallInfo'], bool]] = None   # extra guard for taint reporting
    check_receiver: bool = False      # also treat taint in the callee/receiver (x.constantize)
    severity: Optional[IssueSeverity] = None   # override TAINT_KINDS severity
    remote_only: bool = False         # ignore local sources (env vars, files) for this sink


@dataclass
class LangSpec:
    lang: str
    function_types: Set[str]
    decision_types: Set[str]
    binary_types: Set[str]
    bool_ops: Set[str]
    call_types: Dict[str, Tuple[Tuple[str, ...], Optional[str]]]   # type -> (callee fields, args field)
    assign_types: Dict[str, Tuple[str, Optional[str]]]             # type -> (lhs field, rhs field|None)
    ident_types: Set[str]
    string_types: Set[str]
    interp_types: Set[str]
    literal_types: Set[str]
    comment_types: Set[str] = field(default_factory=lambda: {'comment', 'line_comment', 'block_comment'})
    sources: List[Tuple[Pattern, str]] = field(default_factory=list)
    out_arg_sources: List[Tuple[Pattern, int]] = field(default_factory=list)   # (callee, arg idx | -1 all)
    sanitizers: Optional[Pattern] = None
    sinks: List[Sink] = field(default_factory=list)
    assign_sinks: List[Tuple[Pattern, Sink]] = field(default_factory=list)       # lhs regex -> sink
    handler_params: Optional[Callable[['TSTree', Any, List[Tuple[str, str]]], Set[str]]] = None
    name_of: Optional[Callable[['TSTree', Any], Tuple[str, Any]]] = None
    params_of: Optional[Callable[['TSTree', Any], List[Tuple[str, str]]]] = None
    body_field: str = 'body'
    callee_text: Optional[Callable[['TSTree', Any], str]] = None
    args_of: Optional[Callable[['TSTree', Any], List[Any]]] = None
    source_node_types: Set[str] = field(default_factory=set)   # node types whose text is matched against sources
    local_sources: List[Tuple[Pattern, str]] = field(default_factory=list)  # env vars, files, argv
    literal_idents: Set[str] = field(default_factory=lambda: {'NULL', 'nullptr', 'nil', 'null', 'None',
                                                              'undefined', 'true', 'false', 'True', 'False'})
    binding_hooks: Dict[str, Callable] = field(default_factory=dict)   # node type -> fn(engine, node, env)


@dataclass
class ExprState:
    taint: Optional[Tuple[str, int, bool]] = None   # (source label, line, local source?)
    dynamic: bool = False                     # contains identifiers/calls (not a pure literal)
    sql: bool = False                         # contains an SQL-looking string literal
    sqldyn: bool = False                      # dynamic string built with SQL text
    node: Any = None

    @property
    def literal(self) -> bool:
        return not self.dynamic and self.taint is None


@dataclass
class CallInfo:
    t: TSTree
    node: Any
    callee: str               # whitespace-free callee text
    args: List[Any]
    states: List[ExprState]
    line: int

    def arg_text(self, i: int) -> str:
        return self.t.text(self.args[i]) if i < len(self.args) else ''

    def is_literal(self, i: int) -> bool:
        return i < len(self.states) and self.states[i].literal

    def all_literal(self) -> bool:
        return all(s.literal for s in self.states)


# --------------------------------------------------------------------------
# Generic AST helpers
# --------------------------------------------------------------------------

def named_children(node, spec: LangSpec) -> List[Any]:
    return [c for c in node.named_children if c.type not in spec.comment_types]


def default_callee_text(t: TSTree, node, spec: LangSpec) -> str:
    fields, _ = spec.call_types[node.type]
    parts = []
    for f in fields:
        c = node.child_by_field_name(f)
        if c is not None:
            parts.append(t.text(c))
    return squeeze('.'.join(parts))


def default_args(t: TSTree, node, spec: LangSpec) -> List[Any]:
    _, af = spec.call_types[node.type]
    if af is None:
        return []
    a = node.child_by_field_name(af)
    if a is None:
        return []
    out = []
    for c in named_children(a, spec):
        if c.type == 'argument' and c.named_child_count:       # C#: argument wrapper
            kids = named_children(c, spec)
            c = kids[-1] if kids else c
        out.append(c)
    return out


def callee_of(t: TSTree, node, spec: LangSpec) -> str:
    return spec.callee_text(t, node) if spec.callee_text else default_callee_text(t, node, spec)


def args_of(t: TSTree, node, spec: LangSpec) -> List[Any]:
    return spec.args_of(t, node) if spec.args_of else default_args(t, node, spec)


def function_name(t: TSTree, node, spec: LangSpec) -> Tuple[str, Any]:
    if spec.name_of:
        return spec.name_of(t, node)
    n = node.child_by_field_name('name')
    return (t.text(n), n) if n is not None else ('', None)


def complexity(t: TSTree, node, spec: LangSpec, skip_nested: bool = True) -> int:
    """1 + decision points; nested function bodies excluded when skip_nested."""
    cx = 1
    stack = list(node.children)
    while stack:
        n = stack.pop()
        if skip_nested and n.type in spec.function_types:
            continue
        if n.type in spec.decision_types:
            cx += 1
        elif n.type in spec.binary_types:
            op = n.child_by_field_name('operator')
            if op is not None and t.text(op) in spec.bool_ops:
                cx += 1
        stack.extend(n.children)
    return cx


def functions(t: TSTree, spec: LangSpec) -> List[Dict[str, Any]]:
    """Function/method definitions with name, line (of the name), end line, complexity."""
    out = []
    for n in walk(t.root):
        if n.type not in spec.function_types:
            continue
        name, name_node = function_name(t, n, spec)
        if not name:
            continue
        body = n.child_by_field_name(spec.body_field)
        out.append({'name': name, 'node': n, 'body_node': body,
                    'line': t.line(name_node if name_node is not None else n),
                    'start_line': t.line(n), 'end_line': t.end_line(n),
                    'complexity': complexity(t, n, spec)})
    out.sort(key=lambda f: f['line'])
    return out


# --------------------------------------------------------------------------
# Taint engine
# --------------------------------------------------------------------------

class TaintEngine:
    """Intra-procedural, flow-sensitive-in-order taint tracking over a tree-sitter AST.

    Each function is a scope that starts from its enclosing scope's state (closures),
    plus parameters marked as untrusted by spec.handler_params (web handlers, main's argv).
    Statements are processed in source order; the pass is run twice so loop-carried flows
    are seen. Reassigning a variable with a clean value removes its taint."""

    def __init__(self, t: TSTree, spec: LangSpec, track_taint: bool = True):
        self.t = t
        self.spec = spec
        self.track = track_taint
        self.calls: List[Tuple[CallInfo, Optional[Sink], Optional[Tuple[str, int]], Optional[ExprState]]] = []
        self.assign_hits: List[Tuple[Any, Sink, ExprState]] = []
        self._assign_cache: Dict[int, ExprState] = {}
        self._src_memo: Dict[str, Optional[Tuple[str, bool]]] = {}

    # ---- expression evaluation ----
    def source_label(self, node) -> Optional[Tuple[str, bool]]:
        if node.end_byte - node.start_byte > 600:
            return None
        txt = squeeze(self.t.text(node))
        if len(txt) > 400:
            return None
        memo = self._src_memo
        if txt in memo:
            return memo[txt]
        memo[txt] = self._source_label(txt)
        return memo[txt]

    def _source_label(self, txt: str) -> Optional[Tuple[str, bool]]:
        for pat, label in self.spec.sources:
            if pat.search(txt):
                return (label, False)
        for pat, label in self.spec.local_sources:
            if pat.search(txt):
                return (label, True)
        return None

    def _mk(self, lab, node):
        return (lab[0], self.t.line(node), lab[1])

    def eval_expr(self, node, env: Dict[str, Tuple[str, int]], sqlvars: Set[str]) -> ExprState:
        st = ExprState(node=node)
        if node is None:
            return st
        spec = self.spec
        stack = [node]
        seen = 0
        while stack:
            n = stack.pop()
            seen += 1
            if seen > 20000:
                st.dynamic = True
                break
            ty = n.type
            if ty in spec.comment_types:
                continue
            if n is not node and ty in spec.assign_types:
                # nested assignment (a = b = src): reuse its already computed value
                prev = self._assign_cache.get(n.id)
                if prev is not None:
                    st.dynamic = st.dynamic or prev.dynamic
                    st.sql = st.sql or prev.sql
                    if st.taint is None and prev.taint is not None:
                        st.taint = prev.taint
                    continue
            if ty in spec.call_types:
                st.dynamic = True
                callee = callee_of(self.t, n, spec)
                if spec.sanitizers is not None and spec.sanitizers.fullmatch(callee):
                    continue                     # sanitized: ignore everything inside
                if self.track and st.taint is None:
                    lab = self.source_label(n)
                    if lab:
                        st.taint = self._mk(lab, n)
            elif ty in spec.ident_types:
                name = self.t.text(n)
                if name in spec.literal_idents:
                    continue
                st.dynamic = True
                if name in sqlvars:
                    st.sqldyn = st.sql = True
                if self.track and st.taint is None:
                    if name in env:
                        st.taint = env[name]
                    else:
                        lab = self.source_label(n)
                        if lab:
                            st.taint = self._mk(lab, n)
                continue
            elif ty in spec.source_node_types:
                st.dynamic = True
                key = squeeze(self.t.text(n))
                if self.track and st.taint is None:
                    if key in env:
                        st.taint = env[key]
                    else:
                        lab = self.source_label(n)
                        if lab:
                            st.taint = self._mk(lab, n)
            elif ty in spec.string_types:
                if SQL_WORDS.search(self.t.text(n)):
                    st.sql = True
            elif ty in spec.interp_types:
                st.dynamic = True
            stack.extend(n.children)
        if st.sql and st.dynamic:
            st.sqldyn = True
        return st

    # ---- binding helpers ----
    def lhs_names(self, node) -> List[str]:
        if node is None:
            return []
        if node.type in self.spec.ident_types:
            return [self.t.text(node)]
        if node.type in self.spec.source_node_types:       # obj.field / this.x / @ivar
            return [squeeze(self.t.text(node))]
        if node.end_byte - node.start_byte > 500 or node.type in self.spec.assign_types:
            return []          # not a real binding target (error recovery on garbage input)
        names = []
        for n in walk(node, skip_types=tuple(self.spec.call_types) + tuple(self.spec.assign_types)):
            if n.type in self.spec.ident_types or n.type.endswith('identifier_pattern'):
                names.append(self.t.text(n))
        return names

    def rhs_of(self, node, rhs_field: Optional[str], lhs):
        if rhs_field:
            r = node.child_by_field_name(rhs_field)
            if r is not None:
                return r
        kids = [c for c in named_children(node, self.spec)
                if lhs is None or (c.start_byte, c.end_byte) != (lhs.start_byte, lhs.end_byte)]
        return kids[-1] if kids and (lhs is None or kids[-1].start_byte >= lhs.end_byte) else None

    # ---- scopes ----
    def scopes(self):
        """(scope node, parent scope node) in pre-order: the file, then each function."""
        out = [(self.t.root, None)]
        stack = [(self.t.root, self.t.root)]
        while stack:
            n, parent = stack.pop()
            for c in n.children:
                if c.type in self.spec.function_types or c.type in EXTRA_SCOPE_TYPES.get(self.spec.lang, ()):
                    out.append((c, parent))
                    stack.append((c, c))
                else:
                    stack.append((c, parent))
        return out

    def scope_events(self, scope):
        """Assignment and call nodes belonging to `scope` (not to nested functions), in order."""
        spec = self.spec
        events = []
        stack = list(reversed(scope.children))
        nested = spec.function_types | set(EXTRA_SCOPE_TYPES.get(spec.lang, ()))
        while stack:
            n = stack.pop()
            if n.type in nested:
                continue
            if n.type in spec.assign_types or n.type in spec.call_types or n.type in spec.binding_hooks:
                events.append(n)
            stack.extend(reversed(n.children))
        events.sort(key=lambda n: ((n.end_byte, -n.start_byte) if n.type in spec.assign_types else (n.start_byte, 0)))
        return events

    def run(self) -> None:
        spec = self.spec
        final_env: Dict[int, Dict[str, Tuple[str, int]]] = {}
        final_sql: Dict[int, Set[str]] = {}
        for scope, parent in self.scopes():
            env: Dict[str, Tuple[str, int]] = dict(final_env.get(parent.id, {})) if parent is not None else {}
            sqlvars: Set[str] = set(final_sql.get(parent.id, set())) if parent is not None else set()
            if scope.type in spec.function_types and spec.handler_params and self.track:
                params = spec.params_of(self.t, scope) if spec.params_of else []
                for name in spec.handler_params(self.t, scope, params):
                    env[name] = (f"request/handler parameter '{name}'", self.t.line(scope), False)
            events = self.scope_events(scope)
            for rnd in (0, 1):
                record = rnd == 1
                for n in events:
                    if n.type in spec.binding_hooks:
                        spec.binding_hooks[n.type](self, n, env)
                        if n.type not in spec.call_types and n.type not in spec.assign_types:
                            continue
                    if n.type in spec.assign_types:
                        self._assign(n, env, sqlvars, record)
                    else:
                        self._call(n, env, sqlvars, record)
            final_env[scope.id] = env
            final_sql[scope.id] = sqlvars

    def _assign(self, n, env, sqlvars, record):
        lf, rf = self.spec.assign_types[n.type]
        lhs = n.child_by_field_name(lf) if lf else None
        rhs = self.rhs_of(n, rf, lhs)
        if lhs is None or rhs is None:
            return
        st = self.eval_expr(rhs, env, sqlvars)
        self._assign_cache[n.id] = st
        names = self.lhs_names(lhs)
        op = n.child_by_field_name('operator')
        augmented = op is not None and self.t.text(op) not in ('=', ':=')
        for name in names:
            if st.taint is not None:
                env[name] = st.taint
            elif not augmented:
                env.pop(name, None)
            if st.sqldyn or (augmented and name in sqlvars) or (st.sql and augmented):
                sqlvars.add(name)
            elif not augmented and st.literal and name in sqlvars:
                sqlvars.discard(name)
        if record:
            lhs_txt = squeeze(self.t.text(lhs))
            for pat, sink in self.spec.assign_sinks:
                if pat.search(lhs_txt):
                    self.assign_hits.append((n, sink, st))
                    break

    def _call(self, n, env, sqlvars, record):
        spec = self.spec
        callee = callee_of(self.t, n, spec)
        if not callee or len(callee) > 300:
            return
        args = args_of(self.t, n, spec)
        # output-argument sources: fgets(buf, ...), read_line(&mut s), fmt.Scan(&x) ...
        if self.track:
            for pat, idx in spec.out_arg_sources:
                if pat.search(callee):
                    targets = args if idx == -1 else args[idx:idx + 1]
                    for a in targets:
                        for name in self.lhs_names(a):
                            env[name] = (f"{callee.split('(')[0]}()", self.t.line(n), False)
                    break
        if not record:
            return
        matched = None
        for sink in spec.sinks:
            if sink.callee.fullmatch(callee):
                matched = sink
                break
        if matched is None:
            return
        states = [self.eval_expr(a, env, sqlvars) for a in args]
        info = CallInfo(self.t, n, callee, args, states, self.t.line(n))
        positions = range(len(args)) if matched.args is None else [i for i in matched.args if i < len(args)]
        taint = None
        taint_state = None
        cands = [states[i] for i in positions]
        if matched.check_receiver:
            fn = n.child_by_field_name(spec.call_types[n.type][0][0]) if spec.call_types[n.type][0] else None
            if fn is not None:
                cands.append(self.eval_expr(fn, env, sqlvars))
        for s in cands:
            if s.taint is not None and not (matched.remote_only and s.taint[2]):
                taint, taint_state = s.taint, s
                break
        if taint is not None and matched.only_if is not None and not matched.only_if(info):
            taint = None
        self.calls.append((info, matched, taint, taint_state))


# per-language node types that open their own scope besides spec.function_types
EXTRA_SCOPE_TYPES: Dict[str, Tuple[str, ...]] = {}


def taint_issue(kind: str, sink_name: str, line: int, taint: Tuple[str, int, bool], code: str = '',
                severity: Optional[IssueSeverity] = None) -> Issue:
    """Issue for a source->sink flow. Local sources (environment, files, command line) are
    one level less severe than remote ones (request data, stdin from users)."""
    cwe, sev, advice = TAINT_KINDS[kind]
    label, src_line = taint[0], taint[1]
    local = len(taint) > 2 and taint[2]
    sev = severity or sev
    if local and sev == IssueSeverity.CRITICAL:
        sev = IssueSeverity.HIGH
    severity = sev
    return Issue(
        severity=severity, category=IssueCategory.SECURITY,
        message=f"Tainted data reaches {sink_name} ({KIND_TITLES[kind]}): from {label} on line {src_line}",
        line=line, cwe_id=cwe, code=code, suggestion=advice, rule_id=f"taint-{kind}",
        trace=[{'line': src_line, 'note': f"untrusted source: {label}"},
               {'line': line, 'note': f"reaches sink {sink_name}"}])


def merge_taint(issues: List[Issue], new: Issue) -> None:
    """Attach a taint finding to an existing finding on the same line with the same CWE
    (upgrading its severity and recording the trace), or add it."""
    for i in issues:
        if i.line == new.line and i.category == IssueCategory.SECURITY and (
                (i.cwe_id and i.cwe_id == new.cwe_id) or (i.rule_id and i.rule_id == new.rule_id)):
            if SEV_RANK[new.severity] < SEV_RANK[i.severity]:
                i.severity = new.severity
            if 'Tainted data' not in i.message and 'tainted input' not in i.message:
                label, src_line = new.trace[0]['note'].replace('untrusted source: ', ''), new.trace[0]['line']
                i.message = f"{i.message} [tainted input: {label} on line {src_line}]"
            i.trace = new.trace
            i.rule_id = new.rule_id
            return
    issues.append(new)
