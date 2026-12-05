"""
SCRAWL (ROSETTA) language support tests.
ML Innovations - M. L. McKnight
SCRAWL created by M. L. McKnight / ML Innovations Research Lab
Contributor: Korg (AI assistant, Grok Bot) - SCRAWL language support

Every rule is checked against a minimal ROSETTA snippet, and the SCRAWL example programs in
examples/scrawl/ are analyzed as shipped. The compiler port itself is tested in test_scrawl_rosetta.py.
"""

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from code_cleaner import CodeCleaner, Language, detect_language          # noqa: E402
from code_cleaner.languages import scrawl_isa as isa                     # noqa: E402
from code_cleaner.languages.scrawl_parser import SCRAWLParser            # noqa: E402
from code_cleaner.languages import scrawl_rosetta as rosetta              # noqa: E402

HEAD = "# test\nCR0 = identity.derive(seed=0xCAFE, depth=16)\nR1 = identity.verify(CR0, R0)\n"
TAIL = "yield R1\nhalt\n"

# (rule id, snippet, 1-based line of the finding). The rules follow the ROSETTA v1.4 compiler and
# VM in SCRAWL v1.4.0.
RULE_CASES = [
    # syntax: lines the ROSETTA v1.4 compiler rejects
    ('scrawl-unknown-statement', HEAD + "frobnicate(R1)\n" + TAIL, 4),
    ('scrawl-raw-mnemonic', HEAD + "X_HALT\n" + TAIL, 4),
    ('scrawl-no-compile-form', HEAD + "for i in range(R0): # body@1, end@3\n" + TAIL, 4),
    ('scrawl-no-compile-form', HEAD + "R2 = tensor.einsum(TR0, expr=ij)\n" + TAIL, 4),
    ('scrawl-vote-form', "consensus.propose(proposal_1, data=R1, agents=[agent_0])\n"
                         "consensus.vote(proposal_1, agent=agent_0, vote=APPROVE)\n", 2),
    ('scrawl-bad-operand', HEAD + "TR2 = tensor.normalize(TR0, mode=L3)\n" + TAIL, 4),
    ('scrawl-bad-operand', HEAD + "R2 = identity.fingerprint(CRX)\n" + TAIL, 4),
    ('scrawl-bad-operand', HEAD + "yield R1 R2\n" + TAIL, 4),
    ('scrawl-bad-operand', HEAD + "consensus.propose(proposal_1, data=R1, agents=[agent_0, bob])\n" + TAIL, 4),
    ('scrawl-bad-operand', HEAD + "X_FORK(1, two)\n" + TAIL, 4),
    ('scrawl-macro-arity', HEAD + "identity_check(CR0)\n" + TAIL, 4),
    ('scrawl-trailing-text', HEAD + 'lex.call("Heartbeat at Cafe") now\n' + TAIL, 4),
    ('scrawl-register-bounds', HEAD + "R256 = identity.fingerprint(CR0)\n" + TAIL, 4),
    ('scrawl-register-bounds', HEAD + "TR64 = tensor.fill(value=1.0)\n" + TAIL, 4),
    ('scrawl-register-bounds', "CR16 = identity.derive(seed=0xCAFE, depth=16)\n", 1),
    ('scrawl-label-undefined', HEAD + "if R1: goto done\n" + TAIL, 4),
    ('scrawl-label-duplicate', HEAD + "top:\nnop\ntop:\n" + TAIL, 6),
    ('scrawl-label-name', HEAD + "R7:\n" + TAIL, 4),
    ('scrawl-label-name', HEAD + "halt:\n" + TAIL, 4),
    ('scrawl-idiom-text', HEAD + "Heartbeat at Cafe\n" + TAIL, 4),
    ('scrawl-idiom-text', HEAD + "  the   round AT two \n" + TAIL, 4),
    ('scrawl-idiom-text', HEAD + "LEX_CALL 1 0xCAFE 16\n" + TAIL, 4),
    ('scrawl-vote-fields', "consensus.vote(proposal=1, agent=0)\n", 1),
    ('scrawl-vote-fields', "consensus.vote(proposal=1, agent=0, vote=MAYBE)\n", 1),
    ('scrawl-vote-fields', "consensus.vote(proposal=1, agent=0, vote=APPROVE, weight=2)\n", 1),
    ('scrawl-vote-form', "consensus.vote(proposal=1, 0, vote=APPROVE)\n", 1),
    ('scrawl-idiom-unknown', HEAD + 'lex.call("Heartbeat at Dusk")\n' + TAIL, 4),
    ('scrawl-idiom-unknown', HEAD + "lex.call(id=9)\n" + TAIL, 4),
    ('scrawl-idiom-host-level', HEAD + 'lex.call("Silent Retransmit")\n' + TAIL, 4),
    ('scrawl-idiom-host-level', HEAD + "lex.call(id=4)\n" + TAIL, 4),
    ('scrawl-idiom-param', HEAD + 'lex.call("Heartbeat at Cafe", speed=3)\n' + TAIL, 4),
    ('scrawl-idiom-param', HEAD + 'lex.call("Heartbeat at Cafe", depth=deep)\n' + TAIL, 4),
    ('scrawl-idiom-form', HEAD + "lex.call()\n" + TAIL, 4),
    ('scrawl-idiom-form', HEAD + "lex.call(1)\n" + TAIL, 4),
    # compiled, with a compiler note
    ('scrawl-vote-operand-order', "consensus.propose(proposal_1, data=R1, agents=[agent_0])\n"
                                  "consensus.vote(proposal_1, vote=APPROVE, evidence=R2)\n", 2),
    ('scrawl-legacy-form', HEAD + "R3 = state.compare_and_swap(R1, R2)\n" + TAIL, 4),
    ('scrawl-legacy-form', "CR1 = identity.establish_baseline(pair=(agent_1, agent_2))\nhalt\n", 1),
    ('scrawl-vote-evidence-dropped', "consensus.propose(proposal_1, data=R1, agents=[agent_0])\n"
                                     "consensus.vote(proposal=1, agent=0, vote=APPROVE, evidence=R1)\n", 2),
    ('scrawl-idiom-spelling', HEAD + 'lex.call("heartbeat  AT cafe")\n' + TAIL, 4),
    ('scrawl-label-unused', HEAD + "spare:\n" + TAIL, 4),
    # logic, performance, security
    ('scrawl-register-bank', "TR0 = identity.derive(seed=0xCAFE, depth=16)\n", 1),
    ('scrawl-vm-trap', HEAD + "TR2 = attention.mask(TR1, mode=CAUSAL)\n" + TAIL, 4),
    ('scrawl-vm-trap', HEAD + "fused_attention(TR0, TR1, TR2, TR3)\n" + TAIL, 4),
    ('scrawl-branch-target', HEAD + "if R1: goto 9 else: goto 3\n" + TAIL, 4),
    ('scrawl-branch-target', HEAD + "loop R1: goto 40\n" + TAIL, 4),
    ('scrawl-unknown-proposal', HEAD + "R2 = consensus.commit(proposal_7)\n" + TAIL, 4),
    ('scrawl-quorum-range', HEAD + "consensus.propose(proposal_1, data=R1, agents=[agent_0])\n"
                            "consensus.quorum(proposal_1, threshold=1.5)\n" + TAIL, 5),
    ('scrawl-verify-no-baseline', "R1 = identity.verify(CR3, R0)\nyield R1\n", 1),
    ('scrawl-unreachable', HEAD + "yield R1\nhalt\nyield R1\n", 6),
    ('scrawl-unreachable', HEAD + "if R1: goto a else: goto b\nnop\na:\nb:\nhalt\n", 5),
    ('scrawl-nop', HEAD + "nop\n" + TAIL, 4),
    ('scrawl-redundant-derive', HEAD + "CR0 = identity.derive(seed=0xCAFE, depth=16)\n" + TAIL, 4),
    ('scrawl-verify-unchecked', HEAD + "R2 = identity.fingerprint(CR0)\nyield R2\nhalt\n", 3),
    ('scrawl-unauthenticated-commit', "consensus.propose(proposal_1, data=R0, agents=[agent_0])\n"
                                      "R1 = consensus.commit(proposal_1)\n", 2),
    ('scrawl-weak-quorum', HEAD + "consensus.propose(proposal_1, data=R1, agents=[agent_0])\n"
                           "consensus.quorum(proposal_1, threshold=0)\n" + TAIL, 5),
]

