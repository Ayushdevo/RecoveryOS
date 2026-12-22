'''Interpret simulated gateway responses without granting settlement from notification delivery.'''
from apps.backend.agents.verifier import verify_recovery_outcome


def parse_gateway_reply(data, transaction_id, action):
    """Accept only a structured simulator response for the requested action and order."""
    if not isinstance(data, dict):
        return {"success": False, "error": "Malformed gateway response"}
    if data.get("transaction_id") != transaction_id or data.get("action_type") != action:
        return {"success": False, "error": "Gateway response identity does not match request"}
    status = data.get("status")
    if status == "captured" or (status == "notified" and action in ("reminder", "link")):
        return {"success": True, "data": data}
    return {"success": False, "error": "Gateway did not confirm capture or notification"}


def classify_gateway_outcome(action, result, expected_amount):
    if not isinstance(result, dict) or result.get("success") is not True:
        return "failed"
    data = result.get("data")
    if not isinstance(data, dict):
        return "failed"
    if data.get("status") == "notified":
        return "notified" if action in ("reminder", "link") else "failed"
    verification = verify_recovery_outcome(action, data)
    if verification.is_settled and verification.recovered_amount == expected_amount:
        return "success"
    return "failed"
