import datetime
import math
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from apps.backend.models import Transaction, Customer, RecoveryAction

class PolicyEngine:
    def __init__(self, max_retries: int = 2, high_amount_threshold: float = 50000.0, min_probability: float = 0.30):
        if isinstance(max_retries, bool) or not isinstance(max_retries, int) or max_retries < 0:
            raise ValueError("max_retries must be a nonnegative integer")
        self.max_retries = max_retries
        if not math.isfinite(high_amount_threshold) or high_amount_threshold <= 0:
            raise ValueError("high_amount_threshold must be finite and positive")
        self.high_amount_threshold = high_amount_threshold
        if not math.isfinite(min_probability) or not 0 <= min_probability <= 1:
            raise ValueError("min_probability must be finite and between zero and one")
        self.min_probability = min_probability
        
    def evaluate_intervention(
        self, 
        db: Session, 
        transaction: Transaction, 
        customer: Customer, 
        action_type: str, 
        probability: float, 
        expected_value: float
    ) -> tuple[str, str]:
        """
        Evaluate proposed action against deterministic fintech policies.
        Returns: (status, reason)
        status: 'approved', 'rejected', 'escalated'
        """
        # Policy 0: "Do Nothing" is always allowed, but doesn't require execution
        if action_type == "none":
            return "rejected", "Policy: Action 'none' requires no execution."
            
        if action_type not in {"retry", "reminder", "link"}:
            return "rejected", "Policy: Unsupported autonomous action."

        if transaction.customer_id != customer.id:
            return "rejected", "Policy: Customer does not own this transaction."

        if not math.isfinite(transaction.amount) or transaction.amount <= 0:
            return "rejected", "Policy: Transaction amount must be finite and positive."

        if not math.isfinite(probability) or not 0 <= probability <= 1:
            return "rejected", "Policy: Recovery probability must be finite and between zero and one."

        if not math.isfinite(expected_value):
            return "rejected", "Policy: Expected recovery value must be finite."

        # Policy 1: High Transaction Value Guardrail -> Escalate to human
        if transaction.amount > self.high_amount_threshold:
            return "escalated", f"Policy: Transaction amount (INR {transaction.amount:,.2f}) exceeds automatic recovery threshold (INR {self.high_amount_threshold:,.2f}). Human review required."

        # Policy 2: Maximum Retry Count Check
        if action_type == "retry":
            # Count existing retries in recovery_actions or transactional retry count
            retry_actions_count = db.query(RecoveryAction).filter(
                and_(
                    RecoveryAction.transaction_id == transaction.id,
                    RecoveryAction.action_type == "retry",
                    RecoveryAction.status == "success"  # or attempted
                )
            ).count()
            
            total_retries = max(transaction.retry_count, retry_actions_count)
            if total_retries >= self.max_retries:
                return "escalated", f"Policy: Maximum automatic retry limit ({self.max_retries}) reached. Escalating to human."

        # Policy 3: Customer Contact Cooldown (Suppression)
        if action_type in ["reminder", "link"]:
            # Check if customer has received a reminder or link in the last 24 hours
            cooldown_cutoff = datetime.datetime.utcnow() - datetime.timedelta(hours=24)
            recent_contact = db.query(RecoveryAction).join(Transaction).filter(
                and_(
                    Transaction.customer_id == customer.id,
                    RecoveryAction.action_type.in_(["reminder", "link"]),
                    RecoveryAction.executed_at >= cooldown_cutoff,
                    RecoveryAction.status.in_(["success", "notified"])
                )
            ).first()
            
            if recent_contact:
                return "rejected", "Policy: Customer received recovery notification within the last 24 hours. Contact suppressed to prevent spam."

        # Policy 4: Quality & Probability Guardrail
        if probability < self.min_probability:
            return "rejected", f"Policy: Recovery probability ({probability * 100:.1f}%) is below the minimum threshold ({self.min_probability * 100:.1f}%)."

        # Policy 5: Expected Recovery Value Guardrail
        if expected_value <= 0:
            return "rejected", f"Policy: Expected Recovery Value (INR {expected_value:,.2f}) is negative or zero. Intervention is not cost-effective."

        # All guardrails passed
        return "approved", "Policy: Approved for autonomous execution."

policy_engine = PolicyEngine()

