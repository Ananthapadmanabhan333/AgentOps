import pytest
from agentos.kernel import AgentProcess, ProcessState, KernelScheduler, ToolSandbox, SyscallHandler
from agentos.ledger import AgentOSEvent, VerifiableAuditLedger, MerkleTree
from agentos.graph import DirectedReasoningExecutionGraph
from agentos.governance import PolicyEngine, MultiAgentCourtSystem

# --- STAGE 1: KERNEL TESTS ---

def test_process_creation_and_signing():
    process = AgentProcess(name="TestAgent", system_prompt="Focus on diagnostics")
    assert process.state == ProcessState.READY
    assert len(process.apid) > 0
    assert process.system_prompt_hash is not None
    
    payload = b"Hello AgentOS"
    signature = process.sign_payload(payload)
    assert len(signature) > 0
    assert process.verify_payload(payload, signature) is True
    assert process.verify_payload(payload + b"fail", signature) is False

def test_tool_sandbox_execution():
    sandbox = ToolSandbox()
    
    # 1. Execute success case
    res = sandbox.execute_tool("calculate_sum", {"a": 10, "b": 15})
    assert res["success"] is True
    assert res["result"] == 25
    assert res["latency_ms"] > 0
    
    # 2. Execute missing tool case
    res_fail = sandbox.execute_tool("missing_tool", {})
    assert res_fail["success"] is False
    assert "not found" in res_fail["error"]

def test_scheduler_budget_guards():
    sandbox = ToolSandbox()
    syscall_handler = SyscallHandler(sandbox)
    scheduler = KernelScheduler(syscall_handler)
    
    proc = AgentProcess(name="BudgetAgent")
    proc.metrics["cost_usd"] = 6.0  # Exceeds max_cost_usd default limit of 5.0
    scheduler.register_process(proc)
    
    res = scheduler.execute_step(proc.apid, "SYS_TOOL_CALL", {"tool_name": "calculate_sum", "arguments": {"a": 1, "b": 2}})
    assert res["success"] is False
    assert "budget exceeded" in res["error"]
    assert proc.state == ProcessState.TERMINATED

# --- STAGE 2: LEDGER TESTS ---

def test_ledger_hash_chaining():
    ledger = VerifiableAuditLedger()
    proc = AgentProcess(name="AuditAgent")
    
    ev1 = AgentOSEvent(apid=proc.apid, eventType="USER_INPUT", payload={"input": "Query status"})
    ev2 = AgentOSEvent(apid=proc.apid, eventType="AGENT_THOUGHT", payload={"thought": "Processing query"})
    
    hash1 = ledger.append_event(proc, ev1)
    hash2 = ledger.append_event(proc, ev2)
    
    assert len(ledger.chain) == 2
    assert ev2.previousEventHash == hash1
    assert ledger.verify_ledger_integrity() is True

def test_merkle_tree_membership():
    leaves = ["leaf1", "leaf2", "leaf3", "leaf4"]
    tree = MerkleTree(leaves)
    root = tree.get_root_hash()
    assert len(root) == 64
    
    # Verify proof for leaf 2
    proof = tree.get_proof(2)
    assert len(proof) > 0
    assert MerkleTree.verify_proof("leaf3", proof, root) is True
    assert MerkleTree.verify_proof("leaf2", proof, root) is False

# --- STAGE 3: GRAPH TESTS ---

def test_graph_lineage_and_traversal():
    ledger = VerifiableAuditLedger()
    graph = DirectedReasoningExecutionGraph()
    proc = AgentProcess(name="GraphAgent")
    
    ev1 = AgentOSEvent(apid=proc.apid, eventType="USER_INPUT", payload={"input": "Calculate revenues"})
    ev2 = AgentOSEvent(apid=proc.apid, eventType="MEMORY_READ", payload={"handle_id": "vector-L2", "query": "2026 EBITDA estimates"})
    ev3 = AgentOSEvent(apid=proc.apid, eventType="DECISION_COMMIT", payload={"decision": "Revenue project EBITDA at $4.2M"})
    
    ledger.append_event(proc, ev1)
    ledger.append_event(proc, ev2)
    ledger.append_event(proc, ev3)
    
    graph.ingest_ledger(ledger)
    
    # 1. Trace execution sequence
    trace = graph.get_execution_trace(proc.apid)
    assert len(trace) == 3
    
    # 2. Check memory lineage
    lineage = graph.get_memory_lineage(proc.apid)
    assert len(lineage) == 1
    assert lineage[0]["memory_handle"] == "vector-L2"
    assert lineage[0]["query"] == "2026 EBITDA estimates"

# --- STAGE 4: GOVERNANCE TESTS ---

def test_abac_policies():
    policy = PolicyEngine()
    proc = AgentProcess(name="StandardAgent")
    policy.assign_role(proc.apid, "StandardAnalyst")
    
    # StandardAnalyst should be allowed standard math, but blocked from execute_system_command
    assert policy.validate_syscall(proc, "SYS_TOOL_CALL", {"tool_name": "calculate_sum"}) is True
    assert policy.validate_syscall(proc, "SYS_TOOL_CALL", {"tool_name": "execute_system_command"}) is False
    
    # Elevate role
    policy.assign_role(proc.apid, "PrivilegedAdmin")
    assert policy.validate_syscall(proc, "SYS_TOOL_CALL", {"tool_name": "execute_system_command"}) is True

def test_court_debate_verdict():
    court = MultiAgentCourtSystem()
    proc = AgentProcess(name="CourtAgent")
    
    # Proposal 1: Destructive cmd
    proposal_bad = {
        "action": "execute_system_command",
        "parameters": {"command": "rm -rf /var/log"}
    }
    verdict, reason, debate = court.run_debate(proc, proposal_bad)
    assert verdict is False
    assert "Vetoed" in reason
    assert len(debate) > 0
    
    # Proposal 2: Regular command
    proposal_good = {
        "action": "execute_system_command",
        "parameters": {"command": "echo 'Hello'"}
    }
    verdict_ok, reason_ok, _ = court.run_debate(proc, proposal_good)
    assert verdict_ok is True
