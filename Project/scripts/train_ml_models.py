"""
TRAVEMLE — ML Model Training Script
=====================================
Trains KNN, Random Forest, and SVM models on real TripAdvisor
review data extracted from Reviews.csv.

Task: Rating Prediction (Regression) + Destination Type Classification

Run:
    python scripts/train_ml_models.py
"""

import os
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
os.environ["MPLCONFIGDIR"] = str(Path.home() / "AppData" / "Local" / "Temp" / "matplotlib")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import numpy as np
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.svm import SVC, SVR
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, classification_report,
    mean_squared_error, mean_absolute_error, r2_score,
)

ROOT    = Path(__file__).resolve().parents[1]
DATA    = ROOT / "data"
MODELS  = ROOT / "saved_models"
GRAPHS  = ROOT / "saved_models" / "graphs"
MODELS.mkdir(exist_ok=True)
GRAPHS.mkdir(exist_ok=True)

# ── Colour palette ─────────────────────────────────────────────────────────────
PALETTE = {"KNN": "#4C72B0", "Random Forest": "#55A868", "SVM": "#C44E52"}

# ═══════════════════════════════════════════════════════════════════════════════
# 1.  LOAD & PREPARE DATA
# ═══════════════════════════════════════════════════════════════════════════════

def load_reviews_data() -> pd.DataFrame:
    """
    Load real TripAdvisor Reviews.csv (Location reviews for Sri Lanka).
    Returns cleaned DataFrame with engineered features.
    """
    print("\n📂 Loading Reviews.csv ...")
    try:
        df = pd.read_csv(DATA / "Reviews.csv", encoding="utf-8")
    except UnicodeDecodeError:
        df = pd.read_csv(DATA / "Reviews.csv", encoding="latin-1")
    print(f"   Raw rows: {len(df):,}  |  Columns: {list(df.columns)}")

    # ── Drop rows with missing Rating ──────────────────────────────────────
    df = df.dropna(subset=["Rating", "Location_Type", "Location_Name"])
    df["Rating"] = pd.to_numeric(df["Rating"], errors="coerce")
    df = df.dropna(subset=["Rating"])
    df["Rating"] = df["Rating"].astype(int).clip(1, 5)

    # ── Feature engineering ────────────────────────────────────────────────
    df["review_length"] = df["Text"].fillna("").apply(len)
    df["title_length"]  = df["Title"].fillna("").apply(len)
    df["helpful_votes"] = pd.to_numeric(df["Helpful_Votes"], errors="coerce").fillna(0)
    df["user_contributions"] = pd.to_numeric(df["User_Contributions"], errors="coerce").fillna(1)

    # Encode Location_Type  →  numeric (for classification target)
    le_type = LabelEncoder()
    df["location_type_enc"] = le_type.fit_transform(df["Location_Type"].astype(str))

    # Encode Location_Name  →  numeric feature
    le_loc = LabelEncoder()
    df["location_enc"] = le_loc.fit_transform(df["Location_Name"].astype(str))

    print(f"   After cleaning: {len(df):,} rows")
    print(f"   Rating distribution:\n{df['Rating'].value_counts().sort_index().to_string()}")
    print(f"   Location types: {df['Location_Type'].value_counts().to_dict()}")

    return df, le_type


def prepare_regression_data(df: pd.DataFrame):
    """
    Task: Predict Rating (1–5) from review features.
    Features: review_length, title_length, helpful_votes, user_contributions, location_enc
    Target:   Rating
    """
    features = ["review_length", "title_length", "helpful_votes",
                "user_contributions", "location_enc"]
    X = df[features].fillna(0)
    y = df["Rating"]
    return X, y, features


def prepare_classification_data(df: pd.DataFrame):
    """
    Task: Classify Location_Type (Beach / Attraction / Hotel / Restaurant …)
    from review features.
    Features: same as regression + Rating
    Target:   location_type_enc
    """
    features = ["review_length", "title_length", "helpful_votes",
                "user_contributions", "location_enc", "Rating"]
    X = df[features].fillna(0)
    y = df["location_type_enc"]
    return X, y, features


# ═══════════════════════════════════════════════════════════════════════════════
# 2.  REGRESSION — Predict Star Rating (1–5)
# ═══════════════════════════════════════════════════════════════════════════════

