"""HTTP client for the accounting service."""
import json
import urllib.error
import urllib.request


class SendError(Exception):
    """The accounting service did not accept the report."""


class AccountingClient:
    """Posts reports to the accounting service."""

    def __init__(self, url, timeout_s):
        self.url = url
        self.timeout_s = timeout_s

    def post(self, report):
        """Send one report; raise SendError when the service is unreachable or refuses it."""
        body = json.dumps(report).encode("utf-8")
        request = urllib.request.Request(self.url, data=body, method="POST",
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
                if response.status != 201:
                    raise SendError(f"HTTP {response.status}")
        except (urllib.error.URLError, TimeoutError) as err:
            raise SendError(str(err)) from err
