# DocuAgent --- Developer Guide & Codebase Walkthrough

This README is the internal learning guide for understanding the current
DocuAgent implementation: what each file does, what its functions are
responsible for, how requests flow through the system, and how to run
and test the code.

> **Implementation boundary:** This guide documents the features built
> so far. The `search_document` tool, document-aware agent workflow,
> persistent state, and frontend are planned work---not implemented
> functionality yet.

## 1. What is DocuAgent?

DocuAgent is a Python/FastAPI application that combines:

1.  Deterministic document parsing.
2.  Direct LLM-based document question answering.
3.  A tool-using agent powered by Gemini function calling.
4.  Backend-controlled tool execution.
5.  Validation, execution limits, retry handling, and automated tests.

A useful distinction:

-   **Parser:** extracts text using deterministic Python libraries.
-   **LLM integration:** sends text and an instruction to Gemini and
    receives generated output.
-   **Agent:** gives Gemini a set of tools, receives a tool-call
    request, executes the requested function in Python, returns the
    result to Gemini, and continues until a final answer is produced.

A model requesting a tool does not mean the model executes your code.
The application is responsible for execution.

## 2. Repository structure

``` text
document-parser-agent/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── document_parser.py
│   ├── llm.py
│   ├── agent.py
│   └── tools.py
├── tests/
│   ├── test_llm.py
│   └── test_tools.py
├── run_agent.py
├── .env
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

  -----------------------------------------------------------------------
  Path                                Responsibility
  ----------------------------------- -----------------------------------
  `app/__init__.py`                   Marks `app` as a Python package.

  `app/main.py`                       Creates the FastAPI application and
                                      exposes HTTP endpoints.

  `app/document_parser.py`            Extracts text from PDF and DOCX
                                      byte content.

  `app/llm.py`                        Calls Gemini for direct document
                                      Q&A and retries selected transient
                                      failures.

  `app/agent.py`                      Implements the Gemini tool-calling
                                      loop and tracks tool execution
                                      history.

  `app/tools.py`                      Defines calculator input
                                      validation, calculator logic, and
                                      tool dispatch.

  `tests/test_llm.py`                 Tests direct LLM retry behaviour
                                      using a mocked Gemini client.

  `tests/test_tools.py`               Tests arithmetic, invalid
                                      operations, argument validation,
                                      and unknown tools.

  `run_agent.py`                      Runs the calculator agent from the
                                      terminal without an HTTP request.

  `.env`                              Local secrets and configuration;
                                      must not be committed.

  `.env.example`                      Documents required environment
                                      variable names without real
                                      secrets.

  `requirements.txt`                  Python package dependencies.
  -----------------------------------------------------------------------

## 3. Request flows

### 3.1 Document extraction endpoint

The current API exposes a document extraction route in `app/main.py`.

``` mermaid
sequenceDiagram
    actor Client
    participant API as FastAPI (main.py)
    participant Parser as document_parser.py

    Client->>API: POST /documents/extract (PDF/DOCX)
    API->>API: Validate extension and file size
    API->>Parser: extract_text(file_bytes, filename)
    Parser->>Parser: Detect extension
    Parser->>Parser: Extract PDF or DOCX text
    Parser-->>API: Extracted text
    API-->>Client: JSON response
```

### 3.2 Direct document Q&A

``` mermaid
sequenceDiagram
    actor Client
    participant API as FastAPI
    participant Parser as Document Parser
    participant LLM as llm.py
    participant Gemini as Gemini API

    Client->>API: POST /documents/ask (file + instruction)
    API->>API: Validate input and size limits
    API->>Parser: Extract document text
    Parser-->>API: Document text
    API->>LLM: generate_answer(text, instruction)
    LLM->>Gemini: Send prompt
    Gemini-->>LLM: Generated answer
    LLM-->>API: Answer
    API-->>Client: JSON response
