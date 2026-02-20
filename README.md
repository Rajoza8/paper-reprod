# paper-reprod

A pipeline for systematically reproducing AI research papers.

## Overview

`paper-reprod` provides a structured workflow for reproducing results from AI/ML research papers. Each reproduction is a self-contained directory with a YAML config and Python scripts that define the data, training, evaluation, and expected metrics.

The pipeline handles:

- **Paper discovery** — search arXiv and fetch metadata/PDFs
- **Environment setup** — install dependencies automatically
- **Reproducible execution** — seed management, step-by-step pipeline with dependency tracking
- **Metrics comparison** — compare your results against the paper's reported numbers
- **Reporting** — generate Markdown/JSON reports showing pass/fail for each metric

## Installation

```bash
pip install -e .

# With ML dependencies (scikit-learn, torch):
pip install -e ".[ml]"
```

## Quick start

### 1. Run the included example

```bash
# List available reproductions
paper-reprod list

# See details about a reproduction
paper-reprod info example_linear_regression

# Run it
paper-reprod run example_linear_regression
```

### 2. Create a new reproduction

```bash
# From an arXiv paper (auto-fills metadata)
paper-reprod init my_paper --arxiv-id 2301.12345

# From scratch
paper-reprod init my_paper --title "My Paper Title"
```

This creates `reproductions/my_paper/` with a `reproduction.yaml` and starter `train.py`.

### 3. Search arXiv

```bash
paper-reprod search "attention is all you need"
paper-reprod fetch 1706.03762 --download ./pdfs
```

## Project structure

```
paper-reprod/
├── paper_reprod/
│   ├── core/
│   │   ├── config.py       # YAML config parsing (ReproductionConfig)
│   │   ├── pipeline.py     # Step-by-step pipeline orchestrator
│   │   └── registry.py     # Discovers reproductions on disk
│   ├── fetcher/
│   │   └── arxiv.py        # arXiv API: search, fetch metadata, download PDF
│   ├── environment/
│   │   └── manager.py      # Dependency installation & verification
│   ├── runner/
│   │   └── experiment.py   # Seed management, metrics tracking, artifacts
│   ├── reporting/
│   │   └── report.py       # Compare results vs. paper, generate reports
│   ├── utils/
│   │   └── logging.py
│   └── cli.py              # CLI entry point
├── reproductions/
│   └── example_linear_regression/   # Working example
│       ├── reproduction.yaml
│       └── train.py
├── tests/
├── pyproject.toml
└── README.md
```

## How reproductions work

Each reproduction lives in `reproductions/<name>/` and contains:

### `reproduction.yaml`

```yaml
paper:
  title: "Attention Is All You Need"
  authors: ["Vaswani et al."]
  year: 2017
  arxiv_id: "1706.03762"

environment:
  pip_packages: [torch, numpy]
  gpu_required: true

steps:
  - name: prepare_data
    type: function
    function: "train:prepare_data"

  - name: train_model
    type: function
    function: "train:train_model"
    depends_on: [prepare_data]

  - name: evaluate
    type: function
    function: "train:evaluate"
    depends_on: [train_model]

expected_metrics:
  - name: bleu_score
    expected: 27.3
    tolerance: 0.05    # 5% relative tolerance
```

### Step types

- **`function`** — calls a Python function (`module:function_name`). The function receives `output_dir`, `config`, and any `args` from the YAML.
- **`script`** — runs a Python script as a subprocess. Metrics are parsed from stdout lines formatted as `METRIC <name> <value>`.

### Metrics protocol

Functions should return `dict[str, float]` with metric values. Scripts should print `METRIC accuracy 0.95` to stdout. The report compares actual values against `expected_metrics` using relative tolerance.

## CLI reference

| Command | Description |
|---------|-------------|
| `paper-reprod list` | List all reproductions |
| `paper-reprod info <name>` | Show reproduction details |
| `paper-reprod run <name>` | Run a reproduction pipeline |
| `paper-reprod init <name>` | Scaffold a new reproduction |
| `paper-reprod fetch <arxiv_id>` | Fetch arXiv paper metadata |
| `paper-reprod search <query>` | Search arXiv for papers |

## Adding a reproduction

1. `paper-reprod init my_paper --arxiv-id <id>`
2. Edit `reproductions/my_paper/reproduction.yaml` — add datasets, steps, expected metrics
3. Implement the training/eval logic in `train.py` (or multiple scripts)
4. `paper-reprod run my_paper`
5. Check the generated report in `reproductions/my_paper/outputs/report.md`
