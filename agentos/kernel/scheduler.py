import time
import json
from typing import Dict, List, Optional, Any
from agentos.kernel.process import AgentProcess, ProcessState
from agentos.kernel.syscalls import SyscallHandler

class KernelScheduler:
    def __init__(self, syscall_handler: SyscallHandler, court_system=None):
        self.active_processes: Dict[str, AgentProcess] = {}
        self.syscall_handler = syscall_handler
        self.court_system = court_system
        self.execution_history: List[str] = []

    def register_process(self, process: AgentProcess) -> str:
        """Registers a process with the scheduler and marks it as READY."""
        process.state = ProcessState.READY
        process.metrics["creation_time"] = time.time()
        self.active_processes[process.apid] = process
        return process.apid

    def terminate_process(self, apid: str, reason: str = "Completed"):
        """Gracefully terminates a running agent process."""
        if apid in self.active_processes:
            proc = self.active_processes[apid]
            proc.state = ProcessState.TERMINATED
            self.execution_history.append(f"Process {apid} terminated: {reason}")

    def execute_step(self, apid: str, step_fn: str, step_args: dict) -> dict:
        """Executes a single processing step/syscall for the specified agent process."""
        if apid not in self.active_processes:
            return {"success": False, "error": f"Process '{apid}' is not registered."}

        proc = self.active_processes[apid]
        if proc.state == ProcessState.TERMINATED:
            return {"success": False, "error": f"Process '{apid}' is terminated."}

        proc.state = ProcessState.RUNNING
        
        # Enforce budget guard limits before starting the step
        max_cost = proc.allocated_resources.get("max_cost_usd", 5.0)
        current_cost = proc.metrics.get("cost_usd", 0.0)
        if current_cost >= max_cost:
            proc.state = ProcessState.SUSPENDED
            self.terminate_process(apid, "Cost Budget Exceeded")
            return {"success": False, "error": f"Process suspended. Resource budget exceeded: Cost limit {max_cost} USD."}

        # Dispatch syscall
        try:
            res = self.syscall_handler.dispatch(proc, step_fn, step_args)
            
            # Simple state updates based on results
            if res.get("success") is False:
                if "Violation" in res.get("error", ""):
                    proc.state = ProcessState.BLOCKED
                    self.terminate_process(apid, f"Security Blocked: {res.get('error')}")
            else:
                proc.state = ProcessState.READY
                
            return res
        except Exception as e:
            proc.state = ProcessState.READY
            return {"success": False, "error": f"Execution error: {str(e)}"}

    def run_agent_to_completion(self, apid: str, user_input: str, llm_driver) -> str:
        """Runs the agent virtual machine process in a dynamic reasoning-syscall loop until completion."""
        if apid not in self.active_processes:
            return "Error: APID not registered."
        proc = self.active_processes[apid]
        
        # 1. Append User Input context and log
        proc.working_memory.append({"role": "user", "content": user_input})
        if self.syscall_handler.event_logger:
            from agentos.ledger import AgentOSEvent
            ev = AgentOSEvent(apid=proc.apid, eventType="USER_INPUT", payload={"input": user_input})
            self.syscall_handler.event_logger.ledger.append_event(proc, ev)

        loop_count = 0
        max_loops = 5
        
        while proc.state != ProcessState.TERMINATED and loop_count < max_loops:
            loop_count += 1
            
            # 2. Check budgets
            max_cost = proc.allocated_resources.get("max_cost_usd", 5.0)
            if proc.metrics.get("cost_usd", 0.0) >= max_cost:
                self.terminate_process(apid, "Cost Budget Exceeded")
                return "Error: Cost budget exceeded."

            # 3. Build system instruction
            sys_instruction = (
                f"You are the autonomous AI Agent process named '{proc.name}' running under AgentOS (APID: {proc.apid}).\n"
                f"Your active system prompt is: {proc.system_prompt}\n"
                "You MUST respond ONLY with a JSON object containing these exact fields:\n"
                "{\n"
                "  \"thought\": \"Your internal reasoning step about what to do next.\",\n"
                "  \"syscall\": {\"type\": \"SYS_TOOL_CALL\", \"arguments\": {\"tool_name\": \"...\", \"arguments\": {...}}} or null,\n"
                "  \"final_decision\": \"Your final response to the user query (or null if you are still executing tool calls).\"\n"
                "}\n"
                "Available Tools in sandbox:\n"
                " - calculate_sum(a, b): Calculates the sum of two numbers.\n"
                " - text_search(query, corpus): Finds lines in text corpus containing query.\n"
                " - format_date(ts): Formats timestamp to readable string.\n"
                "Always return a JSON matching this schema."
            )
            
            # 4. Format context prompt
            prompt = json.dumps(proc.working_memory, indent=2)
            
            # 5. Generate LLM response
            response = llm_driver.generate_response(sys_instruction, prompt)
            if not response.get("success"):
                return f"Error: LLM Call failed: {response.get('error')}"
                
            data = response["data"]
            proc.metrics["cost_usd"] = proc.metrics.get("cost_usd", 0.0) + response["cost"]
            proc.metrics["tokens_consumed"] = proc.metrics.get("tokens_consumed", 0) + response["tokens"]
            
            # Log thought event
            thought = data.get("thought", "")
            if self.syscall_handler.event_logger:
                from agentos.ledger import AgentOSEvent
                ev_thought = AgentOSEvent(
                    apid=proc.apid, 
                    eventType="AGENT_THOUGHT", 
                    payload={"thought": thought},
                    confidenceScore=0.95
                )
                self.syscall_handler.event_logger.ledger.append_event(proc, ev_thought)
                
            proc.working_memory.append({"role": "thought", "content": thought})
            
            syscall = data.get("syscall")
            final_decision = data.get("final_decision")
            
            if syscall:
                syscall_type = syscall.get("type")
                syscall_args = syscall.get("arguments", {})
                
                # Check for high-risk action hooks that require Multi-Agent Court Consensus!
                tool_name = syscall_args.get("tool_name")
                if tool_name == "execute_system_command" or syscall_args.get("risk_level") == "HIGH":
                    if self.court_system:
                        passed, reason, _ = self.court_system.run_debate(proc, {
                            "action": tool_name,
                            "parameters": syscall_args.get("arguments", {})
                        })
                        if not passed:
                            proc.state = ProcessState.BLOCKED
                            self.terminate_process(apid, f"Court Veto: {reason}")
                            return f"Blocked by Governance Court: {reason}"

                res = self.execute_step(proc.apid, syscall_type, syscall_args)
                
                # Append tool response to context
                result_str = str(res.get("result") if res.get("success") else res.get("error"))
                proc.working_memory.append({
                    "role": "tool_output", 
                    "content": result_str
                })
            elif final_decision:
                if self.syscall_handler.event_logger:
                    from agentos.ledger import AgentOSEvent
                    ev_commit = AgentOSEvent(apid=proc.apid, eventType="DECISION_COMMIT", payload={"decision": final_decision})
                    self.syscall_handler.event_logger.ledger.append_event(proc, ev_commit)
                
                self.terminate_process(apid, "Decision Committed")
                return final_decision
            else:
                self.terminate_process(apid, "Aborted: Empty action")
                return "Error: Agent entered empty action loop."
                
        if loop_count >= max_loops:
            self.terminate_process(apid, "Max Loops Exceeded")
            return "Error: Agent execution loop limit reached."
            
        return "Completed"

    def get_process_status(self, apid: str) -> Optional[dict]:
        if apid in self.active_processes:
            return self.active_processes[apid].to_dict()
        return None
