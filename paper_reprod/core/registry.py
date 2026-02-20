"""Registry for paper reproductions.

Keeps track of all available reproductions and provides lookup/discovery.
"""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

from paper_reprod.core.config import ReproductionConfig


class ReproductionRegistry:
    """Discovers and manages registered reproductions."""

    def __init__(self, reproductions_dir: str | Path | None = None) -> None:
        self._entries: dict[str, ReproductionConfig] = {}
        if reproductions_dir is not None:
            self.scan_directory(reproductions_dir)

    def scan_directory(self, directory: str | Path) -> None:
        """Scan a directory tree for reproduction.yaml files."""
        directory = Path(directory)
        if not directory.is_dir():
            return
        for config_path in sorted(directory.rglob("reproduction.yaml")):
            name = config_path.parent.name
            config = ReproductionConfig.from_yaml(config_path)
            self._entries[name] = config

    def register(self, name: str, config: ReproductionConfig) -> None:
        """Manually register a reproduction."""
        self._entries[name] = config

    def get(self, name: str) -> ReproductionConfig:
        """Retrieve a reproduction config by name."""
        if name not in self._entries:
            available = ", ".join(sorted(self._entries.keys())) or "(none)"
            raise KeyError(
                f"Reproduction '{name}' not found. Available: {available}"
            )
        return self._entries[name]

    def list_all(self) -> list[str]:
        """Return names of all registered reproductions."""
        return sorted(self._entries.keys())

    def summary(self) -> list[dict[str, Any]]:
        """Return a summary of all registered reproductions."""
        results = []
        for name in self.list_all():
            cfg = self._entries[name]
            results.append(
                {
                    "name": name,
                    "title": cfg.paper.title,
                    "authors": cfg.paper.authors,
                    "year": cfg.paper.year,
                    "arxiv_id": cfg.paper.arxiv_id,
                    "steps": len(cfg.steps),
                    "expected_metrics": len(cfg.expected_metrics),
                }
            )
        return results
