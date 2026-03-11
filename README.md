# 🤖 AI QA Agent

An intelligent, LLM-powered QA automation agent that can autonomously test web applications. It uses a custom JavaScript-based DOM extraction engine to identify interactive elements, then leverages an LLM (local or cloud) to plan and execute test actions — all through a real browser powered by Playwright.

![Python](https://img.shields.io/badge/Python-3.12+-blue?logo=python)
![Playwright](https://img.shields.io/badge/Playwright-Browser%20Automation-green?logo=playwright)
![Ollama](https://img.shields.io/badge/Ollama-Local%20LLM-orange)

---

## ✨ Features

| Feature | Description |
|---|---|
| **🎯 Instruction Mode** | Give the agent a plain-English test case and watch it execute step-by-step |
| **🔍 Exploratory Mode** | Let the agent autonomously explore your app to discover bugs and edge cases |
| **🧠 Multi-LLM Support** | Works with OpenAI, Anthropic, Google Gemini, Grok, or **local models via Ollama** |
| **📍 Precision Coordinate Clicking** | Uses bounding-box coordinates for pixel-perfect interaction |
| **🔁 Loop Detection** | Automatically detects and breaks out of repeated action loops |
| **🎨 Visual Highlighting** | Highlights elements on screen with colored overlays as it interacts |
| **📊 Action Feedback** | The LLM learns from success/failure of previous actions to self-correct |
| **🖥️ Viewport-Aware** | Only extracts elements visible on screen — no wasted tokens on hidden content |
| **🧹 Smart Deduplication** | Removes nested/redundant interactive elements to reduce noise |
| **🐛 Auto Bug Reports** | Generates markdown bug reports with screenshots on error detection |

---

## 🏗️ Architecture

```
┌─────────────┐     ┌──────────────┐     ┌──────────────┐
│   Runner    │────▶│   Planner    │────▶│   Executor   │
│ (Orchestor) │     │  (LLM Brain) │     │ (Playwright) │
└──────┬──────┘     └──────┬───────┘     └──────┬───────┘
       │                   │                     │
       ▼                   ▼                     ▼
┌──────────────┐   ┌──────────────┐     ┌──────────────┐
│  JS Snippet  │   │Element Ranker│     │  Visual      │
│ (DOM Extract)│   │  (Filter)    │     │  Highlight   │
└──────────────┘   └──────────────┘     └──────────────┘
```

---

## 📦 Installation

### Prerequisites
- **Python 3.12+**
- **Ollama** (for local LLM) — [Download here](https://ollama.com/)

### 1. Clone the Repository

```bash
git clone https://github.com/singhsumit880/qa_agent.git
cd qa_agent
```

### 2. Create a Virtual Environment

```bash
python -m venv venv

# Windows
.\venv\Scripts\Activate.ps1

# macOS / Linux
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Install Playwright Browsers

```bash
playwright install chromium
```

### 5. Configure Environment

Copy the template and add your API keys:

```bash
cp .env.template .env
```

Edit `.env` with your preferred LLM provider:

```env
# Choose your provider: openai, anthropic, gemini, grok, or ollama
DEFAULT_LLM_PROVIDER=ollama

# If using Ollama (recommended for local/free usage):
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:14b

# If using cloud APIs, add your keys:
# OPENAI_API_KEY=sk-...
# ANTHROPIC_API_KEY=sk-ant-...
# GEMINI_API_KEY=AI...
```

### 6. Setup Local LLM (Ollama)

```bash
# Pull a recommended model (requires ~9GB RAM)
ollama run qwen2.5:14b

# Or use a smaller model (~5GB RAM)
ollama run llama3.1
```

---

## 🚀 Usage

### Instruction Mode
Give the agent a specific test case to execute:

```bash
python main.py --mode instruction \
  --url "https://example.com" \
  --prompt "Search for a jacket and add it to my cart."
```

### Exploratory Mode
Let the agent freely explore and hunt for bugs:

```bash
python main.py --mode exploratory \
  --url "https://example.com"
```

### Command-Line Arguments

| Argument | Required | Description |
|----------|----------|-------------|
| `--mode` | ✅ | `instruction` or `exploratory` |
| `--url` | ✅ | Target URL to test |
| `--prompt` | Instruction mode only | Plain-English test case description |

---

## 📁 Project Structure

```
qa_agent/
├── main.py                          # CLI entry point
├── requirements.txt                 # Python dependencies
├── .env.template                    # Environment config template
│
├── src/
│   ├── agents/
│   │   ├── planner.py               # LLM-powered action planner
│   │   └── executor.py              # Playwright action executor
│   │
│   ├── config/
│   │   ├── settings.py              # Pydantic config loader
│   │   └── logger.py                # Logging setup
│   │
│   ├── llm/
│   │   └── provider.py              # Multi-provider LLM client
│   │
│   ├── observation/
│   │   ├── accessibility_tree.py    # JS DOM extraction + parser
│   │   └── element_ranker.py        # Interactive element filter
│   │
│   ├── runners/
│   │   ├── instruction_mode.py      # Instruction test runner
│   │   └── exploratory_mode.py      # Exploratory test runner
│   │
│   └── state/
│       ├── state_graph.py           # Screen state tracking
│       └── ui_hasher.py             # UI fingerprinting
│
├── bug_reports/                     # Auto-generated bug reports
├── logs/                            # Exploration reports
└── tests/
    └── dummy_app/                   # Test HTML pages
```

---

## ⚙️ Configuration

All settings are managed via the `.env` file:

| Variable | Default | Description |
|----------|---------|-------------|
| `DEFAULT_LLM_PROVIDER` | `ollama` | LLM provider to use |
| `OLLAMA_MODEL` | `qwen2.5:14b` | Local model name |
| `MAX_STEPS` | `50` | Maximum actions per test run |
| `HEADLESS` | `false` | Set to `true` to hide the browser |
| `TIMEOUT_SECONDS` | `30` | Action timeout |

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📝 License

This project is open source and available under the [MIT License](LICENSE).
