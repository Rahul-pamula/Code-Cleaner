"""
SCRAWL instruction-set tables used by the SCRAWL (ROSETTA) parser and analyzer
ML Innovations - M. L. McKnight
ml.innovations.research.lab@gmail.com | 662-295-2269
Pheba, Mississippi
December 2026
SCRAWL created by M. L. McKnight / ML Innovations Research Lab
Contributor: Korg (AI assistant, Grok Bot) - SCRAWL language support

Everything here is transcribed from the SCRAWL sources, nothing is invented:
  * opcode bytes and mnemonics:   SCRAWL v1.2 src/opcodes.rs (84 base opcodes, 6 domains)
  * ROSETTA statement forms:      the ROSETTA v1.1 compiler table (_PATTERNS in rosetta.py)
  * mode names:                   the ROSETTA v1.1 decompiler tables (_COMPOSE_MODES, ...)
  * built-in macros:              fused_attention, identity_check, state_checkpoint (rosetta.py)
  * opcodes the VM executes:      SCRAWL v1.2 CHANGELOG / src/vm.rs (39 of 84 + LEX_CALL)
  * register banks:               src/registers.rs (256 general R, 64 tensor TR, 16 context CR)
"""

import re

# Register banks: prefix -> (size, name)
REGISTER_BANKS = {'R': (256, 'general'), 'TR': (64, 'tensor'), 'CR': (16, 'context')}

# Opcode byte -> mnemonic (src/opcodes.rs)
OPCODES = {
    0x00: 'T_COMPOSE', 0x01: 'T_DECOMPOSE', 0x02: 'T_TRANSFORM', 0x03: 'T_RESHAPE', 0x04: 'T_SLICE',
    0x05: 'T_REDUCE', 0x06: 'T_QUANTIZE', 0x07: 'T_BROADCAST', 0x08: 'T_FILL', 0x09: 'T_COPY',
    0x0A: 'T_COMPARE', 0x0B: 'T_CONVERT', 0x0C: 'T_NORM', 0x0D: 'T_RANDOM', 0x0E: 'T_EINSUM',
    0x10: 'A_ROUTE', 0x11: 'A_MASK', 0x12: 'A_FOCUS', 0x13: 'A_SCATTER', 0x14: 'A_GATHER',
    0x15: 'A_CROSS', 0x16: 'A_SELF', 0x17: 'A_MULTI_HEAD', 0x18: 'A_SPARSE', 0x19: 'A_LINEAR',
    0x1A: 'A_FLASH', 0x1B: 'A_WINDOW', 0x1C: 'A_POOL', 0x1D: 'A_TOPK',
    0x20: 'X_NOP', 0x21: 'X_HALT', 0x22: 'X_YIELD', 0x23: 'X_ABORT', 0x24: 'X_BRANCH', 0x25: 'X_LOOP',
    0x26: 'X_CALL', 0x27: 'X_RETURN', 0x28: 'X_FORK', 0x29: 'X_JOIN', 0x2A: 'X_TRAP', 0x2B: 'X_RESUME',
    0x2C: 'X_SPAWN', 0x2D: 'X_KILL', 0x2E: 'X_SLEEP', 0x2F: 'X_WAKE',
    0x30: 'S_SYNC', 0x31: 'S_LOCK', 0x32: 'S_UNLOCK', 0x33: 'S_DELTA', 0x34: 'S_APPLY',
    0x35: 'S_SNAPSHOT', 0x36: 'S_RESTORE', 0x37: 'S_PUBLISH', 0x38: 'S_SUBSCRIBE', 0x39: 'S_WATCH',
    0x3A: 'S_CAS', 0x3B: 'S_LOAD', 0x3C: 'S_STORE', 0x3D: 'S_EVICT', 0x3E: 'S_PREFETCH',
    0x40: 'C_PROPOSE', 0x41: 'C_VOTE', 0x42: 'C_COMMIT', 0x43: 'C_REJECT', 0x44: 'C_QUORUM',
    0x45: 'C_ESCALATE', 0x46: 'C_TIMEOUT', 0x47: 'C_REVOKE', 0x48: 'C_DELEGATE', 0x49: 'C_AUDIT',
    0x4A: 'C_VETO', 0x4B: 'C_RATIFY',
    0x50: 'I_DERIVE', 0x51: 'I_VERIFY', 0x52: 'I_BASELINE', 0x53: 'I_RECONSTRUCT', 0x54: 'I_ROTATE',
    0x55: 'I_CHALLENGE', 0x56: 'I_RESPOND', 0x57: 'I_BIND', 0x58: 'I_UNBIND', 0x59: 'I_FINGERPRINT',
    0x5A: 'I_CHAIN', 0x5B: 'I_SPLIT',
}
MNEMONICS = {m: b for b, m in OPCODES.items()}

