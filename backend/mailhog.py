import json
import os
import time
import unittest
import uuid
from urllib.parse import urlsplit
from urllib.request import urlopen

from app import app
from tasks import send_email


def header_values(headers, name):
    for header_name, values in headers.items():
        if header_name.lower() == name.lower():
            return values if isinstance(values, list) else [values]
    return []


class MailHogIntegrationTests(unittest.TestCase):
    def test_email_is_sent_and_captured_by_mailhog(self):
        recipient = os.environ.get("TEST_MAILHOG_RECIPIENT", "test@localhost")
        subject = f"MailHog integration test {uuid.uuid4()}"
        body = f"MailHog delivery check: {uuid.uuid4()}"
        api_url = os.environ.get(
            "MAILHOG_API_URL", "http://127.0.0.1:8025/api/v2/messages"
        )
        timeout = float(os.environ.get("MAILHOG_WAIT_SECONDS", "10"))
        parsed_url = urlsplit(api_url)
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            self.fail("MAILHOG_API_URL must be an absolute HTTP(S) URL.")

        with app.app_context():
            send_email(recipient, subject, body)

        deadline = time.monotonic() + timeout
        while True:
            with urlopen(api_url, timeout=5) as response:
                payload = json.load(response)

            for message in payload.get("items", []):
                content = message.get("Content", {})
                headers = content.get("Headers", {})
                subjects = header_values(headers, "Subject")
                recipients = header_values(headers, "To")
                if subject in subjects and any(
                    recipient.lower() in value.lower()
                    for value in recipients
                    if isinstance(value, str)
                ):
                    self.assertIn(body, content.get("Body", ""))
                    return

            if time.monotonic() >= deadline:
                self.fail(
                    f"MailHog did not capture the test email within {timeout:g} seconds."
                )
            time.sleep(0.25)


if __name__ == "__main__":
    unittest.main()
