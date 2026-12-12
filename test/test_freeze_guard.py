import contextlib
import io
import json
import unittest

from src import cli
from src.freeze_guard import (
    count_frozen_by_kind,
    evaluate_freeze,
    restart_steps,
)


class EvaluateFreezeTests(unittest.TestCase):
    def test_active_when_not_paused(self):
        result = evaluate_freeze(
            paused=False,
            watcher_enabled=True,
            watcher_next_run_iso="2026-01-01T00:00:00Z",
            pending_items=["ship-release"],
        )
        self.assertEqual(result["status"], "active")
        self.assertTrue(result["dispatch_allowed"])
        self.assertTrue(result["watcher_ok"])
        self.assertEqual(result["frozen_items"], [])
        self.assertEqual(result["violations"], [])

    def test_restart_authorized_overrides_pause(self):
        result = evaluate_freeze(
            paused=True,
            watcher_enabled=True,
            watcher_next_run_iso="2026-01-01T00:00:00Z",
            pending_items=["ship-release"],
            restart_order_given=True,
        )
        self.assertEqual(result["status"], "restart_authorized")
        self.assertTrue(result["dispatch_allowed"])
        self.assertTrue(result["watcher_ok"])
        self.assertEqual(result["frozen_items"], [])
        self.assertEqual(result["violations"], [])

    def test_frozen_clean(self):
        result = evaluate_freeze(
            paused=True,
            watcher_enabled=False,
            watcher_next_run_iso=None,
            pending_items=["build-report"],
        )
        self.assertEqual(result["status"], "frozen")
        self.assertFalse(result["dispatch_allowed"])
        self.assertTrue(result["watcher_ok"])
        self.assertEqual(result["frozen_items"], ["build-report"])
        self.assertEqual(result["violations"], [])

    def test_freeze_incomplete_when_watcher_enabled(self):
        result = evaluate_freeze(paused=True, watcher_enabled=True)
        self.assertEqual(result["status"], "freeze_incomplete")
        self.assertFalse(result["dispatch_allowed"])
        self.assertFalse(result["watcher_ok"])
        self.assertEqual(result["violations"], ["watcher_still_enabled"])

    def test_freeze_incomplete_when_next_run_scheduled(self):
        result = evaluate_freeze(
            paused=True,
            watcher_enabled=False,
            watcher_next_run_iso="2026-02-02T09:30:00Z",
        )
        self.assertEqual(result["status"], "freeze_incomplete")
        self.assertFalse(result["watcher_ok"])
        self.assertEqual(result["violations"], ["watcher_has_next_run"])

    def test_freeze_incomplete_when_both_violations(self):
        result = evaluate_freeze(
            paused=True,
            watcher_enabled=True,
            watcher_next_run_iso="2026-02-02T09:30:00Z",
        )
        self.assertEqual(result["status"], "freeze_incomplete")
        self.assertFalse(result["dispatch_allowed"])
        self.assertFalse(result["watcher_ok"])
        self.assertEqual(
            result["violations"],
            ["watcher_still_enabled", "watcher_has_next_run"],
        )

    def test_frozen_items_preserved_in_order(self):
        pending = ["alpha", "beta", "gamma"]
        result = evaluate_freeze(paused=True, pending_items=pending)
        self.assertEqual(result["frozen_items"], ["alpha", "beta", "gamma"])
        pending.append("delta")
        self.assertEqual(result["frozen_items"], ["alpha", "beta", "gamma"])

    def test_explanation_names_status_reason(self):
        active = evaluate_freeze(paused=False)
        frozen = evaluate_freeze(paused=True)
        incomplete = evaluate_freeze(paused=True, watcher_enabled=True)
        self.assertIn("not paused", active["explanation"])
        self.assertIn("frozen", frozen["explanation"])
        self.assertIn("incomplete", incomplete["explanation"])


class RestartStepsTests(unittest.TestCase):
    def test_restart_steps_with_items(self):
        steps = restart_steps(["alpha", "beta"])
        self.assertEqual(
            steps,
            [
                "re-enable the watcher",
                "verify the watcher has a next run scheduled",
                "resume frozen item: alpha",
                "resume frozen item: beta",
            ],
        )

    def test_restart_steps_without_items(self):
        self.assertEqual(
            restart_steps([]),
            [
                "re-enable the watcher",
                "verify the watcher has a next run scheduled",
            ],
        )


class CountFrozenByKindTests(unittest.TestCase):
    def test_counts_by_kind(self):
        items = [
            {"kind": "report", "id": "a"},
            {"kind": "release", "id": "b"},
            {"kind": "report", "id": "c"},
        ]
        self.assertEqual(
            count_frozen_by_kind(items), {"report": 2, "release": 1}
        )

    def test_missing_kind_raises_value_error(self):
        with self.assertRaises(ValueError):
            count_frozen_by_kind([{"id": "a"}])


class CliTests(unittest.TestCase):
    def _run(self, argv):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = cli.main(argv)
        return code, json.loads(buffer.getvalue())

    def test_cli_exit_zero_for_frozen(self):
        code, payload = self._run(["--paused", "--pending", "build-report"])
        self.assertEqual(code, 0)
        self.assertEqual(payload["status"], "frozen")
        self.assertEqual(payload["frozen_items"], ["build-report"])

    def test_cli_exit_zero_for_active(self):
        code, payload = self._run([])
        self.assertEqual(code, 0)
        self.assertEqual(payload["status"], "active")

    def test_cli_exit_zero_for_restart_authorized(self):
        code, payload = self._run(["--paused", "--restart-order"])
        self.assertEqual(code, 0)
        self.assertEqual(payload["status"], "restart_authorized")

    def test_cli_exit_one_for_freeze_incomplete(self):
        code, payload = self._run(["--paused", "--watcher-enabled"])
        self.assertEqual(code, 1)
        self.assertEqual(payload["status"], "freeze_incomplete")
        self.assertEqual(payload["violations"], ["watcher_still_enabled"])


if __name__ == "__main__":
    unittest.main()
