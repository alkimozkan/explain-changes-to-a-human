"""Builds the daily order report."""
import datetime


def build_report(orders):
    """Return the report for today's orders as a dictionary."""
    return {
        "date": datetime.date.today().isoformat(),
        "count": len(orders),
        "total": round(sum(o["amount"] for o in orders), 2),
    }
