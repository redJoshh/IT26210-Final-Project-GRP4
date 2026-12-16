import os
import sys
import unittest
from unittest import mock

import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from webex_notifier import WEBEX_MESSAGES_URL, WebexNotifier  # noqa: E402

FAKE_TOKEN = "fake-token-123"
ROOM_ID = "room-abc"


class TestWebexNotifier(unittest.TestCase):
    """send_alert() with requests.post mocked: no real network calls."""

    def setUp(self):
        self.notifier = WebexNotifier(FAKE_TOKEN, ROOM_ID)

    @mock.patch("webex_notifier.requests.post")
    def test_success_returns_true_and_sends_correct_request(self, mock_post):
        mock_post.return_value.raise_for_status.return_value = None

        self.assertTrue(self.notifier.send_alert("**Rollback** done"))

        mock_post.assert_called_once_with(
            WEBEX_MESSAGES_URL,
            headers={
                "Authorization": f"Bearer {FAKE_TOKEN}",
                "Content-Type": "application/json",
            },
            json={"roomId": ROOM_ID, "markdown": "**Rollback** done"},
            timeout=10,
        )

    @mock.patch("webex_notifier.requests.post")
    def test_http_error_returns_false(self, mock_post):
        response = mock.Mock(status_code=401)
        mock_post.return_value.raise_for_status.side_effect = (
            requests.exceptions.HTTPError(response=response)
        )

        self.assertFalse(self.notifier.send_alert("msg"))

    @mock.patch("webex_notifier.requests.post")
    def test_timeout_returns_false(self, mock_post):
        mock_post.side_effect = requests.exceptions.Timeout()

        self.assertFalse(self.notifier.send_alert("msg"))

    @mock.patch("webex_notifier.requests.post")
    def test_connection_error_returns_false(self, mock_post):
        mock_post.side_effect = requests.exceptions.ConnectionError()

        self.assertFalse(self.notifier.send_alert("msg"))

    @mock.patch("webex_notifier.requests.post")
    def test_token_never_logged(self, mock_post):
        mock_post.side_effect = requests.exceptions.ConnectionError(
            f"failed with Bearer {FAKE_TOKEN}"
        )

        with self.assertLogs("webex_notifier", level="ERROR") as logs:
            self.notifier.send_alert("msg")

        self.assertNotIn(FAKE_TOKEN, "\n".join(logs.output))

    def test_repr_hides_token(self):
        self.assertNotIn(FAKE_TOKEN, repr(self.notifier))


if __name__ == "__main__":
    unittest.main()
