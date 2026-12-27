"""Computer GUI automation tools for TaskPilot (optional pyautogui + Pillow)."""

from __future__ import annotations

from pathlib import Path

from .base import Tool, ToolResult


def make_computer_tools(workspace: Path) -> list[Tool]:
    ws = Path(workspace).resolve()

    def take_screenshot(output_path: str = "screenshot.png") -> ToolResult:
        try:
            import pyautogui  # type: ignore
        except ImportError:
            return ToolResult(
                success=False,
                output="",
                error="Dependências GUI não instaladas. Execute: pip install pyautogui Pillow",
            )
        target = Path(output_path)
        if not target.is_absolute():
            target = (ws / target).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        image = pyautogui.screenshot()
        image.save(str(target))
        return ToolResult(
            success=True,
            output=f"Captura de tela salva em: {target}",
            artifacts=[str(target)],
        )

    def gui_action(
        action: str,
        x: int | None = None,
        y: int | None = None,
        text: str = "",
        keys: list[str] | None = None,
    ) -> ToolResult:
        try:
            import pyautogui  # type: ignore
        except ImportError:
            return ToolResult(
                success=False,
                output="",
                error="Dependências GUI não instaladas. Execute: pip install pyautogui Pillow",
            )

        if action == "click":
            if x is None or y is None:
                return ToolResult(success=False, output="", error="Coordenadas x e y são obrigatórias para click.")
            pyautogui.click(x, y)
            return ToolResult(success=True, output=f"Clique executado em ({x}, {y}).")
        if action == "double_click":
            if x is None or y is None:
                return ToolResult(success=False, output="", error="Coordenadas x e y são obrigatórias para double_click.")
            pyautogui.doubleClick(x, y)
            return ToolResult(success=True, output=f"Duplo clique executado em ({x}, {y}).")
        if action == "type":
            pyautogui.write(text, interval=0.02)
            return ToolResult(success=True, output=f"Texto digitado ({len(text)} caracteres).")
        if action == "hotkey":
            if not keys:
                return ToolResult(success=False, output="", error="Informe 'keys' para hotkey (ex: ['ctrl', 's']).")
            pyautogui.hotkey(*keys)
            return ToolResult(success=True, output=f"Atalho executado: {'+'.join(keys)}")

        return ToolResult(success=False, output="", error=f"Ação GUI desconhecida: {action}")

    return [
        Tool(
            name="take_screenshot",
            description="Captura a tela atual do computador e salva como imagem PNG.",
            parameters={
                "type": "object",
                "properties": {
                    "output_path": {"type": "string", "description": "Caminho do arquivo PNG."},
                },
            },
            handler=take_screenshot,
        ),
        Tool(
            name="gui_action",
            description="Controla mouse e teclado na interface gráfica do computador (click, double_click, type, hotkey).",
            parameters={
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["click", "double_click", "type", "hotkey"]},
                    "x": {"type": "integer"},
                    "y": {"type": "integer"},
                    "text": {"type": "string"},
                    "keys": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["action"],
            },
            handler=gui_action,
        ),
    ]
