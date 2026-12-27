"""Office and PDF document tools for TaskPilot."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .base import Tool, ToolResult


def make_document_tools(workspace: Path) -> list[Tool]:
    ws = Path(workspace).resolve()

    def _resolve(raw: str) -> Path:
        p = Path(raw)
        return p.resolve() if p.is_absolute() else (ws / p).resolve()

    def read_document(path: str) -> ToolResult:
        target = _resolve(path)
        if not target.is_file():
            return ToolResult(success=False, output="", error=f"Documento não encontrado: {target}")

        ext = target.suffix.lower()
        if ext in (".txt", ".md", ".csv", ".json"):
            return ToolResult(success=True, output=target.read_text(encoding="utf-8", errors="replace")[:20000])

        if ext == ".docx":
            try:
                import docx  # type: ignore
            except ImportError:
                return ToolResult(success=False, output="", error="Instale python-docx: pip install python-docx")
            doc = docx.Document(str(target))
            return ToolResult(success=True, output="\n".join(p.text for p in doc.paragraphs)[:20000])

        if ext == ".xlsx":
            try:
                import openpyxl  # type: ignore
            except ImportError:
                return ToolResult(success=False, output="", error="Instale openpyxl: pip install openpyxl")
            wb = openpyxl.load_workbook(str(target), data_only=True)
            lines: list[str] = []
            for sheet in wb.sheetnames:
                ws_sheet = wb[sheet]
                lines.append(f"=== Planilha: {sheet} ===")
                for row in ws_sheet.iter_rows(values_only=True):
                    if any(cell is not None for cell in row):
                        lines.append(" | ".join("" if c is None else str(c) for c in row))
            return ToolResult(success=True, output="\n".join(lines)[:20000])

        if ext == ".pptx":
            try:
                from pptx import Presentation  # type: ignore
            except ImportError:
                return ToolResult(success=False, output="", error="Instale python-pptx: pip install python-pptx")
            prs = Presentation(str(target))
            slides: list[str] = []
            for idx, slide in enumerate(prs.slides, 1):
                texts = [shape.text for shape in slide.shapes if getattr(shape, "has_text_frame", False)]
                slides.append(f"--- Slide {idx} ---\n" + "\n".join(texts))
            return ToolResult(success=True, output="\n\n".join(slides)[:20000])

        if ext == ".pdf":
            try:
                from pypdf import PdfReader  # type: ignore
            except ImportError:
                return ToolResult(success=False, output="", error="Instale pypdf: pip install pypdf")
            reader = PdfReader(str(target))
            pages = [page.extract_text() or "" for page in reader.pages]
            return ToolResult(success=True, output="\n\n".join(pages)[:20000])

        return ToolResult(success=False, output="", error=f"Formato não suportado: {ext}")

    def create_document(path: str, title: str = "", content: str = "", rows: list[list[str]] | None = None) -> ToolResult:
        target = _resolve(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        ext = target.suffix.lower()

        if ext in (".txt", ".md"):
            body = f"# {title}\n\n{content}" if (title and ext == ".md") else (f"{title}\n\n{content}" if title else content)
            target.write_text(body, encoding="utf-8")
            return ToolResult(success=True, output=f"Documento criado: {target}", artifacts=[str(target)])

        if ext == ".csv":
            with target.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                for row in rows or []:
                    writer.writerow(row)
            return ToolResult(success=True, output=f"Planilha CSV criada: {target}", artifacts=[str(target)])

        if ext == ".json":
            payload = {"title": title, "content": content, "rows": rows or []}
            target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            return ToolResult(success=True, output=f"JSON criado: {target}", artifacts=[str(target)])

        if ext == ".docx":
            try:
                import docx  # type: ignore
            except ImportError:
                return ToolResult(success=False, output="", error="Instale python-docx: pip install python-docx")
            doc = docx.Document()
            if title:
                doc.add_heading(title, level=1)
            for paragraph in content.splitlines():
                doc.add_paragraph(paragraph)
            doc.save(str(target))
            return ToolResult(success=True, output=f"Documento Word criado: {target}", artifacts=[str(target)])

        if ext == ".xlsx":
            try:
                import openpyxl  # type: ignore
            except ImportError:
                return ToolResult(success=False, output="", error="Instale openpyxl: pip install openpyxl")
            wb = openpyxl.Workbook()
            sheet = wb.active
            if title:
                sheet.title = title[:31]
            for row in rows or []:
                sheet.append(row)
            wb.save(str(target))
            return ToolResult(success=True, output=f"Planilha Excel criada: {target}", artifacts=[str(target)])

        if ext == ".pptx":
            try:
                from pptx import Presentation  # type: ignore
            except ImportError:
                return ToolResult(success=False, output="", error="Instale python-pptx: pip install python-pptx")
            prs = Presentation()
            slide = prs.slides.add_slide(prs.slide_layouts[1])
            slide.shapes.title.text = title or "TaskPilot Presentation"
            slide.placeholders[1].text = content
            prs.save(str(target))
            return ToolResult(success=True, output=f"Apresentação PowerPoint criada: {target}", artifacts=[str(target)])

        return ToolResult(success=False, output="", error=f"Formato de saída não suportado: {ext}")

    return [
        Tool(
            name="read_document",
            description="Lê documentos nos formatos TXT, Markdown, CSV, JSON, Word (.docx), Excel (.xlsx), PowerPoint (.pptx) e PDF (.pdf).",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Caminho do documento."},
                },
                "required": ["path"],
            },
            handler=read_document,
        ),
        Tool(
            name="create_document",
            description="Cria documentos TXT, Markdown, CSV, JSON, Word (.docx), Excel (.xlsx) ou PowerPoint (.pptx).",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Caminho do documento a criar."},
                    "title": {"type": "string", "description": "Título do documento ou planilha."},
                    "content": {"type": "string", "description": "Conteúdo textual."},
                    "rows": {
                        "type": "array",
                        "items": {"type": "array", "items": {"type": "string"}},
                        "description": "Linhas para planilhas CSV ou Excel.",
                    },
                },
                "required": ["path"],
            },
            handler=create_document,
        ),
    ]
