import unittest
from types import SimpleNamespace
import numpy as np
import pandas as pd
from ml.inference.predictor import RecoveryPredictor


class PredictorProbabilityContractTest(unittest.TestCase):
    def setUp(self):
        self.model = RecoveryPredictor.__new__(RecoveryPredictor)
        self.frame = pd.DataFrame({'x':[1, 2]})

    def test_invalid_classes_or_probability_rows_fail(self):
        for classes, raw in [
            ([False, True], [[.2,.8],[.4,.6]]), ([1,2], [[.2,.8],[.4,.6]]),
            ([0,1], [[.8,.8],[.4,.6]]), ([0,1], [[.2,.8]]),
            ([0,1], [[True,0],[.4,.6]]), ([0,1], [[float('nan'),0],[.4,.6]])]:
            with self.subTest(classes=classes,raw=raw), self.assertRaises(ValueError):
                self.model.pipeline = SimpleNamespace(classes_=classes, predict_proba=lambda X: raw)
                self.model.predict_probs(self.frame)

    def test_reversed_class_order_is_preserved(self):
        self.model.pipeline = SimpleNamespace(classes_=[1,0],predict_proba=lambda X: [[.8,.2],[.6,.4]])
        np.testing.assert_allclose(self.model.predict_probs(self.frame), [.8,.6])