# Rules that existed for the ROSETTA v1.1 compiler and the v1.2 VM and no longer apply.
RETIRED_RULES = {
    'scrawl-comment-spacing': "halt # done\n",                        # any '#' starts a comment now
    'scrawl-call-args': "R5 = call 1(R1)\nhalt\n",                    # call arguments are compiled
    'scrawl-macro-truncated': "state_checkpoint(1, R2)\nhalt\n",       # macros expand in full
    'scrawl-branch-else': "if R0: goto 1 else: goto 2\nnop\nhalt\n",  # the VM honors else (v1.3)
    'scrawl-agent-list-item': "",                                     # now a compile error (bad-operand)
    'scrawl-register-range': "",                                      # merged into register-bounds
}

# Expanded ROSETTA text of the executable Idioms 1.0 built-ins (src/idioms.rs, default params),
# as listed in docs/languages/scrawl/ROSETTA_STONE.md, and the mnemonics idioms::expand emits.
DARMOK_EXPANSIONS = {
    'Heartbeat at Cafe': ("CR0 = identity.derive(seed=0xCAFE, depth=16)\nR1 = identity.verify(CR0, R0)\n"
                          "yield R1\nhalt\n", ['I_DERIVE', 'I_VERIFY', 'X_YIELD', 'X_HALT']),
    'Named Heartbeat': ("CR0 = identity.derive(seed=0xCAFE, depth=16)\nR1 = identity.verify(CR0, R0)\n"
                        "R2 = identity.fingerprint(CR0)\nyield R1\nhalt\n",
                        ['I_DERIVE', 'I_VERIFY', 'I_FINGERPRINT', 'X_YIELD', 'X_HALT']),
    'The Round at Two': ("consensus.propose(proposal_1, data=R0, agents=[agent_0, agent_1])\n"
                         "consensus.quorum(proposal_1, threshold=0.5)\n"
                         "consensus.vote(proposal=1, agent=0, vote=APPROVE)\n"
                         "consensus.vote(proposal=1, agent=1, vote=APPROVE)\n"
                         "R1 = consensus.commit(proposal_1)\nhalt\n",
                         ['C_PROPOSE', 'C_QUORUM', 'C_VOTE', 'C_VOTE', 'C_COMMIT', 'X_HALT']),
}

