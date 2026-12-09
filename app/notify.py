"""In-app notifications. Fixed texts only: no item details, hidden details or contact data."""

from app.storage import Storage

MATCH_FOUND = "A likely match was found for your report. Open your matches to review it."
VERIFIED = "Ownership was verified for one of your matches. Handoff details are now available."


def notify_both(storage: Storage, match: dict, message: str) -> None:
    for item_id in (match["lost_item_id"], match["found_item_id"]):
        storage.add_notification(item_id, message)
