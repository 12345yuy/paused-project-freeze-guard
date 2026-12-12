# paused-project-freeze-guard

`paused-project-freeze-guard` is a small, shell-only verification tool for projects that have been deliberately paused. It answers one narrow question: is the pause real? The caller supplies the observed state; the tool checks that the periodic watcher is disabled and has no next run scheduled, that pending items remain frozen in order, and that no dispatch is allowed until an explicit restart order is given. The project is built from pure functions with a thin CLI wrapper and uses only the Python 3 standard library. It does not connect to a scheduler, change a watcher, move a queue, or dispatch work.

## Where the idea comes from

A real multi-agent project was deliberately paused by its owner so that the work could be wrapped up cleanly rather than left running unattended. The project had a delivery watcher that woke every minute, checked for planned work, and dispatched the next item when one was available. Stopping the conversation was not enough. The watcher had to be disabled, and that disabled state had to be verified: no timer armed, no next run recorded, nothing that could quietly wake the system again.

The remaining planned items were not drained, reshuffled, or dispatched as a final cleanup. They were left in place, in their original order, and frozen. The owner also set the rule for the whole pause: work resumes only after an explicit restart order from the owner. Time passing, a scheduled moment arriving, or someone noticing the queue was not authorization to restart. Only after that explicit order would the watcher be re-enabled and the next run scheduled.

The experience produced a simple lesson:

> "paused" written in a note is not a pause; a pause is a checked state: watcher off, no next run, queue frozen, restart gated.

This project packages that lesson as a verifier for observed state. It does not perform the pause. It checks whether the pause that was reported is actually the pause that exists.

## Design notes

The core of the project is the pure function `evaluate_freeze(...)`. It takes the observed pause inputs, computes a result, and returns it without mutating anything:

    evaluate_freeze(
        paused,
        watcher_enabled,
        watcher_next_run_iso,
        pending_items,
        restart_order_given,
    )

The CLI is the IO-only layer. It parses command-line flags, passes the observed values to the pure function, prints JSON, and sets the exit code. It does not read a scheduler, call a scheduler API, inspect a real queue, start a process, or write state. `config.example.yaml` documents the shape of the inputs; the CLI itself is flag-driven.

`evaluate_freeze(...)` returns a result with `status`, `dispatch_allowed`, `watcher_ok`, `frozen_items`, `violations`, and `explanation`. `watcher_ok` is the pause-specific watcher check: it is true only when the watcher is disabled and `watcher_next_run_iso` is null. It is not a general health check for an active project. `frozen_items` preserves the supplied pending items in their original order. The result always describes the observed state; it never changes that state.

The status values and their conditions are:

| Status | Conditions |
| --- | --- |
| `active` | `paused` is false. The project is not in a pause, so normal dispatch is allowed. |
| `restart_authorized` | `paused` is true and `restart_order_given` is true. The explicit restart order permits dispatch and the restart sequence. |
| `frozen` | `paused` is true, `restart_order_given` is false, `watcher_enabled` is false, `watcher_next_run_iso` is null, and the pending items are preserved in their supplied order. Dispatch is blocked. |
| `freeze_incomplete` | `paused` is true, `restart_order_given` is false, and at least one freeze condition fails: the watcher is enabled or a next run is present. Dispatch is blocked, but the pause is not verified. |

Violations are evidence, not actions. The evaluator reports:

- `watcher_still_enabled` when `watcher_enabled` is true.
- `watcher_has_next_run` when `watcher_next_run_iso` is not null.

A violation never causes the tool to disable a watcher or clear a next run. It only makes the observed pause incomplete. The caller decides what to do with that finding.

Restart is ordered. `restart_steps(pending_items)` returns the fixed sequence: re-enable the watcher, verify the watcher has a next run scheduled, then resume each frozen item in its original order. An enabled watcher or a pending next run must never be treated as authorization; only the explicit restart order opens the gate. The verifier checks the gate; it does not execute the steps.

The scope is deliberately shell-only. There is no scheduler API, no network access, no dispatching, and no hidden mutation. The caller supplies the observed state, including whether the watcher is enabled, whether a next run exists, the ordered pending items, and whether an explicit restart order has been given. The tool turns those observations into a checked result.

## Usage

The two supported calls are:

Verify a properly frozen pause (status `frozen`, exit 0):

    PYTHONPATH=. python3 -m src.cli --paused --pending item-a --pending item-b

Observe an incomplete freeze because the watcher is still enabled (status `freeze_incomplete`, exit 1):

    PYTHONPATH=. python3 -m src.cli --paused --watcher-enabled --pending item-a

The first call produces JSON like this:

    {
      "status": "frozen",
      "dispatch_allowed": false,
      "watcher_ok": true,
      "frozen_items": [
        "item-a",
        "item-b"
      ],
      "violations": [],
      "explanation": "The project is frozen because it is paused with no restart order, the watcher is disabled, and no next run is scheduled."
    }

The second call produces JSON like this:

    {
      "status": "freeze_incomplete",
      "dispatch_allowed": false,
      "watcher_ok": false,
      "frozen_items": [
        "item-a"
      ],
      "violations": [
        "watcher_still_enabled"
      ],
      "explanation": "The project is paused without a restart order, but the freeze is incomplete because the watcher is still enabled."
    }

`--watcher-next-run` supplies the observed next-run marker. When it is omitted, the observed value is null. `--restart-order` records that an explicit restart order has been given (status `restart_authorized`, exit 0). Exit codes: 0 for `active`, `frozen`, and `restart_authorized`; 1 for `freeze_incomplete`.

## Tests

    PYTHONPATH=. python3 -m unittest discover -s test -v

## License

MIT - see the LICENSE file in the repository.