STYLE_CASES = [
    ('scrawl-idiom-available', HEAD + TAIL, 2),
    ('scrawl-missing-halt', HEAD + "yield R1\n", 4),
    ('scrawl-missing-header', "CR0 = identity.derive(seed=0xCAFE, depth=16)\nhalt\n", 1),
    ('scrawl-numeric-target', HEAD + "if R1: goto 3\n" + TAIL, 4),
    ('scrawl-raw-form', HEAD + "X_YIELD(1)\nhalt\n", 4),
]

CLEAN_PROGRAM = HEAD + "TR3 = attention.self(TR0)  # TR0 is loaded by the host\n" + TAIL


class TestSCRAWLRegistration(unittest.TestCase):

    def test_extension_and_enum(self):
        self.assertEqual(Language('scrawl'), Language.SCRAWL)
        self.assertEqual(detect_language('self/programs/identity_chain.rosetta'), Language.SCRAWL)
        self.assertEqual(detect_language('src/main.scrawl'), Language.SCRAWL)
        self.assertIn(Language.SCRAWL, CodeCleaner().get_supported_languages())

    def test_tables_match_the_scrawl_sources(self):
        self.assertEqual(len(isa.OPCODES), 84)
        self.assertEqual(len(isa.VM_IMPLEMENTED), 39)
        self.assertTrue(isa.VM_IMPLEMENTED <= set(isa.MNEMONICS))
        # FORMS is extracted from SCRAWL v1.4.0 src/rosetta.rs: 93 templates (2 legacy) for 82 opcodes;
        # C_VOTE and LEX_CALL are special forms and T_EINSUM has no text form.
        self.assertEqual(len(rosetta.FORMS), 93)
        self.assertEqual(sum(1 for _, _, why in rosetta.FORMS if why), 2)
        self.assertEqual(set(isa.MNEMONICS) - {m for m, _, _ in rosetta.FORMS}, {'C_VOTE', 'T_EINSUM'})

    def test_rosetta_stone_lists_every_opcode(self):
        stone = (ROOT / 'docs' / 'languages' / 'scrawl' / 'ROSETTA_STONE.md').read_text(encoding='utf-8')
        rows = re.findall(r'^\| `0x([0-9A-F]{2})` \| `(\w+)` \|', stone, re.M)
        self.assertEqual({int(b, 16): m for b, m in rows}, isa.OPCODES)


