import json

from exporter.export import save_to_outbox


def test_outbox_file_holds_the_report(tmp_path):
    report = {"date": "2026-03-14", "count": 2, "total": 59.9}
    path = save_to_outbox(report, outbox_dir=tmp_path)
    assert path.endswith("report-2026-03-14.json")
    assert json.loads(open(path, encoding="utf-8").read()) == report
