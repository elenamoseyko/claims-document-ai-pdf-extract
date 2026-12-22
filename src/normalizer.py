"""Normalize monthly claims, enrollment and EOB observations for reporting."""

import numpy as np
import pandas as pd

COLUMNS = ["month", "lob", "provider", "members", "pmpm", "paid_claims", "data_type"]
LOB_ALIASES = {
    "hmo": "HMO/POS",
    "hmo/pos": "HMO/POS",
    "hmo pos": "HMO/POS",
    "ppo": "PPO",
    "medicaid": "Medicaid",
    "mcd": "Medicaid",
    "medicare": "Medicare",
    "mcr": "Medicare",
}


def enrollment_by_lob(df: pd.DataFrame) -> pd.Series:
    """One monthly enrollment count is shared by all providers for each LOB."""
    groups = df.groupby(["month", "lob"])["members"]
    if groups.nunique().gt(1).any():
        raise ValueError("Conflicting enrollment for the same month and line of business")
    return groups.first()


def normalize_to_long_format(extracted: dict) -> pd.DataFrame:
    """Preserve missing data and observed zeros. Derive spend when possible."""
    df = pd.DataFrame(extracted.get("records", []), columns=COLUMNS)
    if df.empty:
        return df

    dates = pd.to_datetime(df["month"], errors="coerce")
    if dates.isna().any():
        raise ValueError("Missing or invalid record month")
    df["month"] = dates.dt.to_period("M").dt.to_timestamp()
    for label in ("lob", "provider"):
        df[label] = df[label].astype("string").str.strip().replace("", pd.NA).fillna("Unspecified")
    df["lob"] = df["lob"].map(lambda x: LOB_ALIASES.get(x.lower(), x))

    for col in ("members", "pmpm", "paid_claims"):
        df[col] = pd.to_numeric(df[col], errors="raise").astype(float)
        if np.isinf(df[col]).any():
            raise ValueError(f"Invalid number in {col}")
    if df[["members", "pmpm", "paid_claims"]].isna().all(axis=1).any():
        raise ValueError("Each record must contain enrollment or spending data")
    members = df["members"].dropna()
    if members.lt(0).any() or members.mod(1).ne(0).any():
        raise ValueError("Enrollment must be a non-negative integer")

    # Enrollment can appear in a separate row from spending in a PDF table.
    enrollment = enrollment_by_lob(df)
    df["members"] = df.join(enrollment.rename("shared"), on=["month", "lob"])["shared"]
    df["pmpm"] = df["pmpm"].fillna(df["paid_claims"] / df["members"].where(df["members"] > 0))
    df["paid_claims"] = df["paid_claims"].fillna(df["members"] * df["pmpm"])
    return df.sort_values(["month", "lob", "provider"]).reset_index(drop=True)
