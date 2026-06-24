# AgentOS (Agent Operating System)

AgentOS is a production-grade, trust-first operating system designed to make autonomous AI agents completely observable, auditable, explainable, replayable, and governable. 

Within five years, enterprises will run millions of autonomous agents making high-stakes decisions in healthcare, finance, defense, research, law, and infrastructure. The primary challenge is not intelligence—**the primary challenge is trust.** AgentOS is the operating system designed to solve that challenge.

---

## Architecture Overview

AgentOS decouples core LLM inference from execution state, tool manipulation, memory operations, and consensus subsystems, acting as a secure runtime kernel.

```
       [User / Trigger]
              |
              v
   +----------------------+
   |    API Gateway       |
   +----------------------+
              |
              v
   +----------------------+         +----------------------+
   |   Agent Scheduler    | <-----> | Multi-Agent Court    |
   +----------------------+         +----------------------+
              |
              v
   +----------------------+         +----------------------+
   | Agent Virtual Machine| <-----> |   Tool Sandbox       |
   +----------------------+         +----------------------+
        /            \
       v              v
+--------------+  +--------------+
| Cryptographic|  |   Directed   |
| Event Ledger |  |  Reasoning   |
| (Audit VAL)  |  | Graph (DREG) |
+--------------+  +--------------+
```

### Core Subsystems

1.  **Agent Virtual Machine (AVM)**: The isolated sandboxed process boundary identifying each running agent thread via an `Agent Process ID (APID)`.
2.  **Syscall Interface & Tool Sandbox**: Standardizes how agents invoke tools (`SYS_TOOL_CALL`), Vector DBs (`SYS_MEM_READ`/`SYS_MEM_WRITE`), and Inter-Agent communication (`SYS_MSG_SEND`). Runs actions inside restricted Python execution layers.
3.  **Verifiable Audit Ledger (VAL)**: An immutable event log where every step generates a structured Pydantic record cryptographically linked to the preceding event using running SHA-256 hash chains:
    $$\text{EventHash}_{n} = \text{SHA256}(\text{EventID}_{n} \mathbin{\Vert} \text{EventHash}_{n-1} \mathbin{\Vert} \text{Payload}_{n} \mathbin{\Vert} \text{Timestamp}_{n})$$
    Also implements a local Merkle Tree representation for verifying block membership.
4.  **Directed Reasoning & Execution Graph (DREG)**: Parses events into NetworkX-based DiGraphs, establishing edges (`READS`, `WRITES`, `CALLS`, `APPROVES`) between agent steps, memories, tools, and decisions to track semantic data provenance and trace data lineage.
5.  **Multi-Agent Court Consensus**: Intercepts high-risk operations (e.g. executing system commands) and subjects them to an adversarial courtroom debate (Planner, Executor, Verification, Prosecutor, Defense, Judge) dynamically powered by the Gemini API before issuing approval or vetoes.
6.  **Hallucination Forensics Engine**: Graph-mines reasoning nodes using LLM validation to detect context-retrieval mismatches and auto-generate **Hallucination Incident Reports (HIR)**.
7.  **Time Travel Replay Debugger**: Hydrates runtime states from historical audit logs and runs steps forward/backward with mocked tool caches to isolate bug states.
8.  **Observability Telemetry Dashboard**: Measures SLA and SLO metrics (Tokens Per Second, cost per decision, availability targets).

---

## Directory Structure

```
AgentOps/
│
├── requirements.txt                 # Project dependencies
├── README.md                        # Documentation
├── agentos_architecture_design.md   # Architectural design specifications
├── walkthrough.md                   # Verification and test walk-through
├── main.py                          # Interactive CLI dashboard console
├── demo.py                          # Non-interactive automated system run
│
├── agentos/                         # Core AgentOS package
│   ├── __init__.py
│   │
│   ├── kernel/                      # VM runtime & scheduling
│   │   ├── __init__.py
│   │   ├── process.py               # Process states & Ed25519 keys
│   │   ├── syscalls.py              # Syscall routing & Tool sandboxing
│   │   ├── scheduler.py             # Agent runtime scheduler loop
│   │   └── llm.py                   # Google GenerativeAI API driver
│   │
│   ├── ledger/                      # Auditing ledger
│   │   ├── __init__.py
│   │   ├── event.py                 # Pydantic AgentOSEvent schema
│   │   └── audit_ledger.py          # Verifiable Audit Ledger & Merkle Trees
│   │
│   ├── graph/                       # Graph database mapping
│   │   ├── __init__.py
│   │   └── dreg.py                  # Directed Reasoning & Execution Graph (DREG)
│   │
│   ├── governance/                  # Security policy & Consensus
│   │   ├── __init__.py
│   │   ├── policy.py                # ABAC rules evaluator
│   │   └── court.py                 # Multi-Agent Court system
│   │
│   ├── forensics/                   # Diagnostics
│   │   ├── __init__.py
│   │   └── engine.py                # Hallucination Forensics Engine
│   │
│   ├── replay/                      # Debugging
│   │   ├── __init__.py
│   │   └── replay_engine.py         # Time Travel Replay debugger
│   │
│   └── observability/               # Metrics
│       ├── __init__.py
│       └── telemetry.py             # Telemetry metrics collector
│
└── tests/                           # Testing suite
    ├── __init__.py
    └── test_agentos.py              # Pytest unit & integration tests
```

---

## Getting Started

### 1. Installation

Clone the repository and install the dependencies:

```bash
git clone https://github.com/Ananthapadmanabhan333/AgentOps.git
cd AgentOps
pip install -r requirements.txt
```

### 2. Configure Environment

To utilize live Gemini API calls for dynamic agent loops and Multi-Agent Court debates, set your API key:

```bash
# Windows (PowerShell)
$env:GEMINI_API_KEY="your-gemini-api-key"

# Linux / macOS
export GEMINI_API_KEY="your-gemini-api-key"
```

If the API key is not set, AgentOS will automatically fall back to its internal LLM simulation engine so that all functions continue to operate.

### 3. Running the Test Suite

Execute the pytest suite to verify all cryptographic and kernel sandboxing operations:

```bash
pytest tests/test_agentos.py
```

---

## Usage Guide

### Automated End-to-End Demo
To execute all 6 stages of the operating system automatically (spawning processes, invoking the dynamic LLM VM loop, mapping graphs, debating a vetoed `rm -rf` command, checking for hallucinations, replaying execution steps, and printing metrics), run:

```bash
python demo.py
```

### Interactive Console Dashboard
To open the interactive CLI dashboard panel to run and inspect tasks manually:

```bash
python main.py
```
