import datetime
import random
import unittest
import numpy as np
import pandas as pd
from data.generator import generate_customers, generate_transactions

class SyntheticGeneratorTests(unittest.TestCase):
    def test_repeatable_seeds_and_timestamp_do_not_change_global_random_state(self):
        random.seed(123);np.random.seed(123)
        py_state=random.getstate();np_state=np.random.get_state()
        customers=generate_customers(20,seed=77)
        start=datetime.datetime(2026,1,1)
        tx=generate_transactions(customers,100,seed=88,start_date=start)
        pd.testing.assert_frame_equal(customers,generate_customers(20,seed=77))
        pd.testing.assert_frame_equal(tx,generate_transactions(customers,100,seed=88,start_date=start))
        self.assertEqual(random.getstate(),py_state)
        actual=np.random.get_state()
        self.assertEqual(actual[0],np_state[0]);np.testing.assert_array_equal(actual[1],np_state[1]);self.assertEqual(actual[2:],np_state[2:])
        self.assertEqual(len(tx),100)
        self.assertTrue(tx["customer_id"].isin(customers["customer_id"]).all())
        self.assertTrue(tx["timestamp"].is_monotonic_increasing)
        self.assertFalse(customers.equals(generate_customers(20,seed=78)))
    def test_invalid_count_or_empty_profiles(self):
        for count in (True,0,-1):
            with self.assertRaises(ValueError): generate_customers(count)
        with self.assertRaises(ValueError): generate_transactions(pd.DataFrame(),5)
