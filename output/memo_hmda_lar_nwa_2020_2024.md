# Data memo: HMDA loan application register, Benton and Washington counties, AR, 2020–2024

## Source and pull date

`data_raw/hmda_lar_nwa_2020_2024_2026-10-27.csv.gz`, downloaded 2026-10-27 at 12:41 (UTC−5) from
https://raw.githubusercontent.com/canpacheco/fda-data/main/raw/hmda_lar_nwa_2020_2024.csv.gz
(6,932,846 bytes, SHA-256 4c93aa20…e7bb6). This is the course's copy of the public HMDA register,
not the CFPB's own download page.

## Rows and unit of observation

179,193 rows and 99 columns. One row is one mortgage application or purchased loan reported by one
lender (`lei`, 905 lenders) in one year for a property in Benton (`05007`, 112,311 rows) or
Washington (`05143`, 66,882 rows) county. Denied, withdrawn and incomplete applications are rows
too: only 103,698 rows (`action_taken` = 1) are originated loans, and 18,484 are denials. There is
no loan identifier, so no column or key identifies a row.

## Period

`activity_year` runs 2020 to 2024 with no year missing: 46,401, 47,646, 31,857, 25,220 and
28,069 rows. The file is long (one row per application, year in a column).

## Missing and duplicates

47 of the 99 columns have blanks. The pricing columns are the most affected: `interest_rate`
27.6% blank, `rate_spread` 44.0%, `loan_to_value_ratio` and `debt_to_income_ratio` 34.9%,
`property_value` 21.7%, `income` 16.1%. On top of the blanks, about 6,470 rows hold the word
`Exempt` in 14 columns, and coded columns use 1111 (exempt), 8888 and 9999 as placeholders.
There are 521 exact duplicate rows (890 rows sit in a duplicate group); without a loan ID they
cannot be told apart from two identical real applications.

## Cleaning

Cleaned file: `data_clean/hmda_nwa_2020_2024_clean.csv` (179,193 rows, 125 columns), rebuilt
from the raw file by `scripts/clean_lar.py`; `output/cleaning_log.md` has one line per step.
Control total is the sum of `loan_amount`, 46,174,395,000 in the raw file and after every step.

- Step 1, Exempt columns to numbers: all 14 columns that contain `Exempt` got a numeric copy
  named `<column>_num`, with `Exempt` (6,467 to 6,472 rows per column) and blanks as missing and
  zero-padded values such as `0002.750` read as numbers. Originals kept. In
  `debt_to_income_ratio` the 66,787 range values (such as `20%-<30%`) are not numbers and also
  became missing, so `debt_to_income_ratio_num` holds only the single values 36 to 49 (43,346
  rows). After the step: 179,193 rows, 113 columns, control total 46,174,395,000.
- Step 2, age codes to missing: `applicant_age_clean` and `co_applicant_age_clean` hold the age
  brackets as text, with 8888 (not applicable) and 9999 (no co-applicant) as missing.
  `applicant_age`: 23,702 rows of 8888, none of 9999. `co-applicant_age`: 17,514 rows of 8888
  and 85,942 of 9999. After the step: 179,193 rows, 115 columns, control total 46,174,395,000.
- Step 3, debt-to-income brackets: `dti_bucket` keeps the five published brackets (66,787 rows),
  puts the whole numbers 36 to 49 into one bracket `36%-49%` (43,346 rows), and makes `Exempt`
  (6,467) and blank (62,593) missing, 69,060 in all. After the step: 179,193 rows, 116 columns,
  control total 46,174,395,000.
- Step 4, code labels: a `<field>_label` column next to each of the seven code columns in
  `hmda_codes.csv` (loan_type, loan_purpose, action_taken, lien_status, occupancy_type,
  purchaser_type, denial_reason-1). All 179,193 rows got a label in all seven; no code in the
  loan file lacks a label. After the step: 179,193 rows, 123 columns, control total
  46,174,395,000.
- Step 5, lender name: `lender` next to `lei` holds each lender's name from its latest year in
  `hmda_filers.csv`, the same name on all its rows. 90 of 905 lenders have more than one name
  across years (37 of them differ only in capitals, punctuation or spaces); every loan row got a
  name. Three lender-years (14 loan rows) are missing from the filers file and took the name from
  the lender's other years. After the step: 179,193 rows, 124 columns, control total
  46,174,395,000.
- Step 6, income in dollars: `income_dollars` next to `income` is income (thousands of dollars)
  times 1,000 for 150,322 rows; 28,871 blanks stay missing. 1,388 zeros and 69 negatives are kept
  as they are. Median income is 95 thousand, $95,000. After the step: 179,193 rows, 125 columns,
  control total 46,174,395,000.
- Filter steps (`scripts/filter_purchases.py`, result `data_clean/hmda_nwa_purchases.csv`), in
  this order: action_taken = 1, loan originated (179,193 → 103,698 rows); total_units = 1
  (103,698 → 100,327); occupancy_type = 1, principal residence (100,327 → 89,938);
  loan_purpose = 1, home purchase (89,938 → 44,330). Control total after the last filter:
  12,924,190,000.

Every `loan_amount` (179,193 of 179,193) and every `property_value` number ends in 5000, so
both are the midpoints of $10,000 ranges, not exact amounts.

## Caveats

- `interest_rate`, `loan_to_value_ratio`, `property_value` and the cost columns are stored as text
  because of `Exempt`; they need converting before any average.
- `loan_term` (1,507 values such as `00360`), `intro_rate_period` (118), `income` (730) and
  `prepayment_penalty_term` (1) contain zero-padded numbers; they are quantities, not identifiers.
- `income` has 69 negative values and a maximum of 405,093; its unit is not stated in the file.
- `debt_to_income_ratio` mixes ranges (`20%-<30%`) with single values (`36` to `49`);
  `applicant_age` and `co-applicant_age` are ranges with 8888/9999 codes; `total_units` mixes
  numbers with ranges such as `5-24`.
- `loan_amount` reaches 450,005,000 and `loan_to_value_ratio` reaches 39,211, so outliers need a
  rule before summaries.
- Means of coded columns (for example `reverse_mortgage`, mean 42.05) are inflated by the 1111
  code and mean nothing.
