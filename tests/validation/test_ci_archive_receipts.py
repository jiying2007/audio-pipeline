#!/usr/bin/env python3
"""Real Git metadata fixtures for append-only research receipt versioning."""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('ci_impact_receipt_test', ROOT / 'scripts/ci_impact.py')
ci = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ci)
ARCHIVE = 'validation/research/evidence/i015-35994848668/'
MANIFEST = '.github/program/i015-finalization.json'
MEMBERS = {name: ('metadata fixture: ' + name + '\n').encode() for name in (
    'SHA256SUMS', 'build-info.txt', 'compiler.txt', 'contract.json', 'corpora.txt',
    'diagnostic-infra-revision.txt', 'probe.sha256', 'result.json',
    'source-base-revision.txt', 'summary.json',
)}


@contextmanager
def repository():
    original = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        try:
            yield Path(tmp)
        finally:
            os.chdir(original)


def git(*args):
    return subprocess.check_output(['git', *args], stderr=subprocess.PIPE, text=True).strip()


def put(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def commit(message):
    # Older Git spawns gc --auto even with gc.auto=0. Build the same real
    # history in the disposable repository without invoking porcelain hooks.
    git('add', '-A')
    tree = git('write-tree')
    parent = subprocess.run(['git', 'rev-parse', '--verify', '--quiet', 'HEAD'],
                            stdout=subprocess.PIPE, text=True)
    if parent.returncode not in (0, 1):
        parent.check_returncode()
    previous = parent.stdout.strip()
    parents = ['-p', previous] if previous else []
    oid = git('commit-tree', tree, *parents, '-m', message)
    git('update-ref', 'HEAD', oid, previous)
    return oid


class ReceiptVersionTests(unittest.TestCase):
    def setUp(self):
        self.repo = repository()
        self.repo.__enter__()
        self.addCleanup(self.repo.__exit__, None, None, None)
        git('init', '-q')
        # Fixture commits must finish all writes before TemporaryDirectory exits.
        # Automatic maintenance can detach and race with .git/objects removal.
        # Keep this local to disposable repositories; never hide cleanup errors.
        git('config', '--local', 'maintenance.auto', 'false')
        git('config', '--local', 'gc.auto', '0')
        git('config', 'user.name', 'offline-test')
        git('config', 'user.email', 'offline-test@example.invalid')
        put('CMakeLists.txt', b'project(audio_pipeline VERSION 2.3.49)\n')
        put('CHANGELOG.md', b'# 2.3.49\n')
        self.frozen = {'run_id': 35994848668, 'archive_root': ARCHIVE[:-1],
                       'member_sha256': {name: hashlib.sha256(data).hexdigest()
                                         for name, data in MEMBERS.items()}}
        put(MANIFEST, (json.dumps(self.frozen) + '\n').encode())
        self.base = commit('trusted registration')
        for name, data in MEMBERS.items():
            put(ARCHIVE + name, data)
        self.head = commit('receipt metadata only')
        self.paths = [ARCHIVE + name for name in MEMBERS]

    def test_fixture_disables_automatic_maintenance_locally(self):
        self.assertEqual(git('config', '--local', '--get', 'maintenance.auto'), 'false')
        self.assertEqual(git('config', '--local', '--get', 'gc.auto'), '0')

    def test_fixture_commit_does_not_spawn_maintenance(self):
        # Exercise real Git with hostile inherited defaults, not a mocked child.
        inherited = Path('.git/inherited-config').resolve()
        inherited.write_text('[maintenance]\n\tauto = true\n[gc]\n\tauto = 1\n',
                             encoding='utf-8')
        trace = Path('.git/fixture-trace.json').resolve()
        with patch.dict(os.environ, {'GIT_CONFIG_GLOBAL': str(inherited),
                                     'GIT_TRACE2_EVENT': str(trace)}):
            head = commit('trace fixture lifetime')
        self.assertEqual(git('rev-parse', 'HEAD'), head)
        self.assertEqual(git('rev-parse', 'HEAD^'), self.head)
        self.assertEqual(git('rev-parse', 'HEAD^{tree}'), git('rev-parse', 'HEAD^^{tree}'))
        events = [json.loads(line) for line in trace.read_text().splitlines()]
        self.assertTrue(any(row.get('event') == 'exit' and row.get('code') == 0
                            for row in events), 'Git trace did not record a successful command')
        children = [row.get('argv', []) for row in events if row.get('event') == 'child_start']
        self.assertFalse(any('maintenance' in argv or 'gc' in argv for argv in children),
                         children)

    def check(self, base=None, head=None, paths=None):
        ci.enforce_release_version(base or self.base, head or self.head,
                                   paths if paths is not None else self.paths)

    def test_complete_byte_exact_receipts_keep_version(self):
        self.assertEqual(ci.verified_archive_paths(self.base, self.head, self.paths), set(self.paths))
        self.check()

    def test_names_alone_are_not_release_neutral(self):
        self.assertTrue(all(not ci.is_release_neutral(path) for path in self.paths))

    def test_tampered_bytes_rejected(self):
        put(ARCHIVE + 'result.json', b'tampered\n')
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            self.check(head=commit('tamper'))

    def test_same_pr_manifest_cannot_approve_tamper(self):
        put(ARCHIVE + 'result.json', b'tampered\n')
        self.frozen['member_sha256']['result.json'] = hashlib.sha256(b'tampered\n').hexdigest()
        put(MANIFEST, json.dumps(self.frozen).encode())
        with self.assertRaisesRegex(ValueError, 'registration changed'):
            self.check(head=commit('self-approval'), paths=self.paths + [MANIFEST])

    def test_head_only_registration_is_not_trusted(self):
        git('checkout', '-q', self.base)
        Path(MANIFEST).unlink()
        no_registration = commit('base without registration')
        with self.assertRaisesRegex(ValueError, 'advance SemVer'):
            self.check(base=no_registration)

    def test_partial_archive_requires_version(self):
        with self.assertRaisesRegex(ValueError, 'advance SemVer'):
            self.check(paths=self.paths[:-1])

    def test_missing_member_rejected(self):
        Path(ARCHIVE + 'compiler.txt').unlink()
        with self.assertRaisesRegex(ValueError, 'regular text file'):
            self.check(head=commit('missing'))

    def test_existing_archive_is_not_append_only(self):
        with self.assertRaisesRegex(ValueError, 'already exists'):
            self.check(base=self.head)

    def test_executable_receipt_rejected(self):
        Path(ARCHIVE + 'result.json').chmod(0o755)
        with self.assertRaisesRegex(ValueError, 'regular text file'):
            self.check(head=commit('executable'))

    def test_symlink_receipt_rejected(self):
        path = Path(ARCHIVE + 'result.json')
        path.unlink()
        path.symlink_to('summary.json')
        with self.assertRaisesRegex(ValueError, 'regular text file'):
            self.check(head=commit('symlink'))

    def test_unknown_and_nested_paths_are_not_exempt(self):
        for name in ('validator.py', 'run.sh', 'probe.c', 'probe', 'policy.json',
                     'corpus.json', 'nested/result.json', '../result.json'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'advance SemVer'):
                self.check(paths=self.paths + [ARCHIVE + name])
        with self.assertRaisesRegex(ValueError, 'advance SemVer'):
            self.check(paths=self.paths + ['validation/research/evidence/other/result.json'])

    def test_mixed_product_paths_still_require_version(self):
        for path in ('src/core/ap_pipeline.c', 'include/audio_pipeline/audio_pipeline.h',
                     'validation/authority.json', 'validation/tools/run_validation.py',
                     'validation/policies/validation-smoke.json'):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'advance SemVer'):
                self.check(paths=self.paths + [path])

    def test_archive_does_not_reduce_ci(self):
        paths = self.paths + ['.github/research/continuous-optimization/development-v4/'
                             'i015-vad-upstream-consumption-decomposition-v1-result.json',
                             'docs/program/I015-FINALIZATION.md']
        self.check(paths=paths)
        self.assertTrue(ci.analyze(paths)['full'])
        self.assertTrue(ci.analyze(paths)['run_tuning'])
        self.assertTrue(ci.analyze(paths, True)['full'])

    def test_deletion_is_not_a_new_receipt(self):
        Path(ARCHIVE + 'result.json').unlink()
        with self.assertRaisesRegex(ValueError, 'advance SemVer'):
            self.check(base=self.head, head=commit('deleted'), paths=[ARCHIVE + 'result.json'])


