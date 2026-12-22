'''Interpret simulated gateway responses without granting settlement from notification delivery.'''
from apps.backend.agents.verifier import verify_recovery_outcome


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
