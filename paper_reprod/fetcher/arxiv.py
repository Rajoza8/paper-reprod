"""arXiv paper fetcher — downloads papers and extracts metadata."""

from __future__ import annotations

import logging
import re
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

ARXIV_API_BASE = "http://export.arxiv.org/api/query"
ARXIV_PDF_BASE = "https://arxiv.org/pdf"
ARXIV_ABS_BASE = "https://arxiv.org/abs"

ATOM_NS = "{http://www.w3.org/2005/Atom}"


@dataclass
class ArxivPaper:
    """Parsed metadata for an arXiv paper."""

    arxiv_id: str
    title: str
    authors: list[str]
    abstract: str
    published: str
    pdf_url: str
    abs_url: str
    categories: list[str]


def normalize_arxiv_id(identifier: str) -> str:
    """Extract a clean arXiv ID from various input formats.

    Handles: "2301.12345", "2301.12345v2", full URLs, etc.
    """
    identifier = identifier.strip()
    # Strip URL prefixes
    for prefix in ("https://arxiv.org/abs/", "http://arxiv.org/abs/",
                    "https://arxiv.org/pdf/", "http://arxiv.org/pdf/"):
        if identifier.startswith(prefix):
            identifier = identifier[len(prefix):]
            break

    # Remove .pdf suffix
    if identifier.endswith(".pdf"):
        identifier = identifier[:-4]

    return identifier


def fetch_metadata(arxiv_id: str) -> ArxivPaper:
    """Fetch paper metadata from the arXiv API."""
    arxiv_id = normalize_arxiv_id(arxiv_id)
    url = f"{ARXIV_API_BASE}?id_list={arxiv_id}"
    logger.info("Fetching arXiv metadata: %s", url)

    with urllib.request.urlopen(url) as resp:
        xml_data = resp.read().decode()

    root = ET.fromstring(xml_data)
    entry = root.find(f"{ATOM_NS}entry")
    if entry is None:
        raise ValueError(f"No entry found for arXiv ID: {arxiv_id}")

    title = (entry.findtext(f"{ATOM_NS}title") or "").strip()
    title = re.sub(r"\s+", " ", title)

    abstract = (entry.findtext(f"{ATOM_NS}summary") or "").strip()

    authors = []
    for author_el in entry.findall(f"{ATOM_NS}author"):
        name = author_el.findtext(f"{ATOM_NS}name")
        if name:
            authors.append(name.strip())

    published = (entry.findtext(f"{ATOM_NS}published") or "").strip()

    categories = []
    for cat_el in entry.findall(f"{ATOM_NS}category"):
        term = cat_el.get("term")
        if term:
            categories.append(term)

    return ArxivPaper(
        arxiv_id=arxiv_id,
        title=title,
        authors=authors,
        abstract=abstract,
        published=published,
        pdf_url=f"{ARXIV_PDF_BASE}/{arxiv_id}.pdf",
        abs_url=f"{ARXIV_ABS_BASE}/{arxiv_id}",
        categories=categories,
    )


def download_pdf(arxiv_id: str, dest_dir: str | Path) -> Path:
    """Download the PDF for a given arXiv paper."""
    arxiv_id = normalize_arxiv_id(arxiv_id)
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)

    pdf_url = f"{ARXIV_PDF_BASE}/{arxiv_id}.pdf"
    safe_name = arxiv_id.replace("/", "_")
    dest_path = dest_dir / f"{safe_name}.pdf"

    if dest_path.exists():
        logger.info("PDF already exists: %s", dest_path)
        return dest_path

    logger.info("Downloading PDF: %s -> %s", pdf_url, dest_path)
    urllib.request.urlretrieve(pdf_url, dest_path)
    return dest_path


def search(query: str, max_results: int = 10) -> list[ArxivPaper]:
    """Search arXiv for papers matching a query."""
    encoded_query = urllib.parse.quote(query)
    url = f"{ARXIV_API_BASE}?search_query=all:{encoded_query}&max_results={max_results}"
    logger.info("Searching arXiv: %s", url)

    import urllib.parse

    with urllib.request.urlopen(url) as resp:
        xml_data = resp.read().decode()

    root = ET.fromstring(xml_data)
    papers = []
    for entry in root.findall(f"{ATOM_NS}entry"):
        arxiv_id_raw = (entry.findtext(f"{ATOM_NS}id") or "").strip()
        arxiv_id = normalize_arxiv_id(arxiv_id_raw)

        title = (entry.findtext(f"{ATOM_NS}title") or "").strip()
        title = re.sub(r"\s+", " ", title)

        abstract = (entry.findtext(f"{ATOM_NS}summary") or "").strip()

        authors = []
        for author_el in entry.findall(f"{ATOM_NS}author"):
            name = author_el.findtext(f"{ATOM_NS}name")
            if name:
                authors.append(name.strip())

        published = (entry.findtext(f"{ATOM_NS}published") or "").strip()

        categories = []
        for cat_el in entry.findall(f"{ATOM_NS}category"):
            term = cat_el.get("term")
            if term:
                categories.append(term)

        papers.append(
            ArxivPaper(
                arxiv_id=arxiv_id,
                title=title,
                authors=authors,
                abstract=abstract,
                published=published,
                pdf_url=f"{ARXIV_PDF_BASE}/{arxiv_id}.pdf",
                abs_url=f"{ARXIV_ABS_BASE}/{arxiv_id}",
                categories=categories,
            )
        )

    return papers