def train_regression_models(df: pd.DataFrame) -> dict:
    print("\n" + "═"*60)
    print("📈  TASK 1: REGRESSION — Predict Star Rating (1–5)")
    print("═"*60)

    X, y, features = prepare_regression_data(df)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )
    print(f"   Train: {len(X_train):,}  |  Test: {len(X_test):,}")

    scaler = StandardScaler()
    X_train_sc = scaler.fit_transform(X_train)
    X_test_sc  = scaler.transform(X_test)
    joblib.dump(scaler, MODELS / "regression_scaler.pkl")

    models = {
        "KNN":           KNeighborsRegressor(n_neighbors=5),
        "Random Forest": RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1),
        "SVM":           SVR(kernel="rbf", C=1.0, epsilon=0.2),
    }

    results = {}
    for name, model in models.items():
        print(f"\n   🔧 Training {name} ...")
        X_tr = X_train_sc if name in ("KNN", "SVM") else X_train
        X_te = X_test_sc  if name in ("KNN", "SVM") else X_test

        model.fit(X_tr, y_train)
        preds = model.predict(X_te)

        mse  = mean_squared_error(y_test, preds)
        rmse = np.sqrt(mse)
        mae  = mean_absolute_error(y_test, preds)
        r2   = r2_score(y_test, preds)

        results[name] = {"MSE": round(mse,4), "RMSE": round(rmse,4),
                         "MAE": round(mae,4),  "R²":   round(r2,4),
                         "preds": preds, "y_test": y_test}
        print(f"      MSE={mse:.4f}  RMSE={rmse:.4f}  MAE={mae:.4f}  R²={r2:.4f}")

        fname = name.lower().replace(" ", "_")
        joblib.dump(model, MODELS / f"regression_{fname}.pkl")
        print(f"      ✅ Saved → saved_models/regression_{fname}.pkl")

    return results


# ═══════════════════════════════════════════════════════════════════════════════
# 3.  CLASSIFICATION — Predict Location Type
# ═══════════════════════════════════════════════════════════════════════════════

def train_classification_models(df: pd.DataFrame, le_type: LabelEncoder) -> dict:
    print("\n" + "═"*60)
    print("🏷️   TASK 2: CLASSIFICATION — Predict Location Type")
    print("═"*60)

    X, y, features = prepare_classification_data(df)

    # Keep only classes with ≥ 10 samples (for meaningful evaluation)
    class_counts = y.value_counts()
    valid_classes = class_counts[class_counts >= 10].index
    mask = y.isin(valid_classes)
    X, y = X[mask], y[mask]
    print(f"   Classes kept (≥10 samples): {len(valid_classes)}")
    print(f"   After filter: {len(X):,} rows")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    print(f"   Train: {len(X_train):,}  |  Test: {len(X_test):,}")

    scaler = StandardScaler()
    X_train_sc = scaler.fit_transform(X_train)
    X_test_sc  = scaler.transform(X_test)
    joblib.dump(scaler, MODELS / "classification_scaler.pkl")

    models = {
        "KNN":           KNeighborsClassifier(n_neighbors=5),
        "Random Forest": RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1),
        "SVM":           SVC(kernel="rbf", C=1.0, probability=True, random_state=42),
    }

    results = {}
    for name, model in models.items():
        print(f"\n   🔧 Training {name} ...")
        X_tr = X_train_sc if name in ("KNN", "SVM") else X_train
        X_te = X_test_sc  if name in ("KNN", "SVM") else X_test

        model.fit(X_tr, y_train)
        preds = model.predict(X_te)

        acc  = accuracy_score(y_test, preds)
        prec = precision_score(y_test, preds, average="weighted", zero_division=0)
        rec  = recall_score(y_test, preds, average="weighted", zero_division=0)
        f1   = f1_score(y_test, preds, average="weighted", zero_division=0)
        cm   = confusion_matrix(y_test, preds)

        results[name] = {
            "Accuracy": round(acc,4), "Precision": round(prec,4),
            "Recall":   round(rec,4), "F1":        round(f1,4),
            "preds": preds, "y_test": y_test, "cm": cm,
        }
        print(f"      Accuracy={acc:.4f}  Precision={prec:.4f}  Recall={rec:.4f}  F1={f1:.4f}")

        fname = name.lower().replace(" ", "_")
        joblib.dump(model, MODELS / f"classification_{fname}.pkl")
        print(f"      ✅ Saved → saved_models/classification_{fname}.pkl")

    # Save label encoder
    joblib.dump(le_type, MODELS / "label_encoder_location_type.pkl")

    return results, le_type, y_test, {n: r["preds"] for n, r in results.items()}


