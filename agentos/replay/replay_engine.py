from typing import List, Dict, Any, Optional
from agentos.ledger.event import AgentOSEvent
from agentos.ledger.audit_ledger import VerifiableAuditLedger
from agentos.kernel.process import AgentProcess, ProcessState

class ReplaySandbox:
    def __init__(self, cached_responses: Dict[str, Dict[str, Any]]):
        self.cached_responses = cached_responses  # eventId -> tool response

    def execute_tool(self, tool_name: str, args: Dict[str, Any], event_id: str) -> Dict[str, Any]:
        """Intercepts system calls during replay and returns cached output instead of executing the code."""
        if event_id in self.cached_responses:
            return self.cached_responses[event_id]
        return {
            "success": False,
            "error": f"Replay Error: No cached tool output found for step eventId '{event_id}'."
        }

class AgentReplaySystem:
    def __init__(self, ledger: VerifiableAuditLedger):
        self.ledger = ledger
        self.replay_events: List[AgentOSEvent] = []
        self.current_index = -1
        self.sandbox: Optional[ReplaySandbox] = None
        self.mock_process: Optional[AgentProcess] = None

    def hydrate_replay(self, apid: str) -> bool:
        """Hydrates the replay engine with all events matching the target APID."""
        self.replay_events = [e for e in self.ledger.chain if e.apid == apid]
        if not self.replay_events:
            return False

        # Gather cached tool outputs to inject into the Mock Sandbox
        cached_responses = {}
        for i, event in enumerate(self.replay_events):
            if event.eventType == "TOOL_CALL":
                # Find matching TOOL_RESPONSE following this event
                for next_event in self.replay_events[i+1:]:
                    if next_event.eventType == "TOOL_RESPONSE" and next_event.payload.get("tool_name") == event.payload.get("tool_name"):
                        cached_responses[event.eventId] = next_event.payload
                        break

        self.sandbox = ReplaySandbox(cached_responses)
        self.mock_process = AgentProcess(name=f"replay-{apid}", parent_apid=apid)
        self.mock_process.state = ProcessState.SUSPENDED
        self.current_index = 0
        return True

    def step_forward(self) -> Optional[AgentOSEvent]:
        """Executes one step forward in time."""
        if not self.replay_events or self.current_index >= len(self.replay_events):
            return None

        event = self.replay_events[self.current_index]
        self.current_index += 1
        
        # Apply simulated updates to mock process state
        if event.eventType == "USER_INPUT":
            self.mock_process.working_memory.append({"role": "user", "content": event.payload.get("input")})
        elif event.eventType == "AGENT_THOUGHT":
            self.mock_process.working_memory.append({"role": "thought", "content": event.payload.get("thought")})
        elif event.eventType == "TOOL_CALL":
            self.mock_process.state = ProcessState.BLOCKED  # Waiting for sandbox return
        elif event.eventType == "TOOL_RESPONSE":
            self.mock_process.state = ProcessState.READY
            self.mock_process.working_memory.append({"role": "tool_output", "content": event.payload.get("result")})

        return event

    def step_backward(self) -> Optional[AgentOSEvent]:
        """Steps one event back in time."""
        if self.current_index <= 0:
            return None

        self.current_index -= 1
        event = self.replay_events[self.current_index]
        
        # Pop updates from working memory to represent state rewind
        if event.eventType in {"USER_INPUT", "AGENT_THOUGHT", "TOOL_RESPONSE"}:
            if self.mock_process.working_memory:
                self.mock_process.working_memory.pop()
        
        return event

    def get_current_state(self) -> Dict[str, Any]:
        """Returns the active state details of the replay process."""
        return {
            "current_step": self.current_index,
            "total_steps": len(self.replay_events),
            "mock_process": self.mock_process.to_dict() if self.mock_process else None,
            "working_memory": self.mock_process.working_memory if self.mock_process else [],
        }
