# Data memo: the website's county data

Built by scripts/build_site_data.py from the raw files in data_raw/ (see data_raw/manifest.csv for the URL, time, size, and hash of each pull). Question: where in the United States is a home still affordable on a finance salary, and what does it cost to live there?

## Sources and columns

### Census county gazetteer 2025

3,222 rows, 11 columns.

| Column | Type | Example |
|---|---|---|
| USPS | text | AL |
| GEOID | text (code) | 01001 |
| GEOIDFQ | text | 0500000US01001 |
| ANSICODE | text (code) | 00161526 |
| NAME | text | Autauga County |
| ALAND | whole number | 1539631460 |
| AWATER | whole number | 25677536 |
| ALAND_SQMI | text | 594.455 |
| AWATER_SQMI | text | 9.914 |
| INTPTLAT | decimal | 32.532237 |
| INTPTLONG | text | -86.64644 |

### Zillow Observed Rent Index, county

1,366 rows, 150 columns (columns used listed).

| Column | Type | Example |
|---|---|---|
| RegionID | whole number | 3101 |
| SizeRank | whole number | 0 |
| RegionName | text | Los Angeles County |
| RegionType | text | county |
| StateName | text | CA |
| State | text | CA |
| Metro | text | Los Angeles-Long Beach-Anaheim, CA |
| StateCodeFIPS | text (code) | 06 |
| MunicipalCodeFIPS | text (code) | 037 |
| 2015-01-31 | decimal | 1685.0505947221648 |
| 2026-09-30 | decimal | 2806.073007185422 |

### USDA ERS unemployment and median household income

3,286 rows, 104 columns (columns used listed).

| Column | Type | Example |
|---|---|---|
| FIPS_Code | text (code) | 00000 |
| State | text | US |
| Area_Name | text | United States |
| Metro_2023 | text (code) | 1 |
| Employed_2018 | whole number | 155727509 |
| Employed_2023 | whole number | 160623678 |
| Median_Household_Income_2022 | whole number | 74755 |

### County Health Rankings 2025 (columns used)

3,204 rows, 796 columns (columns used listed).

| Column | Type | Example |
|---|---|---|
| State FIPS Code | text (code) | 00 |
| County FIPS Code | text (code) | 000 |
| 5-digit FIPS Code | text (code) | 00000 |
| State Abbreviation | text | US |
| Name | text | United States |
| Release Year | whole number | 2025 |
| Some College raw value | decimal | 0.6782543655 |
| Some College numerator | whole number | 60358208 |
| Some College denominator | whole number | 88990519 |

### Census County Business Patterns 2023

1,100,961 rows, 23 columns.

| Column | Type | Example |
|---|---|---|
| fipstate | text (code) | 01 |
| fipscty | text (code) | 001 |
| naics | text | ------ |
| emp_nf | text | G |
| emp | whole number | 12749 |
| qp1_nf | text | G |
| qp1 | whole number | 125014 |
| ap_nf | text | G |
| ap | whole number | 527009 |
| est | whole number | 968 |
| n<5 | text | 471 |
| n5_9 | text | 210 |
| n10_19 | text | 144 |
| n20_49 | text | 94 |
| n50_99 | text | 34 |
| n100_249 | text | 11 |
| n250_499 | text | 3 |
| n500_999 | text | N |
| n1000 | text | N |
| n1000_1 | text | N |
| n1000_2 | text | N |
| n1000_3 | text | N |
| n1000_4 | text | N |

### NOAA nClimDiv county average temperature

413,364 rows, 17 columns.

| Column | Type | Example |
|---|---|---|
| code | text (code) | 01001021895 |
| noaa_state | text (code) | 01 |
| county | text (code) | 001 |
| element | text (code) | 02 |
| year | whole number | 1895 |
| t01 | decimal | 44.00 |
| t02 | decimal | 38.20 |
| t03 | decimal | 55.50 |
| t04 | decimal | 64.10 |
| t05 | decimal | 70.60 |
| t06 | decimal | 78.30 |
| t07 | decimal | 80.40 |
| t08 | decimal | 80.40 |
| t09 | decimal | 79.00 |
| t10 | decimal | 61.40 |
| t11 | decimal | 54.40 |
| t12 | decimal | 45.30 |

## Missing and duplicates