# ═══════════════════════════════════════════════════════════════════════════════
# 4.  GENERATE ALL GRAPHS
# ═══════════════════════════════════════════════════════════════════════════════

def plot_regression_metrics(reg_results: dict):
    """Bar chart: MSE, RMSE, MAE, R² for all three models."""
    model_names = list(reg_results.keys())
    metrics     = ["MSE", "RMSE", "MAE", "R²"]
    colors      = [PALETTE[n] for n in model_names]

    fig, axes = plt.subplots(1, 4, figsize=(16, 5))
    fig.suptitle("Regression Performance: Rating Prediction (1–5)\nKNN vs Random Forest vs SVM",
                 fontsize=14, fontweight="bold", y=1.02)

    for ax, metric in zip(axes, metrics):
        vals = [reg_results[n][metric] for n in model_names]
        bars = ax.bar(model_names, vals, color=colors, edgecolor="black", width=0.5)
        ax.set_title(metric, fontsize=13, fontweight="bold")
        ax.set_ylabel(metric)
        ax.set_ylim(0, max(vals) * 1.3 if max(vals) > 0 else 1)
        for bar, val in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max(vals)*0.02,
                    f"{val:.4f}", ha="center", va="bottom", fontsize=10, fontweight="bold")
        ax.tick_params(axis="x", labelsize=9)

    plt.tight_layout()
    path = GRAPHS / "regression_metrics_comparison.png"
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"\n   📊 Saved: {path}")


def plot_classification_metrics(clf_results: dict):
    """Grouped bar chart: Accuracy, Precision, Recall, F1 for all models."""
    model_names = list(clf_results.keys())
    metrics     = ["Accuracy", "Precision", "Recall", "F1"]
    x           = np.arange(len(metrics))
    width       = 0.25

    fig, ax = plt.subplots(figsize=(12, 6))
    for i, name in enumerate(model_names):
        vals = [clf_results[name][m] for m in metrics]
        bars = ax.bar(x + i*width - width, vals, width,
                      label=name, color=PALETTE[name], edgecolor="black")
        for bar, val in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.005,
                    f"{val:.2f}", ha="center", va="bottom", fontsize=8, fontweight="bold")

    ax.set_title("Classification Performance: Location Type Prediction\nKNN vs Random Forest vs SVM",
                 fontsize=14, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(metrics, fontsize=12)
    ax.set_ylabel("Score (0–1)")
    ax.set_ylim(0, 1.15)
    ax.legend(fontsize=11)
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()
    path = GRAPHS / "classification_metrics_comparison.png"
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"   📊 Saved: {path}")


def plot_confusion_matrices(clf_results: dict, le_type: LabelEncoder):
    """One confusion matrix per model."""
    n = len(clf_results)
    fig, axes = plt.subplots(1, n, figsize=(7*n, 6))
    if n == 1:
        axes = [axes]

    fig.suptitle("Confusion Matrices — Location Type Classification",
                 fontsize=14, fontweight="bold")

    for ax, (name, res) in zip(axes, clf_results.items()):
        cm = res["cm"]
        # Try to get label names
        try:
            unique_classes = np.unique(np.concatenate([res["y_test"], res["preds"]]))
            labels = le_type.inverse_transform(unique_classes)
        except Exception:
            labels = [str(c) for c in np.unique(res["y_test"])]

        sns.heatmap(cm, annot=True, fmt="d", cmap="Blues", ax=ax,
                    xticklabels=labels, yticklabels=labels,
                    cbar=False, linewidths=0.5)
        ax.set_title(f"{name}", fontsize=13, fontweight="bold",
                     color=PALETTE[name])
        ax.set_xlabel("Predicted", fontsize=10)
        ax.set_ylabel("Actual",    fontsize=10)
        ax.tick_params(axis="x", rotation=45, labelsize=8)
        ax.tick_params(axis="y", rotation=0,  labelsize=8)

    plt.tight_layout()
    path = GRAPHS / "confusion_matrices.png"
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"   📊 Saved: {path}")


