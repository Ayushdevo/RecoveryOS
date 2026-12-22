import unittest
from apps.backend.services.gateway_outcome import classify_gateway_outcome

class GatewayOutcomeTests(unittest.TestCase):
    def test_notifications_do_not_count_as_settlements(self):
        notified={"success":True,"data":{"status":"notified","amount":100}}
        self.assertEqual(classify_gateway_outcome("reminder",notified,100),"notified")
        self.assertEqual(classify_gateway_outcome("link",notified,100),"notified")
        self.assertEqual(classify_gateway_outcome("retry",notified,100),"failed")
        captured={"success":True,"data":{"status":"captured","amount":100}}
        self.assertEqual(classify_gateway_outcome("retry",captured,100),"success")
        self.assertEqual(classify_gateway_outcome("retry",captured,120),"failed")
        self.assertEqual(classify_gateway_outcome("retry",captured,None),"failed")
    def test_failed_and_malformed_results_do_not_recover(self):
        for result in (None,{},{"success":1},{"success":True,"data":[]},{"success":True,"data":{"status":"captured","amount":True}}):
            self.assertEqual(classify_gateway_outcome("retry",result,100),"failed")
