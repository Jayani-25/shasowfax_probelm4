# Submission: Pincode serviceability API (P4)

## How to run
```
pip install -r requirements.txt && python app.py
```
Then open: http://127.0.0.1:5000/serviceability?pincode=560067&cod_amount=1200

## Assumptions I made
- Data loads from `p4_pincodes.csv` next to `app.py`; pincodes are read as strings.
- Duplicate pincode rows that conflict (e.g. 411001): the most restrictive row wins (COD off, lowest limit).
- COD enabled but `max_cod` blank (e.g. 411045): treated as COD not allowed, since no limit is configured.
- `serviceable = N` overrides `cod_allowed = Y` (e.g. 560999): not serviceable, so COD is also no.
- `max_cod` of 0 or blank means no COD. An amount equal to the limit is allowed; above it is not.
- Unknown pincode: HTTP 200 with `serviceable: false`. Malformed pincode (not 6 digits) or bad/negative `cod_amount`: HTTP 400.
- `cod_amount` is optional; if omitted, only serviceability is evaluated and `cod_allowed` is `null`. `cod_amount=0` means prepaid, so COD is false.

## One thing the AI got wrong and how I caught it
The AI initially suggested converting cod_amount directly to a float without checking whether the value was finite. I reviewed the validation logic and realized that Python accepts values like NaN and Infinity as valid floats. These values could bypass normal amount comparisons and lead to incorrect COD decisions.

## One bug I hit and how I fixed it
I found a bug where NaN and Infinity could be accepted as COD amounts. I fixed it by using Python's math.isfinite() function to reject non-finite values before performing the COD limit validation. This ensures that only valid, finite numeric amounts are processed.

## What I would do with more time
Add automated tests, hot-reload the CSV without restart, log rejected lookups, and deploy it so the panel gets a public URL.
