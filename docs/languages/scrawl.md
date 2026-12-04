# SCRAWL

**Structured Compressed Runtime for Agent-to-Agent Workload Language**

SCRAWL is a binary instruction set and runtime for communication between AI agents. Where existing
protocols treat agent messages as text to be parsed, SCRAWL treats them as programs to be executed:
84 opcodes across six domains, sent in a compact binary wire format (SYNAPSE), with delta
compression derived from the ML Identity equation. One agent compiles intent into SCRAWL
instructions, and the receiving agent executes them directly on a register-based VM.

SCRAWL was created by M. L. McKnight / ML Innovations Research Lab (Pheba, Mississippi, 2026).
Code Cleaner analyzes SCRAWL source written in its readable form, ROSETTA (`.rosetta` or `.scrawl`
files; same language, and `.scrawl` is the extension for SCRAWL-first source such as
[Code-Cleaner-SCRAWL](https://github.com/ZodiacDog/Code-Cleaner-SCRAWL)).

**Canonical text forms.** On December 4, 2026, ML Innovations chose two readable forms: the
all-named vote `consensus.vote(proposal=1, agent=0, vote=APPROVE)` and the Darmok line
`lex.call("Heartbeat at Cafe")`. Code Cleaner reads both, and so does the **ROSETTA v1.3 compiler**
that SCRAWL v1.3.0 added to the SCRAWL repository (`src/rosetta.rs` and the `rosetta` command-line
tool; reference: [docs/ROSETTA.md](https://github.com/ZodiacDog/SCRAWL-v1.1/blob/main/docs/ROSETTA.md)). It compiles both forms to the byte strings shown on the
Rosetta Stone. See [scrawl/DECISIONS.md](scrawl/DECISIONS.md).

Companion files in this repository:

- [scrawl/ROSETTA_STONE.md](scrawl/ROSETTA_STONE.md): all 84 opcodes side by side as ROSETTA
  text, mnemonic and SYNAPSE bytes, with a byte-by-byte worked example.
- [`examples/scrawl/`](../../examples/scrawl/): the three SCRAWL self-hosted ROSETTA programs and
  the SCRAWL `self/README.md` that describes them, copied unchanged.
- [rules.md](../rules.md): every `scrawl-*` rule (generated from the source).

## Functional purpose: combating latency

SCRAWL was created to combat latency in agent-to-agent communication. Its launch document states
the problem it solves: "AI agents waste bandwidth, latency, and compute parsing text when they could
be executing binary instructions." It attacks that cost in four ways:

- **Binary, not text.** Messages are SYNAPSE frames of opcodes and varint operands, not JSON.
- **Execute, don't parse.** The receiver runs the instructions directly on its register VM: no
  deserialization step, no schema validation, no type coercion.
- **Delta compression.** Agents that share an ML Identity baseline send XOR deltas instead of
  full state. An identical retransmit of a payload up to 255 bytes is 3 bytes.
- **Idioms.** A named phrase from the shared SCRAWL Idioms 1.0 lexicon stands for a whole
  instruction sequence, and travels as a single `LEX_CALL` instruction.

Measured wire sizes (SCRAWL v1.2 Rust `SynapseEncoder` against the equivalent JSON payloads in
`benchmarks/bench_scrawl.py`; source: SCRAWL `README.md` and `BENCHMARKS.md`):

| Operation | SCRAWL | JSON | Smaller by |
|-----------|--------|------|------------|
| Identity derive + verify + halt | 36 B | 192 B | 81.2% |
| Attention route (Q, K, V → out) + halt | 28 B | 113 B | 75.2% |
| 3-agent consensus round + halt | 72 B | 471 B | 84.7% |
| 10-instruction mixed program | 102 B | 664 B | 84.6% |

So the same work travels in 75–85% fewer bytes than JSON. Idiom packing cuts the measured frames
further, for example "Named Heartbeat" from 46 B to 26 B. The first send of a fresh payload
through the delta compressor is raw size plus one flag byte; the 3-byte path is for unchanged
retransmits. The SCRAWL repositories do not publish end-to-end latency measurements, so none are
quoted here.

## Surface forms

The same program exists in several forms:

| Form | What it is | Where |
|------|------------|-------|
| ROSETTA text | Readable pseudocode, one statement per line (`R1 = identity.verify(CR0, R0)`). | `.rosetta` files; ROSETTA decompiler output |
| Host API | Instruction lists built in code (`Instruction::new(Opcode::Identity(IdentityOp::Derive), ...)` in Rust, `Instruction(IdentityOp.I_DERIVE, [...])` in Python). | Rust crate, Python core |
| SYNAPSE frame | The binary wire format agents exchange. | `src/synapse.rs` |
| Idiom phrase / `LEX_CALL` | A named phrase ("Heartbeat at Cafe") or opcode `0x60` with an idiom id. | `docs/IDIOMS.md`, `src/idioms.rs` |

Code Cleaner reads the ROSETTA text form.

## Instruction set

84 base opcodes in six domains (`src/opcodes.rs`):

| Domain | Bytes | Count | Examples |
|--------|-------|-------|----------|
| Tensor | `0x00`–`0x0E` | 15 | `T_COMPOSE`, `T_FILL`, `T_NORM` |
| Attention | `0x10`–`0x1D` | 14 | `A_ROUTE`, `A_SELF`, `A_MASK` |
| Execution | `0x20`–`0x2F` | 16 | `X_HALT`, `X_YIELD`, `X_BRANCH` |
| State | `0x30`–`0x3E` | 15 | `S_LOCK`, `S_SNAPSHOT`, `S_CAS` |
| Consensus | `0x40`–`0x4B` | 12 | `C_PROPOSE`, `C_VOTE`, `C_COMMIT` |
| Identity | `0x50`–`0x5B` | 12 | `I_DERIVE`, `I_VERIFY`, `I_FINGERPRINT` |

`0x60`–`0xFF` is reserved for extensions. SCRAWL Idioms 1.0 uses `0x60` for `LEX_CALL`. The full
table is in [the Rosetta Stone](scrawl/ROSETTA_STONE.md).

## Registers

| Bank | Prefix | Count | Holds |
|------|--------|-------|-------|
| General | `R` | 256 (`R0`–`R255`) | 64-bit integers |
| Tensor | `TR` | 64 (`TR0`–`TR63`) | tensors (flat `f64` data with a shape) |
| Context | `CR` | 16 (`CR0`–`CR15`) | byte strings, e.g. identity baselines and fingerprints |

Source: `src/registers.rs`. ROSETTA drops the prefix when it compiles (`CR0`, `R0` and `0` all
become operand `0`); the VM decides the bank per opcode. For example `identity.derive` writes a
context register and `identity.verify` reads a context register and writes a general one.

## SYNAPSE wire format

`Magic | Version | Flags | SeqID | Payload | CRC-32C` (`src/synapse.rs`, SYNAPSE v1.0):

- magic `SCRW` (`53 43 52 57`), version `0x10`, a flags byte (`0x01` = the payload may contain
  `LEX_CALL`), a 32-bit sequence id, the payload length as a varint, the payload, and a CRC-32C;
- the payload is an instruction count (varint), then per instruction: opcode byte, operand count
  byte, and the operands, each with a type tag (`01` integer as varint, `02` float as 8 bytes,
  `03` list as varint count plus varint items).

## ROSETTA

ROSETTA ("Readable Output System for Evaluating Transparent Transactions in Agents") is the
auditable, bidirectional transpiler between SCRAWL binary and readable pseudocode. Decompiling and
recompiling is deterministic, so any frame two agents exchange can be inspected as text.

ROSETTA syntax, as the ROSETTA v1.1 compiler reads it:

- One statement per line. Blank lines and lines starting with `#` are comments.
- An inline comment must be preceded by **two** spaces (`halt  # stop`). With one space the
  comment stays part of the statement.
- Statements are dotted calls grouped by domain (`tensor.`, `attention.`, `execution.`, `state.`,
  `consensus.`, `identity.`), optionally assigned to a destination register (`TR3 =
  attention.self(TR0)`), plus `halt`, `nop`, `yield R`, `return R`, `trap(N)`, `abort(...)`,
  `if R: goto N else: goto M` and `R = call func_XXXX(...)`.
- Named operands: `proposal_N`, `agent_N` (in lists `[agent_0, agent_1]`), `resource_N`,
  `snapshot_N`, `func_XXXX` (hex), seeds as `0x...` or decimal, and mode names such as `APPROVE`,
  `CAUSAL`, `DOT`, `L2`.
- Branch targets are 0-based instruction indices. There are no labels.
- Built-in macros: `fused_attention`, `identity_check`, `state_checkpoint`.
- `compile_program(source, strict=False)` silently skips lines it cannot compile;
  `strict=True` raises `CompileError` instead.

The three programs in [`examples/scrawl/`](../../examples/scrawl/) are SCRAWL's "SCRAWL-in-SCRAWL"
programs (`self/programs/` in the SCRAWL repository): an identity chain check, a full
propose → vote → commit consensus round, and an identity-verified attention pipeline.

## The Darmok layer: SCRAWL Idioms 1.0

SCRAWL has two forms. The first is full SCRAWL: one instruction per step. The second is the
**Darmok form**, as the SCRAWL docs call it. It is "Darmok-style phrase speech": a short named
idiom stands for a whole multi-step command sequence. Agents that share the **SCRAWL Idioms 1.0**
lexicon can write, speak or send the phrase instead of the expanded instructions.

- **Lexicon.** `src/idioms.rs` defines four ids:
  1. "Heartbeat at Cafe"
  2. "Named Heartbeat"
  3. "The Round at Two"
  4. "Silent Retransmit"

  Ids 1–3 expand to fixed VM programs. Id 4 is host-level: a second
  `DeltaCompressor::compress()` of an unchanged buffer. `docs/IDIOMS.md` also specifies phrases
  5–16 for a later revision. They have no id or frozen expansion yet, and must not be sent as
  `LEX_CALL`.
- **Wire form.** A phrase travels as one `LEX_CALL` instruction: opcode `0x60`, the idiom id, then
  its parameters. The frame sets flag `0x01` (`SYNAPSE_FLAG_LEXICON`). `pack_idioms` replaces
  known sequences with `LEX_CALL`, trying the longest match first. Expansion is always legal
  SYNAPSE, so a sender that is unsure what the receiver knows sends the expanded list instead.
- **Execution.** The v1.2 VM expands `LEX_CALL` at run time with `idioms::expand` and runs the
  result against the same registers. A wrong id traps; it is never a silent no-op. That covers an
  unknown id, a host-level id, or an expansion error.
- **Agreement.** Each lexicon has a fingerprint, an 8-byte SHA-256 prefix over the lexicon name and
  version and each idiom's id, phrase and expansion. Agents fold it into their handshake key with
  `derive_shared_key_with_lexicon`. Agents with different lexicons therefore derive different keys
  and cannot silently disagree about what a phrase means.
- **Text form.** ROSETTA v1.1 has no syntax for phrases or `LEX_CALL`. The canonical readable form,
  chosen by ML Innovations on December 4, 2026, is `lex.call("Heartbeat at Cafe")` (or `lex.call(id=1)`),
  which maps to `LEX_CALL`. The ROSETTA v1.3 compiler in the SCRAWL repository compiles it. The Darmok form also exists as a spoken
  or planner phrase, as a host API call (`idioms::lex_call`, `encode_with_idioms`), and as SYNAPSE bytes.

**How the Darmok form serves the latency purpose.** It is a second layer of compression on top of
the binary format, applied in two places:

- **The wire.** Measured with the v1.2 Rust encoder:

  | Idiom | Expanded frame | `LEX_CALL` frame | Smaller by |
  |-------|---------------:|-----------------:|-----------:|
  | Heartbeat at Cafe | 40 B | 26 B | 35.0% |
  | Named Heartbeat | 46 B | 26 B | 43.5% |
  | The Round at Two | 63 B | 39 B | 38.1% |

  "Silent Retransmit" covers the case where the state hasn't changed: it resends an unchanged
  50-byte payload in 3 bytes.
- **The text that planners and agents produce.** "Heartbeat at Cafe" is 17 bytes, while its four
  ROSETTA lines are 88 bytes.

Fewer bytes to send means less to transmit and less to parse on the receiving side. The receiving
VM expands the phrase locally, from a lexicon both sides have already agreed on. As elsewhere on
this page, these are size measurements. The SCRAWL sources publish no end-to-end timing figures.

The [Rosetta Stone](scrawl/ROSETTA_STONE.md#the-darmok-form-scrawl-idioms-10) lines up each idiom
three ways: the phrase, its `LEX_CALL` bytes, and the expanded ROSETTA text with mnemonics and
bytes. It also includes a run on the VM showing both forms give the same result.

## The ML Identity

SCRAWL's mathematical foundation, discovered by M. L. McKnight in 1999 at Raymond High School,
Mississippi: `a + a² + b = b²` where `b = a + 1`. SCRAWL uses it for shared baselines, gnomon
incremental chain updates, and an algebraic check in `C_COMMIT`. `I_VERIFY` recomputes the identity
chain from its seed and depth.

## Implementation status (as of SCRAWL v1.3.0, December 4, 2026)

- **Rust crate**: SYNAPSE encoder and decoder, identity, VM, idiom registry, and (new in v1.3.0) the
  ROSETTA v1.3 compiler and decompiler. The VM executes 39 of the 84 base opcodes plus `LEX_CALL`;
  the other 45 trap with a clear error rather than doing nothing.
- **ROSETTA v1.3 compiler** (`src/rosetta.rs`, [docs/ROSETTA.md](https://github.com/ZodiacDog/SCRAWL-v1.1/blob/main/docs/ROSETTA.md)): reads the ROSETTA v1.1
  forms and the two canonical forms, decompiles to canonical text, and round-trips every instruction
  byte for byte. It differs from v1.1 in a few deliberate places, listed in its docs:
  - It is strict, so an unknown line is an error instead of being dropped.
  - It expands macros in full.
  - It checks register banks.
  - It emits the operand order the VM runs for `state.restore`, `identity.chain` and `tensor.reduce`.
  - It adds `loop R1: goto N` and `state.watch`.
  - It has no readable form for `tensor.einsum`.
  The v1.3 VM also honors `X_BRANCH` else targets, and `S_EVICT` past TR63 traps instead of panicking.
- **Python core**: described in the SCRAWL docs, not published in the SCRAWL GitHub repositories.
  A partial copy exists locally (`identity.py`, `registers.py`, `rosetta.py`, `vm.py`, `test_v11.py`),
  without `opcodes.py` or `synapse.py`, so it does not run on its own.
- **ROSETTA v1.1 compiler**: `rosetta.py` above (Python, unpublished). It has compile forms for 82 of
  the 84 opcodes; `X_LOOP` and `S_WATCH` can be decompiled but not compiled back.

## What Code Cleaner checks

The SCRAWL analyzer reproduces the ROSETTA v1.1 compiler's line handling and checks the result
against the SCRAWL v1.2 VM. Every rule id starts with `scrawl-`; [rules.md](../rules.md) lists
them all.

**If you compile with SCRAWL v1.3.0 instead.** Most findings mean the same thing there. These are
the exceptions:

- Lines the v1.1 compiler would drop are compile errors in v1.3, not silent drops.
- `scrawl-macro-truncated` does not apply, because v1.3 expands macros in full.
- `scrawl-branch-else` does not apply, because the v1.3 VM jumps to the else target.
- For `state.restore`, `identity.chain` and `tensor.reduce`, v1.3 puts the operands in the order
  the VM reads.

The analyzer still models v1.1 and v1.2, so the findings stay correct for those versions.

| Tier | Checks |
|------|--------|
| Syntax | Lines the compiler would drop or reject: unknown statements, raw mnemonics (`I_DERIVE ...`), decompile-only forms, one-space inline comments, operands that do not convert (bad register names, unknown mode names), wrong macro arity, text the compiler ignores, malformed or ambiguous `consensus.vote` and `lex.call` lines, unknown idiom phrases or ids, and Idioms 1.0 phrases or raw `LEX_CALL` written bare instead of as `lex.call(...)`. |
| Logic | Register indices outside their bank, register prefixes the VM does not use for that operand, opcodes that trap in the v1.2 VM, macros truncated to their first instruction, the `C_VOTE` operand order (below), branch targets past the end, ignored `else` targets, agent-list items that are not `agent_N`, proposals or baselines that were never created, code after `halt`. |
| Performance | Instructions that add wire bytes without effect (`nop`, re-deriving the same baseline). Opt-in: sequences that match a SCRAWL Idioms 1.0 phrase and could be sent as one `LEX_CALL`. |
| Security | Tensor or context register indices past the bank, which the v1.2 VM does not bounds-check (CWE-129); a consensus commit with no identity verification first (CWE-306); a quorum of 0 or less; a verification result that is never checked (CWE-252). |
| Architecture | Opt-in: no closing `halt`, no header comment. |

The shared checks (placeholder text, TODO comments) also run.

### Findings on the SCRAWL example programs

- `fused_attention.rosetta`: no findings.
- `identity_chain.rosetta`: the `identity.verify` result in `R1` is never used (the program yields
  the fingerprint in `R10`), and, with style rules on, the program matches the "Named Heartbeat"
  idiom.
- `consensus_round.rosetta`: its three `consensus.vote(proposal_1, agent=agent_N, vote=APPROVE)`
  lines mix a positional `proposal_1` with named fields. ROSETTA v1.1 has no compile form for it,
  and the compiler's own form `consensus.vote(proposal_N, vote=V, evidence=R)` is misread by the v1.2
  VM. The canonical all-named form, `consensus.vote(proposal=1, agent=0, vote=APPROVE)`, is what the VM
  runs. (The copy in `examples/scrawl/` is the original; in the SCRAWL repository, v1.3.0 rewrote these
  three lines in the canonical form, and the program now compiles and commits.) [`readable_round.scrawl`](../../examples/scrawl/readable_round.scrawl) is the same round written
  that way, and has no findings. [`darmok.scrawl`](../../examples/scrawl/darmok.scrawl) shows the Darmok line.

---

**SCRAWL** created by M. L. McKnight / ML Innovations Research Lab, Pheba, Mississippi, 2026.
SCRAWL support in Code Cleaner: Korg (AI assistant, Grok Bot), contributor.
