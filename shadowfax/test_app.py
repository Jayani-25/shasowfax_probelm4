import os
import tempfile

# Tests use their own small CSV so they don't depend on the real data file.
CSV = """pincode,city,serviceable,cod_allowed,max_cod
560067,Bengaluru,Y,Y,10000
560014,Bengaluru,Y,N,25000
560056,Bengaluru,N,N,10000
560999,Bengaluru,N,Y,5000
411001,Pune,Y,Y,10000
411001,Pune,Y,N,0
411045,Pune,Y,Y,
"""
f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False)
f.write(CSV)
f.close()
os.environ["PINCODE_CSV"] = f.name

import app  # noqa: E402

client = app.app.test_client()


def get(pin, amount=None):
    url = f"/serviceability?pincode={pin}"
    if amount is not None:
        url += f"&cod_amount={amount}"
    r = client.get(url)
    return r.status_code, r.get_json()


def test_cod_allowed_under_limit():
    code, j = get("560067", 1200)
    assert code == 200 and j["serviceable"] and j["cod_allowed"] and j["reason"] is None


def test_cod_allowed_exactly_at_limit():
    assert get("560067", 10000)[1]["cod_allowed"] is True


def test_cod_rejected_over_limit():
    _, j = get("560067", 10001)
    assert j["serviceable"] and not j["cod_allowed"] and "10000" in j["reason"]


def test_cod_not_enabled_for_pincode():
    _, j = get("560014", 500)
    assert j["serviceable"] and not j["cod_allowed"] and "not available" in j["reason"]


def test_not_serviceable():
    _, j = get("560056", 100)
    assert not j["serviceable"] and not j["cod_allowed"] and j["reason"]


def test_not_serviceable_overrides_cod_flag():
    _, j = get("560999", 100)
    assert not j["serviceable"] and not j["cod_allowed"]


def test_duplicate_pincode_most_restrictive_wins():
    _, j = get("411001", 100)
    assert j["serviceable"] and not j["cod_allowed"]


def test_blank_max_cod_means_no_cod():
    _, j = get("411045", 100)
    assert j["serviceable"] and not j["cod_allowed"]


def test_unknown_pincode():
    code, j = get("123456", 100)
    assert code == 200 and not j["serviceable"] and "not found" in j["reason"]


def test_bad_pincode_returns_400():
    for pin in ("12", "abcdef", "5600670"):
        assert get(pin, 100)[0] == 400


def test_bad_amount_returns_400():
    assert get("560067", "abc")[0] == 400
    assert get("560067", -5)[0] == 400


def test_missing_amount_skips_cod_check():
    code, j = get("560067")
    assert code == 200 and j["serviceable"] and j["cod_allowed"] is None


def test_zero_amount_is_prepaid():
    assert get("560067", 0)[1]["cod_allowed"] is False


# --- invalid pincodes ---
def test_invalid_pincode_variants():
    for pin in ("", "0", "56006", "5600670", "56 0067", "56-0067", "abcdef",
                "56006a", "-560067", "560067.0", "%00", "٥٦٠٠٦٧"):  # last: non-ASCII digits
        code, j = get(pin, 100)
        assert code == 400 and "error" in j, pin


def test_missing_pincode_param():
    r = client.get("/serviceability?cod_amount=100")
    assert r.status_code == 400


# --- negative amounts ---
def test_negative_amounts():
    for amt in ("-1", "-0.01", "-10000", "-1e3"):
        assert get("560067", amt)[0] == 400, amt


# --- NaN / infinity / garbage amounts ---
def test_nan_amount_rejected():
    for amt in ("nan", "NaN", "NAN", "-nan"):
        code, j = get("560067", amt)
        assert code == 400 and "error" in j, amt


def test_infinite_amount_rejected():
    for amt in ("inf", "-inf", "Infinity", "1e999"):
        assert get("560067", amt)[0] == 400, amt


def test_garbage_amounts_rejected():
    for amt in ("abc", "12abc", "1,200", "null", "undefined"):
        assert get("560067", amt)[0] == 400, amt


def test_empty_amount_treated_as_missing():
    code, j = get("560067", "")
    assert code == 200 and j["cod_allowed"] is None
