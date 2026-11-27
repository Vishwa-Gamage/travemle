"""
TRAVEMLE — Trained ML Model Recommender
=========================================
Uses the saved KNN / Random Forest / SVM models to predict:
  1. Rating score for a user's potential trip (Regression)
  2. Location type classification (Classification)

Integrates with the existing recommendation pipeline as an enhancement layer.

Usage from Django views:
    from app.recommenders.ml_model_recommender import MLModelRecommender
    rec = MLModelRecommender()
    prediction = rec.predict_rating(review_length=200, helpful_votes=3,
                                     user_contributions=10, location_name="Ella")
"""

from pathlib import Path
import numpy as np
import joblib
import warnings
warnings.filterwarnings("ignore")

ROOT   = Path(__file__).resolve().parents[2]
MODELS = ROOT / "saved_models"


class MLModelRecommender:
    """
    Wraps the three trained ML models (KNN, Random Forest, SVM).
    Falls back gracefully if model files have not been trained yet.
    """

    MODELS_AVAILABLE = {
        "regression": {
            "KNN":           "regression_knn.pkl",
            "Random Forest": "regression_random_forest.pkl",
            "SVM":           "regression_svm.pkl",
        },
        "classification": {
            "KNN":           "classification_knn.pkl",
            "Random Forest": "classification_random_forest.pkl",
            "SVM":           "classification_svm.pkl",
        },
    }

    # Location name → integer encoding (must match training LabelEncoder)
    # This is auto-populated from the saved encoder if available.
    _KNOWN_LOCATIONS: dict = {}

    def __init__(self, preferred_model: str = "Random Forest"):
        """
        Args:
            preferred_model: "KNN" | "Random Forest" | "SVM"
        """
        self.preferred_model = preferred_model
        self._reg_models  = {}
        self._clf_models  = {}
        self._reg_scaler  = None
        self._clf_scaler  = None
        self._le_type     = None
        self._loaded      = False
        self._load_models()

    def _load_models(self):
        """Load all saved model files."""
        try:
            # Regression
            reg_scaler_path = MODELS / "regression_scaler.pkl"
            if reg_scaler_path.exists():
                self._reg_scaler = joblib.load(reg_scaler_path)
            for name, fname in self.MODELS_AVAILABLE["regression"].items():
                path = MODELS / fname
                if path.exists():
                    self._reg_models[name] = joblib.load(path)

            # Classification
            clf_scaler_path = MODELS / "classification_scaler.pkl"
            if clf_scaler_path.exists():
                self._clf_scaler = joblib.load(clf_scaler_path)
            for name, fname in self.MODELS_AVAILABLE["classification"].items():
                path = MODELS / fname
                if path.exists():
                    self._clf_models[name] = joblib.load(path)

            # Label encoder
            le_path = MODELS / "label_encoder_location_type.pkl"
            if le_path.exists():
                self._le_type = joblib.load(le_path)

            self._loaded = bool(self._reg_models)
            if self._loaded:
                print(f"✅ MLModelRecommender: Loaded {len(self._reg_models)} regression "
                      f"+ {len(self._clf_models)} classification models.")
            else:
                print("⚠️  MLModelRecommender: No trained models found. "
                      "Run scripts/train_ml_models.py first.")
        except Exception as exc:
            print(f"⚠️  MLModelRecommender load error: {exc}")

    # ──────────────────────────────────────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────────────────────────────────────

    def predict_rating(
        self,
        review_length:      int   = 100,
        title_length:       int   = 20,
        helpful_votes:      int   = 0,
        user_contributions: int   = 5,
        location_name:      str   = "",
        model_name:         str | None = None,
    ) -> dict:
        """
        Predict the expected star rating (1–5) for a destination.

        Returns dict with predictions from all three models + comparison.
        """
        if not self._loaded or not self._reg_models:
            return {"error": "Models not trained. Run scripts/train_ml_models.py"}

        location_enc = self._encode_location(location_name)
        raw_features = np.array([[
            review_length, title_length, helpful_votes,
            user_contributions, location_enc
        ]], dtype=float)

        results = {}
        for name, model in self._reg_models.items():
            X = self._reg_scaler.transform(raw_features) if name in ("KNN", "SVM") and self._reg_scaler else raw_features
            pred = float(np.clip(model.predict(X)[0], 1.0, 5.0))
            results[name] = round(pred, 2)

        chosen = model_name or self.preferred_model
        best_pred = results.get(chosen, list(results.values())[0])

        return {
            "task":              "Rating Prediction",
            "predicted_rating":  best_pred,
            "model_used":        chosen,
            "all_predictions":   results,
            "confidence_note":   "Prediction based on review-pattern features from real TripAdvisor data.",
        }

    def predict_location_type(
        self,
        review_length:      int  = 100,
        title_length:       int  = 20,
        helpful_votes:      int  = 0,
        user_contributions: int  = 5,
        location_name:      str  = "",
        rating:             float = 4.0,
        model_name:         str | None = None,
    ) -> dict:
        """
        Classify what type of location this likely is
        (Beaches / Attractions / Hotels / Restaurants …).
        """
        if not self._loaded or not self._clf_models:
            return {"error": "Models not trained. Run scripts/train_ml_models.py"}

        location_enc = self._encode_location(location_name)
        raw_features = np.array([[
            review_length, title_length, helpful_votes,
            user_contributions, location_enc, rating
        ]], dtype=float)

        results = {}
        for name, model in self._clf_models.items():
            X = self._clf_scaler.transform(raw_features) if name in ("KNN", "SVM") and self._clf_scaler else raw_features
            pred_class = int(model.predict(X)[0])
            label = self._decode_type(pred_class)
            results[name] = label

        chosen = model_name or self.preferred_model
        best   = results.get(chosen, list(results.values())[0])

        return {
            "task":            "Location Type Classification",
            "predicted_type":  best,
            "model_used":      chosen,
            "all_predictions": results,
        }

    def compare_all_models(self, **kwargs) -> dict:
        """Run both tasks with all models and return a full comparison dict."""
        reg = self.predict_rating(**{k: v for k, v in kwargs.items()
                                     if k in ("review_length","title_length",
                                               "helpful_votes","user_contributions",
                                               "location_name")})
        clf = self.predict_location_type(**kwargs)
        return {"regression": reg, "classification": clf}

    # ──────────────────────────────────────────────────────────────────────────
    # Helpers
    # ──────────────────────────────────────────────────────────────────────────

    def _encode_location(self, name: str) -> int:
        """Simple hash-based encoding when LabelEncoder mapping is unavailable."""
        if not name:
            return 0
        return abs(hash(name.lower().strip())) % 1000

    def _decode_type(self, class_int: int) -> str:
        if self._le_type is not None:
            try:
                return str(self._le_type.inverse_transform([class_int])[0])
            except Exception:
                pass
        return f"Type-{class_int}"

    @property
    def is_ready(self) -> bool:
        return self._loaded

    @property
    def available_models(self) -> list[str]:
        return list(self._reg_models.keys())


# ── Quick test when run directly ──────────────────────────────────────────────
if __name__ == "__main__":
    rec = MLModelRecommender()
    if rec.is_ready:
        result = rec.predict_rating(
            review_length=350, helpful_votes=5,
            user_contributions=20, location_name="Ella"
        )
        print("\nRating prediction for 'Ella':")
        for k, v in result.items():
            print(f"  {k}: {v}")

        result2 = rec.predict_location_type(
            review_length=200, rating=4.5, location_name="Mirissa"
        )
        print("\nType classification for 'Mirissa':")
        for k, v in result2.items():
            print(f"  {k}: {v}")
    else:
        print("Run scripts/train_ml_models.py first!")
