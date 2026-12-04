import unittest

from slowapi.errors import RateLimitExceeded
from starlette.requests import Request


class RateLimitTests(unittest.TestCase):
    def test_rate_limit_exception_returns_json_429(self):
        from app import main as main_module
        from slowapi.wrappers import Limit

        request = Request(
            {
                "type": "http",
                "method": "POST",
                "path": "/api/v1/auth/login",
                "headers": [],
                "query_string": b"",
            }
        )
        limit = Limit(
            limit="10/minute",
            key_func=lambda: "test",
            scope=None,
            per_method=False,
            methods=None,
            error_message=None,
            exempt_when=None,
            cost=1,
            override_defaults=False,
        )
        exc = RateLimitExceeded(limit)
        response = main_module.rate_limit_handler(request, exc)
        self.assertEqual(response.status_code, 429)
        self.assertIn(b"Too many requests", response.body)


if __name__ == "__main__":
    unittest.main()