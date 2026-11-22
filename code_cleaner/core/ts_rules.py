"""
Code Cleaner - tree-sitter rule ports (v1.2)
ML Innovations - M. L. McKnight
Co-author: Korg (AI assistant, Grok Bot) - code review, bug fixes, v1.1/v1.2 engineering

Used only when tree-sitter and the grammar are installed. Each function takes the issues
produced by the pattern-based tiers and returns a refined list:
  * syntax:    real parse errors (exact line) instead of the brace-count heuristic
  * functions: AST function list (names, spans, per-function complexity)
  * security:  call-based rules re-implemented on call nodes (no matches in declarations,
               symbols or hash keys; multi-line calls handled), plus sink reports
  * SQL:       DELETE/UPDATE without WHERE, = NULL, SELECT *, comma joins on the AST
"""

import bisect
import re
from typing import Any, Dict, List, Optional

from .base import Issue, IssueSeverity, IssueCategory
from .treesitter import TSTree, walk, error_nodes, error_ratio
from . import ts_engine
from .ts_specs import SPECS, REPLACED

S = IssueSeverity

HEURISTIC_SYNTAX = re.compile(r"^(Unbalanced braces|\d+ block\(s\) missing 'end')")


# --------------------------------------------------------------------------
# Syntax
# --------------------------------------------------------------------------

def refine_syntax(lang: str, t: TSTree, issues: List[Issue]) -> List[Issue]:
    if lang == 'sql':           # SQL dialects vary too much for parse errors to be findings
        return issues
    heuristic = [i for i in issues if i.category == IssueCategory.SYNTAX and HEURISTIC_SYNTAX.match(i.message)]
    rest = [i for i in issues if i not in heuristic]
    errs = error_nodes(t, limit=3)
    if not errs:
        return rest              # heuristic fired but the real parser accepts the file
    if heuristic:
        for line, desc in errs:
            rest.append(Issue(severity=S.HIGH, category=IssueCategory.SYNTAX,
                              message=f"Syntax error: {desc} (tree-sitter)", line=line,
                              rule_id='ts-syntax-error',
                              suggestion="Fix the syntax near this line"))
    else:
        line, desc = errs[0]
        rest.append(Issue(severity=S.LOW, category=IssueCategory.SYNTAX,
                          message=f"Parser could not understand the code here ({desc}) - "
                                  f"possible syntax error or unsupported macro/dialect",
                          line=line, rule_id='ts-parse-warning'))
    return rest


# --------------------------------------------------------------------------
# Functions (used by the parsers' get_functions when tree['ts'] is present)
# --------------------------------------------------------------------------

def _slice(t: TSTree, text: str, a_byte: int, b_byte: int) -> str:
    return text[t.char_offset(a_byte):t.char_offset(b_byte)]


