import unittest

from app.health import health_payload


class FakeDatabase:
    def __init__(self, *, ping_error: Exception | None = None):
        self.ping_error = ping_error

    def command(self, name: str):
        if name != "ping":
            raise AssertionError(f"unexpected database command: {name}")
        if self.ping_error:
            raise self.ping_error
        return {"ok": 1}


class HealthPayloadTests(unittest.TestCase):
    def test_reports_database_not_configured(self):
        self.assertEqual(
            health_payload(database=None, configured=False),
            {"status": "ok", "database": "not_configured"},
        )

    def test_reports_connected_database(self):
        self.assertEqual(
            health_payload(database=FakeDatabase(), configured=True),
            {"status": "ok", "database": "connected"},
        )

    def test_degrades_without_leaking_database_error(self):
        secret = "mongodb://private-user:private-password"
        result = health_payload(
            database=FakeDatabase(ping_error=ConnectionError(secret)),
            configured=True,
        )
        self.assertEqual(
            result,
            {"status": "degraded", "database": "unavailable"},
        )
        self.assertNotIn(secret, str(result))


if __name__ == "__main__":
    unittest.main()
