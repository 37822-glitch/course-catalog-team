import unittest

from fastapi import FastAPI, WebSocketDisconnect
from fastapi.testclient import TestClient

import realtime
from config import settings


class HandshakeLogTests(unittest.TestCase):
    def test_refusals_identify_guest_without_logging_request_data(self):
        app = FastAPI()
        app.include_router(realtime.router)
        client = self.enterContext(TestClient(app))
        ticket = "private-ticket-marker"
        token = "private-token-marker"
        for origin, reason in (
            ("https://foreign.example", "origin"),
            (settings.origins[0], "ticket"),
        ):
            with self.subTest(reason=reason):
                headers = {"Origin": origin, "Authorization": f"Bearer {token}"}
                with (
                    self.assertLogs("realtime", level="INFO") as logs,
                    self.assertRaises(WebSocketDisconnect) as denied,
                    client.websocket_connect(f"/ws?ticket={ticket}", headers=headers),
                ):
                    self.fail("Unexpectedly accepted an unauthenticated socket")
                self.assertEqual(denied.exception.code, 4401)
                output = "\n".join(logs.output)
                self.assertIn("status=403", output)
                self.assertIn("actor=guest", output)
                self.assertIn(reason, output)
                for private in (ticket, token, origin):
                    self.assertNotIn(private, output)
