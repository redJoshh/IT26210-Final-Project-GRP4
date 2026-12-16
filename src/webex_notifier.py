"""Send Markdown incident alerts to a Webex Teams room over HTTPS."""

import logging

import requests

WEBEX_MESSAGES_URL = "https://webexapis.com/v1/messages"
REQUEST_TIMEOUT = 10

logger = logging.getLogger(__name__)


class WebexNotifier:
    """Posts Markdown messages to one Webex room using a bot Bearer token."""

    def __init__(self, token, room_id):
        self._token = token
        self.room_id = room_id

    def __repr__(self):
        # Keep the token out of debug output and tracebacks.
        return f"WebexNotifier(room_id={self.room_id!r}, token=<hidden>)"

    def send_alert(self, markdown):
        """POST a Markdown message to the room.

        Returns True on success. Returns False on HTTP or network errors
        instead of raising, so a failed alert never stops the caller.
        """
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }
        payload = {"roomId": self.room_id, "markdown": markdown}

        try:
            response = requests.post(
                WEBEX_MESSAGES_URL,
                headers=headers,
                json=payload,
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
        except requests.exceptions.HTTPError as err:
            resp = err.response
            status = resp.status_code if resp is not None else "?"
            logger.error("Webex alert failed: HTTP %s", status)
            return False
        except requests.exceptions.RequestException as err:
            # Log only the exception type: some messages echo request details.
            logger.error("Webex alert failed: %s", type(err).__name__)
            return False

        return True
