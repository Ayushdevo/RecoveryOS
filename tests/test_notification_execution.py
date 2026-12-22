import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, AsyncMock

class NotificationExecutionTests(unittest.TestCase):
    def test_delivery_does_not_settle_transaction_and_is_replayed(self):
        from apps.backend.services.execution import ExecutionService
        service=ExecutionService("http://example.invalid")
        service._http_call_with_backoff=AsyncMock(return_value={"success":True,"data":{"status":"notified","amount":100}})
        tx=SimpleNamespace(status="processing",amount=100,recovered=False,recovered_amount=0,retry_count=0)
        db=Mock()
        query=db.query.return_value.filter.return_value
        query.first.side_effect=[None,tx]
        result=asyncio.run(service.execute_action(db,"order","reminder",1))
        record=db.add.call_args.args[0]
        self.assertEqual(record.status,"notified")
        self.assertEqual(result["status"],"notified")
        self.assertFalse(result["recovered"])
        self.assertFalse(tx.recovered)
        self.assertEqual(tx.recovered_amount,0)
        self.assertEqual(tx.status,"failed")
        query.first.side_effect=None
        query.first.return_value=record
        replay=asyncio.run(service.execute_action(db,"order","reminder",1))
        self.assertEqual(replay["status"],"notified")
        self.assertFalse(replay["recovered"])
        self.assertEqual(service._http_call_with_backoff.await_count,1)
