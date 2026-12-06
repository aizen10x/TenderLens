# TenderLens

**Don't Just Compare Bids. Make Smarter Procurement Decisions.**

TenderLens is an AI-powered construction bid leveling and procurement decision-support platform. It helps general contractors and procurement teams compare vendor quotations against a common Bill of Quantities (BOQ), identify scope gaps and specification mismatches, calculate leveled costs, and evaluate vendor recommendations.

## Challenge

**Track 03 – Vertical Agents | Bid Leveling**

Construction bids for the same package often differ in scope, exclusions, units, and technical specifications. Comparing only quoted totals can hide additional costs and compliance issues.

TenderLens aims to make bid evaluation more structured, transparent, and evidence-informed.

## Key Capabilities

### 1. AI Scope-Gap & Normalization Engine
- Accepts BOQ and vendor quotation data.
- Processes tabular quotation files.
- Normalizes units for comparison.
- Identifies missing scope items and exclusions.
- Calculates leveled prices for vendor comparison.

### 2. Specification Substitution Detection
- Compares required BOQ specifications with vendor offerings.
- Highlights missing or mismatched technical specifications.
- Helps evaluators identify potential substitutions and compliance concerns.

### 3. Evidence-Based Award Intelligence
- Evaluates vendor compliance and leveled cost.
- Produces primary and alternate vendor recommendations.
- Explains important evaluation findings.
- Supports human review before the final award decision.

### Supporting Capabilities
- What-if price reduction simulation.
- Fix-to-Win negotiation assistance.
- AI assistant connected to tender analysis context.
- Audit history and award decision recording.
- Comparative PDF report generation.
- MCP tools for structured bid analysis workflows.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite |
| Styling | Tailwind CSS 4 |
| Backend | Python, FastAPI |
| Database | SQLite, SQLAlchemy |
| Data Processing | Pandas, NumPy, OpenPyXL |
| PDF Processing | PyMuPDF, ReportLab |
| AI Model | Qwen3:8B through Ollama |
| Agent Integration | Model Context Protocol (MCP), FastMCP |

## Architecture

1. Users upload a BOQ and vendor quotation files through the frontend.
2. The FastAPI backend processes the input and runs the bid analysis pipeline.
3. The analysis modules normalize data, validate quotation items, compare scope, and calculate leveled costs.
4. Vendor recommendation logic evaluates the analysis results.
5. The AI assistant uses the analysis context and MCP tools to answer relevant questions.
6. Users can review recommendations, record decisions, inspect audit history, and generate reports.

## Project Structure

```text
TenderLens/
├── backend/
│   └── app/
│       ├── api/
│       │   ├── ai_chat.py
│       │   ├── approvals.py
│       │   ├── analysis_history.py
│       │   └── pdf_reports.py
│       ├── core/
│       │   ├── ingest.py
│       │   ├── pipeline.py
│       │   ├── scope_analysis.py
│       │   ├── spec_analysis.py
│       │   ├── leveled_price.py
│       │   ├── recommendation.py
│       │   ├── validation.py
│       │   ├── units.py
│       │   ├── what_if.py
│       │   └── fix_to_win.py
│       ├── ai_assistant.py
│       ├── db.py
│       ├── main.py
│       ├── mcp_server.py
│       └── models.py
├── frontend/
│   ├── src/
│   │   ├── pages/
│   │   ├── services/
│   │   └── App.tsx
│   └── vite.config.ts
├── data/
├── docs/
├── tests/
├── requirements.txt
└── README.md
```

## Prerequisites

Install the following before running the project:

- Python 3.11 or compatible version.
- Node.js and npm.
- Git.
- Ollama, for the local AI assistant.

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/aizen10x/TenderLens.git
cd TenderLens
```

### 2. Set up the Python environment

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Start the backend

From the project root:

```powershell
uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend health check:

