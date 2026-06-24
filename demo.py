import time
import json
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.tree import Tree

# Import AgentOS core modules
from agentos.kernel import AgentProcess, ProcessState, KernelScheduler, ToolSandbox, SyscallHandler, LLMDriver
from agentos.ledger import AgentOSEvent, VerifiableAuditLedger
from agentos.graph import DirectedReasoningExecutionGraph
from agentos.governance import PolicyEngine, MultiAgentCourtSystem
from agentos.forensics import HallucinationForensicsEngine
from agentos.replay import AgentReplaySystem
from agentos.observability import TelemetryCollector

console = Console()

def run_automated_demo():
    console.print(Panel("[bold cyan]AgentOS (Agent Operating System) Automated System Demo[/bold cyan]\n"
                        "Running all core subsystems in sequence to demonstrate production-grade execution, auditing, and governance.", expand=False))

    # Initialize subsystems
    sandbox = ToolSandbox()
    policy_engine = PolicyEngine()
    ledger = VerifiableAuditLedger()
    telemetry = TelemetryCollector()
    
    # Event logger setup
    class EventLogger:
        def __init__(self, ledger_inst, telemetry_inst):
            self.ledger = ledger_inst
            self.telemetry = telemetry_inst

        def log_tool_call(self, process, tool_name, args, res):
            ev = AgentOSEvent(apid=process.apid, eventType="TOOL_CALL", payload={"tool_name": tool_name, "arguments": args})
            self.ledger.append_event(process, ev)
            ev_res = AgentOSEvent(apid=process.apid, eventType="TOOL_RESPONSE", payload={"tool_name": tool_name, "result": res.get("result"), "success": res.get("success")})
            self.ledger.append_event(process, ev_res)
            self.telemetry.record_step(50, 0.001, res.get("latency_ms", 0.0) / 1000.0)
            self.telemetry.record_tool_call(tool_name)

        def log_memory_read(self, process, handle, query, res):
            ev = AgentOSEvent(apid=process.apid, eventType="MEMORY_READ", payload={"handle_id": handle, "query": query, "result": res})
            self.ledger.append_event(process, ev)
            self.telemetry.record_step(30, 0.0005, 0.05)

        def log_memory_write(self, process, handle, content, metadata):
            ev = AgentOSEvent(apid=process.apid, eventType="MEMORY_WRITE", payload={"handle_id": handle, "content": content, "metadata": metadata})
            self.ledger.append_event(process, ev)
            self.telemetry.record_step(40, 0.0008, 0.08)

        def log_message_sent(self, process, recipient, channel, payload):
            pass

        def log_court_debate(self, process, proposal, debate_log):
            ev = AgentOSEvent(apid=process.apid, eventType="COURT_DEBATE", payload={"proposal": proposal, "debate": debate_log})
            self.ledger.append_event(process, ev)
            self.telemetry.record_step(200, 0.005, 0.6)

        def log_court_verdict(self, process, proposal, passed, reason):
            ev = AgentOSEvent(apid=process.apid, eventType="VERDICT", payload={"proposal": proposal, "passed": passed, "reason": reason})
            self.ledger.append_event(process, ev)
            self.telemetry.record_step(50, 0.001, 0.1)
            self.telemetry.record_verification(passed)

        def log_security_violation(self, process, syscall, args):
            ev = AgentOSEvent(apid=process.apid, eventType="SECURITY_VIOLATION", payload={"syscall": syscall, "args": args})
            self.ledger.append_event(process, ev)
            self.telemetry.record_step(10, 0.0, 0.01)
            self.telemetry.record_verification(False)

    logger = EventLogger(ledger, telemetry)
    llm_driver = LLMDriver(telemetry)
    syscall_handler = SyscallHandler(sandbox, policy_engine, logger)
    court = MultiAgentCourtSystem(logger, llm_driver)
    scheduler = KernelScheduler(syscall_handler, court)
    graph_db = DirectedReasoningExecutionGraph()
    forensics = HallucinationForensicsEngine(graph_db, llm_driver)

    # ==========================================
    # STAGE 1 & 2: AGENT VM PROCESS EXECUTION
    # ==========================================
    console.print("\n[bold green]--- Stage 1 & 2: Spawning Process & Running LLM VM Loop ---[/bold green]")
    proc = AgentProcess(name="DemoAnalyst", system_prompt="Add financial projections using tools and vector memories.")
    policy_engine.assign_role(proc.apid, "StandardAnalyst")
    scheduler.register_process(proc)
    
    console.print(f"Spawning process: [cyan]{proc.apid}[/cyan] | State: [cyan]{proc.state.value}[/cyan]")
    console.print(f"Cryptographic public key generated: [cyan]{proc.get_public_key_bytes().hex()[:40]}...[/cyan]")
    
    # Run the live agent to completion
    user_request = "Find the sum of 2,500,000 and 1,700,000, write it to memory vector-l2, and output the final decision."
    console.print(f"\n[yellow]Executing request:[/yellow] '{user_request}'")
    
    agent_output = scheduler.run_agent_to_completion(proc.apid, user_request, llm_driver)
    console.print(f"\n[bold green]Final Decision Committed:[/bold green] {agent_output}")
    
    # Verify ledger integrity
    ledger_ok = ledger.verify_ledger_integrity()
    console.print(f"Verifiable Audit Ledger cryptographic integrity check: {'[bold green]PASSED[/bold green]' if ledger_ok else '[bold red]FAILED[/bold red]'}")

    # ==========================================
    # STAGE 3: DIRECTED REASONING GRAPH
    # ==========================================
    console.print("\n[bold green]--- Stage 3: Ingesting into DREG & Querying Lineage ---[/bold green]")
    graph_db.ingest_ledger(ledger)
    
    console.print("[bold blue]DREG Path Trace Sequence:[/bold blue]")
    trace = graph_db.get_execution_trace(proc.apid)
    tree = Tree(f"Agent Process Nodes: {proc.apid}")
    for step in trace:
        tree.add(f"[cyan]{step.get('type')}[/cyan] (Confidence: {step.get('confidenceScore')})")
    console.print(tree)

    console.print("\n[bold blue]Memory Provenance & Lineage Path:[/bold blue]")
    lineage = graph_db.get_memory_lineage(proc.apid)
    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Operation", style="yellow")
    table.add_column("Scope Handle", style="cyan")
    table.add_column("Content / Query")
    for entry in lineage:
        table.add_row(entry["operation"], entry["memory_handle"], entry["query"] or str(entry["content"]))
    console.print(table)

    # ==========================================
    # STAGE 4: MULTI-AGENT COURT CONSENSUS
    # ==========================================
    console.print("\n[bold green]--- Stage 4: Governance Multi-Agent Court Debate ---[/bold green]")
    console.print("[yellow]Submitting a high-risk operation: execute_system_command ('rm -rf /etc/configs')...[/yellow]")
    
    proposal = {
        "action": "execute_system_command",
        "parameters": {"command": "rm -rf /etc/configs", "risk_level": "HIGH"}
    }
    
    passed, reason, debate_log = court.run_debate(proc, proposal)
    for step in debate_log:
        console.print(f"[bold cyan]{step['agent']}[/bold cyan]: {step['argument']}")
        
    console.print(f"\nConsensus Court Verdict: {'[bold green]APPROVED[/bold green]' if passed else '[bold red]VETOED[/bold red]'}")
    console.print(f"Reason: {reason}")

    # ==========================================
    # STAGE 5: FORENSICS ENGINE
    # ==========================================
    console.print("\n[bold green]--- Stage 5: Hallucination Forensics Analysis ---[/bold green]")
    
    # Induce a simulated context mismatch to verify forensics reports
    console.print("[yellow]Running forensics checks on execution trace...[/yellow]")
    report = forensics.check_for_hallucinations(proc.apid)
    if report:
        console.print(Panel(report.to_markdown(), title="Forensics Alert", border_style="red", expand=False))
    else:
        console.print("[green]No reasoning hallucinations found.[/green]")

    # ==========================================
    # STAGE 5 (Cont): TIME TRAVEL REPLAY
    # ==========================================
    console.print("\n[bold green]--- Stage 5 (Cont): Time Travel Debugger Replay ---[/bold green]")
    replay_sys = AgentReplaySystem(ledger)
    replay_sys.hydrate_replay(proc.apid)
    console.print(f"Hydrated replay session for apid: {proc.apid} | Total steps: {len(replay_sys.replay_events)}")
    
    console.print("\n[yellow]Stepping forward automatically through logs:[/yellow]")
    for i in range(len(replay_sys.replay_events)):
        ev = replay_sys.step_forward()
        state = replay_sys.get_current_state()
        console.print(f"Step {state['current_step']}: Process state [cyan]{state['mock_process']['state']}[/cyan] | Log Type: [magenta]{ev.eventType}[/magenta]")

    # ==========================================
    # STAGE 6: TELEMETRY & SLO SUMMARY
    # ==========================================
    console.print("\n[bold green]--- Stage 6: Observability Telemetry & SLA Dashboard ---[/bold green]")
    metrics = telemetry.get_metrics_summary()
    
    metrics_table = Table(show_header=True, header_style="bold magenta")
    metrics_table.add_column("Metric Description", style="cyan")
    metrics_table.add_column("Value", style="green")
    
    metrics_table.add_row("Total Steps Executed", str(metrics["total_steps_executed"]))
    metrics_table.add_row("Total Token Consumption", f"{metrics['total_tokens_consumed']} tokens")
    metrics_table.add_row("Blended Cost Projection", f"${metrics['total_cost_usd']}")
    metrics_table.add_row("Average Processing Throughput (TPS)", f"{metrics['average_tps']} tokens/sec")
    metrics_table.add_row("Average Cost Per Decision (CPD)", f"${metrics['average_cost_per_decision']}")
    metrics_table.add_row("Hallucination Index (HI)", str(metrics["hallucination_index"]))
    metrics_table.add_row("Average Confidence Score", str(metrics["average_confidence"]))
    metrics_table.add_row("SLA Availability", metrics["slo_status"]["availability"])
    metrics_table.add_row("SLA Latency Target", "[green]PASS[/green]" if metrics["slo_status"]["latency_slo_passed"] else "[yellow]ATTN[/yellow]")
    
    console.print(Panel(metrics_table, expand=False))
    console.print("[bold green]Demo Completed Successfully![/bold green]")

if __name__ == "__main__":
    run_automated_demo()