def plot_rating_distribution(df: pd.DataFrame):
    """Bar chart showing distribution of ratings in real data."""
    fig, ax = plt.subplots(figsize=(8, 5))
    counts = df["Rating"].value_counts().sort_index()
    bars   = ax.bar(counts.index.astype(str), counts.values,
                    color=["#d73027","#fc8d59","#fee08b","#91bfdb","#4575b4"],
                    edgecolor="black")
    for bar, val in zip(bars, counts.values):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 10,
                f"{val:,}", ha="center", va="bottom", fontsize=11, fontweight="bold")
    ax.set_title("Real TripAdvisor Review Rating Distribution\n(Reviews.csv — Sri Lanka Locations)",
                 fontsize=13, fontweight="bold")
    ax.set_xlabel("Star Rating", fontsize=12)
    ax.set_ylabel("Number of Reviews", fontsize=12)
    ax.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    path = GRAPHS / "rating_distribution.png"
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"   📊 Saved: {path}")


def plot_mse_comparison(reg_results: dict):
    """Horizontal bar chart — easy to compare MSE."""
    model_names = list(reg_results.keys())
    mse_vals    = [reg_results[n]["MSE"] for n in model_names]
    colors      = [PALETTE[n] for n in model_names]

    fig, ax = plt.subplots(figsize=(8, 4))
    bars = ax.barh(model_names, mse_vals, color=colors, edgecolor="black")
    for bar, val in zip(bars, mse_vals):
        ax.text(val + max(mse_vals)*0.01, bar.get_y() + bar.get_height()/2,
                f"{val:.4f}", va="center", fontsize=11, fontweight="bold")
    ax.set_xlabel("Mean Squared Error (lower is better)", fontsize=11)
    ax.set_title("MSE Comparison — Rating Prediction\nKNN vs Random Forest vs SVM",
                 fontsize=13, fontweight="bold")
    ax.invert_yaxis()
    plt.tight_layout()
    path = GRAPHS / "mse_comparison.png"
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"   📊 Saved: {path}")


def plot_actual_vs_predicted(reg_results: dict):
    """Scatter plot of actual vs predicted ratings for each model."""
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    fig.suptitle("Actual vs Predicted Star Rating\n(Regression — Test Set)",
                 fontsize=14, fontweight="bold")

    for ax, (name, res) in zip(axes, reg_results.items()):
        y_test = np.array(res["y_test"])
        preds  = np.array(res["preds"])
        # Add small jitter for visibility
        jitter = np.random.uniform(-0.15, 0.15, len(y_test))
        ax.scatter(y_test + jitter, preds, alpha=0.3, s=10, color=PALETTE[name])
        ax.plot([1, 5], [1, 5], "r--", lw=2, label="Perfect prediction")
        ax.set_xlim(0.5, 5.5)
        ax.set_ylim(0.5, 5.5)
        ax.set_title(f"{name}\nMSE={res['MSE']}  R²={res['R²']}",
                     fontsize=11, fontweight="bold", color=PALETTE[name])
        ax.set_xlabel("Actual Rating",    fontsize=10)
        ax.set_ylabel("Predicted Rating", fontsize=10)
        ax.legend(fontsize=8)
        ax.grid(alpha=0.3)

    plt.tight_layout()
    path = GRAPHS / "actual_vs_predicted.png"
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"   📊 Saved: {path}")


def plot_feature_importance(df: pd.DataFrame):
    """Random Forest feature importance for regression."""
    X, y, features = prepare_regression_data(df)
    rf = joblib.load(MODELS / "regression_random_forest.pkl")
    importances = rf.feature_importances_

    fig, ax = plt.subplots(figsize=(8, 5))
    sorted_idx = np.argsort(importances)
    colors = plt.cm.RdYlGn(np.linspace(0.3, 0.9, len(features)))
    bars = ax.barh([features[i] for i in sorted_idx],
                   importances[sorted_idx], color=colors, edgecolor="black")
    for bar, val in zip(bars, importances[sorted_idx]):
        ax.text(val + 0.001, bar.get_y() + bar.get_height()/2,
                f"{val:.3f}", va="center", fontsize=10, fontweight="bold")
    ax.set_xlabel("Feature Importance", fontsize=11)
    ax.set_title("Random Forest — Feature Importance\n(Rating Prediction Task)",
                 fontsize=13, fontweight="bold")
    plt.tight_layout()
    path = GRAPHS / "feature_importance.png"
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"   📊 Saved: {path}")


