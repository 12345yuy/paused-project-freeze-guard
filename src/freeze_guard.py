"""Pure logic for deciding whether a paused project's freeze is real.

A project pause is only trustworthy when its periodic watcher is disabled,
has no next run scheduled, pending work stays frozen, and no dispatch
happens again until an explicit restart order is given.
"""


def evaluate_freeze(
    paused,
    watcher_enabled=False,
    watcher_next_run_iso=None,
    pending_items=None,
    restart_order_given=False,
):
    """Return a decision dict describing the freeze state of a project."""
    if not paused:
        return {
            "status": "active",
            "dispatch_allowed": True,
            "watcher_ok": True,
            "frozen_items": [],
            "violations": [],
            "explanation": "The project is not paused, so dispatch is allowed.",
        }

    if restart_order_given:
        return {
            "status": "restart_authorized",
            "dispatch_allowed": True,
            "watcher_ok": True,
            "frozen_items": [],
            "violations": [],
            "explanation": (
                "An explicit restart order overrides the pause, "
                "so dispatch is allowed."
            ),
        }

    frozen_items = list(pending_items or [])
    violations = []
    if watcher_enabled:
        violations.append("watcher_still_enabled")
    if watcher_next_run_iso is not None:
        violations.append("watcher_has_next_run")

    watcher_ok = not watcher_enabled and watcher_next_run_iso is None
    status = "frozen" if not violations else "freeze_incomplete"

    if status == "frozen":
        explanation = (
            "The project is frozen because it is paused with no restart "
            "order, the watcher is disabled, and no next run is scheduled."
        )
    else:
        reasons = []
        if watcher_enabled:
            reasons.append("the watcher is still enabled")
        if watcher_next_run_iso is not None:
            reasons.append("a next run is still scheduled")
        explanation = (
            "The project is paused without a restart order, but the freeze "
            "is incomplete because " + " and ".join(reasons) + "."
        )

    return {
        "status": status,
        "dispatch_allowed": False,
        "watcher_ok": watcher_ok,
        "frozen_items": frozen_items,
        "violations": violations,
        "explanation": explanation,
    }


def restart_steps(pending_items):
    """Return human-readable steps required before dispatching again."""
    steps = [
        "re-enable the watcher",
        "verify the watcher has a next run scheduled",
    ]
    steps.extend(
        "resume frozen item: {}".format(item) for item in (pending_items or [])
    )
    return steps


def count_frozen_by_kind(items):
    """Count frozen items by their "kind" field."""
    counts = {}
    for item in items:
        if not isinstance(item, dict) or "kind" not in item:
            raise ValueError("each frozen item must have a 'kind' field")
        kind = item["kind"]
        counts[kind] = counts.get(kind, 0) + 1
    return counts
