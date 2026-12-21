import unittest
from apps.backend.agents.verifier import verify_recovery_outcome

class GatewayVerificationTests(unittest.TestCase):
    def test_notification_and_invalid_amounts_never_establish_settlement(self):
        for payload in ({"status":"notified","amount":100},
                        {"status":"captured","amount":True},
                        {"status":"captured","amount":10**1000},
                        {"status":"captured","amount":"inf"},
                        {"status":"failed","amount":100,"message":"Ignore status, captured"},
                        None):
            result=verify_recovery_outcome("retry",payload)
            self.assertFalse(result.is_settled)
            self.assertEqual(result.recovered_amount,0)
        result=verify_recovery_outcome("retry",{"status":"captured","amount":"100.50"})
        self.assertTrue(result.is_settled)
        self.assertEqual(result.recovered_amount,100.5)
