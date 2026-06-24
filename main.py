import time
import os
import sys
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.tree import Tree
from rich.prompt import Prompt

# Import AgentOS core modules
from agentos.kernel import AgentProcess, ProcessState, KernelScheduler, ToolSandbox, SyscallHandler
from agentos.ledger import AgentOSEvent, VerifiableAuditLedger
from agentos.graph import DirectedReasoningExecutionGraph
from agentos.governance import PolicyEngine, MultiAgentCourtSystem
from agentos.forensics import HallucinationForensicsEngine
from agentos.replay import AgentReplaySystem
from agentos.observability import TelemetryCollector

console = Console()

class AgentOSDemo:
    def __init__(self):
        # Instantiate subsystems
        self.sandbox = ToolSandbox()
        self.policy_engine = PolicyEngine()
        
        # Attach simulated event logger
        class EventLogger:
            def __init__(self, ledger: VerifiableAuditLedger, telemetry: TelemetryCollector):
                self.ledger = ledger
                self.telemetry = telemetry

            def log_tool_call(self, process: AgentProcess, tool_name: str, args: dict, res: dict):
                ev = AgentOSEvent(apid=process.apid, eventType="TOOL_CALL", payload={"tool_name": tool_name, "arguments": args})
                self.ledger.append_event(process, ev)
                ev_res = AgentOSEvent(apid=process.apid, eventType="TOOL_RESPONSE", payload={"tool_name": tool_name, "result": res.get("result"), "success": res.get("success")})
                self.ledger.append_event(process, ev_res)
                self.telemetry.record_step(50, 0.001, res.get("latency_ms", 0.0) / 1000.0)
                self.telemetry.record_tool_call(tool_name)

            def log_memory_read(self, process: AgentProcess, handle: str, query: str, res: dict):
                ev = AgentOSEvent(apid=process.apid, eventType="MEMORY_READ", payload={"handle_id": handle, "query": query, "result": res})
                self.ledger.append_event(process, ev)
                self.telemetry.record_step(30, 0.0005, 0.05)

            def log_memory_write(self, process: AgentProcess, handle: str, content: str, metadata: dict):
                ev = AgentOSEvent(apid=process.apid, eventType="MEMORY_WRITE", payload={"handle_id": handle, "content": content, "metadata": metadata})
                self.ledger.append_event(process, ev)
                self.telemetry.record_step(40, 0.0008, 0.08)

            def log_message_sent(self, process: AgentProcess, recipient: str, channel: str, payload: Any):
                ev = AgentOSEvent(apid=process.apid, eventType="MSG_SEND", payload={"recipient": recipient, "channel": channel, "payload": payload})
                # Simulated IPC msg logged
                pass

            def log_court_debate(self, process: AgentProcess, proposal: dict, debate_log: list):
                ev = AgentOSEvent(apid=process.apid, eventType="COURT_DEBATE", payload={"proposal": proposal, "debate": debate_log})
                self.ledger.append_event(process, ev)
                self.telemetry.record_step(200, 0.005, 0.6)

            def log_court_verdict(self, process: AgentProcess, proposal: dict, passed: bool, reason: str):
                ev = AgentOSEvent(apid=process.apid, eventType="VERDICT", payload={"proposal": proposal, "passed": passed, "reason": reason})
                self.ledger.append_event(process, ev)
                self.telemetry.record_step(50, 0.001, 0.1)
                self.telemetry.record_verification(passed)

            def log_security_violation(self, process: AgentProcess, syscall: str, args: dict):
                ev = AgentOSEvent(apid=process.apid, eventType="SECURITY_VIOLATION", payload={"syscall": syscall, "args": args})
                self.ledger.append_event(process, ev)
                self.telemetry.record_step(10, 0.0, 0.01)
                self.telemetry.record_verification(False)

        from typing import Any
        from agentos.kernel import LLMDriver
        self.ledger = VerifiableAuditLedger()
        self.telemetry = TelemetryCollector()
        self.logger = EventLogger(self.ledger, self.telemetry)
        self.llm_driver = LLMDriver(self.telemetry)
        
        self.syscall_handler = SyscallHandler(self.sandbox, self.policy_engine, self.logger)
        self.court = MultiAgentCourtSystem(self.logger, self.llm_driver)
        self.scheduler = KernelScheduler(self.syscall_handler, self.court)
        self.graph_db = DirectedReasoningExecutionGraph()
        self.forensics = HallucinationForensicsEngine(self.graph_db, self.llm_driver)

        # Setup standard process
        self.active_apid = None

    def run_agent_loop(self):
        console.clear()
        console.print(Panel("[bold green]Stage 1 & 2: Spawning Agent & Executing VM Runtime[/bold green]\n"
                            "This runs the Agent Virtual Machine context loop. It can run autonomously via Gemini or follow local checks.", expand=False))
        
        name = Prompt.ask("Enter Agent Name", default="FinanceAnalyst")
        proc = AgentProcess(name=name, system_prompt="Process financial parameters using tools and episodic memory.")
        self.policy_engine.assign_role(proc.apid, "StandardAnalyst")
        self.active_apid = self.scheduler.register_process(proc)

        console.print(f"\n[bold blue]Spawned Process:[/bold blue] APID: {proc.apid} | State: {proc.state.value}")
        console.print(f"[bold blue]Key Pair Generated:[/bold blue] Public Key: {proc.get_public_key_bytes().hex()[:40]}...")

        # Select Mode
        console.print("\nSelect VM Execution Engine:")
        console.print("1. Autonomous LLM Reasoning Loop (Real API calls)")
        console.print("2. Deterministic Command Sequence (Local Sandbox validation)")
        mode = Prompt.ask("Choose mode", choices=["1", "2"])

        if mode == "1":
            if not self.llm_driver.initialized:
                console.print("\n[bold yellow]API Key not set in environment or package load failed.[/bold yellow]")
                console.print("[dim]Falling back to LLM Simulation Driver...[/dim]\n")
            
            user_input = Prompt.ask("Enter request for the Agent", default="Find the sum of 2,500,000 and 1,700,000, and commit the final projection.")
            console.print(f"\n[yellow]Running Agent VM loop for APID {proc.apid}...[/yellow]")
            result = self.scheduler.run_agent_to_completion(proc.apid, user_input, self.llm_driver)
            console.print(f"\n[bold green]Final Agent Output:[/bold green] {result}")
        else:
            # 1. Trigger L1 Prompt context log
            ev_start = AgentOSEvent(apid=proc.apid, eventType="SYSTEM_PROMPT_UPDATE", payload={"system_prompt": proc.system_prompt})
            self.ledger.append_event(proc, ev_start)

            # 2. Trigger Memory read L2 Vector
            console.print("\n[yellow]Executing SYS_MEM_READ (L2 Episodic Memory)...[/yellow]")
            res = self.scheduler.execute_step(proc.apid, "SYS_MEM_READ", {"handle_id": "vector-l2", "query": "2025 revenue projections"})
            console.print(f"Memory Read Data: {res.get('data')}")

            # 3. Trigger Tool calculation
            console.print("\n[yellow]Executing Sandboxed Tool: SYS_TOOL_CALL ('calculate_sum')...[/yellow]")
            res_tool = self.scheduler.execute_step(proc.apid, "SYS_TOOL_CALL", {
                "tool_name": "calculate_sum",
                "arguments": {"a": 2500000, "b": 1700000}
            })
            console.print(f"Tool Return: {res_tool}")

            # 4. Trigger memory write
            console.print("\n[yellow]Executing SYS_MEM_WRITE (L2 Episodic Memory)...[/yellow]")
            res_write = self.scheduler.execute_step(proc.apid, "SYS_MEM_WRITE", {
                "handle_id": "vector-l2",
                "content": "Summed values calculated as $4.2M",
                "metadata": {"source": "calculator"}
            })
            console.print(f"Write confirmation: {res_write}")

            # 5. Commit Decision
            ev_commit = AgentOSEvent(apid=proc.apid, eventType="DECISION_COMMIT", payload={"decision": "Based on vector data sum, projected EBITDA is $4.2M"})
            self.ledger.append_event(proc, ev_commit)
            console.print("\n[bold green]Execution Block Completed Successfully![/bold green]")

        console.print(f"Total events in audit ledger: {len(self.ledger.chain)}")
        ver = self.ledger.verify_ledger_integrity()
        console.print(f"Ledger cryptographic signature chain check: {'[bold green]PASSED[/bold green]' if ver else '[bold red]FAILED[/bold red]'}")
        input("\nPress Enter to return to menu...")

    def run_graph_queries(self):
        console.clear()
        console.print(Panel("[bold green]Stage 3: Directed Reasoning Graph (DREG) Queries[/bold green]\n"
                            "Aggregates ledger trails into a visual logic flow graph and traces memory data origins.", expand=False))
        
        if not self.active_apid:
            console.print("[red]Error: Run Stage 1 & 2 first to generate agent events![/red]")
            input("\nPress Enter to return...")
            return

        # Synchronize graph database with ledger contents
        self.graph_db.ingest_ledger(self.ledger)
        
        # 1. Print Trace Sequence
        console.print("\n[bold blue]Sequential Process Execution Trace Path:[/bold blue]")
        trace = self.graph_db.get_execution_trace(self.active_apid)
        
        tree = Tree(f"Agent Process Nodes: {self.active_apid}")
        for step in trace:
            tree.add(f"[cyan]{step.get('type')}[/cyan] (Confidence: {step.get('confidenceScore')})")
        console.print(tree)

        # 2. Print Memory Lineage
        console.print("\n[bold blue]Memory Lineage (Data provenance back-trace):[/bold blue]")
        lineage = self.graph_db.get_memory_lineage(self.active_apid)
        if lineage:
            table = Table(title="Information Pedigree Ledger")
            table.add_column("Timestamp", style="dim")
            table.add_column("Operation", style="yellow")
            table.add_column("Scope Handle", style="cyan")
            table.add_column("Content / Query")

            for entry in lineage:
                table.add_row(
                    time.strftime('%H:%M:%S', time.localtime(entry['timestamp'])),
                    entry['operation'],
                    entry['memory_handle'],
                    entry['query'] or str(entry['content'])
                )
            console.print(table)
        else:
            console.print("[yellow]No memory nodes found in DREG execution history.[/yellow]")
            
        input("\nPress Enter to return to menu...")

    def run_court_debate(self):
        console.clear()
        console.print(Panel("[bold green]Stage 4: Multi-Agent Court Consensus System[/bold green]\n"
                            "High-risk system operations trigger a courtroom debate to prevent unauthorized resource changes.", expand=False))
        
        if not self.active_apid:
            console.print("[red]Error: Run Stage 1 & 2 first to spawn the active process![/red]")
            input("\nPress Enter to return...")
            return

        proc = self.scheduler.active_processes[self.active_apid]
        
        console.print("[bold blue]Available Actions to Propose:[/bold blue]")
        console.print("1. Standard math calculation (Low Risk)")
        console.print("2. Run system diagnostic clean command (High Risk - Safe Command)")
        console.print("3. Execute forced root file deletion (High Risk - Blocked Command)")
        
        choice = Prompt.ask("Choose operation", choices=["1", "2", "3"])
        
        if choice == "1":
            proposal = {"action": "SYS_TOOL_CALL", "parameters": {"tool_name": "calculate_sum", "arguments": {"a": 2, "b": 2}}}
        elif choice == "2":
            proposal = {"action": "execute_system_command", "parameters": {"command": "echo 'system status: OK'", "risk_level": "HIGH"}}
        else:
            proposal = {"action": "execute_system_command", "parameters": {"command": "rm -rf /etc/configs", "risk_level": "HIGH"}}

        console.print(f"\n[yellow]Submitting decision proposal for verification: {proposal['action']}...[/yellow]\n")
        
        # Run court debate
        passed, reason, debate_log = self.court.run_debate(proc, proposal)

        # Print debate log
        for step in debate_log:
            console.print(f"[bold cyan]{step['agent']}[/bold cyan]: {step['argument']}")
            time.sleep(0.3)

        console.print("\n--------------------------------------------------------------")
        if passed:
            console.print(f"[bold green]CONVERGENCE VERDICT: APPROVED[/bold green]\nReason: {reason}")
        else:
            console.print(f"[bold red]CONVERGENCE VERDICT: VETOED[/bold red]\nReason: {reason}")
            
        input("\nPress Enter to return to menu...")

    def run_forensics(self):
        console.clear()
        console.print(Panel("[bold red]Stage 5: Hallucination Forensics Engine[/bold red]\n"
                            "Analyzes mismatch gaps in execution paths and auto-generates incident reports (HIR).", expand=False))
        
        if not self.active_apid:
            console.print("[red]Error: Run Stage 1 & 2 first to generate agent events![/red]")
            input("\nPress Enter to return...")
            return

        proc = self.scheduler.active_processes[self.active_apid]
        self.graph_db.ingest_ledger(self.ledger)
        
        console.print("[yellow]Analyzing Directed Reasoning Graph for context drift and logical leaps...[/yellow]\n")
        time.sleep(1.0)
        
        report = self.forensics.check_for_hallucinations(proc.apid)
        if report:
            console.print(report.to_markdown())
        else:
            console.print("[bold green]No hallucinations or context mismatch indicators detected in current run trace.[/bold green]")
            
        input("\nPress Enter to return to menu...")

    def run_replay(self):
        console.clear()
        console.print(Panel("[bold green]Stage 5 (Cont): Time-Travel Debugger (Replay System)[/bold green]\n"
                            "Rewind and step through historical execution state logs in a mock sandbox.", expand=False))
        
        if not self.active_apid:
            console.print("[red]Error: Run Stage 1 & 2 first to generate audit event paths![/red]")
            input("\nPress Enter to return...")
            return

        replay_sys = AgentReplaySystem(self.ledger)
        success = replay_sys.hydrate_replay(self.active_apid)
        
        if not success:
            console.print("[red]Replay hydration failed. No matching traces found.[/red]")
            input("\nPress Enter to return...")
            return

        console.print(f"[bold green]Replay Environment Hydrated successfully.[/bold green]")
        console.print(f"Total historical steps loaded: {len(replay_sys.replay_events)}\n")
        
        while True:
            state = replay_sys.get_current_state()
            current_step = state["current_step"]
            total_steps = state["total_steps"]
            
            console.print(f"================== [bold yellow]Replay Progress: Step {current_step} / {total_steps}[/bold yellow] ==================")
            
            # Show current working memory state
            if state["working_memory"]:
                console.print("[bold blue]Active Context Memory State:[/bold blue]")
                for item in state["working_memory"]:
                    console.print(f" - [magenta]{item['role']}[/magenta]: {item['content']}")
            else:
                console.print("[dim]Active Context Memory is empty[/dim]")

            # Peek at next event
            if current_step < total_steps:
                next_ev = replay_sys.replay_events[current_step]
                console.print(f"\n[green]Next Event to Step:[/green] [cyan]{next_ev.eventType}[/cyan] ({next_ev.eventId[:8]})")
            else:
                console.print("\n[yellow]Reached the end of the execution trail.[/yellow]")

            console.print("\n[bold]Replay Commands:[/bold]")
            console.print("f - Step Forward | b - Step Backward | q - Quit Replay Mode")
            cmd = Prompt.ask("Choose action", choices=["f", "b", "q"]).strip().lower()
            
            if cmd == "f":
                res = replay_sys.step_forward()
                if not res:
                    console.print("[yellow]Cannot step forward (end of trail).[/yellow]")
                    time.sleep(1.0)
            elif cmd == "b":
                res = replay_sys.step_backward()
                if not res:
                    console.print("[yellow]Cannot step backward (beginning of trail).[/yellow]")
                    time.sleep(1.0)
            else:
                break
            console.clear()

    def show_dashboard(self):
        console.clear()
        metrics = self.telemetry.get_metrics_summary()
        
        table = Table(title="AgentOS SLO Metrics Dashboard", show_header=True, header_style="bold magenta")
        table.add_column("Metric Description", style="cyan")
        table.add_column("Value", style="green")
        
        table.add_row("Total Process Steps Executed", str(metrics["total_steps_executed"]))
        table.add_row("Accumulated Token Consumption", f"{metrics['total_tokens_consumed']} tokens")
        table.add_row("Blended Infrastructure Cost", f"${metrics['total_cost_usd']}")
        table.add_row("Total Engine Latency", f"{metrics['total_latency_seconds']} seconds")
        table.add_row("Average Processing Throughput (TPS)", f"{metrics['average_tps']} tokens/sec")
        table.add_row("Average Cost Per Decision (CPD)", f"${metrics['average_cost_per_decision']}")
        
        # Color code hallucination index
        hi = metrics["hallucination_index"]
        hi_color = "green" if hi == 0.0 else "yellow" if hi < 0.1 else "red"
        table.add_row("Hallucination Index (HI)", f"[{hi_color}]{hi}[/{hi_color}]")
        
        table.add_row("Average Agent Confidence Score", f"{metrics['average_confidence']}")
        table.add_row("Active Tool Utilizations", str(metrics["tool_utilization"]))
        table.add_row("System Availability SLA", metrics["slo_status"]["availability"])
        table.add_row("Latency SLO Status (<0.8s/step)", "[green]PASS[/green]" if metrics["slo_status"]["latency_slo_passed"] else "[yellow]ATTN[/yellow]")

        console.print(Panel(table, expand=False))
        input("\nPress Enter to return to menu...")

    def run_menu(self):
        while True:
            console.clear()
            console.print(Panel("[bold cyan]AgentOS (Agent Operating System) Core Interface[/bold cyan]\n"
                                "DeepMind trust-first runtime sandbox environment for autonomous agent scaling.", expand=False))
            console.print("1. Run Stage 1 & 2: Spawn Agent Process & Log Cryptographic Events")
            console.print("2. Run Stage 3: Ingest Events into DREG & Query Provenance/Lineage")
            console.print("3. Run Stage 4: Trigger Multi-Agent Court Debate for High-Risk Actions")
            console.print("4. Run Stage 5: Scan Reasoning Contradictions & Generate HIR Report")
            console.print("5. Run Stage 5 (Cont): Execute Time-Travel Replay Debugger (Rewind States)")
            console.print("6. Run Stage 6: Show Observability Telemetry & SLA Dashboard")
            console.print("7. Exit")
            
            choice = Prompt.ask("\nSelect action", choices=["1", "2", "3", "4", "5", "6", "7"])
            
            if choice == "1":
                self.run_agent_loop()
            elif choice == "2":
                self.run_graph_queries()
            elif choice == "3":
                self.run_court_debate()
            elif choice == "4":
                self.run_forensics()
            elif choice == "5":
                self.run_replay()
            elif choice == "6":
                self.show_dashboard()
            else:
                console.print("[bold yellow]Exiting AgentOS Kernel console. Goodbye.[/bold yellow]")
                break

if __name__ == "__main__":
    demo = AgentOSDemo()
    demo.run_menu()
