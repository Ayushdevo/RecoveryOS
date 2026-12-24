import os
import math
from numbers import Real
from collections.abc import Mapping, Set
import pickle
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Any, Tuple

# Intervention cost definitions
INTERVENTION_COSTS = {
    "none": 0.0,
    "retry": 5.0,        # API call/processing cost
    "reminder": 15.0,    # SMS/email notification cost
    "link": 25.0         # Payment link setup & contact cost
}

# Estimated cost of customer annoyance (false actions / negative customer experience)
INTERVENTION_ANNOYANCE_COSTS = {
    "none": 0.0,
    "retry": 0.0,        # Fully transparent, no customer contact
    "reminder": 10.0,    # Minor customer friction
    "link": 20.0         # Moderate customer friction
}

class RecoveryPredictor:
    def __init__(self, model_path: str | Path | None = None):
        default_path = Path(__file__).resolve().parents[1] / "models" / "champion_model.pkl"
        self.model_path = default_path if model_path is None else model_path
        self.pipeline = None
        self.features = []
        self.num_features = []
        self.cat_features = []
        self.load_model()
        
    def load_model(self):
        if not os.path.exists(self.model_path):
            raise FileNotFoundError(f"Champion model not found at {self.model_path}. Train the model first.")
            
        with open(self.model_path, "rb") as f:
            data = pickle.load(f)
            self.pipeline = data["pipeline"]
            self.features = data["features"]
            self.num_features = data["num_features"]
            self.cat_features = data["cat_features"]
            
    def predict_probs(self, X: pd.DataFrame) -> np.ndarray:
        if self.pipeline is None:
            raise ValueError("Model pipeline is not loaded.")
        try:
            raw_classes = self.pipeline.classes_
            if isinstance(raw_classes, (str, bytes, Mapping, Set)) or np.ma.is_masked(raw_classes):
                raise TypeError("ordered class metadata required")
            classes = list(raw_classes)
        except (AttributeError, TypeError) as exc:
            raise ValueError("Model must expose binary recovery classes 0 and 1.") from exc
        if (len(classes) != 2 or any(isinstance(label, (bool, np.bool_)) or
                not isinstance(label, Real) or label not in (0, 1) for label in classes)
                or set(classes) != {0, 1}):
            raise ValueError("Model must expose binary recovery classes 0 and 1.")
        raw = self.pipeline.predict_proba(X)
        if np.ma.is_masked(raw):
            raise ValueError("Model returned masked recovery probabilities.")
        probabilities = np.asarray(raw)
        if (probabilities.shape != (len(X), 2) or probabilities.dtype.kind not in "iuf"
                or (isinstance(raw, (tuple, list)) and any(
                    isinstance(value, (bool, np.bool_)) for value in np.asarray(raw, dtype=object).flat))
                or not np.isfinite(probabilities).all()
                or np.any((probabilities < 0) | (probabilities > 1))
                or not np.allclose(probabilities.sum(axis=1), 1., rtol=0, atol=1e-6)):
            raise ValueError("Model returned invalid recovery probabilities.")
        return probabilities[:, classes.index(1)]

    def predict_action_probabilities(self, customer_data: Dict[str, Any], transaction_data: Dict[str, Any]) -> Dict[str, float]:
        """
        Evaluate the probability of successful recovery for each possible intervention.
        """
        # Build evaluation df where each row represents a candidate intervention
        records = []
        interventions = ["none", "retry", "reminder", "link"]
        
        for action in interventions:
            record = {
                # Transaction features
                "amount": transaction_data["amount"],
                "payment_method": transaction_data["payment_method"],
                "merchant_category": transaction_data["merchant_category"],
                "gateway_code": transaction_data["gateway_code"],
                "recovery_intervention": action,
                # Customer features
                "tenure_days": customer_data["tenure_days"],
                "historical_success_rate": customer_data["historical_success_rate"],
                "historical_failure_rate": customer_data["historical_failure_rate"],
                "velocity_24h": customer_data["velocity_24h"],
                "time_since_last_success_days": customer_data["time_since_last_success_days"]
            }
            records.append(record)
            
        df_eval = pd.DataFrame(records)
        probs = self.predict_probs(df_eval)
        
        return {interventions[i]: float(probs[i]) for i in range(len(interventions))}

    def calculate_expected_values(self, probs: Dict[str, float], amount: float, *, round_output: bool = True) -> Dict[str, Tuple[float, float]]:
        """
        Calculate Expected Recovery Value for each intervention.
        Returns: { action: (expected_value, success_probability) }
        Formula: E[V] = P(success) * amount - cost - (1 - P(success)) * annoyance_cost
        """
        try:
            valid_amount = not isinstance(amount, (bool, np.bool_)) and isinstance(amount, Real) and math.isfinite(amount) and amount > 0
        except OverflowError:
            valid_amount = False
        if not valid_amount:
            raise ValueError("amount must be finite and positive")
        expected_values = {}
        for action, prob in probs.items():
            if action not in INTERVENTION_COSTS:
                raise ValueError(f"Unknown intervention: {action}")
            if isinstance(prob, (bool, np.bool_)) or not isinstance(prob, Real) or not 0.0 <= prob <= 1.0:
                raise ValueError(f"Invalid recovery probability for intervention: {action}")
            cost = INTERVENTION_COSTS.get(action, 0.0)
            annoyance = INTERVENTION_ANNOYANCE_COSTS.get(action, 0.0)
            
            # Annoyance cost only impacts when the intervention fails
            expected_val = (prob * amount) - cost - ((1.0 - prob) * annoyance)
            expected_values[action] = ((round(expected_val, 2), round(prob, 4))
                                       if round_output else (expected_val, prob))
            
        return expected_values

    def rank_interventions(self, customer_data: Dict[str, Any], transaction_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Predict probability, compute expected value, and return ranked recommendations.
        """
        probs = self.predict_action_probabilities(customer_data, transaction_data)
        if not isinstance(probs, Mapping) or set(probs) != set(INTERVENTION_COSTS):
            raise ValueError("Recovery rankings require one probability for each intervention")
        ev_map = self.calculate_expected_values(probs, transaction_data["amount"], round_output=False)

        # Display rounding must not change a recommendation. Equal expected
        # values prefer the less costly, lower-friction intervention.
        ranked = sorted(ev_map.items(), key=lambda item: (-item[1][0],
                        INTERVENTION_COSTS[item[0]], INTERVENTION_ANNOYANCE_COSTS[item[0]], item[0]))
        best_action, (best_ev, best_prob) = ranked[0]
        
        return {
            "best_action": best_action,
            "expected_value": round(best_ev, 2),
            "probability": round(best_prob, 4),
            "all_options": {
                action: {"expected_value": round(ev, 2), "probability": round(prob, 4)}
                for action, (ev, prob) in ev_map.items()
            }
        }

