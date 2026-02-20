"""Tests for the configuration system."""

from paper_reprod.core.config import ReproductionConfig


def test_from_dict_minimal():
    data = {
        "paper": {"title": "Test Paper"},
    }
    config = ReproductionConfig.from_dict(data)
    assert config.paper.title == "Test Paper"
    assert config.paper.authors == []
    assert config.steps == []
    assert config.expected_metrics == []


def test_from_dict_full():
    data = {
        "paper": {
            "title": "Test Paper",
            "authors": ["Alice", "Bob"],
            "year": 2024,
            "arxiv_id": "2401.00001",
        },
        "environment": {
            "python_version": "3.10",
            "pip_packages": ["numpy", "torch"],
        },
        "datasets": [
            {"name": "test_data", "source": "local", "path": "data/"},
        ],
        "training": {
            "epochs": 10,
            "batch_size": 64,
            "learning_rate": 0.001,
            "seed": 123,
        },
        "steps": [
            {"name": "train", "type": "function", "function": "train:run"},
            {"name": "eval", "type": "function", "function": "train:eval", "depends_on": ["train"]},
        ],
        "expected_metrics": [
            {"name": "accuracy", "expected": 0.95, "tolerance": 0.05},
        ],
    }
    config = ReproductionConfig.from_dict(data)
    assert config.paper.year == 2024
    assert len(config.steps) == 2
    assert config.steps[1].depends_on == ["train"]
    assert config.expected_metrics[0].name == "accuracy"
    assert config.training.seed == 123


def test_round_trip_dict():
    data = {
        "paper": {"title": "Round Trip"},
        "training": {"epochs": 5, "seed": 42},
    }
    config = ReproductionConfig.from_dict(data)
    d = config.to_dict()
    assert d["paper"]["title"] == "Round Trip"
    assert d["training"]["epochs"] == 5
