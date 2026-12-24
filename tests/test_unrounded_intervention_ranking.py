import unittest
from unittest.mock import Mock
from ml.inference.predictor import RecoveryPredictor

class UnroundedRankingTests(unittest.TestCase):
    def test_smaller_than_cent_difference_is_not_lost_in_ranking(self):
        model=RecoveryPredictor.__new__(RecoveryPredictor)
        model.predict_action_probabilities=Mock(return_value={"none":.5,"retry":.55001,"reminder":0,"link":0})
        result=model.rank_interventions({},{"amount":100})
        self.assertEqual(result["best_action"],"retry")
        self.assertEqual(result["expected_value"],50.0)
        self.assertEqual(result["all_options"]["none"]["expected_value"],50.0)
    def test_exact_tie_prefers_no_intervention_regardless_of_mapping_order(self):
        model=RecoveryPredictor.__new__(RecoveryPredictor)
        model.predict_action_probabilities=Mock(return_value={"retry":.75,"link":0,"reminder":0,"none":.5})
        self.assertEqual(model.rank_interventions({},{"amount":20})["best_action"],"none")
