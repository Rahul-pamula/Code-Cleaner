"""
Tests for the built-in ROSETTA v1.4 compiler (scrawl_rosetta) and the optional `rosetta` tool.
ML Innovations - M. L. McKnight
SCRAWL created by M. L. McKnight / ML Innovations Research Lab
Contributor: Korg (AI assistant, Grok Bot) - SCRAWL language support

Every expected byte string below was produced by the SCRAWL v1.4.0 `rosetta` binary
(`rosetta compile`, `rosetta list`). Nothing here needs `rosetta` installed: the tool is mocked.
TestAgainstRealRosetta runs only when `rosetta` 1.4.0+ is found ($CODE_CLEANER_ROSETTA or PATH);
CI installs it in the `scrawl-rosetta` job.
"""

import io
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from code_cleaner import CodeCleaner, Language                              # noqa: E402
from code_cleaner import cli                                           # noqa: E402
from code_cleaner.languages import scrawl_rosetta as rosetta           # noqa: E402
from code_cleaner.languages import scrawl_toolchain as toolchain       # noqa: E402

HEARTBEAT = ("CR0 = identity.derive(seed=0xCAFE, depth=16)\nR1 = identity.verify(CR0, R0)\n"
             "yield R1\nhalt\n")
LABELS = ("top:\nnop\nif R1: goto top else: goto end\nloop R1: goto top\nR2 = call top(R1)\n"
          "end:\nhalt\n")


def frame_hex(code):
    program = rosetta.compile_program(code)
    assert not program['errors'], program['errors']
    return rosetta.program_frame(program).hex()


def instruction_hex(code):
    program = rosetta.compile_program(code)
    assert not program['errors'], program['errors']
    return [rosetta.instruction_bytes(i['mnemonic'], i['operands']).hex() for i in program['instructions']]