```

### 3.3 Agent tool-calling flow

``` mermaid
sequenceDiagram
    autonumber
    actor User
    participant Runner as run_agent.py
    participant Agent as app/agent.py
    participant Gemini as Gemini API
    participant Dispatcher as execute_tool()
    participant Validator as Pydantic
    participant Calculator as calculate()

    User->>Runner: Ask calculation question
    Runner->>Agent: ask_agent(instruction)
    Agent->>Gemini: Instruction + calculator declaration
    Gemini-->>Agent: function_call
    Agent->>Dispatcher: Tool name + arguments
    Dispatcher->>Validator: Validate arguments
    Validator-->>Dispatcher: Validated input
    Dispatcher->>Calculator: Execute operation
    Calculator-->>Dispatcher: Numeric result
    Dispatcher-->>Agent: Structured result
    Agent->>Gemini: function_result + previous interaction ID
    Gemini-->>Agent: Final answer or another function_call
    Agent-->>Runner: Answer + execution history
    Runner-->>User: Print result
```

## 4. File-by-file walkthrough

### 4.1 `app/main.py` --- HTTP application layer

**Purpose:** This is the FastAPI entry point. It translates HTTP
requests into calls to the parsing and LLM service functions.

The implementation built in this project includes:

-   A FastAPI application instance.
-   `GET /` and `GET /health` endpoints.
-   `POST /documents/extract` for PDF/DOCX text extraction.
-   `POST /documents/ask` for asking Gemini a question about an uploaded
    document.

Important responsibilities in the endpoints:

-   Check that the uploaded file has a supported extension.
-   Enforce the configured upload-size limit.
-   Read uploaded bytes.
-   Call `extract_text()` to parse the document.
-   For document Q&A, check that extracted text exists and enforce a
    text-length limit.
-   Call `generate_answer()` without blocking the async request event
    loop.
-   Convert failures into appropriate HTTP responses and log unexpected
    exceptions.

**Why `asyncio.to_thread()` is used:** The endpoint is asynchronous, but
the Gemini SDK call used by `generate_answer()` is synchronous. Running
that blocking function in a worker thread prevents it from blocking the
event loop while the network request is in progress.

### 4.2 `app/document_parser.py` --- deterministic extraction

**Purpose:** Convert uploaded file bytes into plain text. This module
does not use an LLM.

Main function:

#### `extract_text(file_content: bytes, filename: str) -> str`

Responsibilities:

1.  Use `Path(filename).suffix.lower()` to identify the extension.
2.  For `.pdf`, wrap bytes in `BytesIO`, create a `PdfReader`, extract
    text from each page, and join the page text.
3.  For `.docx`, wrap bytes in `BytesIO`, load a `Document`, extract
    paragraph text, and join paragraphs.
4.  Raise `ValueError` for unsupported formats.

**Why accept bytes?** The parser does not need to know about FastAPI's
`UploadFile` or an on-disk temporary file. It receives content and a
filename, which makes it easier to reuse and unit-test.

**Limitations:** Text extraction is not OCR. A scanned PDF with page
images may return little or no text. Tables, headers, footers, layout,
and complex document structure may need more advanced parsing later.

### 4.3 `app/llm.py` --- direct Gemini integration

**Purpose:** Handle a conventional LLM request where the application
supplies the document text and instruction and Gemini returns an answer.

Main function:

#### `generate_answer(document_text: str, instruction: str) -> str`

Responsibilities:

1.  Read `GEMINI_API_KEY` from the environment.
2.  Fail clearly if the key is missing.
3.  Create a Gemini client.
4.  Construct a prompt containing the document text and user
    instruction.
5.  Call the configured Gemini model.
6.  Return `response.output_text`.
7.  Retry selected temporary failures.
8.  Re-raise errors that are permanent or remain after all attempts.

Related constants and helper:

-   `MAX_ATTEMPTS`: maximum application-level attempts.
-   `RETRYABLE_STATUS_CODES`: HTTP status codes considered transient.
-   `is_retryable_error(error)`: checks the status/code and selected
    temporary error messages.

#### Retry behaviour

The implementation uses exponential backoff with jitter:

``` text
delay = (2 ** (attempt - 1)) + random.uniform(0, 0.3)
```

With three attempts, the approximate waits before retries are one second
and two seconds, plus jitter.

**Why retry selectively?** A temporary overload or server error may
recover. An invalid API key or malformed request will not be fixed by
repeating the same request.

**Important implementation note:** The Google SDK may also perform its
own retries. Before production use, understand and coordinate SDK-level
retries with application-level retries so total attempts and latency
remain bounded.

### 4.4 `app/tools.py` --- tool definitions and execution

**Purpose:** Implement the actual Python functions Gemini is allowed to
request. This module is the backend execution boundary.

#### `CalculateInput`

A Pydantic model that validates calculator arguments:

-   `a`: first numeric operand.
-   `b`: second numeric operand.
-   `operation`: one of `add`, `subtract`, `multiply`, or `divide`.
-   `ConfigDict(extra="forbid")`: rejects extra fields rather than
    silently accepting unexpected arguments.

The `Literal` type restricts the operation to the allowed values.

#### `calculate(a, b, operation)`

Executes one explicitly supported arithmetic operation.

-   `add`: returns `a + b`.
-   `subtract`: returns `a - b`.
-   `multiply`: returns `a * b`.
-   `divide`: returns `a / b`, but raises `ValueError` when the divisor
    is zero.
-   Any unsupported operation raises `ValueError`.

The implementation deliberately avoids `eval()`. Never use `eval()` to
execute arbitrary model-generated expressions.

#### `execute_tool(name, arguments)`

This is the tool dispatcher.

Responsibilities:

1.  Check the requested tool name against the allowlist.
2.  Reject unknown tools.
3.  Validate the arguments with `CalculateInput.model_validate()`.
4.  Call `calculate()` using the validated model data.
5.  Return a structured success result:

``` python
{"ok": True, "result": 50}
```

6.  Convert Pydantic validation errors and expected `ValueError`s into
    structured error results:

``` python
{"ok": False, "error": "Cannot divide by zero"}
```

**Why return structured errors?** A tool failure should be observable
and can be passed back to Gemini as a function result. It should not
automatically crash the entire orchestration process.

### 4.5 `app/agent.py` --- agent orchestration

**Purpose:** Connect Gemini's function-calling decisions to the backend
tool dispatcher.

This is the core agent module.

#### Constants

-   `MODEL`: Gemini model used by the agent.
-   `MAX_TOOL_CALLS`: maximum total tool invocations in one agent
    request.
-   `MAX_TOOL_ROUNDS`: maximum interaction rounds.

#### `CALCULATOR_TOOL`

A function declaration sent to Gemini. It describes:

-   Tool name: `calculate`.
-   What the tool does.
-   Its input properties.
-   The permitted operation values.
-   Required arguments.

This declaration describes a capability; it does not execute the
function.

#### `ask_agent(instruction: str) -> dict`

Responsibilities:

1.  Check for `GEMINI_API_KEY`.
2.  Create a Gemini client.
3.  Send the user's instruction and calculator tool declaration to
    Gemini.
4.  Inspect the returned interaction steps for `function_call` items.
5.  If there are no function calls, return the final answer and history.
6.  For each function call, invoke `execute_tool()` in the backend.
7.  Enforce the total tool-call limit.
8.  Append tool name, arguments, result, status, and round to the
    history.
9.  Send `function_result` items to Gemini using the previous
    interaction ID.
10. Continue until Gemini returns a final answer or a configured limit
    is reached.

The return value has this shape:

``` python
{
    "answer": "The total cost including GST is 59000 rupees.",
    "history": [
        {
            "tool": "calculate",
            "arguments": {
                "a": 50000,
                "b": 0.18,
                "operation": "multiply"
            },
            "result": {
                "ok": True,
                "result": 9000.0
            },
            "status": "success",
            "round": 1
        }
    ]
}
```

**Important concepts:**

-   **Tool declaration:** tells the model what it may request.
-   **Function call:** structured request returned by Gemini.
-   **Dispatcher:** maps an allowed tool name to Python code.
-   **Function result:** sends the backend execution result back to
    Gemini.
-   **Agent loop:** repeats model → tool request → backend execution →
    tool result → model until completion.
-   **Execution history:** records what happened during this run.

**Current limitations to address later:**

-   History is in memory and returned only at the end; it is not
    persisted.
-   Tool errors are returned to the model, but the orchestration should
    receive further tests for recovery behaviour.
-   The current tool set contains only a calculator.
-   Add explicit handling for malformed model responses, duplicate call
    IDs, provider errors, and request deadlines before production use.

### 4.6 `run_agent.py` --- local agent runner

**Purpose:** Exercise the agent without going through an HTTP endpoint.

It loads environment variables from `.env`, calls `ask_agent()` with a
sample instruction, prints the final answer, and prints each
execution-history entry.

This is a convenient manual integration test for the Gemini
function-calling flow.

### 4.7 `tests/test_llm.py` --- LLM retry tests

These tests replace the real Gemini client with a mock. They do not make
network requests.

The fixture typically:

-   Sets a fake `GEMINI_API_KEY`.
-   Replaces `genai.Client` with a mock client.
-   Replaces `time.sleep` with a no-op to avoid waiting.

Tests cover:

  -----------------------------------------------------------------------
  Test                                Behaviour checked
  ----------------------------------- -----------------------------------
  `test_success_on_first_attempt`     One successful model response; no
                                      retry.

  `test_success_after_retries`        Two transient failures followed by
                                      success.

  `test_non_retryable_error`          Permanent error is raised without
                                      retrying.

  `test_failure_after_all_attempts`   Error is raised after the maximum
                                      attempts.
  -----------------------------------------------------------------------

### 4.8 `tests/test_tools.py` --- calculator and tool tests

Tests cover:

-   Addition.
-   Subtraction.
-   Multiplication.
-   Division.
-   Division by zero.
-   Unsupported operation.
-   Successful tool dispatch.
-   Invalid tool arguments.
-   Division-by-zero error returned as structured output.
-   Unknown tool rejection.

The current suite contains six calculator tests and four tool-dispatch
tests.

## 5. How to run the project

### Create and activate a virtual environment

``` bash
python -m venv venv
source venv/bin/activate
```

### Install dependencies

``` bash
pip install -r requirements.txt
```

### Configure Gemini

Create `.env` in the project root:

``` env
GEMINI_API_KEY=your_api_key_here
```

Never commit this file. Confirm `.env` is covered by `.gitignore`. Keep
`.env.example` free of real credentials.

### Run the API

``` bash
uvicorn app.main:app --reload
```

Open:

-   API root: `http://127.0.0.1:8000/`
-   Health: `http://127.0.0.1:8000/health`
-   Interactive API docs: `http://127.0.0.1:8000/docs`

