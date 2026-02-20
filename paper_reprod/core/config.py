"""Configuration management for paper reproductions.

Each reproduction is defined by a YAML config file (reproduction.yaml) that
specifies everything needed: paper metadata, dependencies, datasets,
hyperparameters, training steps, and expected results.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass
class PaperMeta:
    """Metadata about the paper being reproduced."""

    title: str
    authors: list[str] = field(default_factory=list)
    year: int | None = None
    arxiv_id: str | None = None
    url: str | None = None
    venue: str | None = None
    abstract: str | None = None


@dataclass
class DatasetConfig:
    """Configuration for a dataset used in reproduction."""

    name: str
    source: str  # "huggingface", "url", "torchvision", "local"
    path: str | None = None  # HF dataset name, URL, or local path
    subset: str | None = None
    split: str | None = None
    preprocessing: dict[str, Any] = field(default_factory=dict)


@dataclass
class EnvironmentConfig:
    """Environment/dependency configuration."""

    python_version: str = "3.10"
    pip_packages: list[str] = field(default_factory=list)
    system_packages: list[str] = field(default_factory=list)
    env_vars: dict[str, str] = field(default_factory=dict)
    gpu_required: bool = False


@dataclass
class TrainingConfig:
    """Training hyperparameters and settings."""

    epochs: int = 1
    batch_size: int = 32
    learning_rate: float = 0.001
    optimizer: str = "adam"
    scheduler: str | None = None
    seed: int = 42
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class MetricExpectation:
    """An expected metric value from the paper."""

    name: str
    expected: float
    tolerance: float = 0.05  # 5% relative tolerance by default
    higher_is_better: bool = True


@dataclass
class StepConfig:
    """A single step in the reproduction pipeline."""

    name: str
    type: str  # "script", "function", "notebook"
    path: str | None = None  # path to script/notebook
    function: str | None = None  # module:function for callable steps
    args: dict[str, Any] = field(default_factory=dict)
    depends_on: list[str] = field(default_factory=list)


@dataclass
class ReproductionConfig:
    """Top-level configuration for a paper reproduction."""

    paper: PaperMeta
    environment: EnvironmentConfig = field(default_factory=EnvironmentConfig)
    datasets: list[DatasetConfig] = field(default_factory=list)
    training: TrainingConfig = field(default_factory=TrainingConfig)
    steps: list[StepConfig] = field(default_factory=list)
    expected_metrics: list[MetricExpectation] = field(default_factory=list)
    output_dir: str = "outputs"

    @classmethod
    def from_yaml(cls, path: str | Path) -> ReproductionConfig:
        """Load a reproduction config from a YAML file."""
        path = Path(path)
        with open(path) as f:
            raw = yaml.safe_load(f)
        return cls.from_dict(raw)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ReproductionConfig:
        """Build a ReproductionConfig from a plain dictionary."""
        paper = PaperMeta(**data.get("paper", {}))

        env_data = data.get("environment", {})
        environment = EnvironmentConfig(**env_data)

        datasets = [DatasetConfig(**d) for d in data.get("datasets", [])]

        training = TrainingConfig(**data.get("training", {}))

        steps = [StepConfig(**s) for s in data.get("steps", [])]

        expected_metrics = [
            MetricExpectation(**m) for m in data.get("expected_metrics", [])
        ]

        return cls(
            paper=paper,
            environment=environment,
            datasets=datasets,
            training=training,
            steps=steps,
            expected_metrics=expected_metrics,
            output_dir=data.get("output_dir", "outputs"),
        )

    def to_dict(self) -> dict[str, Any]:
        """Serialize the config back to a plain dictionary."""
        import dataclasses

        def _to_dict(obj: Any) -> Any:
            if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
                return {k: _to_dict(v) for k, v in dataclasses.asdict(obj).items()}
            if isinstance(obj, list):
                return [_to_dict(i) for i in obj]
            return obj

        return _to_dict(self)

    def to_yaml(self, path: str | Path) -> None:
        """Write the config to a YAML file."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            yaml.dump(self.to_dict(), f, default_flow_style=False, sort_keys=False)
