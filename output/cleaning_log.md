# Cleaning log: HMDA loan file

Raw file: hmda_lar_nwa_2020_2024_2026-10-27.csv.gz, 179193 rows, 99 columns, control total (loan_amount) 46,174,395,000. Cleaned file: data_clean/hmda_nwa_2020_2024_clean.csv.

| Step | Column | What changed | Rows affected | Rows after | Columns after | Control total after |
|---|---|---|---|---|---|---|
| 1 | 14 columns containing Exempt → `<column>_num` | text to numbers (zero-padded values read as numbers); Exempt, blank and the debt_to_income_ratio ranges become missing; rows counted: Exempt or a range in at least one column | 73258 | 179193 | 113 | 46,174,395,000 |
| 2 | applicant_age, co-applicant_age → applicant_age_clean, co_applicant_age_clean | codes 8888 (not applicable) and 9999 (no co-applicant) become missing; brackets kept as text; rows counted: a code in either column | 104694 | 179193 | 115 | 46,174,395,000 |
| 3 | debt_to_income_ratio → dti_bucket | published brackets kept; whole numbers 36 to 49 put into bracket 36%-49%; Exempt and blank missing; rows counted: a whole number bracketed or Exempt made missing | 49813 | 179193 | 116 | 46,174,395,000 |
| 4 | 7 code columns from hmda_codes_2026-10-27.csv → `<field>_label` | label for each code added next to the code; code columns kept; rows counted: at least one label added | 179193 | 179193 | 123 | 46,174,395,000 |
| 5 | lei → lender | lender's most recent name from hmda_filers_nwa_2020_2024_2026-10-27.csv added; rows counted: a name found | 179193 | 179193 | 124 | 46,174,395,000 |
| 6 | income → income_dollars | thousands of dollars times 1,000; blank stays missing; zero and negative kept; rows counted: converted | 150322 | 179193 | 125 | 46,174,395,000 |

## Filter steps

Source: data_clean/hmda_nwa_2020_2024_clean.csv. Result: data_clean/hmda_nwa_purchases.csv.

| Step | Column | Rule | Rows before | Rows after | Rows removed | Columns after | Control total after |
|---|---|---|---|---|---|---|---|
| F1 | action_taken | keep action_taken = 1 (loan originated) | 179193 | 103698 | 75495 | 125 | 27,904,970,000 |
| F2 | total_units | keep total_units = 1 (one unit) | 103698 | 100327 | 3371 | 125 | 24,244,745,000 |
| F3 | occupancy_type | keep occupancy_type = 1 (principal residence) | 100327 | 89938 | 10389 | 125 | 21,909,690,000 |
| F4 | loan_purpose | keep loan_purpose = 1 (home purchase) | 89938 | 44330 | 45608 | 125 | 12,924,190,000 |

## County table

Sources: co-est2024-alldata_2026-11-03.csv (Latin-1) and 2025_Gaz_counties_national_2026-10-21.zip. Result: data_clean/county_table.csv. Control total: sum of POPESTIMATE2024.

| Step | Column | What changed | Rows before | Rows after | Rows affected | Columns after | Control total after |
|---|---|---|---|---|---|---|---|
| F1 | SUMLEV | filter: keep SUMLEV = 050 (county rows), state rows removed | 3195 | 3144 | 51 removed | 83 | 340,110,988 |
| C1 | STATE, COUNTY → GEOID | five-character text key built as STATE + COUNTY | 3144 | 3144 | 3144 | 84 | 340,110,988 |
| J1 | GEOID | left join of POPESTIMATE2024, NPOPCHG2024, BIRTHS2024, DEATHS2024, DOMESTICMIG2024, INTERNATIONALMIG2024 onto the gazetteer (spine, 3222 rows); 3144 matched, 78 spine rows unmatched, 0 population rows unmatched | 3222 | 3222 | 3144 matched | 9 | 340,110,988 |

## Site data

Script: scripts/build_site_data.py. Spine: data_clean/county_table.csv (3,222 rows). Results: data_clean/site_counties.csv, site_temps.csv, site_rent_history.csv, site_counties.geojson. Control total on the spine: sum of POPESTIMATE2024. Step letters: F filter, C cleaning, A aggregate, J join.

