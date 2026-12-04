from decimal import Decimal

from basis.web import Desk


def test_desk_prices_the_sample_ncd_from_the_curve():
    desk = Desk()
    sample = desk.sample()
    ncd = next(bond for bond in sample["bonds"] if bond["instrument_id"] == "NCD-726-2029")
    quoted = desk.quote(
        {
            "sheet": ncd,
            "settlement": sample["settlement"],
            "notional": sample["notional"],
            "use_curve": True,
        }
    )
    assert Decimal(quoted["dirty_per_100"]).quantize(Decimal("0.000001")) == Decimal("101.696923")
    assert Decimal(quoted["dirty_per_100"]) - Decimal(quoted["clean_per_100"]) - Decimal(quoted["accrued_per_100"]) == 0
    assert quoted["cashflows"][0]["payment_date"] == "2026-05-04"
