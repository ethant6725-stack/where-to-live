"""Rebuild the cleaned HMDA loan file from the raw file, one step per
cleaning rule, following the cleaning rules in CLAUDE.md.

Reads the raw file with every column as text (identifiers keep their
zeros), applies the steps in order, and after each step prints the row
count, column count and control total (sum of loan_amount). Writes
data_clean/hmda_nwa_2020_2024_clean.csv and rewrites output/cleaning_log.md
from scratch with one line per step, so both always match this script.

Each step returns the cleaned table and one log entry: the column(s), what
changed, and the rows affected (what is counted is said in "what changed").

Usage: python scripts/clean_lar.py RAW_LOAN_FILE
"""
import sys
from pathlib import Path

import pandas as pd

PROJECT = Path(__file__).resolve().parent.parent
OUT = PROJECT / "data_clean" / "hmda_nwa_2020_2024_clean.csv"
LOG = PROJECT / "output" / "cleaning_log.md"
CONTROL = "loan_amount"


def control_total(df):
    return pd.to_numeric(df[CONTROL]).sum()


def report(label, df):
    print(f"{label}: rows {len(df)}, columns {df.shape[1]}, control total ({CONTROL}) {control_total(df):,.0f}")


def step_exempt_to_numbers(df):
    """For every column where the word Exempt appears, a new column <col>_num
    after the original: the numbers, with Exempt and blank as missing. Any
    other text that is not a number (the ranges in debt_to_income_ratio) also
    becomes missing, and each such value is printed with its count."""
    columns = [c for c in df.columns if df[c].str.contains("Exempt", na=False).any()]
    lost = pd.Series(False, index=df.index)
    for col in columns:
        s = df[col]
        exempt = s == "Exempt"
        num = pd.to_numeric(s.where(~exempt), errors="coerce")
        other = s.notna() & ~exempt & num.isna()
        lost |= exempt | other
        df.insert(df.columns.get_loc(col) + 1, f"{col}_num", num)
        print(f"  {col}: Exempt {int(exempt.sum())}, blank {int(s.isna().sum())}, "
              f"other text {s[other].value_counts().to_dict()}, numbers {int(num.notna().sum())}")
    return df, (
        f"{len(columns)} columns containing Exempt → `<column>_num`",
        "text to numbers (zero-padded values read as numbers); Exempt, blank and the "
        "debt_to_income_ratio ranges become missing; rows counted: Exempt or a range in at least one column",
        int(lost.sum()),
    )


AGE_COLUMNS = {"applicant_age": "applicant_age_clean", "co-applicant_age": "co_applicant_age_clean"}
AGE_CODES = {"8888": "not applicable", "9999": "no co-applicant"}


def step_age_codes_to_missing(df):
    """New column after each age column: the brackets as they are, with the
    codes 8888 and 9999 as missing. Any other value that is not a bracket
    stops the run, so nothing unexpected passes through."""
    coded = pd.Series(False, index=df.index)
    for col, new in AGE_COLUMNS.items():
        s = df[col]
        is_code = s.isin(AGE_CODES)
        rest = s[~is_code & s.notna()]
        unexpected = rest[~rest.str.fullmatch(r"<\d+|>\d+|\d+-\d+")]
        assert unexpected.empty, f"{col} has values that are neither brackets nor codes: {unexpected.unique()}"
        coded |= is_code
        df.insert(df.columns.get_loc(col) + 1, new, s.where(~is_code))
        print(f"  {col}: " + ", ".join(f"{code} {int((s == code).sum())}" for code in AGE_CODES))
    return df, (
        "applicant_age, co-applicant_age → applicant_age_clean, co_applicant_age_clean",
        "codes 8888 (not applicable) and 9999 (no co-applicant) become missing; brackets kept as text; "
        "rows counted: a code in either column",
        int(coded.sum()),
    )


DTI_PUBLISHED = ["<20%", "20%-<30%", "30%-<36%", "50%-60%", ">60%"]


def step_dti_bucket(df):
    """dti_bucket after debt_to_income_ratio_num: the published brackets as
    they are, the whole numbers 36 to 49 as one bracket 36%-49%, and Exempt
    and blank as missing. Any other value stops the run."""
    s = df["debt_to_income_ratio"]
    exempt, blank = s == "Exempt", s.isna()
    published = s.isin(DTI_PUBLISHED)
    whole = s.str.fullmatch(r"\d+", na=False)
    nums = pd.to_numeric(s.where(whole))
    assert nums.dropna().between(36, 49).all(), "a whole number outside 36 to 49"
    other = ~(exempt | blank | published | whole)
    assert not other.any(), f"unexpected values: {s[other].unique()}"
    bucket = s.where(published)
    bucket[whole] = "36%-49%"
    df.insert(df.columns.get_loc("debt_to_income_ratio_num") + 1, "dti_bucket", bucket)
    print(f"  dti_bucket: {bucket.value_counts().to_dict()}, missing {int(bucket.isna().sum())}")
    return df, (
        "debt_to_income_ratio → dti_bucket",
        "published brackets kept; whole numbers 36 to 49 put into bracket 36%-49%; Exempt and blank missing; "
        "rows counted: a whole number bracketed or Exempt made missing",
        int((whole | exempt).sum()),
    )