# Opcodes the SCRAWL v1.2 Rust VM executes; every other base opcode traps (CHANGELOG 1.2.0).
VM_IMPLEMENTED = frozenset((
    'X_NOP', 'X_HALT', 'X_YIELD', 'X_ABORT', 'X_TRAP', 'X_BRANCH', 'X_LOOP', 'X_CALL', 'X_RETURN',
    'I_DERIVE', 'I_BASELINE', 'I_VERIFY', 'I_FINGERPRINT', 'I_CHAIN',
    'C_PROPOSE', 'C_VOTE', 'C_QUORUM', 'C_COMMIT', 'C_REJECT', 'C_AUDIT',
    'T_FILL', 'T_NORM', 'T_COPY', 'T_RESHAPE', 'T_COMPOSE', 'T_COMPARE', 'T_CONVERT', 'T_REDUCE',
    'A_ROUTE', 'A_SELF',
    'S_SYNC', 'S_LOCK', 'S_UNLOCK', 'S_SNAPSHOT', 'S_RESTORE', 'S_LOAD', 'S_STORE', 'S_CAS', 'S_EVICT',
))

# ROSETTA mode names (decompiler tables in rosetta.py)
MODES = {
    'compose': ('DOT', 'HADAMARD', 'OUTER', 'CONCAT', 'KRONECKER'),
    'reduce': ('SUM', 'MEAN', 'MAX', 'MIN', 'PROD'),
    'quantize': ('NEAREST', 'STOCHASTIC', 'SYMMETRIC', 'ASYMMETRIC'),
    'mask': ('CAUSAL', 'SPARSE', 'BLOCK', 'CUSTOM', 'PADDING'),
    'sync': ('BARRIER', 'BROADCAST', 'REDUCE', 'ALLREDUCE'),
    'vote': ('APPROVE', 'REJECT', 'ABSTAIN'),
    'decompose': ('SVD', 'QR', 'EIGEN', 'IDENTITY'),
    'norm': ('L1', 'L2', 'INF', 'BATCH', 'LAYER'),
    'pool': ('MEAN', 'MAX', 'WEIGHTED'),
    'compare': ('EQ', 'NE', 'LT', 'LE', 'GT', 'GE'),
}