```text
http://127.0.0.1:8000/health
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

### 4. Set up the frontend

Open another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the frontend:

```text
http://localhost:5173
```

The Vite development server proxies `/api` and `/health` requests to the backend at `127.0.0.1:8000`.

### 5. Set up the local AI model

Install and start Ollama, then pull the configured model:

```bash
ollama pull qwen3:8b
```

Make sure the Ollama service is running locally. The AI assistant uses:

```text
http://localhost:11434/api/chat
```

Configured model:

```text
qwen3:8b
```

The AI assistant requires the local Ollama service to be available.

## MCP Server

TenderLens includes a FastMCP server exposing structured tools.

Run it from the project root:

```powershell
python -m backend.app.mcp_server
```

The server uses standard input/output (stdio) transport.

### Available MCP Tools

| Tool | Purpose |
|---|---|
| `analyze_bid` | Runs complete bid analysis |
| `compare_scope` | Compares vendor quotation scope against BOQ |
| `check_specifications` | Checks technical specification mismatches |
| `calculate_leveled_cost` | Calculates leveled quotation cost |
| `recommend_vendor` | Evaluates vendor results and recommends a vendor |
| `fix_to_win_advisor` | Generates vendor improvement and negotiation guidance |

The tools accept structured arguments and return JSON-compatible results.

## Main Backend API Routes

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Backend health check |
| POST | `/api/analyze` | Analyze uploaded bid files |
| POST | `/api/analyze-text` | Analyze quotation text |
| POST | `/api/extract-text` | Extract quotation text |
| GET | `/api/analyses` | Retrieve analysis history |
| GET | `/api/analyses/{analysis_id}` | Retrieve an analysis |
| POST | `/api/chat` | AI assistant |
| POST | `/api/analyses/{analysis_id}/what-if/price-reduction` | Price reduction simulation |
| POST | `/api/analyses/{analysis_id}/decisions` | Record an award decision |
| GET | `/api/analyses/{analysis_id}/audit` | Retrieve audit history |
| GET | `/api/analyses/{analysis_id}/report.pdf` | Generate comparative PDF report |

Additional tender and approval endpoints are also available.

For complete request and response schemas, run the backend and visit `/docs`.

## Testing and Build

Run the frontend production build:

```powershell
cd frontend
npm run build
```

Run the backend test scripts from the project root when the required environment and dependencies are available:

```powershell
python test_analyze_bid.py
python test_recommend_vendor.py
python test_fix_to_win.py
python test_mcp_execution.py
```

Additional test scripts are included in the repository.

## AI Model, Cost and Performance

- **Model:** Qwen3:8B
- **Runtime:** Local Ollama
- **Inference:** Runs on the user's local machine.
- **API token cost:** No external per-token API charge for local Ollama inference.
- **Electricity and hardware cost:** Not separately benchmarked.
- **Response time:** Hardware-dependent; a standardized benchmark has not yet been recorded.

## Human Review

TenderLens is designed as a decision-support system. Its vendor recommendations are intended to assist procurement professionals, not replace their judgment. Final award decisions remain with the authorized human evaluator.

## Security Notes

- Never commit `.env` files, API keys, passwords, or other secrets.
- Keep local database files and virtual environments out of version control.
- Use `.env.example` for documenting required environment variables without exposing secret values.

## Current Scope and Limitations

- The AI assistant depends on a running local Ollama service.
- AI response time depends on available hardware.
- Recommendations depend on the quality and completeness of uploaded quotation data.
- Human verification of specifications, exclusions, and final award decisions remains necessary.
- Model performance, per-run cost, and response-time benchmarks have not yet been standardized.

## Team

**Project:** TenderLens
**Institution:** KIIT University
**Challenge:** Track 03 – Vertical Agents, Bid Leveling

---

**TenderLens — Don't Just Compare Bids. Make Smarter Procurement Decisions.**
## Team

TenderLens is developed by a team of two contributors from **KIIT University**.

| Contributor | GitHub |
|---|---|
| Team Member 1 | [aizen10x](https://github.com/aizen10x) |
| Team Member 2 | [sdkcode-05](https://github.com/sdkcode-05) |

**Institution:** KIIT University