TERMINAL_ARCHIVE = 'validation/research/evidence/i016-4242/'
TERMINAL_CLOSURE = (
    '.github/research/continuous-optimization/development-v4/'
    'i016-vad-local-evidence-gated-blend-v1-result.json'
)
TERMINAL_MEMBERS = {
    name: ('terminal fixture: ' + name + '\n').encode()
    for name in (
        'SHA256SUMS', 'build-info.txt', 'contract.json', 'corpora.txt',
        'probe.sha256', 'result.json', 'summary.json',
    )
}


class TerminalClosureReceiptTests(unittest.TestCase):
    def setUp(self):
        self.repo = repository()
        self.repo.__enter__()
        self.addCleanup(self.repo.__exit__, None, None, None)
        git('init', '-q')
        git('config', '--local', 'maintenance.auto', 'false')
        git('config', '--local', 'gc.auto', '0')
        git('config', 'user.name', 'offline-test')
        git('config', 'user.email', 'offline-test@example.invalid')
        put('CMakeLists.txt', b'project(audio_pipeline VERSION 2.3.49)\n')
        put('CHANGELOG.md', b'# 2.3.49\n')
        members = {
            name: hashlib.sha256(data).hexdigest()
            for name, data in TERMINAL_MEMBERS.items()
        }
        self.closure = {
            'schema_version': 1,
            'investigation_id': 'i016-fixture',
            'status': 'CLOSED_REJECTED_DEVELOPMENT_ONLY',
            'authority': 'RESEARCH_SELECTION_ONLY',
            'source_base_sha': 'a' * 40,
            'authoritative_execution': {
                'run_id': 4242,
                'run_attempt': 1,
                'head_sha': 'b' * 40,
                'artifact_id': 9001,
                'artifact_name': 'fixture',
                'artifact_sha256': 'c' * 64,
                'artifact_size_bytes': 1234,
                'member_sha256': members,
            },
            'fresh_authority': {
                'candidate_budget_consumed': 1,
                'confirmation_budget_consumed': 0,
                'development_execution_consumed': 1,
                'rerun_allowed': False,
                'seeds': [1, 2, 3],
            },
            'decision': 'REJECTED_DEVELOPMENT_ONLY',
            'original_result_path': TERMINAL_ARCHIVE + 'result.json',
            'authority_boundary': {
                'shipping_source_changed': False,
                'blind_validation_authorized': False,
                'hil_authority': False,
                'product_certification_authority': False,
                'release_authority': False,
            },
        }
        put(TERMINAL_CLOSURE, (json.dumps(self.closure) + '\n').encode())
        self.base = commit('trusted terminal closure')
        self._put_members()
        self.head = commit('append terminal evidence')
        self.paths = [TERMINAL_ARCHIVE + name for name in TERMINAL_MEMBERS]

    def _put_members(self):
        for name, data in TERMINAL_MEMBERS.items():
            put(TERMINAL_ARCHIVE + name, data)

    def check(self, base=None, head=None, paths=None):
        ci.enforce_release_version(
            base or self.base,
            head or self.head,
            paths if paths is not None else self.paths,
        )

    def test_complete_terminal_archive_keeps_version(self):
        self.assertEqual(
            ci.verified_archive_paths(self.base, self.head, self.paths),
            set(self.paths),
        )
        self.check()

    def test_head_only_terminal_closure_cannot_self_authorize(self):
        git('checkout', '-q', self.base)
        Path(TERMINAL_CLOSURE).unlink()
        no_closure = commit('base without terminal closure')
        put(TERMINAL_CLOSURE, (json.dumps(self.closure) + '\n').encode())
        self._put_members()
        self.assertRaisesRegex(
            ValueError,
            'advance SemVer',
            self.check,
            base=no_closure,
            head=commit('head self-registration'),
            paths=self.paths + [TERMINAL_CLOSURE],
        )

    def test_terminal_closure_cannot_change_with_archive(self):
        git('checkout', '-q', self.base)
        changed = json.loads(json.dumps(self.closure))
        changed['reviewed_decision'] = 'HEAD_SELF_APPROVAL'
        put(TERMINAL_CLOSURE, (json.dumps(changed) + '\n').encode())
        self._put_members()
        with self.assertRaisesRegex(ValueError, 'registration changed'):
            self.check(head=commit('closure drift plus evidence'),
                       paths=self.paths + [TERMINAL_CLOSURE])

    def test_terminal_member_tamper_rejected(self):
        put(TERMINAL_ARCHIVE + 'result.json', b'tampered\n')
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            self.check(head=commit('tampered terminal receipt'))

    def test_partial_terminal_archive_requires_version(self):
        with self.assertRaisesRegex(ValueError, 'advance SemVer'):
            self.check(paths=self.paths[:-1])

    def test_existing_terminal_archive_is_not_append_only(self):
        with self.assertRaisesRegex(ValueError, 'already exists'):
            self.check(base=self.head)

    def test_terminal_archive_rejects_executable_and_symlink(self):
        Path(TERMINAL_ARCHIVE + 'result.json').chmod(0o755)
        with self.assertRaisesRegex(ValueError, 'regular text file'):
            self.check(head=commit('terminal executable'))
        git('reset', '--hard', self.head)
        path = Path(TERMINAL_ARCHIVE + 'result.json')
        path.unlink()
        path.symlink_to('summary.json')
        with self.assertRaisesRegex(ValueError, 'regular text file'):
            self.check(head=commit('terminal symlink'))

    def test_unknown_terminal_archive_file_is_not_exempt(self):
        for name in ('validator.py', 'nested/result.json', 'policy.json'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'advance SemVer'):
                self.check(paths=self.paths + [TERMINAL_ARCHIVE + name])

    def test_terminal_authority_must_be_fully_closed(self):
        git('checkout', '-q', self.base)
        invalid = json.loads(json.dumps(self.closure))
        invalid['authority_boundary']['blind_validation_authorized'] = True
        put(TERMINAL_CLOSURE, (json.dumps(invalid) + '\n').encode())
        bad_base = commit('invalid terminal authority on base')
        self._put_members()
        bad_head = commit('evidence after invalid authority')
        with self.assertRaisesRegex(ValueError, 'invalid trusted-base terminal'):
            self.check(base=bad_base, head=bad_head)

    def test_terminal_run_id_must_bind_archive_root(self):
        git('checkout', '-q', self.base)
        invalid = json.loads(json.dumps(self.closure))
        invalid['authoritative_execution']['run_id'] = 4243
        put(TERMINAL_CLOSURE, (json.dumps(invalid) + '\n').encode())
        bad_base = commit('invalid run/root binding')
        self._put_members()
        bad_head = commit('evidence after invalid run binding')
        with self.assertRaisesRegex(ValueError, 'execution identity'):
            self.check(base=bad_base, head=bad_head)


    def test_trusted_packaging_defect_can_archive_only_original_members(self):
        git('checkout', '-q', self.base)
        defect = json.loads(json.dumps(self.closure))
        members = defect['authoritative_execution']['member_sha256']
        missing = ['SHA256SUMS', 'summary.json']
        for name in missing:
            members.pop(name)
        defect['authoritative_execution']['evaluator_result_valid'] = True
        defect['authoritative_execution']['evaluator_return_code'] = 0
        defect['artifact_packaging_review'] = {
            'research_result_valid': True,
            'packaging_step_failed_after_evaluator_success': True,
            'original_artifact_member_count': len(members),
            'missing_members': missing,
            'synthetic_repair_authorized': False,
            'rerun_required': False,
        }
        put(TERMINAL_CLOSURE, (json.dumps(defect) + '\n').encode())
        defect_base = commit('trusted packaging-defect closure')
        actual = {
            name: data for name, data in TERMINAL_MEMBERS.items()
            if name not in missing
        }
        for name, data in actual.items():
            put(TERMINAL_ARCHIVE + name, data)
        defect_head = commit('append exact partial artifact members')
        paths = [TERMINAL_ARCHIVE + name for name in actual]
        self.assertEqual(
            ci.verified_archive_paths(defect_base, defect_head, paths),
            set(paths),
        )
        self.check(base=defect_base, head=defect_head, paths=paths)

    def test_missing_auxiliary_members_without_trusted_defect_are_rejected(self):
        git('checkout', '-q', self.base)
        invalid = json.loads(json.dumps(self.closure))
        for name in ('SHA256SUMS', 'summary.json'):
            invalid['authoritative_execution']['member_sha256'].pop(name)
        put(TERMINAL_CLOSURE, (json.dumps(invalid) + '\n').encode())
        bad_base = commit('unregistered packaging defect')
        for name, data in TERMINAL_MEMBERS.items():
            if name not in {'SHA256SUMS', 'summary.json'}:
                put(TERMINAL_ARCHIVE + name, data)
        bad_head = commit('partial artifact after unregistered defect')
        paths = [
            TERMINAL_ARCHIVE + name for name in TERMINAL_MEMBERS
            if name not in {'SHA256SUMS', 'summary.json'}
        ]
        with self.assertRaisesRegex(ValueError, 'execution identity'):
            self.check(base=bad_base, head=bad_head, paths=paths)

    def test_packaging_defect_cannot_excuse_missing_result(self):
        git('checkout', '-q', self.base)
        invalid = json.loads(json.dumps(self.closure))
        members = invalid['authoritative_execution']['member_sha256']
        members.pop('result.json')
        invalid['authoritative_execution']['evaluator_result_valid'] = True
        invalid['authoritative_execution']['evaluator_return_code'] = 0
        invalid['artifact_packaging_review'] = {
            'research_result_valid': True,
            'packaging_step_failed_after_evaluator_success': True,
            'original_artifact_member_count': len(members),
            'missing_members': ['result.json'],
            'synthetic_repair_authorized': False,
            'rerun_required': False,
        }
        put(TERMINAL_CLOSURE, (json.dumps(invalid) + '\n').encode())
        bad_base = commit('packaging defect missing result')
        for name, data in TERMINAL_MEMBERS.items():
            if name != 'result.json':
                put(TERMINAL_ARCHIVE + name, data)
        bad_head = commit('archive missing result')
        paths = [
            TERMINAL_ARCHIVE + name for name in TERMINAL_MEMBERS
            if name != 'result.json'
        ]
        with self.assertRaisesRegex(ValueError, 'execution identity'):
            self.check(base=bad_base, head=bad_head, paths=paths)



if __name__ == '__main__':
    unittest.main()
