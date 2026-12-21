import math
from pydantic import BaseModel, Field
from typing import Dict, Any

class VerificationResult(BaseModel):
    is_settled: bool = Field(description="True if the gateway response indicates the payment is successfully settled/captured.")
    recovered_amount: float = Field(description="The final settled amount in INR (0.0 if not settled).")
    explanation: str = Field(description="Brief explanation of the verified state.")

def fallback_verify(api_response: Dict[str, Any]) -> VerificationResult:
    """
    Deterministic fallback verifier.
    """
    if not isinstance(api_response, dict):
        return VerificationResult(is_settled=False, recovered_amount=0.0,
                                  explanation="Invalid gateway response.")
    status = api_response.get("status")
    raw_amount = api_response.get("amount", 0.0)
    try:
        amount = float(raw_amount) if type(raw_amount) in (int, float, str) else 0.0
    except (TypeError, ValueError, OverflowError):
        amount = 0.0
    if not math.isfinite(amount) or amount <= 0:
        return VerificationResult(
            is_settled=False, recovered_amount=0.0,
            explanation="Deterministic rule: No finite positive settled amount was supplied."
        )
    
    if status == "captured":
        return VerificationResult(
            is_settled=True,
            recovered_amount=float(amount),
            explanation=f"Deterministic rule: Status is captured, recovery confirmed for INR {amount:,.2f}."
        )
    else:
        return VerificationResult(
            is_settled=False,
            recovered_amount=0.0,
            explanation="Deterministic rule: Gateway status does not confirm capture."
        )

def verify_recovery_outcome(
    action_type: str,
    api_response: Dict[str, Any]
) -> VerificationResult:
    """Verify only provider-reported capture; a model cannot establish settlement."""
    return fallback_verify(api_response)
