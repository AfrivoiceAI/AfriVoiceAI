import unittest
from unittest.mock import patch

from pymongo.errors import ServerSelectionTimeoutError

from app import main


class StartupTests(unittest.TestCase):
    def test_database_failure_does_not_abort_startup(self):
        with patch.object(main, "ensure_indexes", side_effect=ServerSelectionTimeoutError("TLS handshake failed")):
            main.startup()


if __name__ == "__main__":
    unittest.main()
