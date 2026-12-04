# DocuAgent --- AI-Powered Document Intelligence

> An evolving AI agent project that combines document extraction, LLM
> reasoning, native tool calling, and controlled backend execution.

[![Python](https://img.shields.io/badge/Python-3.14-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688)](https://fastapi.tiangolo.com/)
[![Gemini](https://img.shields.io/badge/LLM-Google%20Gemini-4285F4)](https://ai.google.dev/)
[![Tests](https://img.shields.io/badge/Tests-14%20passing-success)](#testing)

## Overview

DocuAgent is a hands-on AI engineering project exploring how to move
from a conventional LLM-powered application to a tool-using AI agent.

The application currently provides a backend foundation for uploading
and extracting text from PDF and DOCX documents, asking Gemini questions
about extracted content, and executing model-requested tools through a
controlled Python backend.

The first agent tool is a calculator. Gemini can decide when it needs
arithmetic, request one or more calculations, receive their results, and
produce a final response. Tool arguments are validated with Pydantic,
execution errors are returned as structured results, and tool execution
is bounded and recorded.

The project is being developed incrementally, with an emphasis on
understanding the underlying engineering rather than hiding
orchestration behind an agent framework.

## Current capabilities

-   **Document ingestion:** Accepts PDF and DOCX uploads through
    FastAPI.
-   **Text extraction:** Extracts text from PDFs using `pypdf` and DOCX
    files using `python-docx`.
-   **Document Q&A:** Sends extracted document text and a user
    instruction to Google Gemini.
-   **LLM resilience:** Retries selected transient Gemini failures using
    exponential backoff and jitter.
-   **Native function calling:** Exposes a calculator tool to Gemini
    using a function declaration.
-   **Backend-controlled execution:** The model requests tools; the
    application validates and executes them.
-   **Input validation:** Uses Pydantic models to validate calculator
    arguments and reject unexpected fields.
-   **Execution safeguards:** Limits tool calls and agent rounds.
-   **Execution trace:** Records tool name, arguments, result, status,
    and round for each invocation.
-   **Automated tests:** Tests retry behaviour and calculator/tool
    validation without making real Gemini requests.

## High-level architecture

``` mermaid
flowchart TB
    U[User / Client]
    API[FastAPI Application]
    EXT[Document Extraction Layer]
    LLM[Gemini LLM Integration]
    AGENT[Agent Orchestrator]
    TOOLS[Tool Execution Layer]
    VALIDATE[Pydantic Validation]
    CALC[Calculator Tool]
    TRACE[Execution History]

    U --> API
    API --> EXT
    EXT --> API
    API --> LLM
    API --> AGENT
    AGENT <--> LLM
    AGENT --> TOOLS
    TOOLS --> VALIDATE
    VALIDATE --> CALC
    CALC --> TOOLS
    TOOLS --> TRACE
    AGENT --> API
    LLM --> API
    API --> U
```

### Agent tool-calling sequence

``` mermaid
sequenceDiagram
    autonumber
    actor User
    participant API as FastAPI / Client
    participant Agent as DocuAgent Orchestrator
    participant Gemini as Gemini API
    participant Executor as Python Tool Executor
    participant Calculator as Calculator

    User->>API: Submit instruction
    API->>Agent: ask_agent(instruction)
    Agent->>Gemini: Instruction + tool declaration
    Gemini-->>Agent: Function call request
    Agent->>Executor: execute_tool(name, arguments)
    Executor->>Executor: Validate arguments with Pydantic
    Executor->>Calculator: Execute approved operation
    Calculator-->>Executor: Calculation result
    Executor-->>Agent: Structured tool result
    Agent->>Gemini: Function result + previous interaction ID
    Gemini-->>Agent: Final answer (or another tool call)
    Agent-->>API: Answer + execution history
    API-->>User: Result
```

## Technology stack

  -----------------------------------------------------------------------
  Area                    Technology              Purpose
  ----------------------- ----------------------- -----------------------
  Language                Python                  Backend and tool
                                                  implementation

  API                     FastAPI                 HTTP endpoints and file
                                                  uploads

  ASGI server             Uvicorn                 Local API server

  LLM                     Google Gemini           Document Q&A and tool
                          (`google-genai`)        selection

  PDF parsing             `pypdf`                 PDF text extraction

  DOCX parsing            `python-docx`           Word document text
                                                  extraction

  Validation              Pydantic                Validate tool arguments

  Configuration           `python-dotenv`         Load local environment
                                                  variables

  Testing                 `pytest`                Automated tests

  Test doubles            `unittest.mock`         Simulate Gemini
                                                  responses and failures
  -----------------------------------------------------------------------

## Key engineering decisions

### 1. Separate LLM calls from agent orchestration

`app/llm.py` handles a direct LLM request for document Q&A.
`app/agent.py` owns the agent loop: presenting tools to Gemini,
detecting function-call requests, invoking backend functions, and
sending results back to the model.

### 2. Keep tool execution in the backend

Gemini does not execute Python code. It returns a structured request.
The backend checks the tool name, validates arguments, and invokes the
corresponding implementation. This preserves application control over
executable actions.

### 3. Validate model-generated arguments

LLM output is treated as untrusted input. Pydantic validates the
calculator's numeric arguments and restricts the operation to an
explicit set. Unknown tools and invalid inputs are rejected.

### 4. Bound agent execution

The orchestrator enforces limits on tool calls and interaction rounds.
This helps prevent uncontrolled tool execution loops.

### 5. Test external integrations without depending on them

The tests mock the Gemini client and replace retry sleeps. This makes
failure scenarios deterministic, fast, and independent of API
availability.

## Project structure

``` text
document-parser-agent/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI application and HTTP endpoints
│   ├── document_parser.py   # PDF and DOCX text extraction
│   ├── llm.py               # Direct Gemini document Q&A and retries
│   ├── agent.py             # Gemini tool-calling orchestration
│   └── tools.py              # Calculator, validation, tool dispatch
├── tests/
│   ├── test_llm.py           # Retry and LLM integration unit tests
│   └── test_tools.py         # Calculator and tool validation tests
├── run_agent.py              # Local runner for the calculator agent
├── .env.example              # Example environment configuration
├── .gitignore
├── requirements.txt
└── README.md
```

## Run locally

### Prerequisites

-   Python 3.11+ (the project has been exercised in a Python 3.14.6
    virtual environment)
-   A Google Gemini API key

### Setup

``` bash
git clone <your-repository-url>
cd document-parser-agent

python -m venv venv
source venv/bin/activate

pip install -r requirements.txt
```

Create a `.env` file:

``` env
GEMINI_API_KEY=your_api_key_here
```

Do not commit `.env` or expose API keys in source code.

### Start the API

``` bash
uvicorn app.main:app --reload
```

Open the interactive API documentation at:

``` text
http://127.0.0.1:8000/docs
```

### Run the agent demonstration

``` bash
python run_agent.py
```

The demonstration asks the agent to calculate a project cost including
GST. Gemini may request multiple calculator calls---for example,
calculate the GST amount and then add it to the base cost.

### Run tests

``` bash
python -m pytest -v
```

The current test suite contains 14 tests covering: - First-attempt LLM
success. - Recovery after transient LLM failures. - Non-retryable LLM
errors. - Exhaustion of retry attempts. - Calculator arithmetic
operations. - Division-by-zero handling. - Invalid operations. - Tool
argument validation. - Unknown tool rejection.

## Current implementation status

  -----------------------------------------------------------------------
  Component                           Status
  ----------------------------------- -----------------------------------
  FastAPI foundation and health       Implemented
  endpoint                            

  PDF/DOCX text extraction            Implemented

  Document Q&A using Gemini           Implemented

  Retry with exponential backoff and  Implemented
  jitter                              

  Calculator tool                     Implemented

  Gemini native function calling      Implemented

  Pydantic tool argument validation   Implemented

  Tool-call and agent-round limits    Implemented

  In-memory execution history         Implemented

  Automated tests (14 passing)        Implemented

  `search_document` agent tool        Planned

  Agent integration with document     Planned
  context                             

  Persistent agent state /            Planned
  conversation history                

  Frontend                            Planned

  Semantic search / embeddings /      Future consideration
  vector database                     
  -----------------------------------------------------------------------

## Scope and limitations

This is an actively evolving learning and engineering project, not a
production-ready document platform yet.

-   The current agent demonstration uses a calculator; document
    retrieval is the next planned tool.
-   Execution history is currently in memory and is not persisted across
    requests.
-   The document parser extracts text; scanned PDFs requiring OCR are
    not yet covered.
-   The retry policy is intentionally basic and should be reviewed
    against SDK retry behaviour, rate limits, deadlines, and production
    observability before deployment.
-   Uploaded documents and prompts should not contain confidential data
    unless the applicable provider data-handling terms and
    organizational requirements have been reviewed.

## Engineering focus

The project is designed to demonstrate practical understanding of:

-   API and service boundaries.
-   Document ingestion and parsing.
-   LLM integration and failure handling.
-   Function/tool calling.
-   Agent orchestration loops.
-   Input validation and execution controls.
-   Unit testing with mocks.
-   Observability through execution traces.

## Roadmap

1.  Add a `search_document` tool over extracted document text.
2.  Pass document context into the agent and support document-grounded
    multi-tool tasks.
3.  Add tests for agent orchestration, tool-call limits, and model
    failures.
4.  Integrate the agent into a FastAPI endpoint.
5.  Introduce persistent execution state and conversation history.
6.  Evaluate semantic retrieval and a vector store when keyword-based
    retrieval is insufficient.
7.  Add a frontend and production-grade operational controls.

------------------------------------------------------------------------

**DocuAgent** --- learning and building practical AI agent engineering
from the backend up.
