# Margin Guard v1.1

Offline tool that checks approved change orders against your target margin. Python 3.9+ standard library only. No network, no macros, no accounts, no data leaves your machine.

**Scope and limits.** Margin Guard does arithmetic on the numbers you give it. It is not accounting, tax or legal advice, does not guarantee savings, and is not a substitute for your bookkeeper. Examples in this package are synthetic.

## Run it
    python margin_guard.py my_changes.csv --as-of 2026-12-07T00:00:00Z --currency USD --out results.csv --exceptions exceptions.csv
`--as-of` (cutoff, with timezone) and `--currency` are required; neither is guessed. `--target` defaults to 0.40 (must be 0 or more and below 1).

## Input
UTF-8 CSV, header exactly (order matters): `change_id,job_id,approval_status,approved_at,currency,price,material_cost,labor_hours,labor_rate,subcontract_cost,other_cost`. See `sample_input.csv` and `data_dictionary.md`. Quote fields that contain commas.

## Rules
- Cost = material + labor_hours x labor_rate + subcontract + other. Each line rounds half-up to cents, then the total is the sum of the rounded lines. Percentages round only on output.
- Margin = (price - cost) / price. Price 0 gives margin "undefined" and the cost shows as a loss.
- Status "below target" when margin is under your target. Target price = cost / (1 - target).
- Only rows with approval_status `approved` (any case or spacing) and approved_at at or before the cutoff (inclusive) are analysed. Pending or later rows go to the exceptions report as `excluded`.
- `approved_at` must carry a timezone (`Z` or `-08:00`). Rows without one are rejected.
- Rows with a different currency than `--currency` are rejected, never converted.
- `change_id` must be unique across the whole file after trimming and ignoring case. All rows sharing an id are quarantined (none analysed).
- Rejected: negative, non-numeric, non-finite, over-limit (money over 100,000,000; hours over 1,000,000), wrong column count, missing id.
- The aggregate margin is revenue-weighted: (total price - total cost) / total price. It is never an average of row percentages.
- Text cells that start with `= + - @` (even after spaces, tabs or line breaks) are prefixed with `'` in exported CSVs so spreadsheets do not run them as formulas.

## Outputs
`results.csv` (one row per analysed change) and `exceptions.csv` (quarantined, rejected, excluded with reasons). Same input gives byte-identical output.

## Troubleshooting
- "header must be exactly": the message lists missing and extra columns; fix the header row.
- Everything excluded: check `--as-of` is after your approval dates and has a timezone.
- Everything rejected for currency: pass the right `--currency`.
- Numbers like `1,000` must be quoted or written `1000`.

## Tests
    python -m unittest test_margin_guard
