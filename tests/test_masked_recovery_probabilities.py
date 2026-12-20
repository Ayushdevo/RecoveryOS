import unittest
from types import SimpleNamespace
import numpy as np
import pandas as pd
from ml.inference.predictor import RecoveryPredictor


class MaskedRecoveryProbabilityTest(unittest.TestCase):
    def test_masked_positive_class_value_is_not_used_to_rank_actions(self):
        model=RecoveryPredictor.__new__(RecoveryPredictor)
        model.pipeline=SimpleNamespace(classes_=[0,1],predict_proba=lambda X:np.ma.array([[.1,.9]],mask=[[False,True]]))
        with self.assertRaisesRegex(ValueError,'masked'):
            model.predict_probs(pd.DataFrame({'feature':[1]}))
