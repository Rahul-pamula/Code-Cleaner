"""
SCRAWL Language Parser (ROSETTA pseudocode, *.rosetta)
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
                    'assign': assign, 'end': m.end()}
    return None


def compile_statement(text: str) -> Dict[str, Any]:
    """Classify one statement: macro call, instruction form, or unknown."""
    hit = _match_macro(text) or _match_form(text)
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
