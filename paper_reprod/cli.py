"""Command-line interface for paper-reprod."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from paper_reprod.utils.logging import setup_logging


def cmd_list(args: argparse.Namespace) -> None:
    """List all available reproductions."""
    from paper_reprod.core.registry import ReproductionRegistry

    registry = ReproductionRegistry(args.reproductions_dir)
    entries = registry.summary()
    if not entries:
        print("No reproductions found.")
        return
    print(f"{'Name':<35} {'Title':<50} {'Year':<6}")
    print("-" * 91)
    for e in entries:
        title = e["title"][:48]
        year = e.get("year") or "?"
        print(f"{e['name']:<35} {title:<50} {year:<6}")


def cmd_info(args: argparse.Namespace) -> None:
    """Show detailed info about a reproduction."""
    from paper_reprod.core.registry import ReproductionRegistry

    registry = ReproductionRegistry(args.reproductions_dir)
    config = registry.get(args.name)
    p = config.paper
    print(f"Title:   {p.title}")
    print(f"Authors: {', '.join(p.authors)}")
    print(f"Year:    {p.year or '?'}")
    if p.arxiv_id:
        print(f"arXiv:   {p.arxiv_id}")
    if p.url:
        print(f"URL:     {p.url}")
    if p.abstract:
        print(f"\nAbstract:\n{p.abstract}")

    print(f"\nSteps ({len(config.steps)}):")
    for i, s in enumerate(config.steps, 1):
        deps = f" (depends: {', '.join(s.depends_on)})" if s.depends_on else ""
        print(f"  {i}. [{s.type}] {s.name}{deps}")

    print(f"\nExpected metrics ({len(config.expected_metrics)}):")
    for m in config.expected_metrics:
        direction = "higher better" if m.higher_is_better else "lower better"
        print(f"  - {m.name}: {m.expected} (tol: {m.tolerance:.0%}, {direction})")


def cmd_run(args: argparse.Namespace) -> None:
    """Run a reproduction pipeline."""
    from paper_reprod.core.pipeline import Pipeline
    from paper_reprod.core.registry import ReproductionRegistry
    from paper_reprod.environment.manager import EnvironmentManager
    from paper_reprod.reporting.report import generate_report, render_markdown, save_report

    registry = ReproductionRegistry(args.reproductions_dir)
    config = registry.get(args.name)

    reprod_dir = Path(args.reproductions_dir) / args.name
    output_dir = Path(args.output_dir) if args.output_dir else reprod_dir / config.output_dir

    # Environment setup
    if not args.skip_env:
        env_mgr = EnvironmentManager(config.environment)
        if not env_mgr.setup(quiet=True):
            print("Environment setup failed.", file=sys.stderr)
            sys.exit(1)

    # Run pipeline
    pipeline = Pipeline(config, reprod_dir, output_dir)
    result = pipeline.run()

    # Generate report
    report = generate_report(config, result)
    save_report(report, output_dir)

    print("\n" + render_markdown(report))

    if not result.success:
        sys.exit(1)


def cmd_fetch(args: argparse.Namespace) -> None:
    """Fetch paper metadata from arXiv."""
    from paper_reprod.fetcher.arxiv import fetch_metadata, download_pdf

    paper = fetch_metadata(args.arxiv_id)
    print(f"Title:      {paper.title}")
    print(f"Authors:    {', '.join(paper.authors)}")
    print(f"Published:  {paper.published}")
    print(f"Categories: {', '.join(paper.categories)}")
    print(f"PDF:        {paper.pdf_url}")
    print(f"\nAbstract:\n{paper.abstract}")

    if args.download:
        dest = Path(args.download)
        path = download_pdf(args.arxiv_id, dest)
        print(f"\nPDF downloaded to: {path}")


def cmd_init(args: argparse.Namespace) -> None:
    """Initialize a new reproduction from an arXiv paper or from scratch."""
    dest = Path(args.reproductions_dir) / args.name
    dest.mkdir(parents=True, exist_ok=True)

    paper_data = {
        "title": args.title or args.name,
        "authors": [],
    }

    if args.arxiv_id:
        try:
            from paper_reprod.fetcher.arxiv import fetch_metadata

            paper = fetch_metadata(args.arxiv_id)
            paper_data = {
                "title": paper.title,
                "authors": paper.authors,
                "year": int(paper.published[:4]) if paper.published else None,
                "arxiv_id": paper.arxiv_id,
                "url": paper.abs_url,
                "abstract": paper.abstract,
            }
        except Exception as exc:
            print(f"Warning: could not fetch arXiv metadata: {exc}", file=sys.stderr)

    from paper_reprod.core.config import ReproductionConfig

    config = ReproductionConfig.from_dict({"paper": paper_data})
    config.to_yaml(dest / "reproduction.yaml")

    # Create a starter train.py
    train_file = dest / "train.py"
    if not train_file.exists():
        train_file.write_text(
            '"""Reproduction steps for: {title}"""\n\n'
            "from __future__ import annotations\n"
            "from typing import Any\n\n\n"
            "def train(output_dir: str = 'outputs', **kwargs: Any) -> dict[str, float]:\n"
            '    """Main training step. Return a dict of metric_name -> value."""\n'
            "    # TODO: implement training logic\n"
            "    return {{}}\n".format(title=paper_data["title"])
        )

    print(f"Initialized reproduction at: {dest}")
    print(f"  - Edit {dest / 'reproduction.yaml'} to configure steps, metrics, etc.")
    print(f"  - Edit {train_file} to implement training logic.")


def cmd_search(args: argparse.Namespace) -> None:
    """Search arXiv for papers."""
    from paper_reprod.fetcher.arxiv import search

    results = search(args.query, max_results=args.max_results)
    if not results:
        print("No results found.")
        return

    for i, p in enumerate(results, 1):
        year = p.published[:4] if p.published else "?"
        print(f"{i}. [{p.arxiv_id}] ({year}) {p.title}")
        print(f"   Authors: {', '.join(p.authors[:3])}")
        print()


def main(argv: list[str] | None = None) -> None:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="paper-reprod",
        description="Reproduce AI research papers systematically.",
    )
    parser.add_argument(
        "--reproductions-dir",
        default="reproductions",
        help="Directory containing reproduction configs (default: reproductions/)",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose (DEBUG) logging.",
    )

    subparsers = parser.add_subparsers(dest="command")

    # list
    sub_list = subparsers.add_parser("list", help="List available reproductions.")

    # info
    sub_info = subparsers.add_parser("info", help="Show info about a reproduction.")
    sub_info.add_argument("name", help="Name of the reproduction.")

    # run
    sub_run = subparsers.add_parser("run", help="Run a reproduction pipeline.")
    sub_run.add_argument("name", help="Name of the reproduction to run.")
    sub_run.add_argument("--output-dir", default=None, help="Override output directory.")
    sub_run.add_argument("--skip-env", action="store_true", help="Skip environment setup.")

    # fetch
    sub_fetch = subparsers.add_parser("fetch", help="Fetch paper metadata from arXiv.")
    sub_fetch.add_argument("arxiv_id", help="arXiv paper ID or URL.")
    sub_fetch.add_argument("--download", metavar="DIR", help="Download PDF to this directory.")

    # init
    sub_init = subparsers.add_parser("init", help="Initialize a new reproduction.")
    sub_init.add_argument("name", help="Name for the new reproduction.")
    sub_init.add_argument("--arxiv-id", help="arXiv ID to auto-populate metadata.")
    sub_init.add_argument("--title", help="Paper title (if not using arXiv).")

    # search
    sub_search = subparsers.add_parser("search", help="Search arXiv for papers.")
    sub_search.add_argument("query", help="Search query.")
    sub_search.add_argument("--max-results", type=int, default=10, help="Max results (default: 10).")

    args = parser.parse_args(argv)
    setup_logging("DEBUG" if args.verbose else "INFO")

    commands = {
        "list": cmd_list,
        "info": cmd_info,
        "run": cmd_run,
        "fetch": cmd_fetch,
        "init": cmd_init,
        "search": cmd_search,
    }

    if args.command in commands:
        commands[args.command](args)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