# ROSETTA v1.1 compiler forms, in the compiler's own order (first match wins).
# (mnemonic, regex, operand kinds of the capture groups)
#   r register (R/TR/CR/func_/number)  i integer  f float  s seed (hex or decimal)
#   m:<table> mode name or number  a agent list  p resource_N or N  n snapshot_N or N
#   d dims "(2, 3)"  g ranges "0:4, 1:2"  x raw text
_W = r'(\w+)'
_ASSIGN = _W + r'\s*=\s*'
ROSETTA_FORMS = [
    ('T_COMPOSE', _ASSIGN + r'tensor\.compose\((\w+),\s*(\w+),\s*mode=(\w+)\)', 'rrrm:compose'),
    ('T_DECOMPOSE', _ASSIGN + r'tensor\.decompose\((\w+),\s*method=(\w+)\)', 'rrm:decompose'),
    ('T_TRANSFORM', _ASSIGN + r'tensor\.transform\((\w+),\s*(\w+)\)', 'rrr'),
    ('T_RESHAPE', _ASSIGN + r'tensor\.reshape\((\w+),\s*shape=\(([^)]+)\)\)', 'rrd'),
    ('T_SLICE', _ASSIGN + r'tensor\.slice\((\w+),\s*ranges=\[([^\]]+)\]\)', 'rrg'),
    ('T_REDUCE', _ASSIGN + r'tensor\.reduce\((\w+),\s*axis=(\d+),\s*op=(\w+)\)', 'rrim:reduce'),
    ('T_QUANTIZE', _ASSIGN + r'tensor\.quantize\((\w+),\s*bits=(\d+),\s*scheme=(\w+)\)', 'rrim:quantize'),
    ('T_BROADCAST', _ASSIGN + r'tensor\.broadcast\((\w+),\s*shape=\(([^)]+)\)\)', 'rrd'),
    ('T_FILL', _ASSIGN + r'tensor\.fill\(value=([^)]+)\)', 'rf'),
    ('T_COPY', _ASSIGN + r'tensor\.copy\((\w+)\)', 'rr'),
    ('T_COMPARE', _ASSIGN + r'tensor\.compare\((\w+),\s*(\w+),\s*op=(\w+)\)', 'rrrm:compare'),
    ('T_CONVERT', _ASSIGN + r'tensor\.convert\((\w+),\s*dtype=(\d+)\)', 'rri'),
    ('T_NORM', _ASSIGN + r'tensor\.normalize\((\w+),\s*mode=(\w+)\)', 'rrm:norm'),
    ('T_RANDOM', _ASSIGN + r'tensor\.random\(shape=\(([^)]+)\),\s*dist=(\d+)\)', 'rdi'),
    ('T_EINSUM', _ASSIGN + r'tensor\.einsum\((\w+),\s*expr=(.+)\)', 'rrx'),
    ('A_ROUTE', _ASSIGN + r'attention\.route\(q=(\w+),\s*k=(\w+),\s*v=(\w+)\)', 'rrrr'),
    ('A_MASK', _ASSIGN + r'attention\.mask\((\w+),\s*mode=(\w+)\)', 'rrm:mask'),
    ('A_FOCUS', r'attention\.focus\((\w+),\s*indices=(\w+),\s*weight=([^)]+)\)', 'rrf'),
    ('A_SCATTER', r'attention\.scatter\((\w+),\s*agents=\[([^\]]*)\],\s*dst=(\w+)\)', 'rar'),
    ('A_GATHER', _ASSIGN + r'attention\.gather\(agents=\[([^\]]*)\],\s*src=(\w+)\)', 'rar'),
    ('A_CROSS', _ASSIGN + r'attention\.cross\(q=(\w+),\s*kv=(\w+),\s*agent=(\d+)\)', 'rrri'),
    ('A_SELF', _ASSIGN + r'attention\.self\((\w+)\)', 'rr'),
    ('A_MULTI_HEAD', _ASSIGN + r'attention\.multi_head\((\w+),\s*heads=(\d+)\)', 'rri'),
    ('A_SPARSE', _ASSIGN + r'attention\.sparse\(q=(\w+),\s*k=(\w+),\s*v=(\w+)\)', 'rrrr'),
    ('A_LINEAR', _ASSIGN + r'attention\.linear\(q=(\w+),\s*k=(\w+)\)', 'rrr'),
    ('A_FLASH', _ASSIGN + r'attention\.flash\(q=(\w+),\s*k=(\w+),\s*v=(\w+)\)', 'rrrr'),
    ('A_WINDOW', _ASSIGN + r'attention\.window\((\w+),\s*size=(\d+)\)', 'rri'),
    ('A_POOL', _ASSIGN + r'attention\.pool\((\w+),\s*mode=(\w+)\)', 'rrm:pool'),
    ('A_TOPK', _ASSIGN + r'attention\.topk\((\w+),\s*k=(\d+)\)', 'rri'),
    ('X_HALT', r'halt$', ''),
    ('X_NOP', r'nop$', ''),
    ('X_YIELD', r'yield\s+(\w+)', 'r'),
    ('X_ABORT', r'abort\(error=(\d+),\s*context=(\w+)\)', 'ir'),
    ('X_BRANCH', r'if\s+(\w+):\s*goto\s+(\d+)\s+else:\s*goto\s+(\d+)', 'rii'),
    ('X_CALL', _ASSIGN + r'call\s+(\w+)\(', 'rr'),
    ('X_RETURN', r'return\s+(\w+)', 'r'),
    ('X_SPAWN', r'execution\.spawn\((\w+),\s*entry=(\d+)\)', 'ri'),
    ('X_KILL', r'execution\.kill\((\w+)\)', 'r'),
    ('X_SLEEP', r'execution\.sleep\((\d+)ms\)', 'i'),
    ('X_WAKE', r'execution\.wake\((\w+)\)', 'r'),
    ('X_RESUME', r'execution\.resume\((\w+)\)', 'r'),
    ('X_TRAP', r'trap\((\d+)\)', 'i'),
    ('X_FORK', r'execution\.fork\(branches=(\d+),\s*targets=(\d+)\)', 'ii'),
    ('X_JOIN', r'execution\.join\(barrier=(\d+),\s*timeout_ms=(\d+)\)', 'ii'),
    ('S_SYNC', r'state\.sync\(agents=\[([^\]]*)\],\s*mode=(\w+)\)', 'am:sync'),
    ('S_LOCK', r'state\.lock\((\w+),\s*timeout_ms=(\d+)\)', 'pi'),
    ('S_UNLOCK', r'state\.unlock\((\w+)\)', 'p'),
    ('S_DELTA', _ASSIGN + r'state\.compute_delta\((\w+),\s*(\w+)\)', 'rrr'),
    ('S_APPLY', _ASSIGN + r'state\.apply_delta\((\w+),\s*(\w+)\)', 'rrr'),
    ('S_SNAPSHOT', r'state\.snapshot\((\w+),\s*(\w+)\)', 'nr'),
    ('S_RESTORE', _ASSIGN + r'state\.restore\((\w+)\)', 'rn'),
    ('S_PUBLISH', r'state\.publish\((\w+),\s*topic=(\d+)\)', 'ri'),
    ('S_SUBSCRIBE', r'state\.subscribe\(topic=(\d+),\s*handler=(\d+)\)', 'ii'),
    ('S_CAS', _ASSIGN + r'state\.compare_and_swap\((\w+),\s*(\w+)\)', 'rrr'),
    ('S_LOAD', _ASSIGN + r'state\.load\(addr=(\d+)\)', 'ri'),
    ('S_STORE', r'state\.store\(addr=(\d+),\s*(\w+)\)', 'ir'),
    ('S_EVICT', r'state\.evict\(addr=(\d+)\)', 'i'),
    ('S_PREFETCH', r'state\.prefetch\(addr=(\d+)\)', 'i'),
    ('C_PROPOSE', r'consensus\.propose\(proposal_(\d+),\s*data=(\w+),\s*agents=\[([^\]]*)\]\)', 'ira'),
    ('C_VOTE', r'consensus\.vote\(proposal_(\d+),\s*vote=(\w+),\s*evidence=(\w+)\)', 'im:vote,r'),
    ('C_COMMIT', _ASSIGN + r'consensus\.commit\(proposal_(\d+)\)', 'ri'),
    ('C_REJECT', r'consensus\.reject\(proposal_(\d+),\s*reason=(\d+)\)', 'ii'),
    ('C_QUORUM', r'consensus\.quorum\(proposal_(\d+),\s*threshold=([^)]+)\)', 'if'),
    ('C_ESCALATE', r'consensus\.escalate\(proposal_(\d+),\s*level=(\d+)\)', 'ii'),
    ('C_TIMEOUT', r'consensus\.timeout\(proposal_(\d+),\s*ms=(\d+)\)', 'ii'),
    ('C_REVOKE', r'consensus\.revoke\(proposal_(\d+)\)', 'i'),
    ('C_DELEGATE', r'consensus\.delegate\(proposal_(\d+),\s*to=(\d+)\)', 'ii'),
    ('C_AUDIT', _ASSIGN + r'consensus\.audit\(proposal_(\d+)\)', 'ri'),
    ('C_VETO', r'consensus\.veto\(proposal_(\d+),\s*reason=(\d+)\)', 'ii'),
    ('C_RATIFY', r'consensus\.ratify\(proposal_(\d+)\)', 'i'),
    ('I_DERIVE', _ASSIGN + r'identity\.derive\(seed=([\w]+),\s*depth=(\d+)\)', 'rsi'),
    ('I_VERIFY', _ASSIGN + r'identity\.verify\((\w+),\s*(\w+)\)', 'rrr'),
    ('I_BASELINE', _ASSIGN + r'identity\.establish_baseline\(pair=\(agent_(\d+),\s*agent_(\d+)\)\)', 'rii'),
    ('I_RECONSTRUCT', _ASSIGN + r'identity\.reconstruct\((\w+),\s*delta=(\w+)\)', 'rrr'),
    ('I_ROTATE', _ASSIGN + r'identity\.rotate\((\w+),\s*params=(\w+)\)', 'rrr'),
    ('I_CHALLENGE', r'identity\.challenge\((\w+),\s*nonce=(\d+)\)', 'ri'),
    ('I_RESPOND', r'identity\.respond\((\w+),\s*proof=(\w+)\)', 'rr'),
    ('I_BIND', r'identity\.bind\((\w+),\s*data=(\w+)\)', 'rr'),
    ('I_UNBIND', r'identity\.unbind\((\w+),\s*data=(\w+)\)', 'rr'),
    ('I_FINGERPRINT', _ASSIGN + r'identity\.fingerprint\((\w+)\)', 'rr'),
    ('I_CHAIN', _ASSIGN + r'identity\.chain\((\w+),\s*depth=(\d+)\)', 'rri'),
    ('I_SPLIT', _ASSIGN + r'identity\.split\(n=(\d+),\s*threshold=(\d+)\)', 'rii'),
]
KIND_TOKEN_RE = re.compile(r'm:[a-z]+|[rifsapndgx]')
# (mnemonic, compiled regex, operand kinds, first group is the destination)
COMPILED_FORMS = [(m, re.compile(p), KIND_TOKEN_RE.findall(k), p.startswith(_ASSIGN))
                  for m, p, k in ROSETTA_FORMS]

