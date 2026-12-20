import unittest
from ml.inference.predictor import RecoveryPredictor


class ExpectedValueInputTypesTest(unittest.TestCase):
    def test_non_numeric_metrics_fail_with_value_error(self):
        model = RecoveryPredictor.__new__(RecoveryPredictor)
        for amount in (True, '100', None):
            with self.subTest(amount=amount), self.assertRaisesRegex(ValueError,'amount'):
                model.calculate_expected_values({'retry':0.5}, amount)
        for probability in (True, '0.5', None, float('nan')):
            with self.subTest(probability=probability), self.assertRaisesRegex(ValueError,'probability'):
                model.calculate_expected_values({'retry':probability}, 100)
        self.assertEqual(model.calculate_expected_values({'retry':0.5}, 100), {'retry':(45.,.5)})
