"""
=============================================================
TRAVEMLE - Simple Single Model Training: Random Forest
=============================================================
This is a standalone, beginner-friendly script to train ONE 
Machine Learning Model (Random Forest) on the TripAdvisor dataset.

Steps:
1. Load dataset (Reviews.csv)
2. Feature engineering & encoding
3. Train/Test split (80% train, 20% test)
4. Train Random Forest Classifier
5. Evaluate: Accuracy, Precision, Recall, F1-Score
6. Plot and save Confusion Matrix graph
7. Save trained model to disk (.pkl)
=============================================================
"""

import os
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
os.environ["MPLCONFIGDIR"] = str(Path.home() / "AppData" / "Local" / "Temp" / "matplotlib")

import pandas as pd
import numpy as np
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix

# Directories
BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "Reviews.csv"
SAVE_DIR = BASE_DIR / "saved_models"
SAVE_DIR.mkdir(exist_ok=True)

print("="*60)
print("🚀 STEP 1: Loading Dataset...")
print("="*60)
try:
    df = pd.read_csv(DATA_PATH, encoding="utf-8")
except UnicodeDecodeError:
    df = pd.read_csv(DATA_PATH, encoding="latin-1")

print(f"Dataset Loaded Successfully! Total Rows: {len(df):,}")

# Data Cleaning
df = df.dropna(subset=["Rating", "Location_Type", "Location_Name"])
df["Rating"] = pd.to_numeric(df["Rating"], errors="coerce").fillna(4)

print("\n" + "="*60)
print("⚙️ STEP 2: Feature Engineering & Preprocessing...")
print("="*60)

# Create input features
df["review_length"] = df["Text"].fillna("").apply(len)
df["title_length"] = df["Title"].fillna("").apply(len)
df["helpful_votes"] = pd.to_numeric(df["Helpful_Votes"], errors="coerce").fillna(0)
df["user_contributions"] = pd.to_numeric(df["User_Contributions"], errors="coerce").fillna(1)

# Encode Location Name & Location Type
le_loc = LabelEncoder()
df["location_enc"] = le_loc.fit_transform(df["Location_Name"].astype(str))

le_target = LabelEncoder()
df["target_category"] = le_target.fit_transform(df["Location_Type"].astype(str))

# Keep categories with >= 10 reviews
valid_classes = df["target_category"].value_counts()[lambda x: x >= 10].index
df = df[df["target_category"].isin(valid_classes)]

feature_columns = ["review_length", "title_length", "helpful_votes", "user_contributions", "location_enc", "Rating"]
X = df[feature_columns]
y = df["target_category"]

print(f"Features (Inputs): {feature_columns}")
print(f"Target (Output): Location Category ({len(valid_classes)} unique categories)")

print("\n" + "="*60)
print("✂️ STEP 3: Train / Test Split (80% Train, 20% Test)...")
print("="*60)
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.20, random_state=42, stratify=y
)
print(f"Training Samples: {len(X_train):,} (80%)")
print(f"Testing Samples:  {len(X_test):,} (20%) [Unseen data]")

print("\n" + "="*60)
print("🧠 STEP 4: Training Random Forest Model...")
print("="*60)
# Create and train Random Forest model with 100 decision trees
model = RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=-1)
model.fit(X_train, y_train)
print("✅ Model Training Complete!")

print("\n" + "="*60)
print("📊 STEP 5: Model Evaluation on Unseen Test Data...")
print("="*60)
y_pred = model.predict(X_test)

accuracy = accuracy_score(y_test, y_pred)
precision = precision_score(y_test, y_pred, average="weighted", zero_division=0)
recall = recall_score(y_test, y_pred, average="weighted", zero_division=0)
f1 = f1_score(y_test, y_pred, average="weighted", zero_division=0)

print(f"  🎯 Accuracy  : {accuracy * 100:.2f}%")
print(f"  🎯 Precision : {precision:.4f}")
print(f"  🎯 Recall    : {recall:.4f}")
print(f"  🎯 F1-Score  : {f1:.4f}")

print("\n" + "="*60)
print("📈 STEP 6: Generating & Saving Confusion Matrix Graph...")
print("="*60)
cm = confusion_matrix(y_test, y_pred)
labels = le_target.inverse_transform(np.unique(y_test))

plt.figure(figsize=(10, 8))
sns.heatmap(cm, annot=True, fmt="d", cmap="Blues",
            xticklabels=labels, yticklabels=labels)
plt.title(f"Random Forest Confusion Matrix\nAccuracy: {accuracy*100:.2f}% | F1-Score: {f1:.4f}", fontsize=13, fontweight="bold")
plt.xlabel("Predicted Category", fontsize=11)
plt.ylabel("Actual Category", fontsize=11)
plt.xticks(rotation=45, ha="right", fontsize=9)
plt.yticks(rotation=0, fontsize=9)
plt.tight_layout()

cm_path = SAVE_DIR / "random_forest_confusion_matrix.png"
plt.savefig(cm_path, dpi=200)
plt.close()
print(f"✅ Graph Saved at: {cm_path}")

print("\n" + "="*60)
print("💾 STEP 7: Saving the Trained Model File...")
print("="*60)
model_path = SAVE_DIR / "trained_random_forest.pkl"
joblib.dump(model, model_path)
print(f"✅ Model File Saved at: {model_path}")

print("\n" + "="*60)
print("🎉 ALL DONE! You can now show this output to your supervisor!")
print("="*60)