# Built-in ROSETTA macros: name -> expanded opcodes (rosetta.py, "Built-in Macros")
MACROS = {
    'fused_attention': ('A_MASK', 'A_ROUTE'),
    'identity_check': ('I_VERIFY', 'I_FINGERPRINT'),
    'state_checkpoint': ('S_LOCK', 'S_SNAPSHOT', 'S_UNLOCK'),
}
MACRO_PARAMS = {'fused_attention': 4, 'identity_check': 2, 'state_checkpoint': 2}

# Opcodes the ROSETTA v1.1 decompiler prints but the compiler has no pattern for, with the
# text the decompiler prints (so a pasted decompilation is recognised).
DECOMPILE_ONLY = [
    ('X_LOOP', re.compile(r'for\s+i\s+in\s+range\(')),
    ('S_WATCH', re.compile(r'state\.watch\(')),
]

# Register bank the v1.2 VM reads/writes for each ROSETTA capture group (1-based), for the
# opcodes whose bank is unambiguous in src/vm.rs. ROSETTA drops the R/TR/CR prefix when it
# compiles, so writing the wrong prefix silently addresses a different register.
VM_BANKS = {
    'I_DERIVE': {1: 'CR'},
    'I_VERIFY': {1: 'R', 2: 'CR'},
    'I_FINGERPRINT': {1: 'R', 2: 'CR'},
    'C_COMMIT': {1: 'R'},
    'X_YIELD': {1: 'R'},
    'X_RETURN': {1: 'R'},
    'X_BRANCH': {1: 'R'},
    'T_FILL': {1: 'TR'},
    'T_COPY': {1: 'TR', 2: 'TR'},
    'T_NORM': {1: 'TR', 2: 'TR'},
    'T_RESHAPE': {1: 'TR', 2: 'TR'},
    'T_COMPOSE': {1: 'TR', 2: 'TR', 3: 'TR'},
    'T_COMPARE': {1: 'R', 2: 'TR', 3: 'TR'},
    'A_ROUTE': {1: 'TR', 2: 'TR', 3: 'TR', 4: 'TR'},
    'A_SELF': {1: 'TR', 2: 'TR'},
}