def merge_functions(lang: str, tree: Dict[str, Any], regex_funcs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """AST functions are authoritative for which functions exist, their spans and complexity.
    Language-specific keys computed by the regex parser are kept when the same function is
    found there (same name, within 2 lines)."""
    t: Optional[TSTree] = tree.get('ts') if isinstance(tree, dict) else None
    spec = SPECS.get(lang)
    if t is None or spec is None:
        return regex_funcs
    if t.has_error and error_ratio(t) > 0.2:
        return regex_funcs       # badly broken file: keep the heuristic result
    stripped = tree.get('stripped', t.code)
    # name -> sorted [(line, order, func)] so each lookup is a bisect, not a scan (files with
    # thousands of same-named functions were quadratic)
    by_name: Dict[str, List[Any]] = {}
    for k, f in enumerate(regex_funcs):
        by_name.setdefault(f['name'].split('::')[-1].split('.')[-1], []).append((f['line'], k, f))
    for v in by_name.values():
        v.sort(key=lambda e: (e[0], e[1]))
    slines = stripped.split('\n') if lang == 'ruby' else None
    out = []
    for af in ts_engine.functions(t, spec):
        short = af['name'].split('::')[-1].split('.')[-1]
        match = None
        cands = by_name.get(short)
        if cands:
            lo = min(af['line'] - 2, af['start_line'])
            hi = max(af['line'] + 2, af['end_line'])
            i0 = bisect.bisect_left(cands, (lo, -1))
            best = None
            for line, k, rf in cands[i0:]:
                if line > hi:
                    break
                if abs(line - af['line']) <= 2 or af['start_line'] <= line <= af['end_line']:
                    if best is None or k < best[0]:
                        best = (k, rf)
            match = best[1] if best else None
        node, body = af['node'], af['body_node']
        if match is not None:
            f = dict(match)
        else:
            f = {'name': af['name'], 'params': [], 'params_list': [], 'ret': '', 'post': '', 'mods': '',
                 'modifiers': [], 'return_type': '', 'is_async': False, 'receiver': None,
                 'visibility': 'public', 'self': node.type == 'singleton_method', 'public': False}
            if spec.params_of:
                ps = spec.params_of(t, node)
                f['params_list'] = [f"{ty} {p}".strip() for p, ty in ps]
            if lang == 'rust':
                f['public'] = any(c.type == 'visibility_modifier' for c in node.children)
            if lang == 'go' and node.type == 'method_declaration':
                r = node.child_by_field_name('receiver')
                f['receiver'] = t.text(r)[1:-1] if r is not None else None
            if lang in ('csharp', 'cpp'):
                mods = [t.text(c) for c in node.children if c.type in ('modifier', 'storage_class_specifier',
                                                                       'virtual', 'type_qualifier')]
                f['modifiers'] = mods
                f['mods'] = ' '.join(mods)
                f['is_async'] = 'async' in mods
        f['name'] = af['name'] if match is None else f['name']
        f['line'] = af['line']
        f['end_line'] = af['end_line']
        f['complexity'] = af['complexity']
        if body is not None:
            if lang == 'ruby':
                f['body'] = '\n'.join(slines[af['start_line'] - 1:af['end_line']])
            else:
                f['body'] = _slice(t, stripped, body.start_byte + 1, max(body.start_byte + 1, body.end_byte - 1))
                f['body_start'] = t.char_offset(body.start_byte + 1)
                f['body_end'] = t.char_offset(max(body.start_byte + 1, body.end_byte - 1))
            f['header'] = _slice(t, stripped, node.start_byte, body.start_byte)
        else:
            f.setdefault('body', '')
            f.setdefault('header', _slice(t, stripped, node.start_byte, node.end_byte))
        out.append(f)
    if t.has_error and len(out) < len(regex_funcs):
        return regex_funcs
    return out


def file_complexity(lang: str, tree: Dict[str, Any]) -> Optional[int]:
    t = tree.get('ts') if isinstance(tree, dict) else None
    spec = SPECS.get(lang)
    if t is None or spec is None:
        return None
    return ts_engine.complexity(t, t.root, spec, skip_nested=False)


# --------------------------------------------------------------------------
# Security: sink rules + taint
# --------------------------------------------------------------------------

def _src_line(code_lines: List[str], line: int) -> str:
    return code_lines[line - 1].strip() if 0 < line <= len(code_lines) else ''


def run_engine(lang: str, t: TSTree, track_taint: bool) -> Optional[ts_engine.TaintEngine]:
    spec = SPECS.get(lang)
    if spec is None:
        return None
    eng = ts_engine.TaintEngine(t, spec, track_taint)
    eng.run()
    return eng


def refine_security(lang: str, t: TSTree, code: str, issues: List[Issue], track_taint: bool,
                    replace: bool = True) -> List[Issue]:
    """Replace the call-based pattern rules for `lang` with AST sink reports and add taint
    findings. `replace=False` (JavaScript) keeps all existing findings and only adds taint."""
    eng = run_engine(lang, t, track_taint)
    if eng is None:
        return issues
    lines = code.split('\n')
    pat = REPLACED.get(lang) if replace else None
    if pat is not None:
        issues = [i for i in issues if not (i.category == IssueCategory.SECURITY and pat.search(i.message))]
    for info, sink, taint, _st in eng.calls:           # pass 1: rule reports
        if replace and sink.report is not None:
            r = sink.report(info)
            if r is not None:
                sev, msg, sugg = r
                issues.append(Issue(severity=sev, category=IssueCategory.SECURITY, message=msg,
                                    line=info.line, cwe_id=sink.report_cwe, code=_src_line(lines, info.line),
                                    suggestion=sugg))
    for info, sink, taint, _st in eng.calls:           # pass 2: taint (merged into reports)
        if taint is not None and sink.kind:
            name = sink.name or (info.callee.split('(')[0] + '()' if info.callee != '`' else 'backticks')
            ts_engine.merge_taint(issues, ts_engine.taint_issue(
                sink.kind, name, info.line, taint, _src_line(lines, info.line), sink.severity))
    for node, sink, st in eng.assign_hits:
        line = t.line(node)
        if st.taint is not None and sink.kind and not (sink.remote_only and st.taint[2]):
            lhs = node.child_by_field_name(SPECS[lang].assign_types[node.type][0])
            name = ts_engine.squeeze(t.text(lhs)) if lhs is not None else 'assignment'
            ts_engine.merge_taint(issues, ts_engine.taint_issue(
                sink.kind, f"{name} assignment", line, st.taint, _src_line(lines, line), sink.severity))
        elif replace and sink.kind == 'sql-injection' and st.sqldyn:
            issues.append(Issue(severity=S.CRITICAL, category=IssueCategory.SECURITY,
                                message="SQL injection risk - use parameters", line=line, cwe_id='CWE-89',
                                code=_src_line(lines, line), suggestion="Use SqlParameter"))
    return issues


# --------------------------------------------------------------------------
# SQL (tree-sitter-sql)
# --------------------------------------------------------------------------

SQL_PORTED = re.compile(r"^(DELETE/UPDATE without WHERE|Use IS NULL / IS NOT NULL|Avoid SELECT \*|"
                        r"Potential cartesian join)")


def _has_child(node, ty: str) -> bool:
    return any(c.type == ty for c in node.children)


def refine_sql(t: TSTree, issues: List[Issue]) -> List[Issue]:
    """Re-check four statement-level rules on the AST for every statement that parsed cleanly;
    statements with parse errors keep the pattern-based result."""
    clean_lines = set()
    new: List[Issue] = []
    for st in t.root.named_children:
        if st.type != 'statement' or st.has_error:
            continue
        clean_lines.update(range(t.line(st), t.end_line(st) + 1))
        kids = {c.type: c for c in st.named_children}
        # DELETE / UPDATE without their own WHERE (subquery WHEREs do not count)
        if 'delete' in kids or 'update' in kids:
            where = False
            for c in st.named_children:
                if c.type == 'where':
                    where = True
                for d in c.named_children:
                    if d.type == 'where':
                        where = True
            if not where:
                new.append(Issue(severity=S.HIGH, category=IssueCategory.LOGIC,
                                 message="DELETE/UPDATE without WHERE affects all rows", line=t.line(st),
                                 suggestion="Add a WHERE clause (or use TRUNCATE intentionally)"))
        # comma joins without WHERE in the same SELECT
        for frm in walk(st):
            if frm.type != 'from':
                continue
            rels = [c for c in frm.named_children if c.type == 'relation']
            commas = [c for c in frm.children if c.type == ',']
            if len(rels) > 1 and commas and not _has_child(frm, 'where'):
                new.append(Issue(severity=S.HIGH, category=IssueCategory.PERFORMANCE,
                                 message="Potential cartesian join - comma-joined tables without WHERE",
                                 line=t.line(st), suggestion="Use explicit JOIN with ON clause"))
                break
        for n in walk(st):
            if n.type == 'binary_expression':
                op = n.child_by_field_name('operator')
                l, r = n.child_by_field_name('left'), n.child_by_field_name('right')
                if op is not None and t.text(op) in ('=', '<>', '!=') and any(
                        x is not None and x.type == 'literal' and _has_child(x, 'keyword_null') for x in (l, r)):
                    new.append(Issue(severity=S.HIGH, category=IssueCategory.LOGIC,
                                     message="Use IS NULL / IS NOT NULL instead of = NULL", line=t.line(n),
                                     suggestion="WHERE column IS NULL"))
            elif n.type == 'all_fields':
                p = n.parent
                inside_call = False
                while p is not None and p is not st:
                    if p.type in ('invocation', 'exists', 'subquery') or (p.type == 'binary_expression'):
                        inside_call = p.type != 'subquery' or _in_exists(p)
                        if inside_call:
                            break
                    p = p.parent
                if not inside_call:
                    new.append(Issue(severity=S.MEDIUM, category=IssueCategory.SYNTAX,
                                     message="Avoid SELECT * - specify columns explicitly", line=t.line(n),
                                     suggestion="List specific columns needed"))
    kept = [i for i in issues if not (SQL_PORTED.match(i.message) and i.line in clean_lines)]
    return kept + new


def _in_exists(node) -> bool:
    p = node.parent
    return p is not None and p.type in ('exists',)
