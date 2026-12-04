import unittest
from types import SimpleNamespace
from unittest.mock import patch

from bson import ObjectId

from app.api.routes import auth
from app.core.security import verify_password
from app.models.schemas import RegisterIn


class PasswordResetTests(unittest.TestCase):
    def test_registration_hashes_recovery_answer(self):
        saved = {}

        def insert_one(document):
            saved.update(document)
            return SimpleNamespace(inserted_id=ObjectId())

        fake_db = SimpleNamespace(users=SimpleNamespace(insert_one=insert_one))
        data = RegisterIn(
            email="ada@example.com",
            password="test-password-123",
            display_name="Ada",
            recovery_question="What is my private phrase?",
            recovery_answer="  Blue   River  ",
        )

        with patch.object(auth, "db", fake_db):
            auth.register(data)

        self.assertNotIn("recovery_answer", saved)
        self.assertNotEqual(saved["recovery_answer_hash"], "blue river")
        self.assertTrue(verify_password("blue river", saved["recovery_answer_hash"]))


if __name__ == "__main__":
    unittest.main()