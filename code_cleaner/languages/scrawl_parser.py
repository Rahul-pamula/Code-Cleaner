"""
SCRAWL Language Parser (ROSETTA pseudocode, *.rosetta and *.scrawl)
ML Innovations - M. L. McKnight
ml.innovations.research.lab@gmail.com | 662-295-2269
Pheba, Mississippi
December 2026
SCRAWL created by M. L. McKnight / ML Innovations Research Lab
Contributor: Korg (AI assistant, Grok Bot) - SCRAWL language support

Reads ROSETTA text the way the ROSETTA v1.1 compiler (compile_line / compile_program) does:
  * blank lines and lines starting with '#' are skipped;
  * an inline comment starts at the first "  #" (two spaces, then '#');
  * built-in macros are tried first, then the statement forms in compiler order (first match
    wins, matched from the start of the line);
  * a line that matches nothing, or whose operands do not convert, is dropped by
    compile_program(strict=False) and raises CompileError with strict=True.
Each kept statement is one instruction (a macro keeps only its first expanded instruction).

Two canonical readable forms are accepted on top of the compiler's own (decided 2026-12-04, see
docs/languages/scrawl/DECISIONS.md): the all-named consensus.vote(proposal=, agent=, vote=) and the
Darmok form lex.call("<phrase>"). The ROSETTA compiler does not read them yet.
"""

import re
from typing import Any, Dict, List, Optional, Tuple

from ..core.base import Language, LanguageParser
from . import scrawl_isa as isa

KIND_NAMES = {'r': 'register', 'i': 'integer', 'f': 'number', 's': 'seed', 'a': 'agent list',
              'p': 'resource id', 'n': 'snapshot id', 'd': 'shape', 'g': 'range list', 'x': 'text'}


def _int(text: str, base: int = 10) -> int:
    return int(text.strip(), base)


def parse_register(text: str) -> Tuple[Optional[str], int]:
    """ROSETTA _parse_reg: (bank prefix or None, index). Raises ValueError like the compiler."""
    name = text.strip()
    for prefix in ('TR', 'CR', 'R'):
        if name.startswith(prefix):
            return prefix, _int(name[len(prefix):])
    if name.startswith('func_'):
        return None, _int(name[5:], 16)
    return None, _int(name)


def _prefixed(text: str, prefix: str) -> int:
    text = text.strip()
    return _int(text[len(prefix):]) if text.startswith(prefix) else _int(text)


def _mode(text: str, table: str) -> int:
    name = text.strip().upper()
    names = isa.MODES[table]
    return names.index(name) if name in names else _int(name)


def _agents(text: str) -> Dict[str, Any]:
    ids, ignored = [], []
    for part in text.split(','):
        part = part.strip()
        if part.startswith('agent_'):
            ids.append(_int(part[6:]))
        elif part:
            ignored.append(part)
    return {'ids': ids, 'ignored': ignored}


def _ranges(text: str) -> List[Tuple[int, int]]:
    out = []
    for r in text.split(','):
        parts = r.strip().split(':')
        out.append((_int(parts[0]), _int(parts[1])))
    return out


_CONVERT = {
    'r': parse_register,
    'i': _int,
    'f': float,
    's': lambda t: _int(t, 16) if t.strip()[:2] in ('0x', '0X') else _int(t),
    'a': _agents,
    'p': lambda t: _prefixed(t, 'resource_'),
    'n': lambda t: _prefixed(t, 'snapshot_'),
    'd': lambda t: [_int(d) for d in t.split(',')],
    'g': _ranges,
    'x': lambda t: t,
}


def convert_operand(kind: str, text: str):
    """Value the compiler handler would produce; raises ValueError/IndexError like it does."""
    if kind.startswith('m:'):
        return _mode(text, kind[2:])
    return _CONVERT[kind](text)


def code_part(line: str) -> str:
    """Statement text as compile_line sees it ('' for blank/comment lines)."""
    text = line.strip()
    if not text or text.startswith('#'):
        return ''
    if '  #' in text:
        text = text[:text.index('  #')].strip()
    return text


def _match_macro(text: str) -> Optional[Dict[str, Any]]:
    for name in isa.MACROS:
        m = re.match(re.escape(name) + r'\(([^)]*)\)', text)
        if m:
            args = [a.strip() for a in m.group(1).split(',') if a.strip()]
            return {'kind': 'macro', 'macro': name, 'args': args, 'mnemonic': isa.MACROS[name][0],
                    'end': m.end()}
    return None


# --------------------------------------------------------------------------- canonical forms
# Readable text forms chosen by ML Innovations (decided 2026-12-04, docs/languages/scrawl/DECISIONS.md).
# The ROSETTA v1.1 compiler does not accept them; the ROSETTA v1.3 compiler (SCRAWL v1.3.0) does. Code Cleaner reads them
# as the instruction the v1.2 VM would run:
#   consensus.vote(proposal=1, agent=0, vote=APPROVE)  -> C_VOTE (prop, agent, vote)
#   lex.call("Heartbeat at Cafe")                      -> LEX_CALL (id, params...)
VOTE_FIELDS = ('proposal', 'agent', 'vote', 'evidence')


