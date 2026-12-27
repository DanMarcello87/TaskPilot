# TaskPilot — Autonomous AI Computer Agent

> **YOU GIVE THE MISSION. TASKPILOT EXECUTES.**

TaskPilot é um agente de inteligência artificial autônomo, multidisciplinar e orientado à execução. Ele não existe para conversar sobre tarefas — existe para **planejar, executar, resolver problemas, verificar resultados reais e entregar**.

---

## Princípios Fundamentais

1. **Autonomia Orientada à Missão**: Recebe o objetivo final e executa ações ordinárias (criar arquivos, editar documentos, rodar comandos, instalar dependências, testar e corrigir erros) sem transformar o processo em uma sequência de aprovações.
2. **Controle Multidisciplinar do Computador**:
   - Terminal / Shell (PowerShell no Windows, Bash no Linux/macOS)
   - Sistema de arquivos (leitura, escrita, edição, busca, organização)
   - Navegação web e automação de navegador (HTTP + Playwright opcional)
   - Controle de interface gráfica (captura de tela, mouse e teclado via `pyautogui` opcional)
   - Documentos Office e PDF (`.docx`, `.xlsx`, `.pptx`, `.pdf`, `.csv`, `.json`, `.md`)
3. **Memória Operacional Persistente**:
   - `TASKPILOT_RULES.md` — regras permanentes
   - `TASKPILOT_MEMORY.md` — informações e decisões importantes
   - `TASKPILOT_HISTORY.md` — histórico cronológico de missões
   - `TASKPILOT_PROJECTS.md` — projetos em andamento
   - Redação automática de segredos/credenciais (nunca grava senhas ou API keys em texto puro).
4. **Segurança e Limites (`SafetyGuard`)**:
   - Ações rotineiras autorizadas pela missão executam automaticamente.
   - Ações extraordinárias (exclusões destrutivas críticas, alterações críticas de segurança, transações financeiras, exposição de credenciais) exigem autorização explícita.
5. **Multi-Provedor LLM sem Dependências Obrigatórias no Core**:
   - Suporte nativo via biblioteca padrão do Python 3.10+ para **OpenAI**, **Anthropic Claude**, **Google Gemini**, **Ollama** e endpoints **OpenAI-compatible**.

---

## Instalação

### 1. Core (zero dependências externas)

```bash
git clone https://github.com/DanMarcello87/TaskPilot.git
cd TaskPilot
pip install -e .
```

### 2. Com recursos completos (GUI, Browser Playwright e Office/PDF)

```bash
pip install -e ".[full]"
playwright install
```

---

## Configuração

Copie `.env.example` para `.env` e informe a chave do provedor desejado:

```bash
cp .env.example .env
```

Exemplo (`.env`):

```env
TASKPILOT_PROVIDER=openai
TASKPILOT_MODEL=gpt-4o
OPENAI_API_KEY=sua_chave_aqui
```

Também funciona com `anthropic`, `gemini`, `ollama` ou qualquer endpoint `openai-compatible` (via `TASKPILOT_BASE_URL`).

---

## Como Usar

### Verificar status, ferramentas e memória
```bash
taskpilot status
# ou sem instalar:
python -m taskpilot status
```

### Inicializar memória operacional em um projeto
```bash
taskpilot init --workspace /caminho/do/projeto
```

### Executar uma missão autônoma
```bash
taskpilot run "Crie um script Python que analisa vendas.csv, gere um relatório em Markdown e valide com testes."
```

### Modo interativo (REPL)
```bash
taskpilot repl
```

### Inspecionar memória operacional
```bash
taskpilot memory history
taskpilot memory rules
```

---

## Arquitetura

```text
TaskPilot/
├── taskpilot/
│   ├── agent.py         # Loop autônomo: Planejar -> Executar -> Resolver -> Verificar -> Entregar
│   ├── cli.py           # Interface de linha de comando (run, repl, init, status, memory)
│   ├── config.py        # Carregamento de .env e variáveis de ambiente
│   ├── llm.py           # Clientes OpenAI, Anthropic, Gemini e Ollama (stdlib)
│   ├── memory.py        # Memória operacional persistente + redação de segredos
│   ├── prompts.py       # Constituição e System Prompt completo do TaskPilot
│   ├── safety.py        # SafetyGuard para ações extraordinárias
│   └── tools/
│       ├── base.py      # Registro e contrato de ferramentas
│       ├── shell.py     # Execução PowerShell / Bash
│       ├── filesystem.py# Leitura, escrita, edição, busca e organização de arquivos
│       ├── documents.py # Word, Excel, PowerPoint, PDF, CSV, JSON, Markdown
│       ├── web.py       # HTTP fetch, navegador e Playwright
│       └── computer.py  # Captura de tela e automação GUI (pyautogui)
├── tests/               # Suíte de testes automatizados (unittest)
├── TASKPILOT_RULES.md
├── TASKPILOT_MEMORY.md
├── TASKPILOT_HISTORY.md
└── TASKPILOT_PROJECTS.md
```

---

## Testes

```bash
python -m unittest discover -s tests -v
```

---

## Licença

Distribuído sob a licença MIT. Consulte [LICENSE](LICENSE) para mais detalhes.

---

**RECEBA A MISSÃO. PLANEJE. EXECUTE. RESOLVA. VERIFIQUE. ENTREGUE.**
