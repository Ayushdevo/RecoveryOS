import asyncio
import unittest
from unittest.mock import AsyncMock
from types import SimpleNamespace

# This test uses the repository's actual SQLAlchemy model and config when
# available; the existing integration suite provides those dependencies.
class FailedActionReplayTests(unittest.TestCase):
    def test_failed_record_is_returned_without_gateway_or_insert(self):
        from apps.backend.services.execution import ExecutionService
        from unittest.mock import Mock
        service=ExecutionService("http://example.invalid")
        service._http_call_with_backoff=AsyncMock()
        db=Mock()
        db.query.return_value.filter.return_value.first.return_value=SimpleNamespace(
            id="record",status="failed",error_message="rejected")
        result=asyncio.run(service.execute_action(db,"order","retry",1))
        self.assertEqual(result,{"action_id":"record","status":"failed","source":"cache","recovered":False,"error":"rejected"})
        db.add.assert_not_called()
        service._http_call_with_backoff.assert_not_called()
