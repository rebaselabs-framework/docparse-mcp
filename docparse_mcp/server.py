"""
DocParse MCP Server v1.0.0

Exposes the DocParse API as MCP tools — agents can parse PDFs, DOCX files,
and images from URLs or base64, getting back clean structured text.

Usage:
    pip install docparse-mcp
    # Configure in Claude Desktop:
    # {
    #   "mcpServers": {
    #     "docparse": {
    #       "command": "uvx",
    #       "args": ["docparse-mcp"],
    #       "env": {"DOCPARSE_API_KEY": "your-key-here"}
    #     }
    #   }
    # }
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Optional

import httpx
from mcp.server.fastmcp import FastMCP

# ── Config ────────────────────────────────────────────────────────────────────
API_BASE = os.environ.get("DOCPARSE_API_URL", "https://doc-parse-api.rebaselabs.online")
API_KEY = os.environ.get("DOCPARSE_API_KEY", "")
DEFAULT_TIMEOUT = 60.0

mcp = FastMCP(
    "docparse",
    instructions=(
        "DocParse converts documents (PDF, DOCX, images) into clean text, Markdown, and structured data. "
        "Feed it a URL or local file path and get back content ready to process. "
        "Supports OCR for scanned documents and image-based PDFs."
    ),
)

# ── Helpers ───────────────────────────────────────────────────────────────────

def _headers() -> dict[str, str]:
    if not API_KEY:
        raise ValueError(
            "DOCPARSE_API_KEY environment variable is not set. "
            "Get a key at https://doc-parse-api.rebaselabs.online"
        )
    return {"X-API-Key": API_KEY, "Content-Type": "application/json"}


async def _post_json(path: str, body: dict) -> dict:
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
        resp = await client.post(f"{API_BASE}{path}", json=body, headers=_headers())
        resp.raise_for_status()
        return resp.json()


def _fmt_parse(result: dict) -> str:
    """Format a parse result as readable text."""
    lines = []

    # Markdown or text content
    if "markdown" in result and result["markdown"]:
        lines.append(result["markdown"])
    elif "text" in result and result["text"]:
        lines.append(result["text"])
    elif "content" in result and result["content"]:
        lines.append(result["content"])

    # Metadata summary
    meta = result.get("metadata", {})
    if meta:
        meta_parts = []
        if meta.get("page_count"):
            meta_parts.append(f"pages: {meta['page_count']}")
        if meta.get("word_count"):
            meta_parts.append(f"words: {meta['word_count']}")
        if meta.get("title"):
            meta_parts.append(f"title: {meta['title']}")
        if meta.get("author"):
            meta_parts.append(f"author: {meta['author']}")
        if meta_parts:
            lines.append(f"\n[{', '.join(meta_parts)}]")

    if not lines:
        return json.dumps(result, indent=2)
    return "\n".join(lines)


# ── Tools ─────────────────────────────────────────────────────────────────────

@mcp.tool()
async def parse_document_url(
    url: str,
    output_format: str = "markdown",
    include_metadata: bool = True,
) -> str:
    """
    Parse a document (PDF, DOCX, or image) from a URL.
    Downloads and parses the document, returning clean text or Markdown.

    Supported formats:
    - PDF (.pdf) — text, tables, metadata, TOC
    - Word (.docx) — paragraphs, headings, tables, styles
    - Images (.png, .jpg, .jpeg, .tiff, .bmp, .webp) — OCR text extraction

    Args:
        url: URL of the document to parse (direct link to PDF/DOCX/image)
        output_format: "markdown" (default) or "text"
        include_metadata: Include document metadata (title, author, page count, etc.)
    """
    body = {
        "url": url,
        "output_format": output_format,
        "include_metadata": include_metadata,
    }
    result = await _post_json("/api/parse", body)
    return _fmt_parse(result)


@mcp.tool()
async def parse_pdf_url(
    url: str,
    pages: Optional[str] = None,
    extract_tables: bool = False,
) -> str:
    """
    Parse a PDF from a URL with page-level control.

    Args:
        url: Direct URL to a PDF file
        pages: Page range to extract, e.g. "1-5", "3", "1,3,5-7". Default: all pages.
        extract_tables: If True, also extract tables as structured data
    """
    body: dict = {"url": url, "output_format": "markdown", "include_metadata": True}
    if pages:
        body["pages"] = pages
    if extract_tables:
        body["extract_tables"] = True
    result = await _post_json("/api/parse/pdf", body)
    return _fmt_parse(result)


@mcp.tool()
async def parse_document_base64(
    content_base64: str,
    filename: str,
    output_format: str = "markdown",
) -> str:
    """
    Parse a document from base64-encoded content.
    Use when you have a document as bytes (e.g. from a file upload or download).

    Args:
        content_base64: Base64-encoded document content
        filename: Original filename with extension (e.g. "report.pdf", "contract.docx")
        output_format: "markdown" (default) or "text"
    """
    body = {
        "content_base64": content_base64,
        "filename": filename,
        "output_format": output_format,
        "include_metadata": True,
    }
    result = await _post_json("/api/parse", body)
    return _fmt_parse(result)


@mcp.tool()
async def extract_tables_from_url(url: str) -> str:
    """
    Extract all tables from a PDF or DOCX document at a URL.
    Returns tables as structured JSON data with headers and rows.

    Much more accurate than extracting tables from markdown output.
    Use for financial reports, data sheets, comparison tables.

    Args:
        url: Direct URL to a PDF or DOCX file containing tables
    """
    body = {"url": url}
    result = await _post_json("/api/tables", body)
    if "tables" in result:
        tables = result["tables"]
        if not tables:
            return "No tables found in the document."
        parts = []
        for i, table in enumerate(tables, 1):
            rows = table.get("rows", [])
            headers = table.get("headers", [])
            page = table.get("page", "?")
            parts.append(f"### Table {i} (page {page})")
            if headers:
                parts.append("Headers: " + " | ".join(str(h) for h in headers))
            parts.append(f"Rows: {len(rows)}")
            # Show first 5 rows as preview
            for row in rows[:5]:
                parts.append("  " + " | ".join(str(v) for v in (row if isinstance(row, list) else row.values())))
            if len(rows) > 5:
                parts.append(f"  ... and {len(rows) - 5} more rows")
        return "\n\n".join(parts)
    return json.dumps(result, indent=2)


@mcp.tool()
async def ocr_image_url(url: str) -> str:
    """
    Extract text from an image using OCR.
    Supports PNG, JPG, JPEG, TIFF, BMP, WebP.
    Use for scanned documents, screenshots with text, receipts, invoices.

    Args:
        url: Direct URL to an image file
    """
    body = {"url": url, "output_format": "text"}
    result = await _post_json("/api/parse/image", body)
    return _fmt_parse(result)


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    """Run the DocParse MCP server via stdio transport."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