### Run the standalone agent

``` bash
python run_agent.py
```

### Run automated tests

Prefer:

``` bash
python -m pytest -v
```

This invokes pytest through the active Python interpreter and avoids
some executable/import-path mismatches.

The last verified suite had **14 passing tests**.

## 6. Dependencies and their roles

The project has used these dependencies:

  Package               Why it is used
  --------------------- ------------------------------------------------
  `fastapi`             API framework.
  `uvicorn[standard]`   ASGI development server.
  `python-dotenv`       Loads `.env` configuration.
  `python-multipart`    Parses multipart file-upload requests.
  `pypdf`               Reads PDF text.
  `python-docx`         Reads DOCX paragraphs.
  `google-genai`        Gemini SDK and Interactions API.
  `pytest`              Automated test runner.
  `pydantic`            Input schema validation; also used by FastAPI.

Keep `requirements.txt` aligned with the actual installed dependencies.
If tests are intended to run in development/CI, include `pytest` in the
project's development dependency setup.

## 7. Engineering concepts learned so far

### Deterministic code versus model reasoning

Parsing a PDF and adding two numbers are deterministic operations. The
LLM is useful for understanding natural-language instructions and
choosing which capability to use; it should not replace deterministic
code where deterministic code is appropriate.

### Tool calling is not code execution by the model