class TestSCRAWLDarmok(unittest.TestCase):
    """The Idioms 1.0 (Darmok) layer: lexicon table, Rosetta Stone rows, expanded text."""

    def test_lexicon_matches_idioms_rs(self):
        self.assertEqual(isa.LEXICON, {1: 'Heartbeat at Cafe', 2: 'Named Heartbeat',
                                       3: 'The Round at Two', 4: 'Silent Retransmit'})

    def test_rosetta_stone_translates_every_idiom(self):
        stone = (ROOT / 'docs' / 'languages' / 'scrawl' / 'ROSETTA_STONE.md').read_text(encoding='utf-8')
        rows = re.findall(r'^\| (\d+) \| \*\*(.+?)\*\* \|', stone, re.M)
        self.assertEqual({int(i): p for i, p in rows}, isa.LEXICON)
        for ident in (1, 2, 3):
            self.assertRegex(stone, rf'`60 0[37] 01 0{ident} ')

    def test_expanded_text_compiles_to_the_idiom_body(self):
        for phrase, (code, mnemonics) in DARMOK_EXPANSIONS.items():
            tree = SCRAWLParser().parse(code)
            self.assertEqual([s['mnemonic'] for s in tree['instructions']], mnemonics, phrase)

    def test_heartbeat_expansions_have_no_findings(self):
        cc = CodeCleaner()
        for phrase in ('Heartbeat at Cafe', 'Named Heartbeat'):
            self.assertEqual(cc.analyze(DARMOK_EXPANSIONS[phrase][0], Language.SCRAWL).issues, [], phrase)

    def test_round_at_two_canonical_text_has_no_vote_findings(self):
        issues = CodeCleaner().analyze(DARMOK_EXPANSIONS['The Round at Two'][0], Language.SCRAWL).issues
        self.assertEqual([i.rule_id for i in issues if i.rule_id.startswith('scrawl-vote')], [])

    def test_canonical_vote_maps_to_the_vm_layout(self):
        # idioms.rs builds votes as (prop_id, agent_id, vote); the Stone shows 41 03 01 01 01 00 01 00
        for text in ('consensus.vote(proposal=1, agent=0, vote=APPROVE)',
                     'consensus.vote(vote=APPROVE, agent=agent_0, proposal=proposal_1)',
                     'consensus.vote(proposal=1, agent=0, vote=0)'):
            st = SCRAWLParser().parse(text + '\n')['instructions'][0]
            self.assertEqual((st['mnemonic'], st['operands']), ('C_VOTE', [1, 0, 0]), text)

    def test_canonical_lex_call_maps_to_the_idiom_id(self):
        for text, ident in (('lex.call("Heartbeat at Cafe")', 1), ('lex.call(id=1)', 1),
                            ('lex.call("Named Heartbeat")', 2), ('lex.call("The Round at Two")', 3)):
            st = SCRAWLParser().parse(text + '\n')['instructions'][0]
            self.assertEqual((st['mnemonic'], st['operands'][0]), ('LEX_CALL', ident), text)
        # Parameters are carried in operand order up to the last one given, defaults filled in.
        st = SCRAWLParser().parse('lex.call(id=3, quorum=0.67, dest=2)\n')['instructions'][0]
        self.assertEqual(st['operands'], [3, 1, 0, 0, 1, 0.67, 2])

    def test_canonical_forms_are_documented_in_the_stone(self):
        stone = (ROOT / 'docs' / 'languages' / 'scrawl' / 'ROSETTA_STONE.md').read_text(encoding='utf-8')
        for text in ('consensus.vote(proposal=1, agent=0, vote=APPROVE)', 'lex.call("Heartbeat at Cafe")',
                     '`60 01 01 01`', 'How to read this'):
            self.assertIn(text, stone)

    def test_canonical_examples_have_no_findings(self):
        cc = CodeCleaner(config={'style_rules': True})
        for name in ('readable_round.scrawl', 'darmok.scrawl'):
            r = cc.analyze_file(str(ROOT / 'examples' / 'scrawl' / name))
            self.assertEqual([(i.line, i.rule_id) for i in r.issues], [], name)


