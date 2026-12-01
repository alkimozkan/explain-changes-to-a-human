"""Daily export of the order report to the accounting service."""
import json
import logging
import os

from . import config
from .client import AccountingClient
from .report import build_report
from .retry import send_with_retry

log = logging.getLogger(__name__)


def export_daily(orders, client=None):
    """Build today's report and send it; return True when the service accepted it."""
    client = client or AccountingClient(config.ACCOUNTING_URL, config.REQUEST_TIMEOUT_S)
    report = build_report(orders)
    if send_with_retry(client.post, report, config.MAX_ATTEMPTS, config.FIRST_DELAY_S):
        return True
    path = save_to_outbox(report)
    log.error("export failed after %d attempts; report saved to %s", config.MAX_ATTEMPTS, path)
    return False


def save_to_outbox(report, outbox_dir=None):
    """Write the report as JSON into the outbox folder and return the file path."""
    outbox_dir = outbox_dir or config.OUTBOX_DIR
    os.makedirs(outbox_dir, exist_ok=True)
    path = os.path.join(outbox_dir, f"report-{report['date']}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    return path