The model returns a structured function-call request. Your application
decides whether the requested tool is allowed, validates the inputs,
executes the function, and returns the result.

### Input validation is a trust boundary

Model-generated arguments are external input. Validate types, allowed
values, ranges, and extra fields before execution. For future tools,
also validate authorization and resource access.

### Retries and backoff

Transient network/provider errors may recover. Exponential backoff
spaces retries out; jitter avoids synchronized retry bursts. Retries
need a total deadline and must be coordinated with SDK retries.

### Mocks and isolated tests

Mocks let tests simulate success and failure without relying on a live
API. This makes tests faster and repeatable.

### Separation of responsibilities

-   `main.py`: HTTP concerns.
-   `document_parser.py`: file parsing.
-   `llm.py`: direct LLM request.
-   `agent.py`: orchestration and model/tool interaction.
-   `tools.py`: tool implementation, validation, and dispatch.
-   `tests/`: verifies behaviour.

## 8. Current status versus next steps

### Implemented

-   [x] FastAPI application and health endpoints.
-   [x] PDF and DOCX text extraction.
-   [x] Document question answering with Gemini.
-   [x] Transient error retry logic.
-   [x] Calculator tool.
-   [x] Gemini native function calling.
-   [x] Backend tool dispatcher.
-   [x] Pydantic argument validation.
-   [x] Tool-call and round limits.
-   [x] In-memory tool execution history.
-   [x] 14 automated tests passing.

