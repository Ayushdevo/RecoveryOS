import unittest
from unittest.mock import Mock
import numpy as np
import pandas as pd
from ml.inference.predictor import RecoveryPredictor

class RecoveryClassOrderTests(unittest.TestCase):
    def test_invalid_class_metadata_never_calls_estimator(self):
        predictor = RecoveryPredictor.__new__(RecoveryPredictor)
        for classes in ({0: 0, 1: 1}, {0, 1}, np.ma.array([0, 1], mask=[True, False])):
            predictor.pipeline = Mock(classes_=classes)
            with self.assertRaises(ValueError):
                predictor.predict_probs(pd.DataFrame({"x":[1]}))
            predictor.pipeline.predict_proba.assert_not_called()
