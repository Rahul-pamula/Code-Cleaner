# The SCRAWL Rosetta Stone

The same SCRAWL instruction can be written three ways. This page lines them up, the way the
Rosetta Stone lines up one decree in three scripts:

1. **ROSETTA text**: the readable pseudocode that people (and planners) write and that the
   ROSETTA decompiler prints. Files use the `.rosetta` extension.
2. **Mnemonic**: the opcode name used by the Rust and Python host APIs (`I_DERIVE`, `X_HALT`, ...).
3. **SYNAPSE bytes**: what actually goes over the wire between agents.

ROSETTA ("Readable Output System for Evaluating Transparent Transactions in Agents") is SCRAWL's
deterministic transpiler: it decompiles SCRAWL binary to readable pseudocode and compiles readable
pseudocode back to SCRAWL binary. The roundtrip is the point: agents exchange compact binary, and
any frame can still be audited as text.

Sources: opcode bytes and mnemonics from SCRAWL v1.2 `src/opcodes.rs`; ROSETTA text from the
ROSETTA v1.1 decompiler (`_decompile_instruction` in `rosetta.py`); compile support from the
ROSETTA v1.1 compiler table (`_PATTERNS`); VM support from the SCRAWL v1.2 `CHANGELOG.md` and
`src/vm.rs`. `rosetta.py` is part of the Python core, which is not published in the SCRAWL
GitHub repositories. See [../scrawl.md](../scrawl.md).

## Worked example: "Heartbeat at Cafe"

Encoded with the SCRAWL v1.2 Rust `SynapseEncoder` and executed on the v1.2 VM
(`success=true`, `yielded=[1]`). Each instruction is `opcode, operand count, operands`, and each
integer operand is a type tag `01` followed by a varint.

| ROSETTA text | Mnemonic | SYNAPSE bytes (hex) |
|--------------|----------|---------------------|
| `CR0 = identity.derive(seed=0xCAFE, depth=16)` | `I_DERIVE` | `50 03 01 00 01 fe 95 03 01 10` |
| `R1 = identity.verify(CR0, R0)` | `I_VERIFY` | `51 03 01 00 01 00 01 01` |
| `yield R1` | `X_YIELD` | `22 01 01 01` |
| `halt` | `X_HALT` | `21 00` |

The whole program as one SYNAPSE frame is 40 bytes:

```
53 43 52 57 10 00 00 00 00 00 19 04 50 03 01 00 01 fe 95 03 01 10 51 03 01 00 01 00 01 01 22 01 01 01 21 00 6e c0 82 a6
```

| Bytes | Field |
|-------|-------|
| `53 43 52 57` | magic `SCRW` |
| `10` | SYNAPSE version 1.0 |
| `00` | flags (`0x01` would mean the payload may contain `LEX_CALL`) |
| `00 00 00 00` | sequence id (u32, little-endian) |
| `19` | payload length, varint (25 bytes) |
| `04` | instruction count, varint |
| `50 03 ... 21 00` | the four instructions above |
| `6e c0 82 a6` | CRC-32C of everything before it |

That is the 40 B expanded frame listed for "Heartbeat at Cafe" in SCRAWL Idioms 1.0; packed as a
single `LEX_CALL` it is 26 B.

ROSETTA drops the `R` / `TR` / `CR` prefix when it compiles: `CR0`, `R0` and `0` all become the
integer `0`. Which bank an operand uses is decided by the VM for that opcode, which is why Code
Cleaner checks the prefixes (`scrawl-register-bank`).

## All 84 opcodes

`opN` is the N-th operand of the instruction (0-based), in the order the decompiler prints them.
"ROSETTA v1.1 compiles it" means the compiler has a statement form for it; "SCRAWL v1.2 VM runs it"
means the Rust VM executes it instead of trapping.

