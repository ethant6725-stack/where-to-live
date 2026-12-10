# Sources

Question: where in the United States is a home still affordable on a finance
salary, and what does it cost to live there?

Drafted by the agent on 2026-10-13 from its own knowledge. No link below has
been opened or checked yet. Years covered are approximate until confirmed on
the publisher's page.

For each source, open the link in a browser and mark one:
**primary** (the page opens and belongs to the publisher), **copy** (it opens
but someone else posted it), or **dead** (it does not open, or opens to an
error). Move the primary sources to the top.

---

## 1. Occupational Employment and Wage Statistics (OEWS)

- **Publisher:** U.S. Bureau of Labor Statistics
- **What it gives:** wages by occupation and area, including finance
  occupations such as financial and investment analysts (SOC 13-2051)
- **One row:** one occupation in one area (nation, state, or metro area) in
  one survey year, with employment and wage percentiles
- **Years:** about 1997 to 2025, one release a year (each May's figures are
  published the following spring)
- **Link:** https://www.bls.gov/oes/tables.htm
- **License:** U.S. government work, public domain; BLS asks that it be cited
- **Status:**

## 2. American Community Survey 5-year estimates

- **Publisher:** U.S. Census Bureau
- **What it gives:** median household income, median home value, median
  gross rent, and monthly owner costs for every county
- **One row:** one geography (such as a county) for one 5-year period, with
  one column per variable requested
- **Years:** 2005–2009 through 2020–2024 (one period released a year)
- **Link:** https://www.census.gov/data/developers/data-sets/acs-5year.html
- **License:** public domain; the API has its own terms of service and asks
  for a free key for heavy use
- **Status:**

## 3. Zillow Home Value Index (ZHVI)

- **Publisher:** Zillow
- **What it gives:** a typical home value by region
- **One row:** one region (county, metro, city, or zip code) with its whole
  history, one column per month
- **Years:** 2000 to present, monthly
- **Link:** https://www.zillow.com/research/data/
- **License:** free to use under Zillow's terms of use, with attribution to
  Zillow
- **Status:**

## 4. Zillow Observed Rent Index (ZORI)

- **Publisher:** Zillow
- **What it gives:** typical asking rent by region
- **One row:** one region with its whole history, one column per month
- **Years:** 2015 to present, monthly
- **Link:** https://www.zillow.com/research/data/
- **License:** same as ZHVI, Zillow's terms of use, with attribution
- **Status:**

## 5. FHFA House Price Index

- **Publisher:** Federal Housing Finance Agency
- **What it gives:** repeat-sales house price indexes, a check on Zillow
  from a different method
- **One row:** one area (nation, state, metro, county, or zip) in one period
  (quarter or year), with the index value
- **Years:** about 1975 to present, depending on the series
- **Link:** https://www.fhfa.gov/data/hpi
- **License:** U.S. government work, public domain
- **Status:**
- **Note:** FHFA rebuilt its website in 2024, so this link could have moved.

## 6. Fair Market Rents

- **Publisher:** U.S. Department of Housing and Urban Development (HUD
  User)
- **What it gives:** HUD's estimate of rent for a modest unit, by bedroom
  count
- **One row:** one FMR area (a metro area or nonmetro county) in one fiscal
  year, with rents for 0 to 4 bedrooms
- **Years:** fiscal years from the 1980s to present; recent years as
  spreadsheets, older years as history files
- **Link:** https://www.huduser.gov/portal/datasets/fmr.html
- **License:** U.S. government work, public domain
- **Status:**

## 7. Regional Price Parities

- **Publisher:** U.S. Bureau of Economic Analysis
- **What it gives:** how far a dollar goes in each place compared with the
  national average (100 = national average), overall and for housing
- **One row:** one state or metro area in one year
- **Years:** 2008 to about 2024
- **Link:** https://www.bea.gov/data/prices-inflation/regional-price-parities-state-and-metro-area
- **License:** U.S. government work, public domain
- **Status:**

## 8. Primary Mortgage Market Survey (PMMS)

- **Publisher:** Freddie Mac
- **What it gives:** average 30-year and 15-year fixed mortgage rates
- **One row:** one week, national
- **Years:** April 1971 to present, weekly (Thursdays)
- **Link:** https://www.freddiemac.com/pmms
- **License:** Freddie Mac's website terms of use; cite Freddie Mac as the
  source. FRED republishes it as series MORTGAGE30US; FRED's copy is a
  redistribution, not the source.
- **Status:**

## 9. Living Wage Calculator

- **Publisher:** Massachusetts Institute of Technology (Amy Glasmeier)
- **What it gives:** the yearly cost of food, housing, childcare,
  transportation, and other basics needed to live in each place
- **One row:** one county or metro area for one family type (for example,
  one adult with no children)
- **Years:** current year only on the site; older versions are not posted
- **Link:** https://livingwage.mit.edu/
- **License:** copyrighted by MIT. Pages are free to read, but bulk data is
  licensed and the site asks people not to scrape it. Check the terms before
  pulling anything.
- **Status:**

## 10. Disaster Declarations Summaries (OpenFEMA)

- **Publisher:** Federal Emergency Management Agency
- **What it gives:** federal disaster declarations by county, a rough guide
  to risk that feeds into insurance costs
- **One row:** one declaration for one county (or tribal area)
- **Years:** 1953 to present, updated often
- **Link:** https://www.fema.gov/openfema-data-page/disaster-declarations-summaries-v2
- **License:** free to use under OpenFEMA's terms and conditions, which
  forbid implying FEMA endorses your work
- **Status:**

---

## Added for the capstone website (pulled 2026-12-10; see data_raw/manifest.csv)

## 11. nClimDiv county average temperature

- **Publisher:** NOAA National Centers for Environmental Information
- **What it gives:** monthly average temperature (degrees F) for every county, 1895 to present
- **Link:** https://www.ncei.noaa.gov/pub/data/cirs/climdiv/ (file climdiv-tmpccy-v1.0.0-20261207; format in county-readme.txt)
- **Note:** NOAA numbers states alphabetically (Arkansas 03), not by Census code (Arkansas 05); translated by state name.
- **Status:** primary

## 12. County Health Rankings & Roadmaps, 2025 analytic data

- **Publisher:** University of Wisconsin Population Health Institute
- **What it gives:** county health measures, including Some College (adults 25-44 with some post-secondary education)
- **Link:** https://www.countyhealthrankings.org/sites/default/files/media/document/analytic_data2025_v2.csv
- **Status:** primary

## 13. County Business Patterns 2023

- **Publisher:** U.S. Census Bureau
- **What it gives:** establishments by county and industry (NAICS); industry 71 is arts, entertainment, and recreation
- **Link:** https://www2.census.gov/programs-surveys/cbp/datasets/2023/cbp23co.zip
- **Status:** primary

## 14. Cartographic boundary file, counties, 2024, 1:20,000,000 (KML)

- **Publisher:** U.S. Census Bureau
- **What it gives:** county outlines for the website's map
- **Link:** https://www2.census.gov/geo/tiger/GENZ2024/kml/cb_2024_us_county_20m.zip
- **Status:** primary
