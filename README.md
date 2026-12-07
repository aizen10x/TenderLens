# TenderLens

**Don't Just Compare Bids. Make Smarter Procurement Decisions.**

TenderLens is an AI-powered construction bid leveling and procurement decision-support platform. It helps construction companies and procurement teams evaluate vendor quotations against a common Bill of Quantities (BOQ), identify scope gaps and specification mismatches, compare leveled costs, and make evidence-based procurement decisions.

## Challenge

**Track 03 – Vertical Agents | Bid Leveling**

Bids for the same construction package rarely cover exactly the same scope. Differences in quantities, materials, exclusions, specifications, and pricing make direct price comparisons unreliable.

TenderLens brings these differences into a structured comparison workflow so procurement teams can make more informed decisions.

## Project Workflow

1. **Previous Analysis** – View previously saved tender analyses.
2. **Upload Documents** – Upload the BOQ, optional technical specification PDF, and multiple vendor quotations. The platform also supports WhatsApp-style quotation extraction.
3. **Comparison Dashboard** – Review normalized vendor quotations, scope differences, technical compliance, and pricing.
4. **USP 1: AI Scope-Gap & Normalization Engine** – Identifies missing items, exclusions, unit differences, and calculates leveled prices.
5. **USP 2: Specification Substitution Detector** – Compares required technical specifications with vendor offerings and highlights mismatches or potential substitutions.
6. **USP 3: Evidence-Based Award Intelligence** – Evaluates vendor findings and provides a recommendation with supporting reasons and risk-aware cost information.
7. **What-If Simulator** – Explore how price changes can affect the comparison.
8. **Fix-to-Win** – Provides vendor-specific improvement and negotiation guidance.
9. **Review & Approve** – Review the proposed award decision and record the final human decision.
10. **Audit Trail & Edit History** – Review recorded decision and analysis history.
11. **AI Assistant** – Ask questions about the tender and its analysis context.

## Core Capabilities

### USP 1 – AI Scope-Gap & Normalization Engine
- Processes BOQ and vendor quotation data.
- Supports CSV and Excel quotation inputs.
- Normalizes units for consistent comparison.
- Identifies included, missing, excluded, and partial scope items.
- Calculates leveled prices to make vendor comparisons more meaningful.

### USP 2 – Specification Substitution Detector
- Uses BOQ requirements and optional technical specification PDF input.
- Compares required specifications against vendor offerings.
- Highlights mismatched, missing, or potentially downgraded materials.
- Provides findings to support technical evaluation.

**PDF limitation:** Technical specification extraction currently supports selectable text in PDF files. Scanned/image-only PDFs requiring OCR are not supported.

### USP 3 – Evidence-Based Award Intelligence
- Evaluates scope, technical compliance, and leveled pricing.
- Identifies recommended vendors and suitable alternatives.
- Presents supporting reasons and risk-related findings.
- Keeps the final award decision with the authorized human evaluator.

### Supporting Features
- Previous tender analysis history.
- WhatsApp-style quotation extraction.
- What-If price reduction simulator.
- Fix-to-Win vendor negotiation assistance.
- Review and approval workflow.
- Audit trail and edit history.
- Comparative PDF reporting.
- AI Assistant connected to tender analysis context through MCP tools.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite |
| Styling | Tailwind CSS |
| Backend | Python, FastAPI |
| Database | SQLite, SQLAlchemy |
| Data Processing | Pandas, NumPy, OpenPyXL |
| PDF Processing | PyMuPDF, ReportLab |
| AI Model | Qwen3:8B through Ollama |
| Agent Integration | Model Context Protocol (MCP), FastMCP |

## Architecture

1. Users upload BOQ, technical specifications, and vendor quotation documents through the frontend.
2. The FastAPI backend validates and processes the uploaded data.
3. The analysis pipeline normalizes quotation data and evaluates scope and technical specifications.
4. Leveled pricing and vendor recommendation modules generate comparison results.
5. Users explore the results through comparison, simulation, and negotiation workflows.
6. Review and approval actions can be recorded for auditability.
7. The AI Assistant uses the tender analysis context and MCP tools to answer questions.

## Project Structure

```text
TenderLens/
├── backend/
│   └── app/
│       ├── api/
│       ├── core/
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
│   └── golden/
├── docs/
├── tests/
├── requirements.txt
└── README.md
```

## Prerequisites

- Python 3.11 or compatible version.
- Node.js and npm.
- Git.
- Ollama, for the local AI Assistant.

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
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend health check:

`http://127.0.0.1:8000/health`

API documentation:

`http://127.0.0.1:8000/docs`

### 4. Start the frontend

Open another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open:

`http://localhost:5173`

The Vite development server proxies API requests to the local backend.

### 5. Set up the AI Assistant

Install Ollama and download the configured model:

```powershell
ollama pull qwen3:8b
```

The AI Assistant uses the local Ollama service at:

`http://localhost:11434`

The AI Assistant requires Ollama to be running. Its response time depends on the available hardware and may be slow on CPU-only systems.

## Testing and Build

Run backend tests from the project root:

```powershell
python -m pytest -q
```

Build the frontend:

```powershell
cd frontend
npm run build
```

### Current Verification

- Backend automated test suite: **89 tests passed**.
- Frontend TypeScript compilation and Vite production build: **passed**.
- AI Assistant response performance: known limitation; further optimization is deferred.

## Limitations

- The AI Assistant requires a locally running Ollama service.
- AI response speed depends on the user's hardware and can be slow on CPU-only machines.
- Technical specification PDF extraction currently requires selectable text; OCR for scanned PDFs is not included.
- Vendor analysis depends on the accuracy and completeness of uploaded quotation data.
- Final technical verification and procurement award decisions require human review.

## Human Review

TenderLens is a procurement decision-support platform. Its recommendations assist evaluators but do not replace professional judgment. The final award decision remains with the authorized buyer.
