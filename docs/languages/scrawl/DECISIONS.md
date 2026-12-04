# SCRAWL text-form decisions

**ML Innovations - M. L. McKnight**  
SCRAWL created by M. L. McKnight / ML Innovations Research Lab. Contributor: Korg (AI assistant, Grok Bot).

These are the open design questions about SCRAWL's readable text, with the choice made for each, the
date, and a one-line reason. ML delegated the choices on **December 4, 2026** with one rule:
choose what is easiest to read and understand. Code Cleaner reads these forms. **The ROSETTA v1.3
compiler that SCRAWL v1.3.0 added to the SCRAWL repository** (`src/rosetta.rs`, the `rosetta`
command-line tool; reference: [docs/ROSETTA.md](https://github.com/ZodiacDog/SCRAWL-v1.1/blob/main/docs/ROSETTA.md)) **implements decisions 1-4 and 7** and
produces the byte strings shown on the Rosetta Stone. Decisions 5 and 6 are about files and
documentation.

| # | Question | Decision | Why |
|---|----------|----------|-----|
| 1 | How is a vote written? | `consensus.vote(proposal=1, agent=0, vote=APPROVE)`: every field named, any order. It maps to the v1.2 VM layout `(proposal, agent, vote)`. The ROSETTA v1.1 positional form `consensus.vote(proposal_N, vote=V, evidence=R)` is legacy and flagged. | Naming each field means the order can't be misread, and it states what the VM actually runs. |
| 2 | What happens to `evidence`? | Accepted as an optional named field, reported as INFO because the v1.2 layout has no slot for it. | It was part of the ROSETTA v1.1 form; dropping it silently would hide that it isn't carried. |
| 3 | How is the Darmok (idiom) form written in text? | `lex.call("Heartbeat at Cafe")`, or `lex.call(id=1)`, with optional named parameters (`seed=`, `depth=`, ...). It maps to `LEX_CALL` (0x60). Ids 1-3 are accepted; id 4 (host-level) and unknown phrases are flagged. | It reuses the dotted-call style ROSETTA already has, and the phrase reads as plain language. |
| 4 | Is the phrase case-sensitive? | The lexicon spelling is canonical. Other case or spacing is accepted but flagged LOW, because the Rust `lookup_phrase` ignores both. | One spelling keeps every reader and tool in agreement, without rejecting what the VM side would accept. |
| 5 | Which file extensions? | `.rosetta` and `.scrawl` are the same language. `.scrawl` is the extension for SCRAWL-first source (used by [Code-Cleaner-SCRAWL](https://github.com/ZodiacDog/Code-Cleaner-SCRAWL)). | A SCRAWL-first project shouldn't name its source after a transpiler's pseudocode. |
| 6 | Where does the Rosetta Stone live and how is it read? | `docs/languages/scrawl/ROSETTA_STONE.md`, with a "How to read this" section at the top and the Darmok form beside the full SCRAWL. | Newcomers should be able to read one row left to right before meeting the 84-opcode table. |
| 7 | When ROSETTA v1.1's operand order differs from what the VM reads, which wins? | The VM's order, in the ROSETTA v1.3 compiler: `R7 = state.restore(snapshot_1)` is `(1, 7)`, `R3 = identity.chain(CR0)` is `(0, 3)`, `TR1 = tensor.reduce(TR0, op=MEAN)` is `(1, 0, 1)`. Forms the VM cannot run (three-operand `compare_and_swap`, `establish_baseline(pair=...)`) still compile as legacy, with a note. | The same rule as decision 1: the text should say what actually runs. (Decided 2026-12-04 under ML's delegation; recorded here and in the SCRAWL repository's docs/ROSETTA.md.) |

## What this does not change

- Decisions 1-6 were made in Code Cleaner first. The SCRAWL repository then implemented them in
  SCRAWL v1.3.0 ([SCRAWL-v1.1 PR #1](https://github.com/ZodiacDog/SCRAWL-v1.1/pull/1), [release v1.3.0](https://github.com/ZodiacDog/SCRAWL-v1.1/releases/tag/v1.3.0)). The Python ROSETTA v1.1 compiler is unchanged and still
  unpublished.
- The byte strings shown for the canonical forms were first produced by the SCRAWL v1.2 Rust encoder.
  The ROSETTA v1.3 compiler's tests (`tests/rosetta.rs`) check that it produces the same bytes.
