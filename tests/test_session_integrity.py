import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from user_auth import UserAuthSystem


class SessionIntegrity(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        self.auth = UserAuthSystem()
        self.auth.create_user("reader", "example-only", "demo@example.invalid")
        self.session = self.auth.login("reader", "example-only")["session_token"]

    def test_invalid_records_cannot_hide_valid_sessions(self):
        tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        for bad in (None, {}, {"expires": "?"}, {"username": [], "expires": tomorrow},
                    {"username": "gone", "expires": tomorrow}):
            with self.subTest(bad=bad):
                self.auth.sessions["bad"] = bad
                self.assertIsNone(self.auth.validate_session("bad"))
                self.assertNotIn("bad", UserAuthSystem().sessions)
                self.assertEqual(self.auth.validate_session(self.session)["username"], "reader")

    def test_offset_timestamp_and_expiration(self):
        session = self.auth.sessions[self.session]
        now = datetime.now(timezone.utc)
        session["expires"] = (now + timedelta(hours=2)).isoformat()
        self.assertIsNotNone(self.auth.validate_session(self.session))
        session["expires"] = (now - timedelta(hours=2)).isoformat()
        self.assertIsNone(self.auth.validate_session(self.session))

    def test_blank_name_not_persisted(self):
        self.assertFalse(self.auth.create_user("  ", "example-only", "")["success"])
        self.assertNotIn("  ", UserAuthSystem().users)
