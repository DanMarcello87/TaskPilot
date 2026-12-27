"""Filesystem management tools for TaskPilot."""

from __future__ import annotations

import shutil
from pathlib import Path

from .base import Tool, ToolResult


def _resolve_path(workspace: Path, raw_path: str) -> Path:
    p = Path(raw_path)
    return p.resolve() if p.is_absolute() else (workspace / p).resolve()


def make_filesystem_tools(workspace: Path) -> list[Tool]:
    ws = Path(workspace).resolve()

    def read_file(path: str, max_chars: int = 20000) -> ToolResult:
        target = _resolve_path(ws, path)
        if not target.is_file():
            return ToolResult(success=False, output="", error=f"Arquivo não encontrado: {target}")
        content = target.read_text(encoding="utf-8", errors="replace")
        if len(content) > max_chars:
            content = content[:max_chars] + "\n...[conteúdo truncado]..."
        return ToolResult(success=True, output=content)

    def write_file(path: str, content: str, append: bool = False) -> ToolResult:
        target = _resolve_path(ws, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        mode = "a" if append else "w"
        with target.open(mode, encoding="utf-8") as handle:
            handle.write(content)
        action = "anexado" if append else "salvo"
        return ToolResult(
            success=True,
            output=f"Arquivo {action} com sucesso: {target} ({len(content)} caracteres)",
            artifacts=[str(target)],
        )

    def edit_file(path: str, target_text: str, replacement: str) -> ToolResult:
        target = _resolve_path(ws, path)
        if not target.is_file():
            return ToolResult(success=False, output="", error=f"Arquivo não encontrado: {target}")
        original = target.read_text(encoding="utf-8")
        if target_text not in original:
            return ToolResult(success=False, output="", error="Trecho alvo não encontrado no arquivo.")
        updated = original.replace(target_text, replacement)
        target.write_text(updated, encoding="utf-8")
        return ToolResult(
            success=True,
            output=f"Arquivo editado com sucesso: {target}",
            artifacts=[str(target)],
        )

    def list_directory(path: str = ".", recursive: bool = False) -> ToolResult:
        target = _resolve_path(ws, path)
        if not target.is_dir():
            return ToolResult(success=False, output="", error=f"Diretório não encontrado: {target}")
        iterator = target.rglob("*") if recursive else target.iterdir()
        entries: list[str] = []
        for idx, item in enumerate(sorted(iterator)):
            if idx >= 200:
                entries.append("...(lista truncada em 200 itens)...")
                break
            rel = item.relative_to(target)
            suffix = "/" if item.is_dir() else ""
            entries.append(f"{rel}{suffix}")
        return ToolResult(success=True, output="\n".join(entries) or "(diretório vazio)")

    def search_files(pattern: str, path: str = ".") -> ToolResult:
        target = _resolve_path(ws, path)
        if not target.is_dir():
            return ToolResult(success=False, output="", error=f"Diretório não encontrado: {target}")
        matches = [str(p.relative_to(target)) for p in sorted(target.rglob(pattern))][:200]
        return ToolResult(success=True, output="\n".join(matches) or "(nenhum arquivo encontrado)")

    def create_directory(path: str) -> ToolResult:
        target = _resolve_path(ws, path)
        target.mkdir(parents=True, exist_ok=True)
        return ToolResult(success=True, output=f"Diretório criado: {target}", artifacts=[str(target)])

    def move_path(source: str, destination: str) -> ToolResult:
        src = _resolve_path(ws, source)
        dst = _resolve_path(ws, destination)
        if not src.exists():
            return ToolResult(success=False, output="", error=f"Origem não encontrada: {src}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        return ToolResult(success=True, output=f"Movido: {src} -> {dst}", artifacts=[str(dst)])

    def delete_path(path: str) -> ToolResult:
        target = _resolve_path(ws, path)
        if not target.exists():
            return ToolResult(success=False, output="", error=f"Caminho não encontrado: {target}")
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
        return ToolResult(success=True, output=f"Removido com sucesso: {target}")

    return [
        Tool(
            name="read_file",
            description="Lê o conteúdo de um arquivo de texto.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Caminho do arquivo."},
                    "max_chars": {"type": "integer", "description": "Limite máximo de caracteres."},
                },
                "required": ["path"],
            },
            handler=read_file,
        ),
        Tool(
            name="write_file",
            description="Cria ou sobrescreve (ou anexa) um arquivo de texto.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Caminho do arquivo."},
                    "content": {"type": "string", "description": "Conteúdo a escrever."},
                    "append": {"type": "boolean", "description": "Se true, anexa ao final do arquivo."},
                },
                "required": ["path", "content"],
            },
            handler=write_file,
        ),
        Tool(
            name="edit_file",
            description="Substitui um trecho exato de texto dentro de um arquivo existente.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Caminho do arquivo."},
                    "target_text": {"type": "string", "description": "Trecho exato a ser substituído."},
                    "replacement": {"type": "string", "description": "Novo texto."},
                },
                "required": ["path", "target_text", "replacement"],
            },
            handler=edit_file,
        ),
        Tool(
            name="list_directory",
            description="Lista arquivos e pastas de um diretório.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Diretório alvo."},
                    "recursive": {"type": "boolean", "description": "Se true, lista recursivamente."},
                },
            },
            handler=list_directory,
        ),
        Tool(
            name="search_files",
            description="Busca arquivos por padrão glob (ex: *.py, **/*.md).",
            parameters={
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Padrão glob."},
                    "path": {"type": "string", "description": "Diretório base."},
                },
                "required": ["pattern"],
            },
            handler=search_files,
        ),
        Tool(
            name="create_directory",
            description="Cria um diretório (incluindo diretórios pais).",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Caminho da pasta."},
                },
                "required": ["path"],
            },
            handler=create_directory,
        ),
        Tool(
            name="move_path",
            description="Move ou renomeia um arquivo ou diretório.",
            parameters={
                "type": "object",
                "properties": {
                    "source": {"type": "string", "description": "Caminho de origem."},
                    "destination": {"type": "string", "description": "Caminho de destino."},
                },
                "required": ["source", "destination"],
            },
            handler=move_path,
        ),
        Tool(
            name="delete_path",
            description="Remove um arquivo ou diretório específico.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Caminho a remover."},
                },
                "required": ["path"],
            },
            handler=delete_path,
        ),
    ]