CODES = PROJECT / "data_raw" / "hmda_codes_2026-10-27.csv"


def step_code_labels(df):
    """For each field in the codes file, <field>_label right after the code
    column. A code with no row in the codes file gets a missing label, and
    each such code is printed with its count."""
    codes = pd.read_csv(CODES, dtype=str, keep_default_na=False, na_values=[""])
    labelled = pd.Series(False, index=df.index)
    for field, table in codes.groupby("field", sort=False):
        label = df[field].map(dict(zip(table["code"], table["label"])))
        unlabelled = df[field][df[field].notna() & label.isna()]
        labelled |= label.notna()
        df.insert(df.columns.get_loc(field) + 1, f"{field}_label", label)
        print(f"  {field}: labelled {int(label.notna().sum())}, codes with no label {unlabelled.value_counts().to_dict()}")
    return df, (
        f"{codes['field'].nunique()} code columns from {CODES.name} → `<field>_label`",
        "label for each code added next to the code; code columns kept; rows counted: at least one label added",
        int(labelled.sum()),
    )


FILERS = PROJECT / "data_raw" / "hmda_filers_nwa_2020_2024_2026-10-27.csv"


def step_lender_name(df):
    """lender right after lei: the lender's name in the latest year it
    appears in the filers file, the same name on every year's rows."""
    filers = pd.read_csv(FILERS, dtype=str, keep_default_na=False, na_values=[""])
    assert not filers.duplicated(["activity_year", "lei"]).any(), "a lender has two rows in one year"
    latest = filers.sort_values("activity_year").drop_duplicates("lei", keep="last").set_index("lei")["name"]
    lender = df["lei"].map(latest)
    df.insert(df.columns.get_loc("lei") + 1, "lender", lender)
    multi = int((filers.groupby("lei")["name"].nunique() > 1).sum())
    print(f"  lenders {len(latest)}, with more than one name {multi}, rows with no name {int(lender.isna().sum())}")
    return df, (
        "lei → lender",
        f"lender's most recent name from {FILERS.name} added; rows counted: a name found",
        int(lender.notna().sum()),
    )


def step_income_dollars(df):
    """income_dollars right after income: income (thousands of dollars) times
    1,000. Blank stays missing; zero and negative values are kept as they
    are and counted. Any value that is not a number stops the run."""
    thousands = pd.to_numeric(df["income"], errors="raise")
    df.insert(df.columns.get_loc("income") + 1, "income_dollars", thousands * 1000)
    print(f"  income: converted {int(thousands.notna().sum())}, blank {int(thousands.isna().sum())}, "
          f"zero {int((thousands == 0).sum())}, negative {int((thousands < 0).sum())}")
    return df, (
        "income → income_dollars",
        "thousands of dollars times 1,000; blank stays missing; zero and negative kept; rows counted: converted",
        int(thousands.notna().sum()),
    )


STEPS = [
    step_exempt_to_numbers,
    step_age_codes_to_missing,
    step_dti_bucket,
    step_code_labels,
    step_lender_name,
    step_income_dollars,
]

if __name__ == "__main__":
    df = pd.read_csv(sys.argv[1], dtype=str, keep_default_na=False, na_values=[""])
    report("Raw file", df)
    rows0, total0 = len(df), control_total(df)
    log = [
        "# Cleaning log: HMDA loan file", "",
        f"Raw file: {Path(sys.argv[1]).name}, {rows0} rows, {df.shape[1]} columns, "
        f"control total ({CONTROL}) {total0:,.0f}. Cleaned file: {OUT.relative_to(PROJECT).as_posix()}.", "",
        f"| Step | Column | What changed | Rows affected | Rows after | Columns after | Control total after |",
        "|---|---|---|---|---|---|---|",
    ]
    for number, step in enumerate(STEPS, start=1):
        df, (column, change, affected) = step(df)
        report(f"Step {number}", df)
        assert len(df) == rows0, "a cleaning step removed rows"
        assert control_total(df) == total0, "the control total changed"
        log.append(f"| {number} | {column} | {change} | {affected} | {len(df)} | {df.shape[1]} | "
                   f"{control_total(df):,.0f} |")
    OUT.parent.mkdir(exist_ok=True)
    df.to_csv(OUT, index=False)
    LOG.write_text("\n".join(log) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(PROJECT)} and {LOG.relative_to(PROJECT)}")
