import unittest
from unittest.mock import Mock
from ml.inference.predictor import RecoveryPredictor

class RecoveryRankingTests(unittest.TestCase):
    def test_huge_amount_has_a_clear_validation_error(self):
        predictor = RecoveryPredictor.__new__(RecoveryPredictor)
        with self.assertRaisesRegex(ValueError, "finite and positive"):
            predictor.calculate_expected_values({"retry": 0.5}, 10 ** 1000)

    def test_incomplete_candidates_never_produce_a_recommendation(self):
        predictor = RecoveryPredictor.__new__(RecoveryPredictor)
        for probabilities in ({}, {"retry":0.8}, {"none":0.1,"retry":0.8,"reminder":0.4,"other":0.2}):
            predictor.predict_action_probabilities = Mock(return_value=probabilities)
            with self.assertRaisesRegex(ValueError, "each intervention"):
                predictor.rank_interventions({}, {"amount":100})
        predictor.predict_action_probabilities = Mock(return_value={"none":0.1,"retry":0.8,"reminder":0.4,"link":0.2})
        self.assertEqual(predictor.rank_interventions({}, {"amount":100})["best_action"], "retry")
