"""Status rules, enforced server-side: items move one step forward only, matches follow a fixed graph."""

ITEM_FLOW = ("reported", "matched", "verified", "returned")
MATCH_NEXT: dict[str, set[str]] = {
    "possible": {"matched", "verified", "rejected"},  # the claimant may verify a "possible" match
    "matched": {"verified", "rejected"},
    "verified": {"returned"},
}
OPEN_MATCH = ("possible", "matched")  # recomputing may still refresh score and reasons


class FlowError(ValueError):
    """A status change that would skip a step or go backwards."""


def next_item_status(current: str, target: str) -> str:
    """`target` if it is exactly one step after `current`. Same status is a no-op; anything else raises."""
    if current == target:
        return target
    if current not in ITEM_FLOW or target not in ITEM_FLOW:
        raise FlowError("unknown status")
    if ITEM_FLOW.index(target) != ITEM_FLOW.index(current) + 1:
        raise FlowError("status cannot skip or go backwards")
    return target


def check_match_move(current: str, target: str) -> None:
    if target not in MATCH_NEXT.get(current, set()):
        raise FlowError("match state cannot skip or go backwards")
