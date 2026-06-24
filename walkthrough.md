# AgentOS Core Framework Implementation Walkthrough

We have successfully implemented the core prototype of **AgentOS** (Agent Operating System) containing all 8 subsystems in the workspace: `c:\Users\Ananthapadmanabhan\Desktop\Projects\AgentOps`.

---

## 1. Summary of Codebase Changes

The following files make up the core AgentOS kernel implementation:

### Runtime & Kernel Subsystems
- **[NEW] [process.py](file:///c:/Users/Ananthapadmanabhan/Desktop/Projects/AgentOps/agentos/kernel/process.py)**: Defines `AgentProcess` state transitions and handles Ed25519 cryptographic key generation to authenticate actions.
- **[NEW] [syscalls.py](file:///c:/Users/Ananthapadmanabhan/Desktop/Projects/AgentOps/agentos/kernel/syscalls.py)**: Intercepts and isolates system calls (`SYS_TOOL_CALL`, `SYS_MEM_READ`, `SYS_MEM_WRITE`, `SYS_MSG_SEND`) through the `SyscallHandler` and `ToolSandbox` boundaries.
- **[NEW] [scheduler.py](file:///c:/Users/Ananthapadmanabhan/Desktop/Projects/AgentOps/agentos/kernel/scheduler.py)**: Registers processes, enforces cost/token budgets, and executes agent loops. Includes the `run_agent_to_completion` reasoning-syscall loop.
- **[NEW] [llm.py](file:///c:/Users/Ananthapadmanabhan/Desktop/Projects/AgentOps/agentos/kernel/llm.py)**: The LLM integration layer configuration that drives model reasoning via the `google.generativeai` SDK.

### Auditing & Ledger Subsystems
- **[NEW] [event.py](file:///c:/Users/Ananthapadmanabhan/Desktop/Projects/AgentOps/agentos/ledger/event.py)**: Unified event schema model (Pydantic model) mapping prompts, memories, and verdicts.
- **[NEW] [audit_ledger.py](file:///c:/Users/Ananthapadmanabhan/Desktop/Projects/AgentOps/agentos/ledger/audit_ledger.py)**: Verifiable Audit Ledger (VAL) managing SHA-256 chain linkages and a Merkle Tree engine for log membership validation.

### Analytics, Forensics & Debugging Subsystems
- **[NEW] [dreg.py](file:///c:/Users/Ananthapadmanabhan/Desktop/Projects/AgentOps/agentos/graph/dreg.py)**: Directed Reasoning & Execution Graph (DREG) mapped using `networkx` to trace semantic data lineages.
- **[NEW] [engine.py](file:///c:/Users/Ananthapadmanabhan/Desktop/Projects/AgentOps/agentos/forensics/engine.py)**: Hallucination Forensics Engine checking retrieval mismatches and compiling structured reports (HIR) using the LLM.
- **[NEW] [replay_engine.py](file:///c:/Users/Ananthapadmanabhan/Desktop/Projects/AgentOps/agentos/replay/replay_engine.py)**: Time Travel Debugger that hydrates runtime states from historical audit logs and mocks tool outputs.

### Governance, Telemetry & User Interfaces
- **[NEW] [policy.py](file:///c:/Users/Ananthapadmanabhan/Desktop/Projects/AgentOps/agentos/governance/policy.py)**: ABAC rules checking tool allowances and privileged command runs.
- **[NEW] [court.py](file:///c:/Users/Ananthapadmanabhan/Desktop/Projects/AgentOps/agentos/governance/court.py)**: Multi-Agent Court simulation system executing consensus debates dynamically via the LLM driver.
- **[NEW] [telemetry.py](file:///c:/Users/Ananthapadmanabhan/Desktop/Projects/AgentOps/agentos/observability/telemetry.py)**: Real-time telemetry tracking TPS, Cost per Decision, and Hallucination Index.
- **[NEW] [main.py](file:///c:/Users/Ananthapadmanabhan/Desktop/Projects/AgentOps/main.py)**: Interactive dashboard CLI utilizing `rich`.

---

## 2. Verification & Test Results

We verified the codebase by running the comprehensive pytest suite:

```bash
pytest tests/test_agentos.py
```

### Test Session Summary
- **Total Tests Collected**: 8
- **Tests Passed**: 8
- **Execution Time**: 4.10 seconds

---

## 3. How to Run the Interactive Dashboard

You can start the terminal dashboard in your workspace project directory using the command:

```bash
python main.py
```

### LLM loop verification:
1. **Select Option 1**: Spawns an agent, and prompts you to select the execution engine. Select **1 (Autonomous LLM Reasoning Loop)** to execute a live reasoning-action cycle via the Gemini API.
2. **Select Option 2**: Views the resulting execution trace structure and traces information pedigree tables.
3. **Select Option 3**: Submits a command run to the **Multi-Agent Court** to run a dynamic debate simulation using custom model prompts for Planner, Executor, Prosecutor, Defense, and Judge.
4. **Select Option 4**: Triggers a simulated context mismatch to view a formatted **Hallucination Incident Report**.
5. **Select Option 5**: Enters **Time-Travel Debugger Mode** to step forward (`f`) and backward (`b`) through historical audit trail states.
6. **Select Option 6**: Inspects real-time SLO metrics.

---

## 4. Automated Demo Execution

You can also run the fully automated sequence checking all components in the workspace:

```bash
python demo.py
```

This runs:
- **AVM Process loop**: Spawns agent process and runs dynamic step executions.
- **DREG Graph Generation**: Ingests logs and parses execution traces.
- **Multi-Agent Court**: Proposes high-risk operations (e.g. `rm -rf`) and executes debates.
- **Forensics Engine**: Evaluates memory lineages.
- **Time-Travel Debugger**: Hydrates mock processes and steps through logged indices.
- **Observability Dashboard**: Prints final SLO metrics.
