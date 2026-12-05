# SCRAWL text-form decisions

**ML Innovations - M. L. McKnight**  
SCRAWL created by M. L. McKnight / ML Innovations Research Lab. Contributor: Korg (AI assistant, Grok Bot).

These are the open design questions about SCRAWL's readable text, with the choice made for each, the
date, and a one-line reason. ML delegated the choices on **December 4, 2026** with one rule:
choose what is easiest to read and understand. **The ROSETTA compiler in the SCRAWL repository**
(`src/rosetta.rs`, the `rosetta` command-line tool; v1.3 in SCRAWL v1.3.0, v1.4 in SCRAWL v1.4.0;
reference: [docs/ROSETTA.md](https://github.com/ZodiacDog/SCRAWL-v1.1/blob/main/docs/ROSETTA.md))
**implements decisions 1-4, 7 and 8** and produces the byte strings shown on the Rosetta Stone.
Decisions 5 and 6 are about files and documentation; decision 9 is about Code Cleaner itself.

| # | Question | Decision | Why |
|---|----------|----------|-----|
| 1 | How is a vote written? | `consensus.vote(proposal=1, agent=0, vote=APPROVE)`: every field named, any order. It maps to the v1.2 VM layout `(proposal, agent, vote)`. The ROSETTA v1.1 positional form `consensus.vote(proposal_N, vote=V, evidence=R)` is legacy and flagged. | Naming each field means the order can't be misread, and it states what the VM actually runs. |
| 2 | What happens to `evidence`? | Accepted as an optional named field, reported as INFO because the v1.2 layout has no slot for it. | It was part of the ROSETTA v1.1 form; dropping it silently would hide that it isn't carried. |
| 3 | How is the Darmok (idiom) form written in text? | `lex.call("Heartbeat at Cafe")`, or `lex.call(id=1)`, with optional named parameters (`seed=`, `depth=`, ...). It maps to `LEX_CALL` (0x60). Ids 1-3 are accepted; id 4 (host-level) and unknown phrases are flagged. | It reuses the dotted-call style ROSETTA already has, and the phrase reads as plain language. |
| 4 | Is the phrase case-sensitive? | The lexicon spelling is canonical. Other case or spacing is accepted but flagged LOW, because the Rust `lookup_phrase` ignores both. | One spelling keeps every reader and tool in agreement, without rejecting what the VM side would accept. |
| 5 | Which file extensions? | `.rosetta` and `.scrawl` are the same language. `.scrawl` is the extension for SCRAWL-first source (used by [Code-Cleaner-SCRAWL](https://github.com/ZodiacDog/Code-Cleaner-SCRAWL)). | A SCRAWL-first project shouldn't name its source after a transpiler's pseudocode. |
| 6 | Where does the Rosetta Stone live and how is it read? | `docs/languages/scrawl/ROSETTA_STONE.md`, with a "How to read this" section at the top and the Darmok form beside the full SCRAWL. | Newcomers should be able to read one row left to right before meeting the 84-opcode table. |
| 7 | When ROSETTA v1.1's operand order differs from what the VM reads, which wins? | The VM's order, in the ROSETTA v1.3 compiler: `R7 = state.restore(snapshot_1)` is `(1, 7)`, `R3 = identity.chain(CR0)` is `(0, 3)`, `TR1 = tensor.reduce(TR0, op=MEAN)` is `(1, 0, 1)`. Forms the VM cannot run (three-operand `compare_and_swap`, `establish_baseline(pair=...)`) still compile as legacy, with a note. | The same rule as decision 1: the text should say what actually runs. (Decided 2026-12-04 under ML's delegation; recorded here and in the SCRAWL repository's docs/ROSETTA.md.) |
| 8 | How are jump targets named? | Labels: `name:` alone on its line names the next instruction; `goto`, `loop` and `call` take the name. Letters, digits and `_`, not starting with a digit; keywords and register names are rejected. Undefined or repeated labels are errors, an unused label is a note, and numeric targets still work. The decompiler writes `L<index>:` labels. Implemented in ROSETTA v1.4 (SCRAWL v1.4.0). | `name:` is the label syntax most readers already know (assembly, C, Python's own `else:` look), and it needs no new symbol. `@name` was the alternative; it reads as a decorator or an address. Counting instruction numbers by hand breaks when a line is added. (Decided 2026-12-04 under ML's delegation; recorded here and in the SCRAWL repository's docs/ROSETTA.md.) |
| 9 | Which compiler does Code Cleaner check against? | ROSETTA v1.4 and the SCRAWL v1.4 VM, through a pure-Python port of `src/rosetta.rs` built into Code Cleaner (`scrawl_rosetta.py`), so the core still needs no dependencies. When the `rosetta` tool is installed, analysis also runs `rosetta check` and reports any disagreement (`scrawl-compile-error`); when it is not, analysis is unchanged and says so. Code Cleaner 1.3 modelled ROSETTA v1.1, which is unpublished. | Users should be checked against the compiler they can actually install, and get the same answer with or without it. (Decided 2026-12-04 under ML's delegation.) |

## What this does not change

- Decisions 1-6 were made in Code Cleaner first. The SCRAWL repository then implemented them in
  SCRAWL v1.3.0 ([SCRAWL-v1.1 PR #1](https://github.com/ZodiacDog/SCRAWL-v1.1/pull/1), [release v1.3.0](https://github.com/ZodiacDog/SCRAWL-v1.1/releases/tag/v1.3.0)). The Python ROSETTA v1.1 compiler is unchanged and still
  unpublished.
- Decision 8 was made with the SCRAWL repository first, in SCRAWL v1.4.0
  ([SCRAWL-v1.1 PR #2](https://github.com/ZodiacDog/SCRAWL-v1.1/pull/2), [release v1.4.0](https://github.com/ZodiacDog/SCRAWL-v1.1/releases/tag/v1.4.0)).
- The byte strings shown for the canonical forms were first produced by the SCRAWL v1.2 Rust encoder.
  The ROSETTA compiler's tests (`tests/rosetta.rs`) check that it produces the same bytes, and Code
  Cleaner's tests check its port against both.
