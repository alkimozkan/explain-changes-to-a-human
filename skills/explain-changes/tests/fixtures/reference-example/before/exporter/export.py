"""Daily export of the order report to the accounting service."""
import logging

from . import config
from .client import AccountingClient, SendError
from .legacy_ftp import upload_backup
from .report import build_report

log = logging.getLogger(__name__)


def export_daily(orders, client=None):
    """Build today's report and send it; return True when the service accepted it."""
    client = client or AccountingClient(config.ACCOUNTING_URL, config.REQUEST_TIMEOUT_S)
    report = build_report(orders)
    try:
        client.post(report)
    except SendError as err:
        log.error("export failed: %s", err)
        upload_backup(report)
        return False
    return True
