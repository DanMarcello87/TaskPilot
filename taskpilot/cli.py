"""Command-line interface for TaskPilot."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .agent import TaskPilotAgent
from .config import TaskPilotConfig
from .memory import MEMORY_FILES, OperationalMemory
from .safety import SafetyGuard
from .tools import build_default_registry


def _interactive_confirm(prompt: str) -> bool:
    try:
        answer = input(prompt).strip().lower()
    except EOFError:
        return False
    return answer in ("s", "sim", "y", "yes")


def _cmd_init(workspace: Path) -> int:
    memory = OperationalMemory(workspace)
    created = memory.ensure_initialized()
    if created:
        print("Arquivos de memória operacional criados:")
        for path in created:
            print(f"  - {path}")
    else:
        print(f"Memória operacional já inicializada em: {workspace}")
    return 0


def _cmd_status(config: TaskPilotConfig) -> int:
    memory = OperationalMemory(config.workspace)
    registry = build_default_registry(config.workspace, memory, command_timeout=config.command_timeout)
    print(f"TaskPilot v{__version__} — YOU GIVE THE MISSION. TASKPILOT EXECUTES.")
    print(f"Workspace: {config.workspace}")
    print(f"Provider : {config.provider} | Model: {config.model}")
    print(f"API Key  : {'configurada' if config.api_key else 'NÃO configurada (defina no .env ou ambiente)'}")
    print(f"Tools ({len(registry.list_tools())}): {', '.join(t.name for t in registry.list_tools())}")
    print("Memória Operacional:")
    for key, filename in MEMORY_FILES.items():
        path = memory.path_for(key)
        state = "OK" if path.is_file() else "ausente"
        print(f"  - {filename}: {state}")
    return 0


def _cmd_memory(workspace: Path, key: str) -> int:
    memory = OperationalMemory(workspace)
    content = memory.read(key)
    print(content or f"({MEMORY_FILES[key]} está vazio ou ainda não foi criado)")
    return 0


def _cmd_run(config: TaskPilotConfig, mission: str, verbose: bool = True) -> int:
    safety = SafetyGuard(
        auto_approve_routine=config.auto_approve_routine,
        confirm_callback=_interactive_confirm,
    )
    agent = TaskPilotAgent(
        config=config,
        safety=safety,
        on_event=(print if verbose else None),
    )
    report = agent.run_mission(mission)
    print()
    print(report.format_delivery())
    return 0 if report.completed else 1


def _cmd_repl(config: TaskPilotConfig) -> int:
    print(f"TaskPilot v{__version__} — Modo Interativo (digite 'sair' para encerrar)")
    print("YOU GIVE THE MISSION. TASKPILOT EXECUTES.\n")
    while True:
        try:
            mission = input("Missão > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nEncerrando TaskPilot.")
            return 0
        if not mission:
            continue
        if mission.lower() in ("sair", "exit", "quit"):
            return 0
        try:
            _cmd_run(config, mission, verbose=True)
        except Exception as exc:
            print(f"[ERRO] {exc}", file=sys.stderr)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="taskpilot",
        description="TaskPilot — Autonomous AI Computer Agent. You give the mission. TaskPilot executes.",
    )
    parser.add_argument("--version", action="version", version=f"TaskPilot {__version__}")
    parser.add_argument("--workspace", default=None, help="Diretório de trabalho do agente.")
    parser.add_argument("--provider", default=None, help="Provedor LLM (openai, anthropic, gemini, ollama, openai-compatible).")
    parser.add_argument("--model", default=None, help="Modelo LLM a utilizar.")

    sub = parser.add_subparsers(dest="command")

    run_p = sub.add_parser("run", help="Executa uma missão de forma autônoma.")
    run_p.add_argument("mission", nargs="+", help="Descrição da missão a executar.")
    run_p.add_argument("-q", "--quiet", action="store_true", help="Oculta logs intermediários.")

    sub.add_parser("init", help="Inicializa os arquivos de memória operacional no workspace.")
    sub.add_parser("status", help="Exibe configuração, ferramentas e estado da memória operacional.")
    sub.add_parser("repl", help="Inicia o modo interativo para enviar múltiplas missões.")

    mem_p = sub.add_parser("memory", help="Exibe o conteúdo de um arquivo de memória operacional.")
    mem_p.add_argument("key", choices=list(MEMORY_FILES.keys()), help="Arquivo de memória (rules, memory, history, projects).")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    config = TaskPilotConfig.from_env(workspace=args.workspace)
    if args.provider:
        config.provider = args.provider
    if args.model:
        config.model = args.model

    if args.command == "init":
        return _cmd_init(config.workspace)
    if args.command == "status":
        return _cmd_status(config)
    if args.command == "memory":
        return _cmd_memory(config.workspace, args.key)
    if args.command == "run":
        mission = " ".join(args.mission).strip()
        try:
            return _cmd_run(config, mission, verbose=not args.quiet)
        except Exception as exc:
            print(f"[ERRO] {exc}", file=sys.stderr)
            return 1
    if args.command == "repl":
        return _cmd_repl(config)

    parser.print_help()
    return 0
