from typing import Dict, Any, List, Set
from agentos.kernel.process import AgentProcess

class PolicyEngine:
    def __init__(self):
        # Default policies mapped by agent role/type
        self.role_policies: Dict[str, Dict[str, Any]] = {
            "StandardAnalyst": {
                "clearanceLevel": 1,
                "allowed_syscalls": {"SYS_TOOL_CALL", "SYS_MEM_READ", "SYS_MSG_SEND", "SYS_MSG_RECV"},
                "allowed_tools": {"calculate_sum", "text_search", "format_date"},
            },
            "PrivilegedAdmin": {
                "clearanceLevel": 3,
                "allowed_syscalls": {"SYS_TOOL_CALL", "SYS_MEM_READ", "SYS_MEM_WRITE", "SYS_MSG_SEND", "SYS_MSG_RECV", "SYS_DECISION_PROPOSE"},
                "allowed_tools": {"calculate_sum", "text_search", "format_date", "execute_system_command", "update_routing_tables"},
            },
            "ExecutorAgent": {
                "clearanceLevel": 2,
                "allowed_syscalls": {"SYS_TOOL_CALL", "SYS_MEM_READ", "SYS_MSG_SEND", "SYS_MSG_RECV", "SYS_DECISION_PROPOSE"},
                "allowed_tools": {"calculate_sum", "text_search", "format_date", "execute_system_command"},
            }
        }
        # In-memory user metadata for ABAC comparisons
        self.process_roles: Dict[str, str] = {}

    def assign_role(self, apid: str, role: str):
        if role in self.role_policies:
            self.process_roles[apid] = role

    def get_allowed_tools(self, process: AgentProcess) -> List[str]:
        role = self.process_roles.get(process.apid, "StandardAnalyst")
        policy = self.role_policies[role]
        return list(policy.get("allowed_tools", []))

    def validate_syscall(self, process: AgentProcess, syscall_type: str, arguments: Dict[str, Any]) -> bool:
        """Evaluates whether the given agent process is allowed to run the requested syscall type."""
        role = self.process_roles.get(process.apid, "StandardAnalyst")
        policy = self.role_policies.get(role, self.role_policies["StandardAnalyst"])

        # 1. Validate call allowance
        if syscall_type not in policy.get("allowed_syscalls", set()):
            return False

        # 2. Advanced ABAC conditions
        if syscall_type == "SYS_TOOL_CALL":
            tool_name = arguments.get("tool_name")
            if tool_name not in policy.get("allowed_tools", set()):
                return False

        # 3. Guard high-risk system commands for L3 clearance only
        if arguments.get("tool_name") == "execute_system_command":
            if policy.get("clearanceLevel", 0) < 3:
                return False

        return True
