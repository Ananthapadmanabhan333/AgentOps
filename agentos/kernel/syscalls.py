import sys
import io
import time
import traceback
from typing import Dict, Any, Callable, Optional, List
from agentos.kernel.process import AgentProcess, ProcessState

class SyscallType:
    SYS_TOOL_CALL = "SYS_TOOL_CALL"
    SYS_MEM_READ = "SYS_MEM_READ"
    SYS_MEM_WRITE = "SYS_MEM_WRITE"
    SYS_MSG_SEND = "SYS_MSG_SEND"
    SYS_MSG_RECV = "SYS_MSG_RECV"
    SYS_DECISION_PROPOSE = "SYS_DECISION_PROPOSE"

class ToolSandbox:
    def __init__(self):
        self.allowed_modules = {"math", "json", "datetime", "re", "collections"}
        self.registered_tools: Dict[str, Callable] = {}
        self._register_default_tools()

    def _register_default_tools(self):
        # Register a set of standard, secure default tools
        self.register_tool("calculate_sum", lambda a, b: a + b)
        self.register_tool("text_search", lambda query, corpus: [line for line in corpus.split("\n") if query.lower() in line.lower()])
        self.register_tool("format_date", lambda ts: time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(ts)))

    def register_tool(self, name: str, func: Callable):
        self.registered_tools[name] = func

    def execute_tool(self, tool_name: str, args: Dict[str, Any], allowed_ops: List[str] = None) -> Dict[str, Any]:
        """Executes a tool inside a captured, monitored context."""
        start_time = time.perf_counter()
        
        if tool_name not in self.registered_tools:
            return {
                "success": False,
                "error": f"Tool '{tool_name}' not found in sandbox registry.",
                "stdout": "",
                "latency_ms": 0.0
            }

        # Check ABAC / Permission scope for tools
        if allowed_ops is not None and tool_name not in allowed_ops:
            return {
                "success": False,
                "error": f"Security Violation: APID is not authorized to call tool '{tool_name}'.",
                "stdout": "",
                "latency_ms": 0.0
            }

        # Sandbox protection: redirect stdout/stderr
        stdout_capture = io.StringIO()
        old_stdout = sys.stdout
        sys.stdout = stdout_capture
        
        try:
            func = self.registered_tools[tool_name]
            result = func(**args)
            sys.stdout = old_stdout
            latency = (time.perf_counter() - start_time) * 1000.0
            return {
                "success": True,
                "result": result,
                "stdout": stdout_capture.getvalue().strip(),
                "latency_ms": latency
            }
        except Exception as e:
            sys.stdout = old_stdout
            latency = (time.perf_counter() - start_time) * 1000.0
            return {
                "success": False,
                "error": str(e),
                "traceback": traceback.format_exc(),
                "stdout": stdout_capture.getvalue().strip(),
                "latency_ms": latency
            }

class SyscallHandler:
    def __init__(self, sandbox: ToolSandbox, policy_engine=None, event_logger=None):
        self.sandbox = sandbox
        self.policy_engine = policy_engine
        self.event_logger = event_logger
        self.message_queues: Dict[str, List[Dict[str, Any]]] = {}  # channel_id -> messages

    def dispatch(self, process: AgentProcess, syscall_type: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Dispatch system calls from an Agent Process, applying governance policies."""
        process.metrics["syscall_count"] += 1
        
        # 1. Apply policy check
        if self.policy_engine:
            allowed = self.policy_engine.validate_syscall(process, syscall_type, arguments)
            if not allowed:
                # Log violation to ledger
                if self.event_logger:
                    self.event_logger.log_security_violation(process, syscall_type, arguments)
                return {
                    "success": False,
                    "error": f"ABAC Security Violation: Access Denied to {syscall_type} system call."
                }

        # 2. Process system call logic
        if syscall_type == SyscallType.SYS_TOOL_CALL:
            tool_name = arguments.get("tool_name")
            tool_args = arguments.get("arguments", {})
            # Get allowed tools for this agent role (derived from policy engine or process context)
            allowed_tools = self.policy_engine.get_allowed_tools(process) if self.policy_engine else None
            res = self.sandbox.execute_tool(tool_name, tool_args, allowed_tools)
            
            # Log event if logger is attached
            if self.event_logger:
                self.event_logger.log_tool_call(process, tool_name, tool_args, res)
            return res

        elif syscall_type == SyscallType.SYS_MEM_READ:
            handle = arguments.get("handle_id")
            query = arguments.get("query")
            # Log read and fetch mock memories
            result = {"memories": [f"Retrieved memory matching '{query}' from index {handle}"]}
            if self.event_logger:
                self.event_logger.log_memory_read(process, handle, query, result)
            return {"success": True, "data": result}

        elif syscall_type == SyscallType.SYS_MEM_WRITE:
            handle = arguments.get("handle_id")
            content = arguments.get("content")
            metadata = arguments.get("metadata", {})
            if self.event_logger:
                self.event_logger.log_memory_write(process, handle, content, metadata)
            return {"success": True, "message": "Memory written successfully"}

        elif syscall_type == SyscallType.SYS_MSG_SEND:
            recipient = arguments.get("recipient_apid")
            channel = arguments.get("channel_id")
            payload = arguments.get("payload")
            msg = {
                "sender_apid": process.apid,
                "recipient_apid": recipient,
                "timestamp": time.time(),
                "payload": payload
            }
            if channel not in self.message_queues:
                self.message_queues[channel] = []
            self.message_queues[channel].append(msg)
            
            if self.event_logger:
                self.event_logger.log_message_sent(process, recipient, channel, payload)
            return {"success": True, "message": "Message sent"}

        elif syscall_type == SyscallType.SYS_MSG_RECV:
            channel = arguments.get("channel_id")
            if channel in self.message_queues and len(self.message_queues[channel]) > 0:
                msg = self.message_queues[channel].pop(0)
                return {"success": True, "message": msg}
            return {"success": True, "message": None}

        else:
            return {"success": False, "error": f"Invalid System Call type '{syscall_type}'"}
