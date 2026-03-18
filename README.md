# DocParse MCP Server

**Document parsing for AI agents — via MCP.**

[DocParse API](https://doc-parse-api.rebaselabs.online) converts PDFs, Word docs, and images into clean Markdown and structured data. This MCP server exposes it as tools for any Claude, ChatGPT, or MCP-compatible agent.

## Tools

| Tool | Description |
|------|-------------|
| `parse_document_url` | Parse any document (PDF/DOCX/image) from a URL |
| `parse_pdf_url` | Parse PDF with page range control |
| `parse_document_base64` | Parse document from base64-encoded bytes |
| `extract_tables_from_url` | Extract tables as structured JSON |
| `ocr_image_url` | OCR text extraction from images |

## Installation

```bash
pip install docparse-mcp
```

## Claude Desktop Configuration

```json
{
  "mcpServers": {
    "docparse": {
      "command": "uvx",
      "args": ["docparse-mcp"],
      "env": {
        "DOCPARSE_API_KEY": "your-api-key-here"
      }
    }
  }
}
```

## Usage Examples

```
"Read this research paper and summarize the key findings"
→ parse_document_url("https://arxiv.org/pdf/...")

"Extract the financial tables from this annual report"
→ extract_tables_from_url("https://company.com/annual-report.pdf")

"What does this scanned receipt say?"
→ ocr_image_url("https://...")

"Parse pages 1-10 of this 200-page PDF"
→ parse_pdf_url("https://...", pages="1-10")
```

## License

MIT
