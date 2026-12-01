#!/usr/bin/env python3
"""Read-only scope and negative tests; no compilation, DSP or speech runs."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import webrtc_aec3_selection_scope as scope


class ScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.current = (scope.ROOT / scope.WORKFLOW).read_text()
        cls.frozen = scope.git_bytes(scope.BASE, scope.WORKFLOW)

    def selected(self, changes, event="pull_request"):
        return scope.select(event, "", changes, self.current)

    def flags(self, result, engineering):
        self.assertEqual(result["f07_selection"], str(engineering).lower())
        self.assertTrue(all(value == "false" for name, value in result.items()
                            if name != "f07_selection"))

    def test_exact_full_predecessor_workflow_is_real_base(self):
        scope.validate_workflow(self.current)
        self.assertEqual(scope.strip_workflow(self.current).encode(), self.frozen)
        self.assertEqual(scope.sha256(self.frozen), scope.BASE_WORKFLOW_SHA256)
        self.assertEqual(scope.strip_workflow(self.frozen.decode()).encode(), self.frozen)
        old_jobs = self.frozen.decode().split("\n  matrix:\n", 1)[1]
        new_jobs = self.current.split("\n  matrix:\n", 1)[1].split(scope.JOB_MARKER, 1)[0]
        self.assertEqual(new_jobs, old_jobs)

    def test_only_exact_dispatch_is_claimed(self):
        self.flags(scope.select("workflow_dispatch", scope.EXPERIMENT, {}, self.current), True)
        for choice in ("webrtc-aec3-linear-tap", "ap-current-portable", "webrtc-aec3-engineering",
                       "dualmic-broadside-output-d8", "unknown"):
            with self.subTest(choice=choice):
                self.assertIsNone(scope.select("workflow_dispatch", choice, {}, self.current))

    def test_each_declared_new_core_requires_engineering(self):
        for path in scope.CORE_PATHS:
            with self.subTest(path=path):
                self.flags(self.selected({path: (None, b"path-only scope fixture; no acoustic result\n")}), True)

    def test_unrelated_change_is_not_claimed(self):
        self.assertIsNone(self.selected({"docs/README.md": (b"before", b"after")}))
        self.assertIsNone(self.selected({}))

    def test_only_exact_initial_workflow_transition(self):
        self.flags(self.selected({scope.WORKFLOW: (self.frozen, self.current.encode())}), True)
        for before, after in ((b"unknown", self.current.encode()),
                              (self.current.encode(), self.frozen),
                              (None, self.current.encode()),
                              (self.frozen, self.current.encode() + b"\n")):
            with self.subTest(), self.assertRaises(ValueError):
                self.selected({scope.WORKFLOW: (before, after)})

    def test_missing_duplicate_moved_changed_job_or_wiring_refused(self):
        corruptions = [
            self.current.replace(scope.OUTPUT_LINE, "", 1),
            self.current.replace(scope.SCOPE_BLOCK, scope.SCOPE_BLOCK * 2, 1),
            self.current.replace(scope.TINY_STEP, "", 1),
            self.current.replace(scope.JOB_MARKER, "\n  selector-renamed:\n", 1),
            self.current.replace(scope.job_text(), scope.job_text().replace("1260s", "9999s"), 1),
            self.current.replace(scope.job_text(), scope.job_text().replace("timeout-minutes: 22", "timeout-minutes: 99"), 1),
            self.current.replace(scope.TINY_STEP, "", 1) + scope.TINY_STEP,
            self.current + "\n  unregistered-job:\n",
            self.current.replace(scope.OPTION, "]", 1),
        ]
        for changed in corruptions:
            with self.subTest(), self.assertRaises(ValueError):
                scope.validate_workflow(changed)

    def test_old_jobs_checkout_and_permissions_cannot_hide(self):
        for before, after in (("  matrix:\n", "  matrix:\n    extra: true\n"),
                              ("contents: read", "contents: write"),
                              ("if: needs.scope.outputs.f07_linear == 'true'", "if: false"),
                              ("ref: ${{ github.event.pull_request.head.sha || github.sha }}", "ref: main"),
                              ("persist-credentials: false", "persist-credentials: true")):
            with self.subTest(before=before), self.assertRaises(ValueError):
                scope.validate_workflow(self.current.replace(before, after, 1))

    def test_mixed_frozen_science_or_new_workflow_is_rejected(self):
        for path in ("src/ap_pipeline.c", "include/audio_pipeline/audio_pipeline.h",
                     scope.REL + "webrtc_aec3_runner.cc",
                     scope.REL + "webrtc_aec3_linear_tap.py",
                     ".github/research/frontend-evolution-v1/webrtc-aec3-linear-tap-v1.json",
                     ".github/research/frontend-evolution-v1/webrtc-aec3-source-lock.json",
                     ".github/workflows/verify.yml", ".github/workflows/selector-extra.yml",
                     "docs/research/frontend-evolution-v1/WEBRTC_AEC3_LINEAR_TAP_20261128/result.json"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.selected({scope.MODULE: (None, b"new scope fixture"), path: (b"old", b"changed")})

    def test_deletion_of_any_declared_path_rejected(self):
        for path in tuple(scope.CORE_PATHS) + scope.RESULT_PATHS + (scope.DOCUMENT, scope.NAVIGATION, scope.REGISTRY):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.selected({path: (b"existing", None)})

    def test_result_publication_is_only_registered_first_additions_without_engineering(self):
        changes = {path: (None, b"result-path-only fixture; not a measurement") for path in scope.RESULT_PATHS}
        self.flags(self.selected(changes), False)
        self.flags(self.selected(changes, "push"), False)
        for path in scope.RESULT_PATHS:
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.selected({path: (b"published", b"changed")})
        with self.assertRaises(ValueError):
            self.selected({scope.RESULT_DIRECTORY + "/extra.json": (None, b"unknown")})
        with self.assertRaises(ValueError):
            self.selected({scope.LT2_RESULT_DIRECTORY + "/extra.json": (None, b"unknown")})

    def test_registry_exact_new_record_without_policy_or_historical_drift(self):
        before = scope.git_bytes(scope.BASE, scope.REGISTRY)
        after = scope.lt_batch.historical_registry_view((scope.ROOT / scope.REGISTRY).read_bytes(), scope.git_bytes)
        after = scope.lt7_delivery.historical_registry_view(after, scope.git_bytes)
        after = scope.lt6_delivery.historical_registry_view(after, scope.git_bytes)
        after = scope.lt5_delivery.historical_registry_view(after, scope.git_bytes)
        after = scope.lt4_delivery.historical_registry_view(after, scope.git_bytes)
        after = scope.lt3_delivery.historical_registry_view(after, scope.git_bytes)
        self.assertEqual(after, scope.expected_registry())
        self.assertEqual(scope.strip_registry(after), before)
        self.flags(self.selected({scope.REGISTRY: (before, after)}), False)
        old, new = json.loads(before), json.loads(after)
        self.assertEqual(new["records"][-1], scope.RETAINED_GAIN_SOURCE)
        self.assertEqual(new["records"][-2], scope.RETAINED_SOURCE)
        self.flags(self.selected({scope.REGISTRY: (scope.expected_selection_registry(), after)}), False)
        self.assertFalse(new["records"][-1]["gc_eligible"])
        self.assertFalse(new["records"][-1]["auto_gc"])
        new["records"].pop()
        new["records"].pop()
        self.assertEqual(new, old)
        for mutation in ("gc", "head", "history", "policy", "extra", "format"):
            value = json.loads(after)
            if mutation == "gc":
                value["records"][-1]["auto_gc"] = True
            elif mutation == "head":
                value["records"][-1]["head_sha"] = "0" * 40
            elif mutation == "history":
                value["records"][0]["status"] = "CHANGED"
            elif mutation == "policy":
                value["policy"] = {}
            elif mutation == "extra":
                value["records"].append(value["records"][-1])
            changed = json.dumps(value).encode()
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.selected({scope.REGISTRY: (before, changed)})
        with self.assertRaises(ValueError):
            self.selected({scope.REGISTRY: (after, before)})

    def test_navigation_is_exact_terminal_append_and_support_only(self):
        before = scope.git_bytes(scope.BASE, scope.NAVIGATION)
        after = (scope.ROOT / scope.NAVIGATION).read_bytes()
        self.assertEqual(after, before + scope.NAVIGATION_APPEND.encode())
        self.assertEqual(scope.strip_navigation(after), before)
        self.flags(self.selected({scope.NAVIGATION: (before, after)}), False)
        for changed in (after + b"\nunknown", scope.NAVIGATION_APPEND.encode() + before,
                        after + scope.NAVIGATION_APPEND.encode(),
                        after.replace(b"F05_DUALMIC_VALIDATION_20261128", b"MUTATED_F05", 1)):
            with self.subTest(), self.assertRaises(ValueError):
                self.selected({scope.NAVIGATION: (before, changed)})

    def test_predecessor_adapters_are_exact_not_blanket_exemptions(self):
        for path in (scope.F07_MODULE, scope.F07_TEST):
            before = scope.git_bytes(scope.BASE, path)
            after = (scope.ROOT / path).read_bytes()
            if path == scope.F07_TEST:
                after = scope.lt3_delivery.historical_f07_test_view(after, scope.git_bytes)
            self.assertEqual(after, scope.expected_predecessor_adapter(path))
            self.assertEqual(scope.predecessor_test_view(path, after), before)
            self.flags(self.selected({scope.MODULE: (None, b"new scope fixture"), path: (before, after)}), True)
            for bad in (after + b"\n# unrelated\n", before + b"\n# replacement\n"):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    self.selected({scope.MODULE: (None, b"new scope fixture"), path: (before, bad)})
                with self.subTest(path=path), self.assertRaises(ValueError):
                    scope.predecessor_test_view(path, bad)

    def test_historical_fixture_view_keeps_all_old_changes(self):
        unknown = "src/ap_pipeline.c"
        before = b"historical before"
        after = b"historical after"
        got = scope.predecessor_test_changes({scope.MODULE: (None, b"new addition"), unknown: (before, after)})
        self.assertEqual(got, {unknown: (before, after)})
        for path in (scope.MODULE, scope.RESULT_PATHS[0]):
            with self.subTest(path=path), self.assertRaises(ValueError):
                scope.predecessor_test_changes({path: (b"already exists", b"rewrite")})
        with self.assertRaises(ValueError):
            scope.predecessor_test_changes({scope.RESULT_DIRECTORY + "/unknown.json": (None, b"unknown")})
        with self.assertRaises(ValueError):
            scope.predecessor_test_changes({scope.LT2_RESULT_DIRECTORY + "/unknown.json": (None, b"unknown")})

    def test_real_scope_dispatch_routes_new_and_existing_jobs_separately(self):
        body = self.current.split("          python3 - <<'PY'\n", 1)[1].split("          PY\n", 1)[0]
        script = "\n".join(line[10:] if line.startswith("          ") else line for line in body.splitlines())
        cases = {scope.EXPERIMENT: "f07_selection", "webrtc-aec3-linear-tap": "f07_linear",
                 "ap-current-portable": "ap", "webrtc-aec3-engineering": "webrtc",
                 "dualmic-broadside-output-d8": "d8_archive"}
        for choice, active in cases.items():
            with self.subTest(choice=choice), tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / "outputs"
                env = dict(os.environ, EVENT_NAME="workflow_dispatch", SELECTED_EXPERIMENT=choice,
                           BASE_SHA=scope.BASE, GITHUB_OUTPUT=str(output), PYTHONDONTWRITEBYTECODE="1")
                result = subprocess.run([sys.executable, "-B", "-c", script], cwd=scope.ROOT, env=env,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr.decode())
                flags = dict(line.split("=", 1) for line in output.read_text().splitlines())
                self.assertEqual(flags[active], "true")
                self.assertTrue(all(value == "false" for name, value in flags.items() if name != active))

    def test_actual_initial_diff_routes_only_the_new_engineering_job(self):
        command = ["git", "-C", str(scope.ROOT), "-c", "core.fsmonitor=false",
                   "-c", "safe.directory=" + str(scope.ROOT.resolve())]
        # Immutable historical LT2 integration, not unrelated later-main changes.
        historical = scope.lt3_delivery.LT2_MAIN
        names = set(subprocess.check_output(command + ["diff", "--name-only", scope.BASE, historical], timeout=30).decode().splitlines())
        changes = {}
        for path in sorted(names):
            before = subprocess.run(command + ["show", scope.BASE + ":" + path], stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, timeout=15)
            changes[path] = (before.stdout if before.returncode == 0 else None, scope.git_bytes(historical, path))
        self.assertIn(scope.MODULE, changes)
        self.flags(self.selected(changes), True)

    def test_job_has_exact_head_finite_budget_and_no_old_or_speech_execution(self):
        job = scope.job_text()
        self.assertIn('--expected-head "$EXECUTION_SHA"', job)
        self.assertIn("timeout-minutes: 22", job)
        self.assertIn("1260s", job)
        self.assertIn("if: always()", job)
        self.assertIn("failed-build-evidence/", job)
        self.assertNotIn("/work/", job)
        self.assertNotIn("webrtc_aec3_selection.py run", job)
        self.assertNotIn("webrtc_aec3_linear_tap_ci.py run", job)
        self.assertNotIn("webrtc_aec3_ci.py run", job)
        self.assertEqual(job.count("webrtc_aec3_selection_ci.py run"), 1)
        self.assertEqual(job.count("ref: ${{ github.event.pull_request.head.sha || github.sha }}"), 1)

    def test_unsupported_events_and_bad_revision_refuse(self):
        for event in ("pull_request_target", "schedule", "repository_dispatch"):
            with self.subTest(event=event), self.assertRaises(ValueError):
                scope.select(event, "", {}, self.current)
        for revision in ("main", "0" * 40, "../main", True):
            with self.subTest(revision=revision), self.assertRaises(ValueError):
                scope.git_bytes(revision)

    def test_live_git_view_rejects_symlink_executable_or_ambiguous_members(self):
        invalid_entries = (b"120000 blob " + b"1" * 40 + b"\t" + scope.MODULE.encode() + b"\n",
                           b"100755 blob " + b"1" * 40 + b"\t" + scope.MODULE.encode() + b"\n",
                           b"040000 tree " + b"1" * 40 + b"\t" + scope.MODULE.encode() + b"\n",
                           b"100644 blob " + b"1" * 40 + b"\tfirst\n100644 blob " + b"2" * 40 + b"\tsecond\n")
        for entry in invalid_entries:
            with self.subTest(entry=entry), tempfile.TemporaryDirectory() as directory:
                env = {"EVENT_NAME": "pull_request", "BASE_SHA": scope.BASE,
                       "GITHUB_OUTPUT": str(Path(directory) / "outputs")}
                responses = [(scope.BASE + "\n").encode(), (scope.MODULE + "\n").encode(), entry]
                with mock.patch.dict(os.environ, env), mock.patch.object(scope, "git_bytes", return_value=b"exists"), \
                        mock.patch.object(scope.subprocess, "check_output", side_effect=responses), \
                        self.assertRaisesRegex(ValueError, "nonregular or ambiguous"):
                    scope.select_workflow()

    def test_read_only_git_survives_different_owner_assumption(self):
        with mock.patch.dict(os.environ, {"GIT_TEST_ASSUME_DIFFERENT_OWNER": "1"}):
            self.assertEqual(scope.git_bytes(scope.BASE, scope.WORKFLOW), self.frozen)



class LT4DeliveryTests(unittest.TestCase):
    def test_exact_three_source_records_append_without_history_or_gc_changes(self):
        helper = scope.lt4_delivery
        current = scope.lt_batch.historical_registry_view((scope.ROOT / helper.REGISTRY).read_bytes(), scope.git_bytes)
        current = scope.lt7_delivery.historical_registry_view(current, scope.git_bytes)
        current = scope.lt6_delivery.historical_registry_view(current, scope.git_bytes)
        current = scope.lt5_delivery.historical_registry_view(current, scope.git_bytes)
        view = helper.historical_registry_view(current, scope.git_bytes)
        self.assertEqual(view, scope.git_bytes(helper.BASE, helper.REGISTRY))
        self.assertEqual(len(json.loads(view)["records"]), 91)
        old_view = scope.lt3_delivery.historical_registry_view(view, scope.git_bytes)
        self.assertEqual(old_view, scope.expected_registry())
        records = json.loads(current)["records"]
        self.assertEqual(records[-3:], helper.RECORDS)
        self.assertEqual(len(records), 94)
        for row in records[-3:]:
            self.assertFalse(row["gc_eligible"])
            self.assertFalse(row["auto_gc"])
        mutated = json.loads(current)
        mutated["records"][-1]["auto_gc"] = True
        with self.assertRaises(ValueError):
            helper.historical_registry_view(json.dumps(mutated).encode(), scope.git_bytes)
        mutated = json.loads(current)
        mutated["records"][0]["status"] = "MUTATED"
        with self.assertRaises(ValueError):
            helper.historical_registry_view(json.dumps(mutated).encode(), scope.git_bytes)

    def test_result_and_custody_contract_is_rejected_not_promoted(self):
        helper = scope.lt4_delivery
        helper.validate_results(scope.ROOT)
        result = json.loads((scope.ROOT / helper.RESULT_DIRECTORY / "result.json").read_text())
        self.assertEqual(result["decision"], "CANDIDATE_REJECTED_BY_FIXED_GUARDS_NO_PROMOTION")
        self.assertEqual(len(result["rows"]), 4)
        self.assertTrue(all(not row["guards_pass"] for row in result["rows"]))
        self.assertTrue(all(min(row["delta"]["far_attenuation_db"]) < -0.5 for row in result["rows"]))
        self.assertFalse(result["promotion_allowed"])

    def test_exact_delivery_transition_and_mutations_fail_closed(self):
        helper = scope.lt4_delivery
        changes = {}
        # Restore only byte-qualified LT7, LT6 then LT5 historical views.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path in helper.PATHS:
                frozen = scope.lt_batch.historical_view(path, (scope.ROOT / path).read_bytes(), scope.git_bytes)
                frozen = scope.lt7_delivery.historical_view(path, frozen, scope.git_bytes)
                frozen = scope.lt6_delivery.historical_view(path, frozen, scope.git_bytes)
                frozen = scope.lt5_delivery.historical_view(path, frozen, scope.git_bytes)
                out = root / path
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(frozen)
            self._check_lt4_transition(helper, root, changes)

    def _check_lt4_transition(self, helper, root, changes):
        for path in helper.PATHS:
            before = None if path in helper.NEW_PATHS else scope.git_bytes(helper.BASE, path)
            changes[path] = (before, (root / path).read_bytes())
        helper.validate_transition(changes, scope.git_bytes, root)
        for path in sorted(helper.PATHS):
            before, after = changes[path]
            mutations = (
                dict(changes, **{path: (before, after + b"\nmutated\n")}),
                dict(changes, **{path: (before, None)}),
                dict(changes, **{path: (after, before)}),
                {key: value for key, value in changes.items() if key != path},
            )
            for mutation in mutations:
                with self.subTest(path=path), self.assertRaises(ValueError):
                    helper.validate_transition(mutation, scope.git_bytes, root)
        with self.assertRaises(ValueError):
            helper.validate_transition(dict(changes, **{"src/ap_pipeline.c": (b"old", b"new")}),
                                       scope.git_bytes, root)

class LT6DeliveryTests(unittest.TestCase):
    def test_exact_lt5_predecessor_is_preserved(self):
        predecessor = scope.lt5_delivery
        helper = scope.lt6_delivery
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            changes = {}
            for path in predecessor.PATHS:
                after = scope.lt_batch.historical_view(path, (scope.ROOT / path).read_bytes(), scope.git_bytes)
                after = scope.lt7_delivery.historical_view(path, after, scope.git_bytes)
                after = helper.historical_view(path, after, scope.git_bytes)
                out = root / path
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(after)
                before = None if path in predecessor.NEW_PATHS else scope.git_bytes(predecessor.BASE, path)
                changes[path] = (before, after)
            predecessor.validate_transition(changes, scope.git_bytes, root)
        predecessor.validate_results(scope.ROOT)

    def test_lt6_observability_only_and_exact_transition(self):
        helper = scope.lt6_delivery
        latest = scope.lt7_delivery
        helper.validate_results(scope.ROOT)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            changes = {}
            for path in helper.PATHS:
                after = scope.lt_batch.historical_view(path, (scope.ROOT / path).read_bytes(), scope.git_bytes)
                after = latest.historical_view(path, after, scope.git_bytes)
                out = root / path
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(after)
                changes[path] = (None if path in helper.NEW_PATHS else scope.git_bytes(helper.BASE, path), after)
            # The previous scope test is evaluated against its exact historical
            # root and unchanged workflow, rather than pretending current bytes
            # are the old tree.
            workflow = (scope.ROOT / scope.WORKFLOW).read_text()
            helper.validate_transition(changes, scope.git_bytes, root)
            # validate_transition already checked each old tree byte. The live
            # selector uses git_bytes with a real checkout, so only substitute
            # the root passed to the old delivery validation, not its Git root.
            original_validate = helper.validate_transition
            with mock.patch.object(helper, "validate_transition", side_effect=lambda selected, read_git, unused_root: original_validate(selected, read_git, root)):
                flags = scope.select("pull_request", "", changes, workflow)
            self.assertTrue(flags)
            self.assertTrue(all(value == "false" for value in flags.values()))
            self.assertEqual(len(json.loads((root / helper.REGISTRY).read_bytes())["records"]), 99)
            self.assertEqual(helper.historical_registry_view((root / helper.REGISTRY).read_bytes(),
                                                              scope.git_bytes),
                             scope.git_bytes(helper.BASE, helper.REGISTRY))
            with self.assertRaises(ValueError):
                helper.validate_transition(dict(changes, **{"src/ap_pipeline.c": (b"old", b"new")}),
                                           scope.git_bytes, root)


class LT7DeliveryTests(unittest.TestCase):
    def test_lt7_preserves_exact_lt6_sources_and_gate(self):
        prior = scope.lt6_delivery
        helper = scope.lt7_delivery
        prior.validate_results(scope.ROOT)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            changes = {}
            for path in prior.PATHS:
                after = scope.lt_batch.historical_view(path, (scope.ROOT / path).read_bytes(), scope.git_bytes)
                after = helper.historical_view(path, after, scope.git_bytes)
                dest = root / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(after)
                changes[path] = (None if path in prior.NEW_PATHS else scope.git_bytes(prior.BASE, path), after)
            prior.validate_transition(changes, scope.git_bytes, root)

    def test_lt7_contract_and_outside_assumption_are_not_promotion(self):
        helper = scope.lt7_delivery
        latest = scope.lt_batch
        helper.validate_results(scope.ROOT)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            changes = {}
            for path in helper.PATHS:
                after = latest.historical_view(path, (scope.ROOT / path).read_bytes(), scope.git_bytes)
                out = root / path
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(after)
                changes[path] = (None if path in helper.NEW_PATHS else scope.git_bytes(helper.BASE, path), after)
            helper.validate_transition(changes, scope.git_bytes, root)
            original_validate = helper.validate_transition
            with mock.patch.object(helper, "validate_transition",
                                   side_effect=lambda selected, read_git, unused_root: original_validate(selected, read_git, root)):
                flags = scope.select("pull_request", "", changes, (scope.ROOT / scope.WORKFLOW).read_text())
            self.assertTrue(flags)
            self.assertTrue(all(value == "false" for value in flags.values()))
            self.assertEqual(len(json.loads((root / helper.REGISTRY).read_bytes())["records"]), 101)
            self.assertEqual(helper.historical_registry_view((root / helper.REGISTRY).read_bytes(),
                                                              scope.git_bytes),
                             scope.git_bytes(helper.BASE, helper.REGISTRY))
            with self.assertRaises(ValueError):
                helper.validate_transition(dict(changes, **{"src/ap_pipeline.c": (b"old", b"new")}),
                                           scope.git_bytes, root)


class LTBatchDeliveryTests(unittest.TestCase):
    def test_batch_exact_four_stages_and_historical_custody(self):
        helper = scope.lt_batch
        helper.validate_results(scope.ROOT)
        current = (scope.ROOT / helper.REGISTRY).read_bytes()
        frozen = helper.historical_registry_view(current, scope.git_bytes)
        self.assertEqual(frozen, scope.git_bytes(helper.BASE, helper.REGISTRY))
        self.assertEqual(len(json.loads(frozen)["records"]), 101)
        self.assertEqual(len(json.loads(current)["records"]), 109)
        self.assertEqual(json.loads(current)["records"][-8:], helper.RECORDS)
        for record in helper.RECORDS:
            self.assertFalse(record["auto_gc"])
            self.assertFalse(record["gc_eligible"])
        changed = json.loads(current)
        changed["records"][0]["status"] = "MUTATED"
        with self.assertRaises(ValueError):
            helper.historical_registry_view(json.dumps(changed).encode(), scope.git_bytes)

    def test_batch_exact_scope_both_events_no_acoustic_reexecution(self):
        helper = scope.lt_batch
        changes = {path: (None if path in helper.NEW_PATHS else scope.git_bytes(helper.BASE, path),
                          (scope.ROOT / path).read_bytes()) for path in helper.PATHS}
        self.assertEqual(len(changes), 40)
        helper.validate_transition(changes, scope.git_bytes, scope.ROOT)
        for event in ("pull_request", "push"):
            flags = scope.select(event, "", changes, (scope.ROOT / scope.WORKFLOW).read_text())
            self.assertTrue(flags)
            self.assertTrue(all(value == "false" for value in flags.values()))
        for path in ("src/ap_pipeline.c", helper.STAGES[0]["directory"] + "unknown.json"):
            with self.assertRaises(ValueError):
                helper.validate_transition(dict(changes, **{path: (None, b"extra")}),
                                           scope.git_bytes, scope.ROOT)


if __name__ == "__main__":
    unittest.main()
