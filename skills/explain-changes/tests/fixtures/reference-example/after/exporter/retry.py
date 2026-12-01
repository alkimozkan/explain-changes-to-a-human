"""Repeat a failed send with a growing pause between attempts."""
import logging
import time

from .client import SendError

log = logging.getLogger(__name__)


def retry_delays(attempts, first_s):
    """Pauses before attempt 2, 3, ...: first_s seconds, then twice as long each time."""
    return [first_s * 2 ** i for i in range(attempts - 1)]


def send_with_retry(send, payload, attempts, first_s, sleep=time.sleep):
    """Call send(payload) up to `attempts` times; True on the first success, False if all fail."""
    delays = retry_delays(attempts, first_s)
    for attempt in range(1, attempts + 1):
        try:
            send(payload)
            return True
        except SendError as err:
            log.warning("attempt %d of %d failed: %s", attempt, attempts, err)
            if attempt < attempts:
                sleep(delays[attempt - 1])
    return False