- The spine has 3222 rows and 3222 distinct GEOIDs, so no duplicates; 78 rows have no 2024 population (Puerto Rico's municipios, which the county population file does not cover).
- Zillow: 1366 rows, 1366 distinct GEOIDs; 0 blank rents in 2026-09-30.
- USDA ERS: 3233 county rows, 3233 distinct codes; 14 blank Employed_2018, 13 blank Employed_2023, 90 blank median income (Connecticut's planning regions have no 2018 or 2023 employment in this file).
- County Health Rankings: 3152 county rows, 3152 distinct codes; 9 blank Some College values (Connecticut's old counties, kept in the file without values).
- County Business Patterns: 3142 counties with a row for all industries, 2496 with an arts row; the 646 counties without an arts row get 0 arts businesses.
- NOAA: 0 monthly values carry the missing code -99.90 in 2015 to 2024; the code is used only for months not yet observed.
- Counties with a value, out of 3,222: rent 1,358, rent_burden 1,358, job_growth 3,210, some_college 3,143, arts_per_10k 3,142, weather 3,133, center point 3,222.
- Counties with a value in all seven factors: 1,357.

## Cleaning

Every step, in order, with its row counts. Filter steps are the only steps that remove rows, and they report the count before and after.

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

## Combining

- **Gazetteer center points**: key GEOID (text on both sides), left join onto the spine. Rows in: spine 3,222, other 3,222; rows out 3,222; matched 3,222. Unmatched spine rows 0 (by state {}), examples []. Unmatched other rows 0, examples [].
- **State lookup (state name, Census region)**: key STATE (first two characters of GEOID) (text on both sides), left join onto the spine, many-to-one: one lookup row per state. Rows in: spine 3,222, other 51; rows out 3,222; matched 3,144. Unmatched spine rows 78 (by state {'PR': 78}), examples ['72001 Adjuntas Municipio, PR', '72003 Aguada Municipio, PR', '72005 Aguadilla Municipio, PR']. Unmatched other rows 0, examples [].
- **Zillow rent, September 2026**: key GEOID (text on both sides), left join onto the spine. Rows in: spine 3,222, other 1,366; rows out 3,222; matched 1,358. Unmatched spine rows 1,864 (by state {'TX': 156, 'KY': 92, 'GA': 90, 'KS': 86, 'MO': 80, 'NE': 79, 'PR': 78, 'IA': 77, 'IL': 70, 'MS': 66, 'VA': 62, 'AR': 57, 'SD': 55, 'MN': 54, 'OK': 49, 'TN': 49, 'IN': 48, 'MT': 46, 'MI': 43, 'ND': 43, 'AL': 40, 'LA': 39, 'WV': 39, 'NC': 38, 'WI': 34, 'OH': 33, 'CO': 31, 'AK': 25, 'ID': 23, 'FL': 22, 'SC': 21, 'NM': 19, 'PA': 18, 'UT': 14, 'NY': 13, 'WA': 12, 'CA': 10, 'OR': 10, 'WY': 10, 'CT': 9, 'NV': 9, 'VT': 5, 'ME': 3, 'AZ': 2, 'MD': 2, 'MA': 2, 'HI': 1}), examples ['01005 Barbour County, AL', '01007 Bibb County, AL', '01011 Bullock County, AL']. Unmatched other rows 8, examples ['09001 Fairfield County, CT', '09003 Hartford County, CT', '09009 New Haven County, CT'].
- **USDA ERS employment and income**: key GEOID (text on both sides), left join onto the spine. Rows in: spine 3,222, other 3,233; rows out 3,222; matched 3,221. Unmatched spine rows 1 (by state {'HI': 1}), examples ['15005 Kalawao County, HI']. Unmatched other rows 12, examples ['02201 Prince of Wales-Outer Ketchikan Census Area, AK', '02232 Skagway-Hoonah-Angoon Census Area, AK', '02261 Valdez-Cordova Census Area, AK'].
- **County Health Rankings, some college**: key GEOID (text on both sides), left join onto the spine. Rows in: spine 3,222, other 3,152; rows out 3,222; matched 3,144. Unmatched spine rows 78 (by state {'PR': 78}), examples ['72001 Adjuntas Municipio, PR', '72003 Aguada Municipio, PR', '72005 Aguadilla Municipio, PR']. Unmatched other rows 8, examples ['09001 Fairfield County, CT', '09003 Hartford County, CT', '09005 Litchfield County, CT'].
- **County Business Patterns, arts businesses**: key GEOID (text on both sides), left join onto the spine. Rows in: spine 3,222, other 3,142; rows out 3,222; matched 3,142. Unmatched spine rows 80 (by state {'PR': 78, 'HI': 1, 'TX': 1}), examples ['15005 Kalawao County, HI', '48269 King County, TX', '72001 Adjuntas Municipio, PR']. Unmatched other rows 0, examples [].
- **NOAA monthly temperatures, 2015-2024**: key GEOID (text on both sides), left join onto the spine. Rows in: spine 3,222, other 3,142; rows out 3,222; matched 3,133. Unmatched spine rows 89 (by state {'PR': 78, 'CT': 9, 'DC': 1, 'VA': 1}), examples ['09110 Capitol Planning Region, CT', '09120 Greater Bridgeport Planning Region, CT', '09130 Lower Connecticut River Valley Planning Region, CT']. Unmatched other rows 9, examples ['09001', '09003', '09005'].

## Check against one county

Benton County, AR (05007): rent $1,607.48 a month in September 2026; employed residents 129,967 in 2018 and 151,167 in 2023, a change of 16.3 percent; some college 67.0 percent; 109 arts businesses for 321,566 residents, 3.39 per 10,000; July mean temperature 79.4 F; median household income $86,374; a year of rent is 22.3 percent of that income.
