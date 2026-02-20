"""Example reproduction: Ordinary Least Squares Linear Regression.

This is a simple, self-contained example showing how to structure a
reproduction.  Each step is a function that receives keyword arguments
from the pipeline (including `output_dir` and `config`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

# Module-level state shared between steps within the same process
_state: dict[str, Any] = {}


def generate_data(
    n_samples: int = 200,
    noise_std: float = 0.5,
    output_dir: str = "outputs",
    **kwargs: Any,
) -> dict[str, float]:
    """Generate a synthetic linear dataset."""
    rng = np.random.RandomState(42)

    X = rng.uniform(-5, 5, size=(int(n_samples), 1))
    true_slope = 2.5
    true_intercept = 1.0
    y = true_slope * X.squeeze() + true_intercept + rng.normal(0, float(noise_std), int(n_samples))

    _state["X"] = X
    _state["y"] = y

    # Save raw data
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    np.savez(out / "data.npz", X=X, y=y)

    return {"n_samples": int(n_samples), "n_features": 1}


def train_model(
    output_dir: str = "outputs",
    **kwargs: Any,
) -> dict[str, float]:
    """Fit an OLS linear regression model."""
    from sklearn.linear_model import LinearRegression

    X = _state["X"]
    y = _state["y"]

    model = LinearRegression()
    model.fit(X, y)

    _state["model"] = model

    coef = float(model.coef_[0])
    intercept = float(model.intercept_)

    # Save model params
    out = Path(output_dir)
    with open(out / "model_params.json", "w") as f:
        json.dump({"coef": coef, "intercept": intercept}, f, indent=2)

    return {"coef": coef, "intercept": intercept}


def evaluate_model(
    output_dir: str = "outputs",
    **kwargs: Any,
) -> dict[str, float]:
    """Evaluate the trained model and report metrics."""
    from sklearn.metrics import mean_squared_error, r2_score

    X = _state["X"]
    y = _state["y"]
    model = _state["model"]

    y_pred = model.predict(X)
    r2 = float(r2_score(y, y_pred))
    mse = float(mean_squared_error(y, y_pred))

    metrics = {"r2_score": r2, "mse": mse}

    out = Path(output_dir)
    with open(out / "eval_metrics.json", "w") as f:
        json.dump(metrics, f, indent=2)

    # Print metrics in the METRIC format for script-based steps
    print(f"METRIC r2_score {r2}")
    print(f"METRIC mse {mse}")

    return metrics