class TestSCRAWLParser(unittest.TestCase):

    def test_comments_start_at_any_hash_outside_a_string(self):
        tree = SCRAWLParser().parse("# c\n\nhalt  # stop\nyield R1 # one space is fine\nnop#none\n")
        self.assertEqual([s['mnemonic'] for s in tree['instructions']], ['X_HALT', 'X_YIELD', 'X_NOP'])

    def test_macros_expand_in_full(self):
        tree = SCRAWLParser().parse("fused_attention(TR0, TR1, TR2, TR3)\nhalt\n")
        self.assertEqual([(s['mnemonic'], s['index']) for s in tree['instructions']],
                         [('A_MASK', 0), ('A_ROUTE', 1), ('X_HALT', 2)])

    def test_labels_resolve_to_instruction_indexes(self):
        tree = SCRAWLParser().parse("top:\nstate_checkpoint(1, R2)\nloop R1: goto top\nif R1: goto end\nend:\nhalt\n")
        self.assertEqual(tree['labels'], {'top': 0, 'end': 5})
        self.assertEqual([i['operands'] for i in tree['instructions'][3:5]], [[1, 0], [1, 5]])

    def test_a_bad_line_is_reported_not_dropped(self):
        tree = SCRAWLParser().parse("nonsense\nhalt\n")
        self.assertEqual([(line, msg) for line, _, msg in tree['errors']], [(1, 'no ROSETTA form matches this line')])
        self.assertIsNone(tree['frame_bytes'])


