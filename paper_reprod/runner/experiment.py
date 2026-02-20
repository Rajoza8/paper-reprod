"""Experiment runner with logging, seed management, and metrics tracking."""

from __future__ import annotations

import json
import logging
import os
import random
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Generator

logger = logging.getLogger(__name__)


def set_seed(seed: int) -> None:
    """Set random seeds for reproducibility across common libraries."""
    random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)

    try:
        import numpy as np
        np.random.seed(seed)
    except ImportError:
        pass

    try:
        import torch
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    except ImportError:
        pass

    try:
        import tensorflow as tf
        tf.random.set_seed(seed)
    except ImportError:
        pass


class MetricsTracker:
    """Tracks metrics over the course of an experiment."""

    def __init__(self) -> None:
        self._history: dict[str, list[dict[str, Any]]] = {}
        self._current: dict[str, float] = {}

    def log(self, name: str, value: float, step: int | None = None) -> None:
        """Log a metric value."""
        entry: dict[str, Any] = {"value": value, "timestamp": time.time()}
        if step is not None:
            entry["step"] = step
        self._history.setdefault(name, []).append(entry)
        self._current[name] = value
        logger.info("METRIC %s %s (step=%s)", name, value, step)

    def get_latest(self, name: str) -> float | None:
        """Get the latest value for a metric."""
        return self._current.get(name)

    def get_history(self, name: str) -> list[dict[str, Any]]:
        """Get the full history for a metric."""
        return self._history.get(name, [])

    def get_all_latest(self) -> dict[str, float]:
        """Get the latest values for all metrics."""
        return dict(self._current)

    def save(self, path: str | Path) -> None:
        """Save all metrics to a JSON file."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(
                {"latest": self._current, "history": self._history},
                f,
                indent=2,
                default=str,
            )
        logger.info("Metrics saved to %s", path)


class Experiment:
    """Manages a single experiment run with seed, logging, and metrics."""

    def __init__(
        self,
        name: str,
        output_dir: str | Path,
        seed: int = 42,
    ) -> None:
        self.name = name
        self.output_dir = Path(output_dir) / name
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.seed = seed
        self.metrics = MetricsTracker()
        self._start_time: float | None = None
        self._log_file = self.output_dir / "experiment.log"

        # Set up file logging
        file_handler = logging.FileHandler(self._log_file)
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
        logging.getLogger().addHandler(file_handler)

    def start(self) -> None:
        """Start the experiment: set seed, record start time."""
        logger.info("Starting experiment: %s", self.name)
        set_seed(self.seed)
        self._start_time = time.time()

        # Save experiment metadata
        meta = {
            "name": self.name,
            "seed": self.seed,
            "start_time": self._start_time,
            "output_dir": str(self.output_dir),
        }
        with open(self.output_dir / "metadata.json", "w") as f:
            json.dump(meta, f, indent=2)

    def finish(self) -> dict[str, Any]:
        """Finish the experiment, save metrics, return summary."""
        duration = time.time() - (self._start_time or time.time())
        logger.info("Experiment '%s' finished in %.2fs", self.name, duration)

        self.metrics.save(self.output_dir / "metrics.json")

        summary = {
            "name": self.name,
            "duration_seconds": duration,
            "metrics": self.metrics.get_all_latest(),
        }
        with open(self.output_dir / "summary.json", "w") as f:
            json.dump(summary, f, indent=2)

        return summary

    @contextmanager
    def run(self) -> Generator[Experiment, None, None]:
        """Context manager that handles start/finish automatically."""
        self.start()
        try:
            yield self
        finally:
            self.finish()

    def save_artifact(self, name: str, data: Any, fmt: str = "json") -> Path:
        """Save an artifact (dict/list as JSON, or raw text)."""
        if fmt == "json":
            path = self.output_dir / f"{name}.json"
            with open(path, "w") as f:
                json.dump(data, f, indent=2, default=str)
        else:
            path = self.output_dir / name
            with open(path, "w") as f:
                f.write(str(data))
        logger.info("Saved artifact: %s", path)
        return path
