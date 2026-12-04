# SCRAWL text-form decisions

**ML Innovations - M. L. McKnight**  
SCRAWL created by M. L. McKnight / ML Innovations Research Lab. Contributor: Korg (AI assistant, Grok Bot).

These are the open design questions about SCRAWL's readable text, with the choice made for each, the
date, and a one-line reason. ML delegated the choices on **December 4, 2026** with one rule:
choose what is easiest to read and understand. **None of them is implemented by the ROSETTA compiler
in the SCRAWL repository yet; that compiler needs updating to match.** Code Cleaner reads these forms
so people can write and check them now.

| # | Question | Decision | Why |
|---|----------|----------|-----|
| 1 | How is a vote written? | `consensus.vote(proposal=1, agent=0, vote=APPROVE)`: every field named, any order. It maps to the v1.2 VM layout `(proposal, agent, vote)`. The ROSETTA v1.1 positional form `consensus.vote(proposal_N, vote=V, evidence=R)` is legacy and flagged. | Naming each field means the order can't be misread, and it states what the VM actually runs. |
| 2 | What happens to `evidence`? | Accepted as an optional named field, reported as INFO because the v1.2 layout has no slot for it. | It was part of the ROSETTA v1.1 form; dropping it silently would hide that it isn't carried. |
| 3 | How is the Darmok (idiom) form written in text? | `lex.call("Heartbeat at Cafe")`, or `lex.call(id=1)`, with optional named parameters (`seed=`, `depth=`, ...). It maps to `LEX_CALL` (0x60). Ids 1-3 are accepted; id 4 (host-level) and unknown phrases are flagged. | It reuses the dotted-call style ROSETTA already has, and the phrase reads as plain language. |
| 4 | Is the phrase case-sensitive? | The lexicon spelling is canonical. Other case or spacing is accepted but flagged LOW, because the Rust `lookup_phrase` ignores both. | One spelling keeps every reader and tool in agreement, without rejecting what the VM side would accept. |
| 5 | Which file extensions? | `.rosetta` and `.scrawl` are the same language. `.scrawl` is the extension for SCRAWL-first source (used by [Code-Cleaner-SCRAWL](https://github.com/ZodiacDog/Code-Cleaner-SCRAWL)). | A SCRAWL-first project shouldn't name its source after a transpiler's pseudocode. |
| 6 | Where does the Rosetta Stone live and how is it read? | `docs/languages/scrawl/ROSETTA_STONE.md`, with a "How to read this" section at the top and the Darmok form beside the full SCRAWL. | Newcomers should be able to read one row left to right before meeting the 84-opcode table. |

## What this does not change

- No SCRAWL repository file was changed. The SCRAWL VM and the ROSETTA v1.1 compiler behave as before.
- The byte strings shown for the canonical forms were produced by the SCRAWL v1.2 Rust encoder, not by a
  ROSETTA compiler (there is none that reads these forms).