def _call_body(text: str, prefix: str) -> Optional[Tuple[str, int]]:
    """Text between the parentheses of `prefix(...)` and the index just past the closing one."""
    depth, quote = 0, False
    for pos in range(len(prefix) - 1, len(text)):
        ch = text[pos]
        if ch == '"':
            quote = not quote
        elif not quote and ch == '(':
            depth += 1
        elif not quote and ch == ')':
            depth -= 1
            if depth == 0:
                return text[len(prefix):pos], pos + 1
    return None


def _split_args(body: str) -> List[str]:
    """Split on commas that are not inside double quotes or brackets."""
    parts, cur, quote, depth = [], [], False, 0
    for ch in body:
        if ch == '"':
            quote = not quote
        elif not quote and ch in '([':
            depth += 1
        elif not quote and ch in ')]':
            depth -= 1
        if ch == ',' and not quote and depth == 0:
            parts.append(''.join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    if ''.join(cur).strip():
        parts.append(''.join(cur).strip())
    return parts


def _invalid(rule: str, problem: str, end: int) -> Dict[str, Any]:
    return {'kind': 'canonical-invalid', 'mnemonic': None, 'rule': rule, 'problem': problem, 'end': end}


def _named_args(parts: List[str]) -> Tuple[Dict[str, str], Optional[str]]:
    args: Dict[str, str] = {}
    for part in parts:
        key, eq, value = part.partition('=')
        key = key.strip()
        if not eq or not key.isidentifier():
            return args, f"'{part[:30]}' is not name=value"
        if key in args:
            return args, f"'{key}' is given twice"
        args[key] = value.strip()
    return args, None


def _match_canonical_vote(text: str) -> Optional[Dict[str, Any]]:
    """consensus.vote(proposal=P, agent=A, vote=V[, evidence=R]): every field named, any order."""
    if not text.startswith('consensus.vote(') or not re.search(r'[(,]\s*proposal\s*=', text):
        return None
    call = _call_body(text, 'consensus.vote(')
    if call is None:
        return None
    body, end = call
    rule = 'scrawl-vote-fields'
    args, err = _named_args(_split_args(body))
    if err:
        return _invalid(rule, f"consensus.vote: {err}; every field must be written name=value", end)
    unknown = [k for k in args if k not in VOTE_FIELDS]
    if unknown:
        return _invalid(rule, f"consensus.vote has no field '{unknown[0]}' "
                              f"(fields: {', '.join(VOTE_FIELDS)})", end)
    missing = [k for k in VOTE_FIELDS[:3] if k not in args]
    if missing:
        return _invalid(rule, f"consensus.vote is missing the field '{missing[0]}'", end)
    try:
        operands = [('i', args['proposal'], _prefixed(args['proposal'], 'proposal_')),
                    ('i', args['agent'], _prefixed(args['agent'], 'agent_')),
                    ('m:vote', args['vote'], _mode(args['vote'], 'vote'))]
        if 'evidence' in args:
            parse_register(args['evidence'])
    except (ValueError, IndexError):
        return _invalid(rule, "consensus.vote: proposal and agent are numbers (or proposal_N / agent_N), "
                              "vote is APPROVE, REJECT or ABSTAIN, evidence is a register", end)
    return {'kind': 'instr', 'mnemonic': 'C_VOTE', 'operands': operands, 'bad': None, 'assign': False,
            'end': end, 'form': 'canonical', 'evidence': args.get('evidence')}


def _normal_phrase(phrase: str) -> str:
    return ' '.join(phrase.split()).lower()


def _lex_target(first: str, end: int):
    """(idiom id, spelling note, error) for the first lex.call argument."""
    if first.startswith('"'):
        if len(first) < 2 or not first.endswith('"'):
            return None, None, _invalid('scrawl-idiom-form', 'lex.call: the phrase needs closing quotes', end)
        phrase = first[1:-1]
        for ident, name in isa.LEXICON.items():
            if phrase == name:
                return ident, None, None
        for ident, name in isa.LEXICON.items():
            if _normal_phrase(phrase) == _normal_phrase(name):
                return ident, name, None
        return None, None, _invalid('scrawl-idiom-unknown', f"'{phrase[:40]}' is not in the SCRAWL Idioms 1.0 "
                                    "lexicon (Heartbeat at Cafe, Named Heartbeat, The Round at Two, "
                                    "Silent Retransmit)", end)
    key, eq, value = first.partition('=')
    if key.strip() != 'id' or not eq:
        return None, None, _invalid('scrawl-idiom-form', 'lex.call starts with a quoted phrase or id=N', end)
    try:
        ident = _int(value)
    except ValueError:
        return None, None, _invalid('scrawl-idiom-form', f"lex.call: id '{value.strip()[:20]}' is not a number", end)
    if ident not in isa.LEXICON:
        return None, None, _invalid('scrawl-idiom-unknown', f"Idiom id {ident} is not assigned (the lexicon has ids "
                                    "1-4; phrases 5-16 in IDIOMS.md have no ids yet)", end)
    return ident, None, None


def _match_lex_call(text: str) -> Optional[Dict[str, Any]]:
    """lex.call("Heartbeat at Cafe"[, seed=0xCAFE, depth=16]) or lex.call(id=1[, ...])."""
    if not text.startswith('lex.call('):
        return None
    call = _call_body(text, 'lex.call(')
    if call is None:
        return _invalid('scrawl-idiom-form', 'lex.call is missing its closing parenthesis', len(text))
    body, end = call
    parts = _split_args(body)
    if not parts:
        return _invalid('scrawl-idiom-form', 'lex.call needs a phrase or id=N', end)
    ident, spelling, err = _lex_target(parts[0], end)
    if err:
        return err
    args, err_text = _named_args(parts[1:])
    if err_text:
        return _invalid('scrawl-idiom-form', f"lex.call: {err_text}", end)
    allowed = {name: kind for name, kind, _ in isa.LEX_PARAMS[ident]}
    params = {}
    for name, raw in args.items():
        if name not in allowed:
            names = ', '.join(allowed) or 'none'
            return _invalid('scrawl-idiom-param', f"'{isa.LEXICON[ident]}' takes no parameter '{name}' "
                                                  f"(parameters: {names})", end)
        try:
            params[name] = convert_operand(allowed[name], raw)
        except (ValueError, IndexError):
            return _invalid('scrawl-idiom-param', f"lex.call: '{raw[:20]}' is not a valid {KIND_NAMES[allowed[name]]} "
                                                  f"for {name}", end)
    return {'kind': 'instr', 'mnemonic': 'LEX_CALL', 'operands': [('i', parts[0], ident)], 'bad': None,
            'assign': False, 'end': end, 'form': 'canonical', 'lex_id': ident, 'lex_params': params,
            'spelling': spelling}


def _convert_all(kinds: List[str], groups) -> Tuple[list, Optional[Tuple[int, str]]]:
    operands = []
    for pos, (kind, raw) in enumerate(zip(kinds, groups), 1):
        try:
            operands.append((kind, raw, convert_operand(kind, raw)))
        except (ValueError, IndexError):
            return operands, (pos, raw)
    return operands, None


def _match_form(text: str) -> Optional[Dict[str, Any]]:
    for mnemonic, rx, kinds, assign in isa.COMPILED_FORMS:
        m = rx.match(text)
        if m:
            operands, bad = _convert_all(kinds, m.groups())
            return {'kind': 'instr', 'mnemonic': mnemonic, 'operands': operands, 'bad': bad,
                    'assign': assign, 'end': m.end(), 'form': 'rosetta-v1.1'}
    return None


def compile_statement(text: str) -> Dict[str, Any]:
    """Classify one statement: macro call, instruction form, or unknown."""
    hit = _match_canonical_vote(text) or _match_lex_call(text) or _match_macro(text) or _match_form(text)
    if hit is None:
        return {'kind': 'unknown', 'mnemonic': None, 'end': 0}
    hit['rest'] = text[hit['end']:]
    return hit


class SCRAWLParser(LanguageParser):
    """ROSETTA (SCRAWL readable form) parser: one statement per line, compiler-accurate."""

    def __init__(self):
        super().__init__(Language.SCRAWL)

    def parse(self, code: str) -> Any:
        """Lines, every statement (classified) and the instructions compile_program would keep."""
        lines = code.split('\n')
        statements = []
        index = 0
        for no, line in enumerate(lines, 1):
            text = code_part(line) if len(line) <= 5000 else ''
            if not text:
                continue
            st = compile_statement(text)
            st.update(line=no, text=text, raw=line)
            st['keeps'] = st['kind'] == 'macro' and len(st['args']) == isa.MACRO_PARAMS[st['macro']] \
                or st['kind'] == 'instr' and st['bad'] is None
            st['index'] = index if st['keeps'] else None
            index += 1 if st['keeps'] else 0
            statements.append(st)
        return {'lines': lines, 'statements': statements,
                'instructions': [s for s in statements if s['keeps']]}

    def get_functions(self, tree: Any) -> List[Dict[str, Any]]:
        """ROSETTA has no function definitions (X_CALL targets are instruction indices)."""
        return []

    def get_classes(self, tree: Any) -> List[Dict[str, Any]]:
        """ROSETTA has no classes."""
        return []

    def count_complexity(self, tree: Any) -> int:
        """1 + conditional branches."""
        return 1 + sum(1 for s in tree['instructions'] if s['mnemonic'] == 'X_BRANCH')
