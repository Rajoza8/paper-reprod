"""Pipeline orchestrator — runs a full paper reproduction end-to-end."""

from __future__ import annotations

import importlib
import json
import logging
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from paper_reprod.core.config import ReproductionConfig, StepConfig

logger = logging.getLogger(__name__)


@dataclass
class StepResult:
    """Result of a single pipeline step."""

    name: str
    status: str  # "success", "failed", "skipped"
    duration_seconds: float = 0.0
    metrics: dict[str, float] = field(default_factory=dict)
    artifacts: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass
class PipelineResult:
    """Aggregated result of a full pipeline run."""

    reproduction_name: str
    step_results: list[StepResult] = field(default_factory=list)
    final_metrics: dict[str, float] = field(default_factory=dict)
    total_duration_seconds: float = 0.0
    success: bool = False


class Pipeline:
    """Executes the steps of a paper reproduction in order."""

    def __init__(
        self,
        config: ReproductionConfig,
        reproduction_dir: Path,
        output_dir: Path | None = None,
    ) -> None:
        self.config = config
        self.reproduction_dir = reproduction_dir
        self.output_dir = output_dir or (reproduction_dir / config.output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def run(self) -> PipelineResult:
        """Run all steps sequentially and collect results."""
        result = PipelineResult(reproduction_name=self.config.paper.title)
        overall_start = time.time()

        completed_steps: set[str] = set()

        for step_cfg in self.config.steps:
            # Check dependencies
            missing = set(step_cfg.depends_on) - completed_steps
            if missing:
                sr = StepResult(
                    name=step_cfg.name,
                    status="skipped",
                    error=f"Missing dependencies: {missing}",
                )
                result.step_results.append(sr)
                logger.warning("Skipping step '%s': missing deps %s", step_cfg.name, missing)
                continue

            logger.info("Running step: %s", step_cfg.name)
            sr = self._run_step(step_cfg)
            result.step_results.append(sr)

            if sr.status == "success":
                completed_steps.add(step_cfg.name)
                result.final_metrics.update(sr.metrics)
            else:
                logger.error("Step '%s' failed: %s", step_cfg.name, sr.error)
                break

        result.total_duration_seconds = time.time() - overall_start
        result.success = all(s.status == "success" for s in result.step_results)

        # Save results
        self._save_results(result)
        return result

    def _run_step(self, step: StepConfig) -> StepResult:
        """Execute a single step."""
        start = time.time()
        try:
            if step.type == "script":
                return self._run_script(step, start)
            elif step.type == "function":
                return self._run_function(step, start)
            else:
                return StepResult(
                    name=step.name,
                    status="failed",
                    duration_seconds=time.time() - start,
                    error=f"Unknown step type: {step.type}",
                )
        except Exception as exc:
            return StepResult(
                name=step.name,
                status="failed",
                duration_seconds=time.time() - start,
                error=str(exc),
            )

    def _run_script(self, step: StepConfig, start: float) -> StepResult:
        """Run a Python script as a subprocess."""
        script_path = self.reproduction_dir / step.path
        if not script_path.exists():
            return StepResult(
                name=step.name,
                status="failed",
                duration_seconds=time.time() - start,
                error=f"Script not found: {script_path}",
            )

        cmd = [sys.executable, str(script_path)]
        env_args = {
            "OUTPUT_DIR": str(self.output_dir),
            "REPRODUCTION_DIR": str(self.reproduction_dir),
        }
        # Pass step args as env vars
        for k, v in step.args.items():
            env_args[k.upper()] = str(v)

        import os

        env = {**os.environ, **env_args}
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=str(self.reproduction_dir),
            env=env,
        )

        if proc.returncode != 0:
            return StepResult(
                name=step.name,
                status="failed",
                duration_seconds=time.time() - start,
                error=proc.stderr[:2000],
            )

        metrics = self._parse_metrics_from_output(proc.stdout)
        return StepResult(
            name=step.name,
            status="success",
            duration_seconds=time.time() - start,
            metrics=metrics,
        )

    def _run_function(self, step: StepConfig, start: float) -> StepResult:
        """Import and call a Python function."""
        if not step.function:
            return StepResult(
                name=step.name,
                status="failed",
                duration_seconds=time.time() - start,
                error="No function specified for function-type step",
            )

        module_path, func_name = step.function.rsplit(":", 1)

        # Add reproduction dir to sys.path so local modules can be imported
        reprod_str = str(self.reproduction_dir)
        if reprod_str not in sys.path:
            sys.path.insert(0, reprod_str)

        module = importlib.import_module(module_path)
        func = getattr(module, func_name)

        kwargs = {
            **step.args,
            "output_dir": str(self.output_dir),
            "config": self.config,
        }
        result_data = func(**kwargs)

        metrics = {}
        if isinstance(result_data, dict):
            metrics = {k: v for k, v in result_data.items() if isinstance(v, (int, float))}

        return StepResult(
            name=step.name,
            status="success",
            duration_seconds=time.time() - start,
            metrics=metrics,
        )

    @staticmethod
    def _parse_metrics_from_output(stdout: str) -> dict[str, float]:
        """Parse metrics from stdout.

        Looks for lines formatted as: METRIC <name> <value>
        """
        metrics: dict[str, float] = {}
        for line in stdout.splitlines():
            line = line.strip()
            if line.startswith("METRIC "):
                parts = line.split()
                if len(parts) >= 3:
                    try:
                        metrics[parts[1]] = float(parts[2])
                    except ValueError:
                        pass
        return metrics

    def _save_results(self, result: PipelineResult) -> None:
        """Save pipeline results to a JSON file."""
        out_path = self.output_dir / "pipeline_results.json"
        data = {
            "reproduction_name": result.reproduction_name,
            "success": result.success,
            "total_duration_seconds": result.total_duration_seconds,
            "final_metrics": result.final_metrics,
            "steps": [
                {
                    "name": s.name,
                    "status": s.status,
                    "duration_seconds": s.duration_seconds,
                    "metrics": s.metrics,
                    "error": s.error,
                }
                for s in result.step_results
            ],
        }
        with open(out_path, "w") as f:
            json.dump(data, f, indent=2)
        logger.info("Results saved to %s", out_path)
