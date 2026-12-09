import csv
import math
import os
from pathlib import Path
from flask import Flask, jsonify, request

app = Flask(__name__)
# PINCODE_CSV is optional; tests use it to point at their own small CSV.
CSV_PATH = Path(os.environ.get("PINCODE_CSV", Path(__file__).parent / "p4_pincodes.csv"))


def load_data():
    """Return {pincode: merged record}. Duplicate pincodes are merged conservatively."""
    data = {}
    with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            pin = (row.get("pincode") or "").strip()
            if not pin:
                continue
            serviceable = (row.get("serviceable") or "").strip().upper() == "Y"
            cod = (row.get("cod_allowed") or "").strip().upper() == "Y"
            raw = (row.get("max_cod") or "").strip()
            try:
                max_cod = float(raw) if raw else None
            except ValueError:
                max_cod = None
            # COD only usable if enabled AND a positive limit is configured
            if not cod or not max_cod or max_cod <= 0:
                cod, max_cod = False, (max_cod if cod else None)
            rec = {"city": (row.get("city") or "").strip(),
                   "serviceable": serviceable, "cod": cod,
                   "max_cod": max_cod if cod else None}
            if pin in data:  # conflicting duplicate -> most restrictive wins
                old = data[pin]
                old["serviceable"] &= rec["serviceable"]
                old["cod"] &= rec["cod"]
                limits = [m for m in (old["max_cod"], rec["max_cod"]) if m is not None]
                old["max_cod"] = min(limits) if (old["cod"] and limits) else None
            else:
                data[pin] = rec
    return data


DATA = load_data()


@app.get("/")
def index():
    return ("Try /serviceability?pincode=560067&cod_amount=1200", 200)


@app.get("/serviceability")
def serviceability():
    pin = (request.args.get("pincode") or "").strip()
    if not (pin.isascii() and pin.isdigit() and len(pin) == 6):
        return jsonify(error="pincode must be exactly 6 digits"), 400

    amt_raw = request.args.get("cod_amount")
    amount = None
    if amt_raw not in (None, ""):
        try:
            amount = float(amt_raw)
        except ValueError:
            return jsonify(error="cod_amount must be a number"), 400

        if not math.isfinite(amount):
            return jsonify(error="cod_amount must be a finite number"), 400

        if amount < 0:
            return jsonify(error="cod_amount cannot be negative"), 400

    rec = DATA.get(pin)
    out = {"pincode": pin, "serviceable": False, "cod_allowed": False, "reason": None}
    if rec is None:
        out["reason"] = "Pincode not found in our delivery network"
        return jsonify(out)
    out["city"] = rec["city"]
    if not rec["serviceable"]:
        out["reason"] = "We do not deliver to this pincode"
        return jsonify(out)

    out["serviceable"] = True
    if amount is None:
        out["cod_allowed"] = None
        out["reason"] = "cod_amount not provided; COD not evaluated"
    elif amount == 0:
        out["cod_allowed"] = False
        out["reason"] = "cod_amount is 0 (prepaid order, no COD needed)"
    elif not rec["cod"]:
        out["reason"] = "COD is not available for this pincode"
    elif amount > rec["max_cod"]:
        out["reason"] = f"Order amount {amount:g} exceeds the COD limit of {rec['max_cod']:g} for this pincode"
    else:
        out["cod_allowed"] = True
    if rec["cod"]:
        out["max_cod"] = rec["max_cod"]
    return jsonify(out)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
