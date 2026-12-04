from decimal import Decimal

from basis.cli import build_report, sample_dir


def test_sample_book_obeys_the_invoice_identity_and_batch_gate(tmp_path, monkeypatch):
    monkeypatch.chdir(sample_dir().parents[1])
    report = build_report(sample_dir())
    assert len(report["bonds"]) == 4
    assert Decimal(report["batch_parity_max_abs_diff"]) <= Decimal("1e-8")
    ids = [bond["instrument_id"] for bond in report["bonds"]]
    assert ids == ["NCD-726-2029", "GSEC-718-2032", "NCD-STUB-2029", "TBILL-91D"]
    stub = next(bond for bond in report["bonds"] if bond["instrument_id"] == "NCD-STUB-2029")
    assert Decimal(stub["accrued_per_100"]) > 0
    may = next(bond for bond in report["bonds"] if bond["instrument_id"] == "NCD-726-2029")
    assert may["cashflows"][0]["payment_date"] == "2026-05-04"
    assert may["cashflows"][0]["accrual_end"] == "2026-05-01"
