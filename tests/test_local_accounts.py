"""Exercise persistence without touching the user's local account files."""
import os
import tempfile
import unittest

from user_auth import UserAuthSystem


class LocalAccountTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(directory.name)
        self.auth = UserAuthSystem()
        self.password = "synthetic-fixture"
        result = self.auth.create_user("sample", self.password, "sample@example.invalid")
        self.assertTrue(result["success"])

    def test_duplicate_does_not_replace_existing_account(self):
        duplicate = self.auth.create_user("sample", "different", "other@example.invalid")
        self.assertFalse(duplicate["success"])
        reloaded = UserAuthSystem()
        self.assertFalse(reloaded.login("sample", "different")["success"])
        self.assertTrue(reloaded.login("sample", self.password)["success"])

    def test_logout_survives_reload(self):
        token = self.auth.login("sample", self.password)["session_token"]
        reloaded = UserAuthSystem()
        self.assertEqual(reloaded.validate_session(token)["username"], "sample")
        self.assertTrue(reloaded.logout(token))
        self.assertIsNone(UserAuthSystem().validate_session(token))
