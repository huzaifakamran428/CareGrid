"""Small, side-effect-free rules shared by restaurant listing operations."""
import hashlib
import json


def submission_digest(values):
    """Fingerprint the original normalized request, not later mutable fields."""
    encoded = json.dumps(values, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def quantity_error(quantity, reserved, collected):
    if quantity < reserved + collected:
        return "Quantity cannot be below reserved and already collected portions."
    return None


def withdrawal_error(has_open_bookings):
    return "Resolve pending and approved bookings before withdrawal." if has_open_bookings else None
