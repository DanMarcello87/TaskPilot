"""Web & Browser automation tools for TaskPilot."""

from __future__ import annotations

import re
import urllib.request
import webbrowser

from .base import Tool, ToolResult


def _strip_html(raw_html: str) -> str:
    text = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", raw_html)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def make_web_tools() -> list[Tool]:
    def http_fetch(url: str, max_chars: int = 12000, strip_html: bool = True) -> ToolResult:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "TaskPilot/0.1 (+https://github.com/DanMarcello87/TaskPilot)"},
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
        except Exception as exc:
            return ToolResult(success=False, output="", error=f"Falha ao acessar {url}: {exc}")

        content = _strip_html(raw) if strip_html else raw
        if len(content) > max_chars:
            content = content[:max_chars] + "\n...[conteúdo truncado]..."
        return ToolResult(success=True, output=content)

    def open_in_browser(url: str) -> ToolResult:
        opened = webbrowser.open(url)
        if not opened:
            return ToolResult(success=False, output="", error=f"Não foi possível abrir {url} no navegador padrão.")
        return ToolResult(success=True, output=f"URL aberta no navegador padrão: {url}")

    def browser_run_script(url: str, action: str = "title", selector: str = "", text: str = "") -> ToolResult:
        """Optional Playwright browser automation for interactive web apps."""
        try:
            from playwright.sync_api import sync_playwright  # type: ignore
        except ImportError:
            return ToolResult(
                success=False,
                output="",
                error="Playwright não está instalado. Instale com: pip install playwright && playwright install",
            )

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            if action == "title":
                result = page.title()
            elif action == "text":
                result = page.inner_text(selector or "body")[:10000]
            elif action == "click" and selector:
                page.click(selector)
                result = f"Clicou em {selector} em {page.url}"
            elif action == "fill" and selector:
                page.fill(selector, text)
                result = f"Preencheu {selector} em {page.url}"
            else:
                result = page.title()
            browser.close()
        return ToolResult(success=True, output=result)

    return [
        Tool(
            name="http_fetch",
            description="Busca e lê o conteúdo textual de uma página web ou API HTTP/HTTPS.",
            parameters={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL completa (http/https)."},
                    "max_chars": {"type": "integer", "description": "Limite de caracteres."},
                    "strip_html": {"type": "boolean", "description": "Remove tags HTML quando true."},
                },
                "required": ["url"],
            },
            handler=http_fetch,
        ),
        Tool(
            name="open_in_browser",
            description="Abre uma URL diretamente no navegador padrão do usuário.",
            parameters={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL a abrir."},
                },
                "required": ["url"],
            },
            handler=open_in_browser,
        ),
        Tool(
            name="browser_run_script",
            description="Automação web interativa via Playwright (ler texto, clicar, preencher formulários).",
            parameters={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL da aplicação web."},
                    "action": {
                        "type": "string",
                        "enum": ["title", "text", "click", "fill"],
                        "description": "Ação a executar na página.",
                    },
                    "selector": {"type": "string", "description": "Seletor CSS do elemento."},
                    "text": {"type": "string", "description": "Texto para preencher (action=fill)."},
                },
                "required": ["url"],
            },
            handler=browser_run_script,
        ),
    ]
