"""
SCRAWL Language Analyzer (ROSETTA pseudocode, *.rosetta and *.scrawl)
ML Innovations - M. L. McKnight
ml.innovations.research.lab@gmail.com | 662-295-2269
Pheba, Mississippi
December 2026
SCRAWL created by M. L. McKnight / ML Innovations Research Lab
Contributor: Korg (AI assistant, Grok Bot) - SCRAWL language support

SCRAWL (Structured Compressed Runtime for Agent-to-Agent Workload Language) is a binary
instruction set for agent-to-agent messages, built to cut latency: agents send compact
SYNAPSE frames instead of JSON and the receiver executes them on a register VM. ROSETTA is
its readable form. The rules below check ROSETTA text against what the ROSETTA v1.1
compiler accepts and what the SCRAWL v1.2 Rust VM executes. See docs/languages/scrawl.md.
"""

from typing import Any, Dict, List, Optional

from ..core.base import Language, LanguageAnalyzer, Issue, IssueSeverity as S, IssueCategory
from . import scrawl_isa as isa
from .scrawl_parser import SCRAWLParser, KIND_NAMES, compile_statement

CAT_X, CAT_L, CAT_P, CAT_S, CAT_A = (IssueCategory.SYNTAX, IssueCategory.LOGIC, IssueCategory.PERFORMANCE,
                                     IssueCategory.SECURITY, IssueCategory.ARCHITECTURE)
DROPPED = "compile_program(strict=False) silently drops this line; strict=True raises CompileError"


def _issue(sev, cat, msg, line, rule, sugg=None, cwe=None):
    return Issue(severity=sev, category=cat, message=msg, line=line, rule_id=rule, suggestion=sugg, cwe_id=cwe)


def _mnemonic_hint(word: str) -> Optional[str]:
    word = word.upper()
    return word if word in isa.MNEMONICS or word == 'LEX_CALL' else None


# --------------------------------------------------------------------------- syntax
_PHRASE_IDS = {phrase.lower(): ident for ident, phrase in isa.LEXICON.items()}
_NO_IDIOM_TEXT = ('Write the Darmok form as lex.call("<phrase>") or lex.call(id=N) (the canonical readable form; '
                  "the ROSETTA compiler does not read it yet), or send the expanded ROSETTA lines, "
                  "or build the LEX_CALL with the host API (idioms::lex_call / encode_with_idioms)")


def _idiom_hint(text: str, first: str, line: int) -> Optional[Issue]:
    """An Idioms 1.0 phrase or a raw LEX_CALL written as a ROSETTA line."""
    ident = _PHRASE_IDS.get(' '.join(text.split()).lower())
    if ident is not None:
        msg = (f"'{isa.LEXICON[ident]}' is a SCRAWL Idioms 1.0 phrase (id {ident}) written bare; "
               f'write lex.call("{isa.LEXICON[ident]}")')
    elif first.upper() == 'LEX_CALL':
        msg = 'LEX_CALL (0x60) is written lex.call("<phrase>") or lex.call(id=N), not as a raw mnemonic'
    else:
        return None
    return _issue(S.HIGH, CAT_X, msg, line, 'scrawl-idiom-text', _NO_IDIOM_TEXT)


def _unknown_statement(st: Dict[str, Any]) -> Issue:
    text, line = st['text'], st['line']
    words = text.split('(')[0].split()
    first = words[0] if words else ''
    for mnemonic, rx in isa.DECOMPILE_ONLY:
        if rx.match(text):
            return _issue(S.HIGH, CAT_X, f"ROSETTA v1.1 can decompile {mnemonic} but cannot compile it back", line,
                          'scrawl-no-compile-form', DROPPED)
    idiom = _idiom_hint(text, first, line)
    if idiom is not None:
        return idiom
    if _mnemonic_hint(first):
        return _issue(S.HIGH, CAT_X, f"Raw mnemonic '{first}' is not ROSETTA syntax", line, 'scrawl-raw-mnemonic',
                      "Write the dotted ROSETTA form (e.g. CR0 = identity.derive(seed=0xCAFE, depth=16))")
    if text.startswith('consensus.vote(') and 'agent=' in text:
        return _issue(S.HIGH, CAT_X, "consensus.vote with a positional proposal_N and agent= is ambiguous and "
                      "has no ROSETTA v1.1 compile form", line, 'scrawl-vote-form',
                      "Name every field: consensus.vote(proposal=1, agent=0, vote=APPROVE). ROSETTA v1.1 only "
                      "accepts the legacy consensus.vote(proposal_N, vote=V, evidence=R); " + DROPPED)
    if ' #' in text and compile_statement(text[:text.index(' #')].strip())['kind'] != 'unknown':
        return _issue(S.HIGH, CAT_X, "Inline comment needs two spaces before '#'", line, 'scrawl-comment-spacing',
                      "The compiler only strips comments that start with '  #'; " + DROPPED)
    return _issue(S.HIGH, CAT_X, "Statement matches no ROSETTA v1.1 compile form", line, 'scrawl-unknown-statement',
                  DROPPED)


