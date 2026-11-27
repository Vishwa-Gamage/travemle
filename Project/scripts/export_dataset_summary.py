"""
TRAVEMLE — Dataset Summary Export
===================================
Exports dataset statistics and sample rows as a formatted text report.
Can be used as reference for the PDF export (open in browser → Print → Save as PDF).

Run:
    python scripts/export_dataset_summary.py
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT  = ROOT / "saved_models"
OUT.mkdir(exist_ok=True)


def summarize_csv(name: str, path: Path) -> str:
    try:
        df = pd.read_csv(path, encoding="utf-8")
    except UnicodeDecodeError:
        df = pd.read_csv(path, encoding="latin-1")
    lines = [
        f"{'='*70}",
        f"  DATASET: {name}",
        f"{'='*70}",
        f"  File:    {path.name}",
        f"  Rows:    {len(df):,}",
        f"  Columns: {len(df.columns)}",
        f"  Size:    {path.stat().st_size / 1024:.1f} KB",
        "",
        "  COLUMNS & DATA TYPES:",
    ]
    for col in df.columns:
        dtype = str(df[col].dtype)
        nulls = df[col].isnull().sum()
        lines.append(f"    {col:<35} {dtype:<12}  nulls={nulls}")

    # Numeric summary
    num_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    if num_cols:
        lines += ["", "  NUMERIC COLUMN SUMMARY:"]
        desc = df[num_cols].describe().round(3)
        lines.append(f"  {'Column':<35} {'Min':>8} {'Max':>8} {'Mean':>8} {'Std':>8}")
        lines.append(f"  {'-'*65}")
        for col in num_cols[:10]:  # limit to first 10
            mn  = desc.loc["min", col]
            mx  = desc.loc["max", col]
            avg = desc.loc["mean", col]
            std = desc.loc["std", col]
            lines.append(f"  {col:<35} {mn:>8.3f} {mx:>8.3f} {avg:>8.3f} {std:>8.3f}")

    # Sample rows
    lines += ["", "  SAMPLE ROWS (first 5):"]
    sample = df.head(5).to_string(max_cols=6, max_colwidth=30)
    for ln in sample.split("\n"):
        lines.append(f"  {ln}")

    lines += [""]
    return "\n".join(lines)


def main():
    datasets = {
        "TripAdvisor Location Reviews (Sri Lanka)":  DATA / "Reviews.csv",
        "TripAdvisor Hotel Reviews":                  DATA / "tripadvisor_hotel_reviews.csv",
        "TRAVEMLE Destinations Catalog":              DATA / "destinations.csv",
        "TRAVEMLE Accommodations Catalog":            DATA / "accommodations.csv",
        "TRAVEMLE Activities Catalog":                DATA / "activities.csv",
        "Sample User Interactions":                   DATA / "sample_user_interactions.csv",
    }

    report_lines = [
        "TRAVEMLE — SMART TOUR PLANNER",
        "Dataset Summary Report",
        "=" * 70,
        "",
        "PROJECT:  Personalised Smart Tour Planner (TRAVEMLE)",
        "TASK:     Content-Based Recommendation + ML Rating Prediction",
        "MODELS:   KNN  |  Random Forest  |  SVM",
        "REAL DATA: Reviews.csv (TripAdvisor, Sri Lanka)",
        "          tripadvisor_hotel_reviews.csv",
        "",
    ]

    for name, path in datasets.items():
        if path.exists():
            print(f"Processing: {name} ...")
            report_lines.append(summarize_csv(name, path))
        else:
            report_lines.append(f"⚠ File not found: {path.name}")

    # Rating distribution for Reviews.csv
    try:
        rev = pd.read_csv(DATA / "Reviews.csv", encoding="utf-8")
    except UnicodeDecodeError:
        rev = pd.read_csv(DATA / "Reviews.csv", encoding="latin-1")
    rev["Rating"] = pd.to_numeric(rev["Rating"], errors="coerce")
    rev = rev.dropna(subset=["Rating"])

    report_lines += [
        "=" * 70,
        "  RATING DISTRIBUTION — TripAdvisor Reviews.csv",
        "=" * 70,
        f"  {'Rating':>8} {'Count':>10} {'%':>8}",
        f"  {'-'*30}",
    ]
    total = len(rev)
    for rating, count in rev["Rating"].value_counts().sort_index().items():
        pct = count / total * 100
        bar = "█" * int(pct / 2)
        report_lines.append(f"  {int(rating):>8}★  {count:>8,}  ({pct:>5.1f}%)  {bar}")

    report_lines += [
        f"  {'-'*30}",
        f"  {'TOTAL':>8}  {total:>8,}  (100%)",
        "",
        "=" * 70,
        "  LOCATION TYPES — Reviews.csv",
        "=" * 70,
    ]
    for ltype, count in rev["Location_Type"].value_counts().items():
        report_lines.append(f"  {ltype:<30} {count:>8,} reviews")

    report_lines += [
        "",
        "=" * 70,
        "  TOP 10 MOST REVIEWED LOCATIONS — Reviews.csv",
        "=" * 70,
    ]
    for loc, count in rev["Location_Name"].value_counts().head(10).items():
        avg_r = rev[rev["Location_Name"] == loc]["Rating"].mean()
        report_lines.append(f"  {loc:<30} {count:>6,} reviews  avg ★{avg_r:.2f}")

    report_lines += [
        "",
        "NOTE: destinations.csv, accommodations.csv, and activities.csv",
        "      contain GENERATED DEMO DATA (not real market data).",
        "      Reviews.csv and tripadvisor_hotel_reviews.csv contain",
        "      REAL TripAdvisor reviews used for ML model training.",
        "",
        "=" * 70,
        "END OF REPORT",
        "=" * 70,
    ]

    out_path = OUT / "dataset_summary_report.txt"
    out_path.write_text("\n".join(report_lines), encoding="utf-8")
    print(f"\n✅ Report saved to: {out_path}")
    print("   Open this file → Select All → Print → Save as PDF")

    # Also print to console
    print("\n" + "\n".join(report_lines[:80]))


if __name__ == "__main__":
    main()