| Byte | Mnemonic | Domain | ROSETTA text (decompiler form) | ROSETTA v1.1 compiles it | SCRAWL v1.2 VM runs it |
|------|----------|--------|--------------------------------|--------------------------|------------------------|
| `0x00` | `T_COMPOSE` | Tensor | `op0 = tensor.compose(op1, op2, mode=op3)` | yes | yes |
| `0x01` | `T_DECOMPOSE` | Tensor | `op0 = tensor.decompose(op1, method=op2)` | yes | traps |
| `0x02` | `T_TRANSFORM` | Tensor | `op0 = tensor.transform(op1, op2)` | yes | traps |
| `0x03` | `T_RESHAPE` | Tensor | `op0 = tensor.reshape(op1, shape=op2)` | yes | yes |
| `0x04` | `T_SLICE` | Tensor | `op0 = tensor.slice(op1, ranges=op2)` | yes | traps |
| `0x05` | `T_REDUCE` | Tensor | `op0 = tensor.reduce(op1, axis=op2, op=op3)` | yes | yes |
| `0x06` | `T_QUANTIZE` | Tensor | `op0 = tensor.quantize(op1, bits=op2, scheme=op3)` | yes | traps |
| `0x07` | `T_BROADCAST` | Tensor | `op0 = tensor.broadcast(op1, shape=op2)` | yes | traps |
| `0x08` | `T_FILL` | Tensor | `op0 = tensor.fill(value=op1)` | yes | yes |
| `0x09` | `T_COPY` | Tensor | `op0 = tensor.copy(op1)` | yes | yes |
| `0x0A` | `T_COMPARE` | Tensor | `op0 = tensor.compare(op1, op2, op=op3)` | yes | yes |
| `0x0B` | `T_CONVERT` | Tensor | `op0 = tensor.convert(op1, dtype=op2)` | yes | yes |
| `0x0C` | `T_NORM` | Tensor | `op0 = tensor.normalize(op1, mode=op2)` | yes | yes |
| `0x0D` | `T_RANDOM` | Tensor | `op0 = tensor.random(shape=op1, dist=op2)` | yes | traps |
| `0x0E` | `T_EINSUM` | Tensor | `op0 = tensor.einsum(op1, expr=op2)` | yes | traps |
| `0x10` | `A_ROUTE` | Attention | `op3 = attention.route(q=op0, k=op1, v=op2)` | yes | yes |
| `0x11` | `A_MASK` | Attention | `op0 = attention.mask(op1, mode=op2)` | yes | traps |
| `0x12` | `A_FOCUS` | Attention | `attention.focus(op0, indices=op1, weight=op2)` | yes | traps |
| `0x13` | `A_SCATTER` | Attention | `attention.scatter(op0, agents=op1, dst=op2)` | yes | traps |
| `0x14` | `A_GATHER` | Attention | `op0 = attention.gather(agents=op1, src=op2)` | yes | traps |
| `0x15` | `A_CROSS` | Attention | `op2 = attention.cross(q=op0, kv=op1, agent=op3)` | yes | traps |
| `0x16` | `A_SELF` | Attention | `op1 = attention.self(op0)` | yes | yes |
| `0x17` | `A_MULTI_HEAD` | Attention | `op1 = attention.multi_head(op0, heads=op2)` | yes | traps |
| `0x18` | `A_SPARSE` | Attention | `op3 = attention.sparse(q=op0, k=op1, v=op2)` | yes | traps |
| `0x19` | `A_LINEAR` | Attention | `op2 = attention.linear(q=op0, k=op1)` | yes | traps |
| `0x1A` | `A_FLASH` | Attention | `op3 = attention.flash(q=op0, k=op1, v=op2)` | yes | traps |
| `0x1B` | `A_WINDOW` | Attention | `op1 = attention.window(op0, size=op2)` | yes | traps |
| `0x1C` | `A_POOL` | Attention | `op1 = attention.pool(op0, mode=op2)` | yes | traps |
| `0x1D` | `A_TOPK` | Attention | `op1 = attention.topk(op0, k=op2)` | yes | traps |
| `0x20` | `X_NOP` | Execution | `nop` | yes | yes |
| `0x21` | `X_HALT` | Execution | `halt` | yes | yes |
| `0x22` | `X_YIELD` | Execution | `yield op0` | yes | yes |
| `0x23` | `X_ABORT` | Execution | `abort(error=op0, context=op1)` | yes | yes |
| `0x24` | `X_BRANCH` | Execution | `if op0: goto op1 else: goto op2` | yes | yes |
| `0x25` | `X_LOOP` | Execution | `for i in range(op0): # body@op1, end@op2` | **no** | yes |
| `0x26` | `X_CALL` | Execution | `op2 = call op0(op1)` | yes | yes |
| `0x27` | `X_RETURN` | Execution | `return op0` | yes | yes |
| `0x28` | `X_FORK` | Execution | `execution.fork(branches=op0, targets=op1)` | yes | traps |
| `0x29` | `X_JOIN` | Execution | `execution.join(barrier=op0, timeout_ms=op1)` | yes | traps |
| `0x2A` | `X_TRAP` | Execution | `trap(op0)` | yes | yes |
| `0x2B` | `X_RESUME` | Execution | `execution.resume(op0)` | yes | traps |
| `0x2C` | `X_SPAWN` | Execution | `execution.spawn(op0, entry=op1)` | yes | traps |
| `0x2D` | `X_KILL` | Execution | `execution.kill(op0)` | yes | traps |
| `0x2E` | `X_SLEEP` | Execution | `execution.sleep(op0ms)` | yes | traps |
| `0x2F` | `X_WAKE` | Execution | `execution.wake(op0)` | yes | traps |
| `0x30` | `S_SYNC` | State | `state.sync(agents=op0, mode=op1)` | yes | yes |
| `0x31` | `S_LOCK` | State | `state.lock(op0, timeout_ms=op1)` | yes | yes |
| `0x32` | `S_UNLOCK` | State | `state.unlock(op0)` | yes | yes |
| `0x33` | `S_DELTA` | State | `op0 = state.compute_delta(op1, op2)` | yes | traps |
| `0x34` | `S_APPLY` | State | `op0 = state.apply_delta(op1, op2)` | yes | traps |
| `0x35` | `S_SNAPSHOT` | State | `state.snapshot(op0, op1)` | yes | yes |
| `0x36` | `S_RESTORE` | State | `op0 = state.restore(op1)` | yes | yes |
| `0x37` | `S_PUBLISH` | State | `state.publish(op0, topic=op1)` | yes | traps |
| `0x38` | `S_SUBSCRIBE` | State | `state.subscribe(topic=op0, handler=op1)` | yes | traps |
| `0x39` | `S_WATCH` | State | `state.watch(op0, condition=op1, handler=op2)` | **no** | traps |
| `0x3A` | `S_CAS` | State | `op0 = state.compare_and_swap(op1, op2)` | yes | yes |
| `0x3B` | `S_LOAD` | State | `op0 = state.load(addr=op1)` | yes | yes |
| `0x3C` | `S_STORE` | State | `state.store(addr=op0, op1)` | yes | yes |
| `0x3D` | `S_EVICT` | State | `state.evict(addr=op0)` | yes | yes |
| `0x3E` | `S_PREFETCH` | State | `state.prefetch(addr=op0)` | yes | traps |
| `0x40` | `C_PROPOSE` | Consensus | `consensus.propose(proposal_op0, data=op1, agents=op2)` | yes | yes |
| `0x41` | `C_VOTE` | Consensus | `consensus.vote(proposal_op0, vote=op1, evidence=op2)` | yes | yes |
| `0x42` | `C_COMMIT` | Consensus | `op1 = consensus.commit(proposal_op0)` | yes | yes |
| `0x43` | `C_REJECT` | Consensus | `consensus.reject(proposal_op0, reason=op1)` | yes | yes |
| `0x44` | `C_QUORUM` | Consensus | `consensus.quorum(proposal_op0, threshold=op1)` | yes | yes |
| `0x45` | `C_ESCALATE` | Consensus | `consensus.escalate(proposal_op0, level=op1)` | yes | traps |
| `0x46` | `C_TIMEOUT` | Consensus | `consensus.timeout(proposal_op0, ms=op1)` | yes | traps |
| `0x47` | `C_REVOKE` | Consensus | `consensus.revoke(proposal_op0)` | yes | traps |
| `0x48` | `C_DELEGATE` | Consensus | `consensus.delegate(proposal_op0, to=op1)` | yes | traps |
| `0x49` | `C_AUDIT` | Consensus | `op1 = consensus.audit(proposal_op0)` | yes | yes |
| `0x4A` | `C_VETO` | Consensus | `consensus.veto(proposal_op0, reason=op1)` | yes | traps |
| `0x4B` | `C_RATIFY` | Consensus | `consensus.ratify(proposal_op0)` | yes | traps |
| `0x50` | `I_DERIVE` | Identity | `op0 = identity.derive(seed=op1, depth=op2)` | yes | yes |
| `0x51` | `I_VERIFY` | Identity | `op2 = identity.verify(op0, op1)` | yes | yes |
| `0x52` | `I_BASELINE` | Identity | `op0 = identity.establish_baseline(pair=op1)` | yes | yes |
| `0x53` | `I_RECONSTRUCT` | Identity | `op0 = identity.reconstruct(op1, delta=op2)` | yes | traps |
| `0x54` | `I_ROTATE` | Identity | `op0 = identity.rotate(op1, params=op2)` | yes | traps |
| `0x55` | `I_CHALLENGE` | Identity | `identity.challenge(op0, nonce=op1)` | yes | traps |
| `0x56` | `I_RESPOND` | Identity | `identity.respond(op0, proof=op1)` | yes | traps |
| `0x57` | `I_BIND` | Identity | `identity.bind(op0, data=op1)` | yes | traps |
| `0x58` | `I_UNBIND` | Identity | `identity.unbind(op0, data=op1)` | yes | traps |
| `0x59` | `I_FINGERPRINT` | Identity | `op0 = identity.fingerprint(op1)` | yes | yes |
| `0x5A` | `I_CHAIN` | Identity | `op0 = identity.chain(op1, depth=op2)` | yes | yes |
| `0x5B` | `I_SPLIT` | Identity | `op0 = identity.split(n=op1, threshold=op2)` | yes | traps |