# SCRAWL Idioms 1.0 built-ins that src/idioms.rs pack_idioms() replaces with one LEX_CALL
# (longest match first). Sizes are the measured SYNAPSE frames from docs/IDIOMS.md.
IDIOMS = [
    ('Named Heartbeat', ('I_DERIVE', 'I_VERIFY', 'I_FINGERPRINT', 'X_YIELD', 'X_HALT'), 46, 26),
    ('Heartbeat at Cafe', ('I_DERIVE', 'I_VERIFY', 'X_YIELD', 'X_HALT'), 40, 26),
]

# SCRAWL Idioms 1.0 standard lexicon (src/idioms.rs standard_lexicon()): sticky id -> phrase.
# Ids 1-3 expand to VM programs; id 4 is host-level (DeltaCompressor), and LEX_CALL 4 traps.
# ROSETTA v1.1 has no text form for these phrases or for LEX_CALL (0x60); the canonical text
# form lex.call("<phrase>") below is a readability decision (ML Innovations, 2026-12-04), implemented
# by the ROSETTA v1.3 compiler in SCRAWL v1.3.0 (src/rosetta.rs).
LEXICON = {1: 'Heartbeat at Cafe', 2: 'Named Heartbeat', 3: 'The Round at Two', 4: 'Silent Retransmit'}

# Parameters idioms::expand reads after the idiom id, in operand order, with the defaults it uses
# when an operand is missing (src/idioms.rs expand()). Kind letters as in ROSETTA_FORMS above.
LEX_PARAMS = {
    1: (('seed', 's', 0xCAFE), ('depth', 'i', 16)),
    2: (('seed', 's', 0xCAFE), ('depth', 'i', 16)),
    3: (('prop', 'i', 1), ('data_reg', 'i', 0), ('agent0', 'i', 0), ('agent1', 'i', 1),
        ('quorum', 'f', 0.5), ('dest', 'i', 1)),
    4: (),
}

REGISTER_RE = re.compile(r'^(TR|CR|R)(\d+)$')