### Planned

-   [ ] Implement `search_document` over extracted document text.
-   [ ] Pass document context into the agent.
-   [ ] Support a task that searches a document and then calculates from
    the extracted value.
-   [ ] Add automated tests for `ask_agent()` with a mocked Gemini
    interaction sequence.
-   [ ] Add tests for tool-call limits and agent-round limits.
-   [ ] Add a FastAPI endpoint for agent execution.
-   [ ] Persist execution history and conversation state.
-   [ ] Add structured logging, timeouts, and request-level deadlines.
-   [ ] Evaluate semantic retrieval, embeddings, and a vector database
    if keyword retrieval is insufficient.
-   [ ] Build a frontend.

## 9. Suggested next learning exercise

Implement `search_document` as a deterministic Python tool before
introducing embeddings.

A first version can:

1.  Receive the extracted document text and a search query.
2.  Search for relevant terms or matching text segments.
3.  Return a small number of relevant snippets with their locations or
    page metadata when available.
4.  Return a structured "not found" result when no useful match exists.

Then expose it through a function declaration in `agent.py`. The agent
should be able to search first and call `calculate` based on information
it found.

This will turn the current calculator demonstration into a
document-grounded multi-tool workflow.

------------------------------------------------------------------------

## 10. Quick mental model

``` text
main.py
  ├── document_parser.py  -> Extract text
  ├── llm.py              -> Direct document Q&A
  └── agent.py            -> Agent decision/execution loop
                              └── tools.py
                                    ├── CalculateInput
                                    ├── calculate()
                                    └── execute_tool()

tests/
  ├── test_llm.py
  └── test_tools.py
```

When debugging, start at the boundary where the failure occurs:

-   Upload/API validation problem → `main.py`
-   Wrong or empty extracted text → `document_parser.py`
-   Direct Gemini request/retry problem → `llm.py`
-   Function call not detected or loop problem → `agent.py`
-   Invalid calculation or tool dispatch problem → `tools.py`
-   Regression → corresponding test module

**Keep this guide updated as the implementation changes.** In
particular, move planned features into the implemented section only
after their code and tests exist.
