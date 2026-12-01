from exporter.client import SendError
from exporter.retry import retry_delays, send_with_retry


def test_delays_double_each_time():
    assert retry_delays(4, 2) == [2, 4, 8]


def test_success_on_third_attempt():
    calls, pauses = [], []

    def send(payload):
        calls.append(payload)
        if len(calls) < 3:
            raise SendError("HTTP 503")

    assert send_with_retry(send, "report", 4, 2, sleep=pauses.append) is True
    assert pauses == [2, 4]


def test_all_attempts_fail():
    pauses = []

    def send(payload):
        raise SendError("timed out")

    assert send_with_retry(send, "report", 4, 2, sleep=pauses.append) is False
    assert pauses == [2, 4, 8]