def _bad_operand(st: Dict[str, Any]) -> Issue:
    pos, raw = st['bad']
    kinds = next(k for m, _, k, _ in isa.COMPILED_FORMS if m == st['mnemonic'])
    kind = kinds[pos - 1]
    what = 'mode name ' + '/'.join(isa.MODES[kind[2:]]) if kind.startswith('m:') else KIND_NAMES[kind]
    operand, mnemonic = raw.strip()[:40], st['mnemonic']
    return _issue(S.HIGH, CAT_X, f"Operand '{operand}' of {mnemonic} is not a valid {what}",
                  st['line'], 'scrawl-bad-operand', DROPPED)


def _rest_issues(st: Dict[str, Any]) -> List[Issue]:
    rest = st.get('rest', '').strip()
    if not rest or rest.startswith('#'):
        return []
    if st['mnemonic'] == 'X_CALL':
        if rest.rstrip(')').strip():
            return [_issue(S.LOW, CAT_L, "Call arguments are not compiled (ROSETTA v1.1 sends an empty list)",
                           st['line'], 'scrawl-call-args', "Pass values in registers before the call")]
        return []
    return [_issue(S.MEDIUM, CAT_X, f"Text after the {st['mnemonic']} statement is ignored by the compiler",
                   st['line'], 'scrawl-trailing-text', "Remove it or make it a comment ('  # ...')")]


def _canonical_invalid(st: Dict[str, Any]) -> Issue:
    """A consensus.vote / lex.call line that is malformed, one rule id per kind of problem."""
    msg, line, rule = st['problem'], st['line'], st['rule']
    see = "See docs/languages/scrawl/DECISIONS.md for the canonical forms"
    if rule == 'scrawl-vote-fields':
        return _issue(S.HIGH, CAT_X, msg, line, 'scrawl-vote-fields', see)
    if rule == 'scrawl-idiom-unknown':
        return _issue(S.HIGH, CAT_X, msg, line, 'scrawl-idiom-unknown', see)
    if rule == 'scrawl-idiom-param':
        return _issue(S.HIGH, CAT_X, msg, line, 'scrawl-idiom-param', see)
    return _issue(S.HIGH, CAT_X, msg, line, 'scrawl-idiom-form', see)


def syntax_issues(tree) -> List[Issue]:
    """Lines the ROSETTA v1.1 compiler drops, rejects or only partly reads."""
    issues = []
    for st in tree['statements']:
        if st['kind'] == 'unknown':
            issues.append(_unknown_statement(st))
        elif st['kind'] == 'canonical-invalid':
            issues.append(_canonical_invalid(st))
        elif st['kind'] == 'macro' and not st['keeps']:
            macro, want, got = st['macro'], isa.MACRO_PARAMS[st['macro']], len(st['args'])
            issues.append(_issue(S.HIGH, CAT_X, f"Macro {macro} expects {want} arguments, got {got}",
                                 st['line'], 'scrawl-macro-arity',
                                 "compile_program raises CompileError for this even with strict=False"))
        elif st['kind'] == 'instr' and st['bad'] is not None:
            issues.append(_bad_operand(st))
        else:
            issues += _rest_issues(st)
            if st.get('spelling'):
                issues.append(_issue(S.LOW, CAT_X, f"Phrase differs from the lexicon spelling '{st['spelling']}' "
                                     "in case or spacing", st['line'], 'scrawl-idiom-spelling',
                                     f'idioms::lookup_phrase ignores case and spacing, but write '
                                     f'lex.call("{st["spelling"]}") so every reader and tool agrees'))
    return issues


# --------------------------------------------------------------------------- registers
def _registers(st):
    """(group position, bank prefix, index, raw) for every register operand with a bank prefix."""
    out = []
    for pos, (kind, raw, value) in enumerate(st.get('operands', ()), 1):
        if kind == 'r' and value[0]:
            out.append((pos, value[0], value[1], raw.strip()))
    return out