| Step | Source | Column | What changed | Rows before | Rows after | Rows affected | Columns after | Control total after |
|---|---|---|---|---|---|---|---|---|
| 1J | Gazetteer center points | GEOID | left join onto the spine; 3222 matched | 3222 | 3222 | 3222 matched | 12 | 340,110,988 |
| 2C | Gazetteer center points | INTPTLAT, INTPTLONG -> lat, lon | text to decimal degrees | 3222 | 3222 | 3222 | 14 | 340,110,988 |
| 3F | Population file (state rows) | SUMLEV | keep SUMLEV = 040 (state rows) for the state lookup | 3195 | 51 | 3144 removed | 3 | n/a (lookup table) |
| 4C | Population file (state rows) | REGION -> region | Census region code relabeled with its name (1 Northeast, 2 Midwest, 3 South, 4 West) | 51 | 51 | 51 | 4 | n/a (lookup table) |
| 5C | Spine | GEOID -> STATE | two-character state code taken from GEOID | 3222 | 3222 | 3222 | 15 | 340,110,988 |
| 6J | State lookup | STATE | left join, many spine rows to one state row; 3144 matched | 3222 | 3222 | 3144 matched | 17 | 340,110,988 |
| 7C | Zillow rent | StateCodeFIPS, MunicipalCodeFIPS -> GEOID | five-character text key built as StateCodeFIPS + MunicipalCodeFIPS | 1366 | 1366 | 1366 | 151 | 2,190,200.54 (sum of 2026-09-30) |
| 8C | Zillow rent | 2026-09-30 -> rent | text to decimal dollars | 1366 | 1366 | 1366 | 152 | 2,190,200.54 |
| 9C | Zillow rent | 2025-09-30, rent -> rent_change_1y | percent change in rent, September 2025 to September 2026; blank when the county's series starts after September 2025 (shown on the site as information, not used as a factor) | 1366 | 1366 | 1028 | 154 | 2,190,200.54 |
| 10J | Zillow rent, September 2026 | GEOID | left join onto the spine; 1358 matched | 3222 | 3222 | 1358 matched | 19 | 340,110,988 |
| 11F | USDA ERS | FIPS_Code | keep county rows; national and state rows (codes ending in 000) removed | 3286 | 3233 | 53 removed | 104 | 161,750,934 (sum of Employed_2023) |
| 12C | USDA ERS | Employed_2018, Employed_2023 -> job_growth | percent change in employed residents, 2018 to 2023; blank when either year is blank | 3233 | 3233 | 3218 | 105 | 161,750,934 (sum of Employed_2023) |
| 13C | USDA ERS | Median_Household_Income_2022 -> median_income | text to whole dollars | 3233 | 3233 | 3143 | 106 | 161,750,934 (sum of Employed_2023) |
| 14J | USDA ERS employment and income | GEOID | left join onto the spine; 3221 matched | 3222 | 3222 | 3221 matched | 25 | 340,110,988 |
| 15C | Spine | rent, median_income -> rent_burden | a year of rent (12 x September 2026 rent) as a percent of the county's 2022 median household income; blank when either is blank | 3222 | 3222 | 1358 | 26 | 340,110,988 |
| 16F | County Health Rankings | 5-digit FIPS Code | drop the second header row (variable codes such as fipscode and v069_rawvalue), which is not a county | 3205 | 3204 | 1 removed | 796 | 1,895.5914 (sum of Some College raw value) |
| 17F | County Health Rankings | County FIPS Code | keep county rows; national and state rows (county code 000) removed | 3204 | 3152 | 52 removed | 796 | 1,860.2123 (sum of Some College raw value) |
| 18C | County Health Rankings | Some College raw value -> some_college | share (0 to 1) times 100, in percent | 3152 | 3152 | 3143 | 797 | 1,860.2123 (sum of Some College raw value) |
| 19J | County Health Rankings, some college | GEOID | left join onto the spine; 3144 matched | 3222 | 3222 | 3144 matched | 28 | 340,110,988 |
| 20C | County Business Patterns | fipstate, fipscty -> GEOID | five-character text key built as fipstate + fipscty | 1100961 | 1100961 | 1100961 | 24 | n/a |
| 21F | County Business Patterns (all industries) | naics | keep naics ------ (all industries), one row per county, to list the counties in the file | 1100961 | 3192 | 1097769 removed | 24 | 8,361,340 (sum of est) |
| 22F | County Business Patterns (arts) | naics | keep naics 71---- (arts, entertainment, and recreation) | 1100961 | 2496 | 1098465 removed | 24 | 165,630 (sum of est) |
| 23F | County Business Patterns (all industries) | fipscty | drop county code 999 (statewide, no county) | 3192 | 3142 | 50 removed | 24 | 8,321,112 |
| 24F | County Business Patterns (arts) | fipscty | drop county code 999 (statewide, no county) | 2496 | 2496 | 0 removed | 24 | 165,630 |
| 25C | County Business Patterns | est -> arts_estab | a county in the file with no naics 71---- row has no arts business with paid employees, so its count is 0 (the original est stays blank) | 3142 | 3142 | 646 | 3 | 165,630 (sum of arts_estab) |
| 26J | County Business Patterns, arts businesses | GEOID | left join onto the spine; 3142 matched | 3222 | 3222 | 3142 matched | 30 | 340,110,988 |
| 27C | Spine | arts_estab, POPESTIMATE2024 -> arts_per_10k | arts businesses per 10,000 residents; blank when either is blank | 3222 | 3222 | 3142 | 31 | 340,110,988 |
| 28F | NOAA temperatures | year | keep 2015 to 2024 | 413364 | 31420 | 381944 removed | 17 | 2,394,651.2 (sum of July) |
| 29C | NOAA temperatures | t01..t12 -> t01_f..t12_f | text to degrees F; the missing code -99.90 becomes blank (0 cells) | 31420 | 31420 | 0 | 29 | 2,394,651.2 (sum of July) |
| 30C | NOAA temperatures | noaa_state, county -> GEOID | NOAA's state number translated to the Census state code by state name (NOAA 03 Arkansas -> 05), then + county code | 31420 | 31420 | 31420 | 30 | 2,394,651.2 (sum of July) |
| 31A | NOAA temperatures | t01_f..t12_f -> tavg_01..tavg_12 | aggregate to one row per county: mean of each calendar month over 2015 to 2024 | 31420 | 3142 | 3142 counties | 13 | 239,465.1 (sum of July means) |
| 32J | NOAA monthly temperatures, 2015-2024 | GEOID | left join onto the spine; 3133 matched | 3222 | 3222 | 3133 matched | 43 | 340,110,988 |
| 33C | Spine | NAME, USPS -> label | display label such as Benton County, AR | 3222 | 3222 | 3222 | 44 | 340,110,988 |
