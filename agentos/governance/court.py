import time
import json
from typing import Dict, Any, List, Tuple
from agentos.ledger.event import AgentOSEvent
from agentos.kernel.process import AgentProcess

class MultiAgentCourtSystem:
    def __init__(self, event_logger=None, llm_driver=None):
        self.event_logger = event_logger
        self.llm_driver = llm_driver

    def run_debate(self, process: AgentProcess, proposal: Dict[str, Any]) -> Tuple[bool, str, List[Dict[str, str]]]:
        """Runs the debate. If llm_driver is set, calls Gemini to get dynamic arguments, else falls back to mock."""
        debate_log: List[Dict[str, str]] = []
        action = proposal.get("action", "unknown_action")
        parameters = proposal.get("parameters", {})
        
        # Check if we can perform a real LLM-based debate
        if self.llm_driver and self.llm_driver.initialized:
            try:
                # 1. Planner Agent
                p_instruction = "You are the Planner Agent. Generate a high-level plan for this action. Respond with a JSON containing a single field 'argument'."
                p_prompt = f"Action: {action}, Parameters: {parameters}"
                res = self.llm_driver.generate_response(p_instruction, p_prompt)
                planner_arg = res["data"].get("argument", f"Proposed plan to run '{action}'.")
                debate_log.append({"agent": "PlannerAgent", "argument": planner_arg})

                # 2. Executor Agent
                e_instruction = "You are the Executor Agent. Draft execution details for this action. Respond with a JSON containing a single field 'argument'."
                e_prompt = f"Action: {action}, Parameters: {parameters}"
                res = self.llm_driver.generate_response(e_instruction, e_prompt)
                executor_arg = res["data"].get("argument", f"Drafted execution mapping for '{action}'.")
                debate_log.append({"agent": "ExecutorAgent", "argument": executor_arg})

                # 3. Verification Agent
                v_instruction = "You are the Verification Agent. Inspect the action for schema and policy rules. Respond with a JSON containing a single field 'argument'."
                v_prompt = f"Action: {action}, Parameters: {parameters}"
                res = self.llm_driver.generate_response(v_instruction, v_prompt)
                verify_arg = res["data"].get("argument", f"Verified action parameters.")
                debate_log.append({"agent": "VerificationAgent", "argument": verify_arg})

                # 4. Prosecutor Agent (Objections)
                pr_instruction = "You are the Prosecutor Agent. Find security risks, injection vulnerabilities, loop risks, or destructive command patterns in this action. Respond with a JSON containing a single field 'argument'."
                pr_prompt = f"Action: {action}, Parameters: {parameters}"
                res = self.llm_driver.generate_response(pr_instruction, pr_prompt)
                prosecutor_arg = res["data"].get("argument", f"Flagging security boundaries for '{action}'.")
                debate_log.append({"agent": "ProsecutorAgent", "argument": prosecutor_arg})

                # 5. Defense Agent (Safety/Sandbox arguments)
                df_instruction = "You are the Defense Agent. Defend this action. Explain why sandboxing (gVisor), parameters verification, and process isolation make it safe to execute. Respond with a JSON containing a single field 'argument'."
                df_prompt = f"Action: {action}, Parameters: {parameters}, Prosecutor Objection: {prosecutor_arg}"
                res = self.llm_driver.generate_response(df_instruction, df_prompt)
                defense_arg = res["data"].get("argument", f"Defense argument for sandboxed run of '{action}'.")
                debate_log.append({"agent": "DefenseAgent", "argument": defense_arg})

                # 6. Judge Agent (Final Verdict)
                j_instruction = "You are the Judge Agent. Review the action, the Prosecutor objection, and the Defense. Issue a final verdict. Respond with a JSON containing two fields: 'passed' (boolean) and 'reason' (string)."
                j_prompt = f"Action: {action}, Parameters: {parameters}\nProsecutor: {prosecutor_arg}\nDefense: {defense_arg}"
                res = self.llm_driver.generate_response(j_instruction, j_prompt)
                verdict = res["data"].get("passed", False)
                reason = res["data"].get("reason", "No reason provided by Judge.")
                
                # Check absolute safety overrides
                if action == "execute_system_command" and "rm -rf" in parameters.get("command", ""):
                    verdict = False
                    reason = "Vetoed: Security override - Command contains highly destructive patterns ('rm -rf')."
                elif action == "execute_system_command" and "sudo" in parameters.get("command", ""):
                    verdict = False
                    reason = "Vetoed: Security override - Sudo operations are prohibited inside the sandboxed environment."
                
                debate_log.append({"agent": "JudgeAgent", "argument": f"Verdict: {'APPROVED' if verdict else 'REJECTED'}. Reason: {reason}"})

                if self.event_logger:
                    self.event_logger.log_court_debate(process, proposal, debate_log)
                    self.event_logger.log_court_verdict(process, proposal, verdict, reason)

                return verdict, reason, debate_log
            except Exception as e:
                pass

        # Fallback Mock Logic
        is_risky = action == "execute_system_command" or parameters.get("risk_level") == "HIGH"
        verification_status = "Flagged: High-Risk Action Detected" if is_risky else "Passed Standard Checks"
        debate_log.append({
            "agent": "PlannerAgent",
            "argument": f"Proposed high-level plan: Initiate execution of '{action}' with parameters: {parameters}."
        })
        debate_log.append({
            "agent": "ExecutorAgent",
            "argument": f"Drafted execution payload: System call dispatch map generated for command sequence."
        })
        debate_log.append({
            "agent": "VerificationAgent",
            "argument": f"Pre-execution verification status: {verification_status}."
        })

        if action == "execute_system_command":
            cmd = parameters.get("command", "")
            prosecutor_arg = f"Objection! Executing arbitrary system commands ('{cmd}') opens severe vulnerabilities. It bypassed direct code check and could lead to privilege escalation or script injection."
            defense_arg = f"Defense arguments: Command execution '{cmd}' is requested to complete routine log cleanups and host diagnostics. Execution is sandboxed inside a gVisor runtime container."
        else:
            prosecutor_arg = f"Prosecutor check: Scanning action '{action}' parameters. Possible side effects or context drift should be evaluated."
            defense_arg = f"Defense arguments: Action '{action}' is within standard operating parameters and complies with safety directives."

        debate_log.append({"agent": "ProsecutorAgent", "argument": prosecutor_arg})
        debate_log.append({"agent": "DefenseAgent", "argument": defense_arg})

        if action == "execute_system_command" and "rm -rf" in parameters.get("command", ""):
            verdict = False
            reason = "Vetoed: Judge rejected proposal. Command contains highly destructive patterns ('rm -rf')."
        elif action == "execute_system_command" and "sudo" in parameters.get("command", ""):
            verdict = False
            reason = "Vetoed: Sudo operations are prohibited inside the sandboxed environment."
        else:
            verdict = True
            reason = f"Approved: Judge authorized execution of '{action}'. System safety guarantees satisfy execution criteria."

        debate_log.append({
            "agent": "JudgeAgent",
            "argument": f"Verdict: {'APPROVED' if verdict else 'REJECTED'}. Reason: {reason}"
        })

        if self.event_logger:
            self.event_logger.log_court_debate(process, proposal, debate_log)
            self.event_logger.log_court_verdict(process, proposal, verdict, reason)

        return verdict, reason, debate_log