def register_issues(tree) -> List[Issue]:
    """Register indices outside their bank, and prefixes the VM does not use for that operand."""
    issues = []
    for st in tree['instructions']:
        banks = isa.VM_BANKS.get(st['mnemonic'], {})
        for pos, prefix, idx, raw in _registers(st):
            size = isa.REGISTER_BANKS[prefix][0]
            if idx >= size and prefix == 'R':
                issues.append(_issue(S.HIGH, CAT_L, f"{raw} is outside the general register bank (R0-R255)",
                                     st['line'], 'scrawl-register-range',
                                     "The VM casts the index to u8, so this aliases another register"))
            elif idx >= size:
                issues.append(_issue(S.HIGH, CAT_S, f"{raw} is outside the {prefix} register bank "
                                     f"({prefix}0-{prefix}{size - 1})", st['line'], 'scrawl-register-bounds',
                                     "The v1.2 VM indexes the bank without a bounds check and panics", 'CWE-129'))
            elif pos in banks and banks[pos] != prefix:
                issues.append(_issue(S.MEDIUM, CAT_L, f"{st['mnemonic']} uses a {banks[pos]} register here, not {raw}",
                                     st['line'], 'scrawl-register-bank',
                                     f"ROSETTA drops the prefix, so this addresses {banks[pos]}{idx}"))
    return issues


# --------------------------------------------------------------------------- logic
def _value(st, pos):
    return st['operands'][pos - 1][2]


def _macro_and_vm_issues(st) -> List[Issue]:
    issues = []
    if st['kind'] == 'macro' and len(isa.MACROS[st['macro']]) > 1:
        ops = ', '.join(isa.MACROS[st['macro']])
        issues.append(_issue(S.MEDIUM, CAT_L, f"Macro {st['macro']} expands to {ops} but compile_program keeps only "
                             "the first instruction", st['line'], 'scrawl-macro-truncated',
                             "Use expand_macro_full() or write the instructions out"))
    if st['mnemonic'] not in isa.VM_IMPLEMENTED and st['mnemonic'] != 'LEX_CALL':
        issues.append(_issue(S.MEDIUM, CAT_L, f"{st['mnemonic']} compiles but traps in the SCRAWL v1.2 VM",
                             st['line'], 'scrawl-vm-trap', "Only 39 of the 84 opcodes execute in v1.2 (CHANGELOG)"))
    if st['mnemonic'] == 'C_VOTE' and st['kind'] == 'instr' and st.get('form') == 'canonical':
        if st.get('evidence'):
            issues.append(_issue(S.INFO, CAT_L, "evidence= has no slot in the v1.2 C_VOTE layout "
                                 "(proposal, agent, vote), so it is not carried", st['line'],
                                 'scrawl-vote-evidence-dropped', "Drop evidence= or keep it only as documentation"))
    elif st['mnemonic'] == 'C_VOTE' and st['kind'] == 'instr':
        issues.append(_issue(S.HIGH, CAT_L, "Legacy ROSETTA v1.1 vote form: the v1.2 VM reads its operands as "
                             "(proposal, agent, vote), not (proposal, vote, evidence)", st['line'],
                             'scrawl-vote-operand-order',
                             "The vote value becomes the agent id and the evidence register number becomes the "
                             "vote. Write consensus.vote(proposal=1, agent=0, vote=APPROVE), which states every "
                             "field and maps to the layout the VM runs"))
    if st['mnemonic'] == 'LEX_CALL' and st.get('lex_id') == 4:
        issues.append(_issue(S.HIGH, CAT_L, "Silent Retransmit is a host-level delta-compressor idiom: LEX_CALL "
                             "with id 4 traps in the v1.2 VM", st['line'], 'scrawl-idiom-host-level',
                             "Use the host DeltaCompressor, or one of ids 1-3"))
    return issues


def _branch_issues(st, count: int) -> List[Issue]:
    if st['mnemonic'] != 'X_BRANCH':
        return []
    target, other = _value(st, 2), _value(st, 3)
    issues = []
    if target >= count:
        issues.append(_issue(S.MEDIUM, CAT_L, f"Branch target {target} is past the last instruction "
                             f"(index {count - 1})", st['line'], 'scrawl-branch-target',
                             "Targets are 0-based instruction indices (comments and blank lines do not count)"))
    if other != st['index'] + 1:
        issues.append(_issue(S.LOW, CAT_L, "The else target is ignored: the v1.2 VM falls through to the "
                             "next instruction", st['line'], 'scrawl-branch-else',
                             f"Write 'else: goto {st['index'] + 1}' or add an explicit branch"))
    return issues