class TestPublishedBytes(unittest.TestCase):
    """Bytes the SCRAWL v1.4.0 rosetta binary produces for the same text."""

    def test_heartbeat_is_a_40_byte_frame(self):
        self.assertEqual(instruction_hex(HEARTBEAT),
                         ['5003010001fe95030110', '5103010001000101', '22010101', '2100'])
        frame = frame_hex(HEARTBEAT)
        self.assertEqual(len(frame) // 2, 40)
        self.assertEqual(frame, '534352571000000000001904' '5003010001fe95030110' '5103010001000101'
                                '22010101' '2100' '6ec082a6')

    def test_named_vote(self):
        self.assertEqual(instruction_hex("consensus.vote(proposal=1, agent=0, vote=APPROVE)\n"),
                         ['4103010101000100'])

    def test_lex_call_sets_the_lexicon_flag(self):
        code = 'lex.call("Heartbeat at Cafe")\n'
        self.assertEqual(instruction_hex(code), ['60010101'])
        self.assertEqual(frame_hex(code), '534352571001000000000501600101010e46c9d9')

    def test_legacy_vote_compiles_with_a_note(self):
        program = rosetta.compile_program("consensus.vote(proposal_1, vote=APPROVE, evidence=R2)\n")
        self.assertEqual(rosetta.program_frame(program).hex(), '534352571000000000000901410301010100010256716ef4')
        self.assertEqual([line for line, _ in program['notes']], [1])
        self.assertIn('legacy ROSETTA v1.1 vote form', program['notes'][0][1])

    def test_crc32c(self):
        self.assertEqual(rosetta.crc32c(b'123456789'), 0xE3069283)   # the CRC-32C check value


class TestLabels(unittest.TestCase):

    def test_labels_resolve_to_instruction_indexes(self):
        self.assertEqual(instruction_hex(LABELS),
                         ['2000', '2403010101000104', '250201010100', '260301000301010102', '2100'])
        self.assertEqual(frame_hex(LABELS),
                         '534352571000000000001c0520002403010101000104250201010100260301000301010102'
                         '2100c7df9e51')

    def test_labels_count_macro_expansions(self):
        program = rosetta.compile_program("fused_attention(TR0, TR1, TR2, TR3)\nend:\nif R1: goto end\nhalt\n")
        self.assertEqual(program['labels'], {'end': 2})

    def test_label_errors(self):
        cases = {
            "if R1: goto nowhere\nhalt\n": (1, "undefined label 'nowhere'"),
            "a:\nnop\na:\nhalt\n": (3, None),
            "halt:\n": (1, None),
            "R7:\n": (1, None),
        }
        for code, (line, msg) in cases.items():
            program = rosetta.compile_program(code)
            self.assertEqual(program['first_error'][0], line, code)
            if msg:
                self.assertEqual(program['first_error'][2], msg, code)

    def test_unused_label_is_a_note(self):
        program = rosetta.compile_program("spare:\nhalt\n")
        self.assertEqual(program['errors'], [])
        self.assertEqual(program['notes'], [(1, "label 'spare' is defined but never used")])
        self.assertEqual(rosetta.program_frame(program).hex(), '5343525710000000000003012100115be235')

    def test_a_first_pass_error_is_reported_before_an_undefined_label(self):
        program = rosetta.compile_program("nop\nif R1: goto nowhere\nbogus\n")
        self.assertEqual(program['first_error'], (3, 'bogus', 'no ROSETTA form matches this line'))


class TestToolchainMocked(unittest.TestCase):
    """The optional rosetta integration, with the tool mocked or absent."""

    def setUp(self):
        toolchain._cache.clear()
        self.addCleanup(toolchain._cache.clear)

    def _version(self, stdout, code=0):
        return mock.patch.object(toolchain.subprocess, 'run',
                                 return_value=subprocess.CompletedProcess([], code, stdout, ''))

    def test_not_installed(self):
        with mock.patch.dict(os.environ, {'CODE_CLEANER_ROSETTA': ''}), \
                mock.patch.object(toolchain.shutil, 'which', return_value=None):
            tc = toolchain.find_rosetta()
        self.assertFalse(tc.available)
        self.assertIn('rosetta not found', tc.describe())
        self.assertIn('cargo install', tc.describe())

    def test_version_gate(self):
        with mock.patch.dict(os.environ, {'CODE_CLEANER_ROSETTA': '/x/rosetta'}), \
                mock.patch.object(toolchain.os.path, 'isfile', return_value=True):
            with self._version('rosetta 1.4.0 (ROSETTA 1.4)\n'):
                self.assertTrue(toolchain.find_rosetta(refresh=True).available)
            with self._version('rosetta 1.3.0\n'):
                self.assertIn('older than 1.4.0', toolchain.find_rosetta(refresh=True).problem)
            with self._version('', code=1):
                self.assertIn('does not report a version', toolchain.find_rosetta(refresh=True).problem)

    def test_a_bad_override_path(self):
        with mock.patch.dict(os.environ, {'CODE_CLEANER_ROSETTA': os.path.join(tempfile.gettempdir(), 'no-such-rosetta')}):
            self.assertIn('is not a file', toolchain.find_rosetta(refresh=True).problem)

    def test_check_output_is_parsed(self):
        tc = toolchain.Toolchain('/x/rosetta', '1.4.0')
        stderr = ("f.rosetta: line 1: note: label 'spare' is defined but never used\n"
                  "f.rosetta: line 3: cannot compile 'bogus': no ROSETTA form matches this line\n")
        with mock.patch.object(toolchain.subprocess, 'run',
                               return_value=subprocess.CompletedProcess([], 1, '', stderr)):
            res = toolchain.check_file('f.rosetta', tc)
        self.assertFalse(res.ok)
        self.assertEqual(res.errors, [(3, 'bogus', 'no ROSETTA form matches this line')])
        self.assertEqual(res.notes, [(1, "label 'spare' is defined but never used")])

    def test_analysis_without_rosetta_is_unchanged_and_says_so(self):
        absent = toolchain.Toolchain(None, problem='rosetta not found')
        with mock.patch.object(toolchain, 'find_rosetta', return_value=absent):
            r = CodeCleaner().analyze(HEARTBEAT, Language.SCRAWL)
        off = CodeCleaner(config={'scrawl_compiler': 'off'}).analyze(HEARTBEAT, Language.SCRAWL)
        self.assertEqual([i.rule_id for i in r.issues], [i.rule_id for i in off.issues])
        self.assertEqual(r.quality_score, off.quality_score)
        self.assertEqual(r.metrics['scrawl_compiler'], 'skipped: rosetta not found')
        self.assertEqual(off.metrics['scrawl_compiler'], 'off')

    def test_a_line_rosetta_rejects_is_reported(self):
        tc = toolchain.Toolchain('/x/rosetta', '9.9.9')
        res = toolchain.CheckResult(False, [(2, 'R1 = identity.verify(CR0, R0)', 'made-up disagreement')])
        with mock.patch.object(toolchain, 'find_rosetta', return_value=tc), \
                mock.patch.object(toolchain, 'check_source', return_value=res):
            r = CodeCleaner().analyze(HEARTBEAT, Language.SCRAWL)
        hits = [(i.line, i.severity.value) for i in r.issues if i.rule_id == 'scrawl-compile-error']
        self.assertEqual(hits, [(2, 'high')])
        self.assertEqual(r.metrics['scrawl_compiler'], 'checked with rosetta 9.9.9')

    def test_a_broken_tool_does_not_break_analysis(self):
        tc = toolchain.Toolchain('/x/rosetta', '1.4.0')
        with mock.patch.object(toolchain, 'find_rosetta', return_value=tc), \
                mock.patch.object(toolchain, 'check_source', side_effect=OSError('boom')):
            r = CodeCleaner().analyze(HEARTBEAT, Language.SCRAWL)
        self.assertTrue(r.metrics['scrawl_compiler'].startswith('error running rosetta'))


class TestScrawlCommand(unittest.TestCase):
    """`code-cleaner scrawl check|compile|run|toolchain`."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        toolchain._cache.clear()
        self.addCleanup(toolchain._cache.clear)
        self.absent = mock.patch.object(toolchain, 'find_rosetta',
                                        return_value=toolchain.Toolchain(None, problem='rosetta not found'))

    def _file(self, name, text):
        p = os.path.join(self.tmp.name, name)
        with open(p, 'w', encoding='utf-8') as fh:
            fh.write(text)
        return p

    def _run(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_compile_prints_the_frame(self):
        f = self._file('hb.scrawl', HEARTBEAT)
        code, out, _ = self._run('scrawl', 'compile', f)
        self.assertEqual(code, 0)
        self.assertEqual(out.split(), re.findall('..', frame_hex(HEARTBEAT)))

    def test_compile_to_a_file(self):
        f, o = self._file('hb.scrawl', HEARTBEAT), os.path.join(self.tmp.name, 'hb.synapse')
        code, _, err = self._run('scrawl', 'compile', f, '-o', o)
        self.assertEqual(code, 0)
        with open(o, 'rb') as fh:
            self.assertEqual(fh.read().hex(), frame_hex(HEARTBEAT))
        self.assertIn('4 instructions, 40 byte frame', err)

    def test_check_reports_compile_errors(self):
        good, bad = self._file('a.scrawl', HEARTBEAT), self._file('b.scrawl', "nop\nbogus\n")
        with self.absent:
            code, out, err = self._run('scrawl', 'check', good, bad)
        self.assertEqual(code, 1)
        self.assertIn('ok, 4 instructions, 40 byte frame', out)
        self.assertIn("line 2: cannot compile 'bogus': no ROSETTA form matches this line", err)
        self.assertIn('built-in compiler only', err)

    def test_run_without_rosetta_explains_how_to_install(self):
        f = self._file('hb.scrawl', HEARTBEAT)
        with self.absent:
            code, _, err = self._run('scrawl', 'run', f)
        self.assertEqual(code, 2)
        self.assertIn('cargo install', err)

    def test_toolchain_without_rosetta(self):
        with self.absent:
            code, out, _ = self._run('scrawl', 'toolchain')
        self.assertEqual(code, 1)
        self.assertIn('built-in: ROSETTA 1.4', out)

    def test_analyze_notes_a_skipped_compiler_check(self):
        f = self._file('hb.scrawl', "# hb\n" + HEARTBEAT)
        with self.absent:
            code, out, err = self._run('analyze', f, '--format', 'json')
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)['files'][0]['metrics']['scrawl_compiler'], 'skipped: rosetta not found')
        self.assertIn('rosetta', err)


# --------------------------------------------------------------------------- real rosetta
def _cases(seed=14, per_form=6):
    """Deterministic single-line and multi-line programs for the differential test."""
    rnd = random.Random(seed)
    values = ['R1', 'R255', 'R256', '5', 'CR2', 'TR3', 'TR63', 'TR64', 'CR15', 'CR16', '0', '-3', '0x1F',
              '0xCAFE', '1.5', '0.5', 'x', '[agent_0, agent_1]', '[]', '(2, 3)', '[0:2, 1:3]',
              '(agent_1, agent_2)', 'snapshot_1', 'resource_4', 'func_000A', 'DOT', 'MEAN', 'APPROVE',
              'reject', 'EQ', 'CAUSAL', 'L2', 'BOGUS', '99']
    lines = []
    for _, template, _ in rosetta.FORMS:
        for _ in range(per_form):
            lines.append(re.sub(r'\{\d+:[A-Z]+\}', lambda m: rnd.choice(values), template))
    lines += ['consensus.vote(proposal=1, agent=0, vote=APPROVE)', 'consensus.vote(proposal=1, agent=0)',
              'consensus.vote(proposal_1, vote=APPROVE, evidence=R2)', 'consensus.vote(agent=1, vote=1, proposal=2)',
              'lex.call("Heartbeat at Cafe")', 'lex.call("heartbeat   AT cafe")', 'lex.call(id=4)',
              'lex.call("The Round at Two", prop=2, quorum=0.67)', 'lex.call("Nope")', 'lex.call()',
              'X_FORK(1, 2)', 'X_NOP(1.5, [1, 2], -3)', 'X_HALT', 'T_EINSUM(0, 1)', 'state_checkpoint(1)',
              'R1 = state.compare_and_swap(R2, R3)', 'halt # goto nowhere', 'for i in range(R0): # body@1']
    progs = list(lines)
    pieces = ['halt', 'nop', 'yield R1', 'top:', 'end:', 'loop R1: goto top', 'if R0: goto end else: goto top',
              'R2 = call sub(R1)', 'sub:', 'return', 'if R1: goto missing', 'state_checkpoint(1, R2)',
              'fused_attention(TR0, TR1, TR2, TR3)', 'unused:', '# c', '']
    for _ in range(150):
        progs.append('\n'.join(rnd.choice(pieces) if rnd.random() < 0.75 else rnd.choice(lines)
                               for _ in range(rnd.randint(2, 7))))
    return progs


class TestRosettaRequired(unittest.TestCase):

    @unittest.skipUnless(os.environ.get('CODE_CLEANER_REQUIRE_ROSETTA'), 'CODE_CLEANER_REQUIRE_ROSETTA not set')
    def test_rosetta_is_installed(self):
        # Set in CI's scrawl-rosetta job, so the real-compiler tests below cannot silently skip there.
        tc = toolchain.find_rosetta(refresh=True)
        self.assertTrue(tc.available, tc.describe())


@unittest.skipUnless(toolchain.find_rosetta(refresh=True).available,
                     'rosetta 1.4.0+ not installed (set CODE_CLEANER_ROSETTA or put it on PATH)')
class TestAgainstRealRosetta(unittest.TestCase):
    """The built-in compiler and the SCRAWL v1.4 rosetta binary agree, byte for byte."""

    @classmethod
    def setUpClass(cls):
        toolchain._cache.clear()
        cls.tc = toolchain.find_rosetta()
        cls.tmp = tempfile.TemporaryDirectory()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def _rosetta(self, code):
        path = os.path.join(self.tmp.name, 'case.rosetta')
        with open(path, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(code + '\n')
        out = subprocess.run([self.tc.path, 'compile', path], capture_output=True, text=True, timeout=20)
        err = [m.groups() for m in re.finditer(r": line (\d+): cannot compile '.*': (.*)$", out.stderr, re.M)]
        notes = re.findall(r": line \d+: note: ", out.stderr)
        if out.returncode != 0:
            return ('error', int(err[0][0]), err[0][1]) if err else ('failed', out.stderr)
        return ('ok', out.stdout.split('\n')[-2].replace(' ', ''), len(notes))

    def test_differential(self):
        mismatches = []
        cases = _cases()
        for code in cases:
            program = rosetta.compile_program(code + '\n')
            if program['errors']:
                ours = ('error', program['first_error'][0], program['first_error'][2])
            else:
                ours = ('ok', rosetta.program_frame(program).hex(), len(program['notes']))
            theirs = self._rosetta(code)
            if ours != theirs:
                mismatches.append((code, ours, theirs))
        self.assertGreater(len(cases), 700)
        self.assertEqual(mismatches[:10], [])

    def test_examples_check_and_run(self):
        expected = {'countdown.rosetta': '[3, 2, 1, 0]', 'hello.scrawl': '[1]', 'darmok.scrawl': '[1]',
                    'consensus_round.rosetta': '[1]', 'readable_round.scrawl': '[1]', 'fused_attention.rosetta': '[1]'}
        for name, yielded in expected.items():
            path = str(ROOT / 'examples' / 'scrawl' / name)
            self.assertTrue(toolchain.check_file(path, self.tc).ok, name)
            out = toolchain.run_file(path, self.tc)
            self.assertEqual(out.returncode, 0, name)
            self.assertIn(f'yielded: {yielded}', out.stdout, name)

    def test_analysis_uses_rosetta(self):
        r = CodeCleaner().analyze_file(str(ROOT / 'examples' / 'scrawl' / 'hello.scrawl'))
        self.assertEqual(r.metrics['scrawl_compiler'], f'checked with rosetta {self.tc.version}')
        self.assertEqual(r.issues, [])


if __name__ == '__main__':
    unittest.main()
