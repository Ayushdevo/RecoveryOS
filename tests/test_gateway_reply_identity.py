import unittest
from apps.backend.services.gateway_outcome import parse_gateway_reply

class GatewayReplyTests(unittest.TestCase):
    def test_mismatched_or_malformed_replies_never_report_success(self):
        good={"transaction_id":"order1","action_type":"retry","status":"captured","amount":100}
        self.assertTrue(parse_gateway_reply(good,"order1","retry")["success"])
        for bad in (None,[],{**good,"transaction_id":"order2"},{**good,"action_type":"link"},{**good,"status":"notified"}):
            self.assertFalse(parse_gateway_reply(bad,"order1","retry")["success"])