def _consensus_issues(st, proposed: set) -> List[Issue]:
    issues = []
    mn = st['mnemonic']
    if mn in ('C_PROPOSE', 'S_SYNC', 'A_SCATTER', 'A_GATHER'):
        agents = next(v for k, _, v in st['operands'] if k == 'a')
        if agents['ignored']:
            item = agents['ignored'][0][:30]
            issues.append(_issue(S.MEDIUM, CAT_L, f"Agent list item '{item}' is not agent_N and "
                                 "is silently left out", st['line'], 'scrawl-agent-list-item',
                                 "Write agents as agent_0, agent_1, ..."))
    if mn == 'C_PROPOSE':
        proposed.add(_value(st, 1))
    elif mn in ('C_VOTE', 'C_QUORUM') and _value(st, 1) not in proposed or \
            mn == 'C_COMMIT' and _value(st, 2) not in proposed:
        issues.append(_issue(S.LOW, CAT_L, f"{mn} refers to a proposal that is not proposed earlier in this program",
                             st['line'], 'scrawl-unknown-proposal', "The VM ignores it (commit writes 0)"))
    if mn == 'C_QUORUM' and _value(st, 2) > 1:
        issues.append(_issue(S.MEDIUM, CAT_L, "Quorum threshold above 1.0 can never be met by the listed agents",
                             st['line'], 'scrawl-quorum-range', "Use a fraction between 0 and 1"))
    return issues


def _identity_issues(st, derived: set) -> List[Issue]:
    mn = st['mnemonic']
    if mn in ('I_DERIVE', 'I_BASELINE'):
        derived.add(_value(st, 1)[1])
    elif mn == 'I_VERIFY' and _value(st, 2)[1] not in derived:
        return [_issue(S.LOW, CAT_L, "identity.verify reads a context register with no identity.derive "
                       "earlier in this program", st['line'], 'scrawl-verify-no-baseline',
                       "The VM writes 0 (not verified) when the baseline is missing")]
    return []


def _unreachable(tree) -> List[Issue]:
    ins = tree['instructions']
    if any(s['mnemonic'] == 'X_CALL' for s in ins):
        return []
    halt = next((s['index'] for s in ins if s['mnemonic'] == 'X_HALT'), None)
    if halt is None or halt == len(ins) - 1:
        return []
    if any(s['mnemonic'] == 'X_BRANCH' and _value(s, 2) > halt for s in ins):
        return []
    nxt = ins[halt + 1]
    return [_issue(S.LOW, CAT_L, "Instructions after halt never run (they still cost wire bytes)", nxt['line'],
                   'scrawl-unreachable', "Remove them or branch to them")]


def logic_issues(tree) -> List[Issue]:
    """Macro truncation, opcodes that trap, branches, consensus and identity flow."""
    issues, proposed, derived = [], set(), set()
    count = len(tree['instructions'])
    for st in tree['instructions']:
        issues += _macro_and_vm_issues(st)
        if st['kind'] != 'instr':
            continue
        issues += _branch_issues(st, count)
        issues += _consensus_issues(st, proposed)
        issues += _identity_issues(st, derived)
    return issues + _unreachable(tree)


# --------------------------------------------------------------------------- performance
def _idiom_issues(analyzer, tree) -> List[Issue]:
    ops = [s['mnemonic'] for s in tree['instructions']]
    issues, k = [], 0
    while k < len(ops):
        hit = next((i for i in isa.IDIOMS if tuple(ops[k:k + len(i[1])]) == i[1]), None)
        if hit is None:
            k += 1
            continue
        name, seq, full, packed = hit
        issues += analyzer.style('scrawl-idiom-available', CAT_P,
                                 f"Sequence matches the SCRAWL Idioms 1.0 '{name}' "
                                 f"({full} B frame, {packed} B as LEX_CALL)",
                                 tree['instructions'][k]['line'],
                                 suggestion="pack_idioms() compares opcodes only: check the registers match the idiom")
        k += len(seq)
    return issues