Not in the table: `LEX_CALL` (`0x60`), the SCRAWL Idioms 1.0 extension opcode. The v1.2 VM runs
it; ROSETTA v1.1 has no text form for it. `0x60`–`0xFF` is reserved for extensions.

## ROSETTA macros

The ROSETTA v1.1 compiler has three built-in macros. A macro line expands to several instructions
with `expand_macro_full()`, but `compile_line()` / `compile_program()` keep only the first one
(Code Cleaner: `scrawl-macro-truncated`).

| Macro | Expands to |
|-------|------------|
| `fused_attention(q, k, v, dst)` | `A_MASK` (causal), `A_ROUTE` |
| `identity_check(cr, result)` | `I_VERIFY`, `I_FINGERPRINT` |
| `state_checkpoint(snap_id, reg)` | `S_LOCK`, `S_SNAPSHOT`, `S_UNLOCK` |

## Mode names

| Used by | Names (value 0, 1, 2, ...) |
|---------|-----------------------------|
| `tensor.compose mode` | DOT, HADAMARD, OUTER, CONCAT, KRONECKER |
| `tensor.reduce op` | SUM, MEAN, MAX, MIN, PROD |
| `tensor.quantize scheme` | NEAREST, STOCHASTIC, SYMMETRIC, ASYMMETRIC |
| `attention.mask mode` | CAUSAL, SPARSE, BLOCK, CUSTOM, PADDING |
| `state.sync mode` | BARRIER, BROADCAST, REDUCE, ALLREDUCE |
| `consensus.vote vote` | APPROVE, REJECT, ABSTAIN |
| `tensor.decompose method` | SVD, QR, EIGEN, IDENTITY |
| `tensor.normalize mode` | L1, L2, INF, BATCH, LAYER |
| `attention.pool mode` | MEAN, MAX, WEIGHTED |
| `tensor.compare op` | EQ, NE, LT, LE, GT, GE |

---

**SCRAWL** created by M. L. McKnight / ML Innovations Research Lab, Pheba, Mississippi, 2026.
This page: Korg (AI assistant, Grok Bot), contributor.