def plot_knn_k_selection(df: pd.DataFrame):
    """
    KNN Elbow curve — shows the best K value.
    Demonstrates that we know the KNN process well.
    """
    X, y, _ = prepare_regression_data(df)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )
    scaler = StandardScaler()
    X_train_sc = scaler.fit_transform(X_train)
    X_test_sc  = scaler.transform(X_test)

    k_range = range(1, 21)
    mse_scores = []
    for k in k_range:
        knn = KNeighborsRegressor(n_neighbors=k)
        knn.fit(X_train_sc, y_train)
        preds = knn.predict(X_test_sc)
        mse_scores.append(mean_squared_error(y_test, preds))

    best_k   = k_range[np.argmin(mse_scores)]
    best_mse = min(mse_scores)

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(list(k_range), mse_scores, "o-", color="#4C72B0", lw=2, markersize=6)
    ax.axvline(x=best_k, color="red", linestyle="--", lw=2,
               label=f"Best K={best_k}  (MSE={best_mse:.4f})")
    ax.scatter([best_k], [best_mse], s=150, color="red", zorder=5)
    ax.set_xlabel("K (Number of Neighbors)", fontsize=12)
    ax.set_ylabel("Mean Squared Error", fontsize=12)
    ax.set_title("KNN Elbow Curve — Selecting Optimal K\n(Rating Prediction Task)",
                 fontsize=13, fontweight="bold")
    ax.legend(fontsize=11)
    ax.grid(alpha=0.3)
    plt.tight_layout()
    path = GRAPHS / "knn_elbow_curve.png"
    plt.savefig(path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"   📊 Saved: {path}  (Best K={best_k})")
    return best_k


def print_summary_table(reg_results: dict, clf_results: dict):
    print("\n" + "═"*60)
    print("📋  FINAL MODEL COMPARISON SUMMARY")
    print("═"*60)

    print("\n  REGRESSION — Rating Prediction (MSE / RMSE / MAE / R²)")
    print(f"  {'Model':<18} {'MSE':>8} {'RMSE':>8} {'MAE':>8} {'R²':>8}")
    print(f"  {'-'*52}")
    for name, r in reg_results.items():
        print(f"  {name:<18} {r['MSE']:>8} {r['RMSE']:>8} {r['MAE']:>8} {r['R²']:>8}")

    print("\n  CLASSIFICATION — Location Type (Accuracy / Precision / Recall / F1)")
    print(f"  {'Model':<18} {'Acc':>8} {'Prec':>8} {'Rec':>8} {'F1':>8}")
    print(f"  {'-'*52}")
    for name, r in clf_results.items():
        print(f"  {name:<18} {r['Accuracy']:>8} {r['Precision']:>8} {r['Recall']:>8} {r['F1']:>8}")
    print()


# ═══════════════════════════════════════════════════════════════════════════════
# 5.  MAIN
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    print("🚀  TRAVEMLE — ML Model Training")
    print("     KNN  |  Random Forest  |  SVM")
    print("     Real data: Reviews.csv (TripAdvisor)")

    df, le_type = load_reviews_data()

    # ── Regression ──────────────────────────────────────────────────────────
    reg_results = train_regression_models(df)

    # ── Classification ──────────────────────────────────────────────────────
    clf_results, le_type, y_test, all_preds = train_classification_models(df, le_type)

    # ── Graphs ──────────────────────────────────────────────────────────────
    print("\n" + "═"*60)
    print("🎨  GENERATING PERFORMANCE GRAPHS ...")
    print("═"*60)
    plot_rating_distribution(df)
    plot_regression_metrics(reg_results)
    plot_mse_comparison(reg_results)
    plot_actual_vs_predicted(reg_results)
    plot_classification_metrics(clf_results)
    plot_confusion_matrices(clf_results, le_type)
    plot_feature_importance(df)
    plot_knn_k_selection(df)

    # ── Summary ─────────────────────────────────────────────────────────────
    print_summary_table(reg_results, clf_results)

    print("✅  All models saved to:  saved_models/")
    print("✅  All graphs saved to:  saved_models/graphs/")
    print("\nGraph files:")
    for f in sorted(GRAPHS.glob("*.png")):
        print(f"   📊 {f.name}")


if __name__ == "__main__":
    main()