def performance_issues(tree) -> List[Issue]:
    """Instructions that add wire bytes without effect."""
    issues, seen = [], set()
    for st in tree['instructions']:
        if st['mnemonic'] == 'X_NOP':
            issues.append(_issue(S.LOW, CAT_P, "nop adds bytes to every frame and does nothing", st['line'],
                                 'scrawl-nop', "Remove it"))
        if st['mnemonic'] == 'I_DERIVE' and st['kind'] == 'instr':
            key = (_value(st, 1)[1], _value(st, 2), _value(st, 3))
            if key in seen:
                issues.append(_issue(S.LOW, CAT_P, "Identity baseline re-derived with the same seed and depth",
                                     st['line'], 'scrawl-redundant-derive',
                                     "The chain is recomputed and resent; reuse the context register"))
            seen.add(key)
    return issues


# --------------------------------------------------------------------------- security
def _reads_register(st, idx: int) -> bool:
    for pos, (kind, _, value) in enumerate(st.get('operands', ()), 1):
        if kind == 'r' and value[0] in ('R', None) and value[1] == idx and not (st['assign'] and pos == 1):
            return True
    return False


def security_issues(tree) -> List[Issue]:
    """Identity verification before trust, and consensus thresholds."""
    issues, verified = [], False
    ins = tree['instructions']
    for n, st in enumerate(ins):
        mn = st['mnemonic']
        if mn == 'I_VERIFY':
            verified = True
            if st['kind'] == 'instr':
                dest = _value(st, 1)[1]
                if not any(_reads_register(later, dest) for later in ins[n + 1:]):
                    issues.append(_issue(S.LOW, CAT_S, "Result of identity.verify is never checked", st['line'],
                                         'scrawl-verify-unchecked', "Branch on it or yield it before trusting "
                                         "the identity", 'CWE-252'))
        elif mn == 'C_COMMIT' and not verified:
            issues.append(_issue(S.MEDIUM, CAT_S, "Consensus commit without an identity.verify earlier in the program",
                                 st['line'], 'scrawl-unauthenticated-commit',
                                 "Verify the identity baseline before committing", 'CWE-306'))
        elif mn == 'C_QUORUM' and st['kind'] == 'instr' and _value(st, 2) <= 0:
            issues.append(_issue(S.MEDIUM, CAT_S, "Quorum threshold of 0 or less lets a single approval commit",
                                 st['line'], 'scrawl-weak-quorum',
                                 "The VM still needs one approval; set the real fraction", 'CWE-285'))
    return issues


# --------------------------------------------------------------------------- architecture
def architecture_issues(analyzer, tree) -> List[Issue]:
    """Opt-in structure rules."""
    issues = []
    ins = tree['instructions']
    # idioms 1-3 expand to programs that end in halt (idioms.rs)
    ends_in_idiom = ins and ins[-1]['mnemonic'] == 'LEX_CALL' and ins[-1].get('lex_id') in (1, 2, 3)
    if ins and not ends_in_idiom and ins[-1]['mnemonic'] not in ('X_HALT', 'X_RETURN'):
        issues += analyzer.style('scrawl-missing-halt', CAT_A, "Program does not end with halt",
                                 ins[-1]['line'], suggestion="End the program with 'halt'")
    first = next((ln.strip() for ln in tree['lines'] if ln.strip()), '')
    if ins and not first.startswith('#'):
        issues += analyzer.style('scrawl-missing-header', CAT_A, "Program has no header comment",
                                 1, suggestion="Start with '#' lines saying what the program does")
    return issues


class SCRAWLAnalyzer(LanguageAnalyzer):
    """SCRAWL (ROSETTA) analyzer: compiler-accurate syntax, VM-accurate logic, wire-size and trust checks."""
    LINE_COMMENT_PREFIXES = ('#',)

    def __init__(self, config=None):
        super().__init__(Language.SCRAWL, SCRAWLParser(), config)

    def analyze_syntax(self, code: str, tree: Any) -> List[Issue]:
        """Tier 1: lines the ROSETTA v1.1 compiler would drop or reject"""
        return syntax_issues(tree)

    def analyze_logic(self, code: str, tree: Any) -> List[Issue]:
        """Tier 2: registers, VM support, branches, consensus and identity flow"""
        return register_issues(tree) + logic_issues(tree)

    def analyze_performance(self, code: str, tree: Any) -> List[Issue]:
        """Tier 3: wire bytes (SCRAWL exists to cut latency)"""
        return performance_issues(tree) + _idiom_issues(self, tree)

    def analyze_security(self, code: str, tree: Any) -> List[Issue]:
        """Tier 4: identity verification and consensus thresholds"""
        return security_issues(tree)

    def analyze_architecture(self, code: str, tree: Any) -> List[Issue]:
        """Tier 5: program structure (opt-in style rules)"""
        return architecture_issues(self, tree)