class TestSCRAWLRules(unittest.TestCase):

    def setUp(self):
        self.cc = CodeCleaner()
        self.style = CodeCleaner(config={'style_rules': True})

    def _hits(self, cc, code, rule):
        r = cc.analyze(code, Language.SCRAWL)
        self.assertFalse([i for i in r.issues if i.rule_id == 'internal-error'])
        return r, [i.line for i in r.issues if i.rule_id == rule]

    def test_every_syntax_rule_is_in_the_table(self):
        import inspect
        from code_cleaner.languages import scrawl_analyzer
        source = ''.join(inspect.getsource(f) for f in (
            scrawl_analyzer.classify_error, scrawl_analyzer._classify_vote, scrawl_analyzer._classify_lex,
            scrawl_analyzer._classify_unmatched))
        returned = set(re.findall(r"'(scrawl-[a-z-]+)'", source))
        self.assertEqual(returned, set(scrawl_analyzer.SYNTAX_RULES))
        self.assertEqual(returned, {rule for rule, _, _ in RULE_CASES} & returned)

    def test_retired_rules_no_longer_fire(self):
        for rule, code in RETIRED_RULES.items():
            if code:
                self.assertEqual(self._hits(self.style, code, rule)[1], [], rule)
        documented = (ROOT / 'docs' / 'rules.md').read_text(encoding='utf-8')
        for rule in RETIRED_RULES:
            self.assertNotIn(f'`{rule}`', documented)

    def test_each_rule(self):
        for rule, code, line in RULE_CASES:
            with self.subTest(rule=rule, line=line):
                r, lines = self._hits(self.cc, code, rule)
                self.assertIn(line, lines, '\n'.join(f'{i.line} {i.rule_id} {i.message}' for i in r.issues))

    def test_style_rules_are_opt_in(self):
        for rule, code, line in STYLE_CASES:
            with self.subTest(rule=rule):
                self.assertEqual(self._hits(self.cc, code, rule)[1], [])
                r, lines = self._hits(self.style, code, rule)
                self.assertIn(line, lines)
                self.assertTrue(all(i.severity.value == 'info' for i in r.issues if i.rule_id == rule))

    def test_clean_program_has_no_findings(self):
        r = self.style.analyze(CLEAN_PROGRAM, Language.SCRAWL)
        self.assertEqual([(i.line, i.rule_id) for i in r.issues], [])
        self.assertEqual(r.quality_score, 100.0)

    def test_shared_comment_checks_run(self):
        r = self.cc.analyze('# TODO: pick the real seed\nhalt\n', Language.SCRAWL)
        self.assertEqual([(i.line, i.rule_id) for i in r.issues], [(1, 'ai-todo-comment')])


class TestSCRAWLExamples(unittest.TestCase):
    """The SCRAWL example programs, analyzed exactly as shipped in examples/scrawl/."""

    def _analyze(self, name):
        cc = CodeCleaner(config={'style_rules': True, 'scrawl_compiler': 'off'})
        return cc.analyze_file(str(ROOT / 'examples' / 'scrawl' / name))

    def test_clean_examples(self):
        for name in ('fused_attention.rosetta', 'consensus_round.rosetta', 'countdown.rosetta', 'hello.scrawl',
                     'readable_round.scrawl', 'darmok.scrawl'):
            self.assertEqual([(i.line, i.rule_id) for i in self._analyze(name).issues], [], name)

    def test_identity_chain(self):
        found = {(i.line, i.rule_id) for i in self._analyze('identity_chain.rosetta').issues}
        self.assertEqual(found, {(35, 'scrawl-idiom-available'), (36, 'scrawl-verify-unchecked')})

    def test_examples_match_the_scrawl_repository_programs(self):
        # SYNAPSE frames of SCRAWL v1.4.0 self/programs, from `rosetta compile` (CRC included).
        frames = {
            'countdown.rosetta': (
                '5343525710000000000027073a04010101000103010922010101250201010101'
                '24030101010401052a010101220101012100b5364464'),
            'consensus_round.rosetta': (
                '534352571000000000004f0a5003010001fe9503010851030100010001004003'
                '0101010003030001024402010102713d0ad7a370e53f41030101010001004103'
                '0101010101004103010101020100420201010101220101012100b21c00de'),
            'fused_attention.rosetta': (
                '534352571000000000001f0550030100018de003010851030100010001011602'
                '01000103220101012100a696dfda'),
            'identity_chain.rosetta': (
                '534352571000000000001f055003010001effd02011051030100010001015902'
                '010a01002201010a21008d75186d'),
        }
        for name, frame in frames.items():
            program = rosetta.compile_program((ROOT / 'examples' / 'scrawl' / name).read_text(encoding='utf-8'))
            self.assertEqual(rosetta.program_frame(program).hex(), frame, name)


if __name__ == '__main__':
    unittest.main()
