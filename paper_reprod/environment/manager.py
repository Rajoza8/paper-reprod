"""Environment manager — handles dependency installation and verification."""

from __future__ import annotations

import logging
import subprocess
import sys
from pathlib import Path

from paper_reprod.core.config import EnvironmentConfig

logger = logging.getLogger(__name__)


class EnvironmentManager:
    """Manages Python environments and dependencies for reproductions."""

    def __init__(self, config: EnvironmentConfig) -> None:
        self.config = config

    def verify_python_version(self) -> bool:
        """Check that the running Python version is compatible."""
        required = self.config.python_version
        current = f"{sys.version_info.major}.{sys.version_info.minor}"
        if current != required:
            logger.warning(
                "Python version mismatch: running %s, required %s", current, required
            )
            return False
        return True

    def install_pip_packages(self, quiet: bool = False) -> bool:
        """Install required pip packages."""
        if not self.config.pip_packages:
            logger.info("No pip packages to install.")
            return True

        cmd = [sys.executable, "-m", "pip", "install"] + self.config.pip_packages
        if quiet:
            cmd.append("-q")

        logger.info("Installing pip packages: %s", self.config.pip_packages)
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            logger.error("pip install failed:\n%s", result.stderr)
            return False

        logger.info("Pip packages installed successfully.")
        return True

    def check_packages_installed(self) -> dict[str, bool]:
        """Check which required packages are already installed."""
        import importlib.metadata

        status: dict[str, bool] = {}
        for pkg_spec in self.config.pip_packages:
            # Extract package name from spec like "numpy>=1.21"
            name = pkg_spec.split(">=")[0].split("<=")[0].split("==")[0].split("[")[0].strip()
            try:
                importlib.metadata.version(name)
                status[name] = True
            except importlib.metadata.PackageNotFoundError:
                status[name] = False
        return status

    def check_gpu_available(self) -> bool:
        """Check if a CUDA GPU is available."""
        try:
            import torch
            return torch.cuda.is_available()
        except ImportError:
            # Try nvidia-smi as a fallback
            try:
                result = subprocess.run(
                    ["nvidia-smi"], capture_output=True, text=True
                )
                return result.returncode == 0
            except FileNotFoundError:
                return False

    def setup(self, quiet: bool = False) -> bool:
        """Full environment setup: verify Python, install deps, check GPU."""
        logger.info("Setting up environment...")

        py_ok = self.verify_python_version()
        if not py_ok:
            logger.warning("Python version mismatch (continuing anyway).")

        pip_ok = self.install_pip_packages(quiet=quiet)
        if not pip_ok:
            return False

        if self.config.gpu_required:
            gpu_ok = self.check_gpu_available()
            if not gpu_ok:
                logger.warning("GPU required but not available.")

        # Set environment variables
        if self.config.env_vars:
            import os
            for key, value in self.config.env_vars.items():
                os.environ[key] = value
                logger.info("Set env var: %s", key)

        logger.info("Environment setup complete.")
        return True

    def export_requirements(self, path: str | Path) -> None:
        """Write a requirements.txt from the config."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            for pkg in self.config.pip_packages:
                f.write(pkg + "\n")
        logger.info("Wrote requirements to %s", path)
