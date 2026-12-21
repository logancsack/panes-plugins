import hashlib

from report import save_report


def test_checksum_matches_the_file(tmp_path):
    path = tmp_path / "report.csv"
    expected = save_report(path, ["total,42", "status,ok"])
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected


def test_lines_read_back(tmp_path):
    path = tmp_path / "report.csv"
    save_report(path, ["total,42", "status,ok"])
    assert path.read_text(encoding="utf-8").splitlines() == ["total,42", "status,ok"]
