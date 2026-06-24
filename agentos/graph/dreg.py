import networkx as nx
from typing import List, Dict, Any, Tuple
from agentos.ledger.event import AgentOSEvent

class DirectedReasoningExecutionGraph:
    def __init__(self):
        self.graph = nx.DiGraph()

    def ingest_event(self, event: AgentOSEvent):
        """Ingests a ledger event and maps it to nodes and edges in the DiGraph."""
        # 1. Ensure Agent node exists
        agent_node_id = f"agent-{event.apid}"
        if not self.graph.has_node(agent_node_id):
            self.graph.add_node(
                agent_node_id, 
                type="Agent", 
                apid=event.apid,
                label=f"Agent: {event.apid[:12]}"
            )

        payload = event.payload
        event_node_id = f"event-{event.eventId}"

        # 2. Add event node and establish temporal trace edge
        self.graph.add_node(
            event_node_id,
            type=event.eventType,
            eventId=event.eventId,
            confidenceScore=event.confidenceScore,
            timestamp=event.timestamp,
            label=f"{event.eventType}\nConf: {event.confidenceScore}"
        )
        # Connect Agent to its execution event
        self.graph.add_edge(agent_node_id, event_node_id, type="EXECUTES")

        # 3. Create specific relationships based on eventType
        if event.eventType == "USER_INPUT":
            req_id = f"request-{event.eventId}"
            self.graph.add_node(req_id, type="UserRequest", raw=payload.get("input"), label="User Request")
            self.graph.add_edge(req_id, agent_node_id, type="TRIGGERS")

        elif event.eventType == "TOOL_CALL":
            tool_name = payload.get("tool_name")
            tool_node_id = f"tool-{tool_name}"
            if not self.graph.has_node(tool_node_id):
                self.graph.add_node(tool_node_id, type="Tool", name=tool_name, label=f"Tool: {tool_name}")
            
            # Agent calls Tool
            self.graph.add_edge(
                event_node_id, 
                tool_node_id, 
                type="CALLS", 
                arguments=payload.get("arguments", {})
            )

        elif event.eventType == "TOOL_RESPONSE":
            tool_name = payload.get("tool_name")
            tool_node_id = f"tool-{tool_name}"
            # Tool responds to event node
            self.graph.add_edge(
                tool_node_id,
                event_node_id,
                type="RETURNS",
                success=payload.get("success", False),
                result=payload.get("result", "")
            )

        elif event.eventType == "MEMORY_READ":
            mem_id = f"mem-{payload.get('handle_id')}-{hash(payload.get('query')) % 1000}"
            if not self.graph.has_node(mem_id):
                self.graph.add_node(
                    mem_id, 
                    type="Memory", 
                    handle=payload.get("handle_id"),
                    label=f"Memory\n({payload.get('handle_id')})"
                )
            self.graph.add_edge(
                event_node_id, 
                mem_id, 
                type="READS", 
                query=payload.get("query")
            )

        elif event.eventType == "MEMORY_WRITE":
            mem_id = f"mem-{payload.get('handle_id')}-{hash(str(payload.get('content'))[:20]) % 1000}"
            self.graph.add_node(
                mem_id, 
                type="Memory", 
                handle=payload.get("handle_id"), 
                content=payload.get("content"),
                label=f"Memory Write\n({payload.get('handle_id')})"
            )
            self.graph.add_edge(
                event_node_id, 
                mem_id, 
                type="WRITES"
            )

        elif event.eventType == "DECISION_PROPOSAL":
            dec_id = f"decision-{event.eventId}"
            self.graph.add_node(
                dec_id, 
                type="DecisionProposal", 
                proposal=payload.get("proposal"),
                label="Decision Proposal"
            )
            self.graph.add_edge(event_node_id, dec_id, type="PROPOSES")

        elif event.eventType == "VERIFICATION_STEP":
            ver_id = f"verify-{event.eventId}"
            passed = payload.get("passed", False)
            self.graph.add_node(
                ver_id, 
                type="Verification", 
                rule=payload.get("rule"), 
                passed=passed,
                label=f"Verify: {'PASS' if passed else 'FAIL'}"
            )
            
            # Connect verification to corresponding proposed decision
            # Search for active decision proposals connected to the agent
            for node in self.graph.successors(agent_node_id):
                if self.graph.nodes[node].get("type") == "DECISION_PROPOSAL":
                    edge_type = "APPROVES" if passed else "REJECTS"
                    self.graph.add_edge(ver_id, node, type=edge_type, reason=payload.get("reason", ""))

        elif event.eventType == "DECISION_COMMIT":
            commit_id = f"commit-{event.eventId}"
            self.graph.add_node(
                commit_id, 
                type="DecisionCommit", 
                decision=payload.get("decision"),
                label=f"Commit Decision"
            )
            self.graph.add_edge(event_node_id, commit_id, type="COMMITS")

    def ingest_ledger(self, ledger: Any):
        """Hydrates the graph with all events in a VerifiableAuditLedger."""
        for event in ledger.chain:
            self.ingest_event(event)

    def get_execution_trace(self, apid: str) -> List[Dict[str, Any]]:
        """Traces the sequential path of execution nodes for a given Agent Process."""
        agent_node_id = f"agent-{apid}"
        if not self.graph.has_node(agent_node_id):
            return []

        # Find all event nodes executed by this agent
        executed_events = []
        for neighbor in self.graph.successors(agent_node_id):
            node_data = self.graph.nodes[neighbor]
            if "type" in node_data and neighbor.startswith("event-"):
                executed_events.append((neighbor, node_data))
        
        # Sort by timestamp
        executed_events.sort(key=lambda x: x[1].get("timestamp", 0.0))
        return [data for _, data in executed_events]

    def get_memory_lineage(self, apid: str) -> List[Dict[str, Any]]:
        """Traces all memories read/written by the agent process to evaluate decision origins."""
        lineage = []
        agent_node_id = f"agent-{apid}"
        if not self.graph.has_node(agent_node_id):
            return []

        for successor in self.graph.successors(agent_node_id):
            # Check edge targets from active event steps
            for sub_successor in self.graph.successors(successor):
                edge_data = self.graph.edges[successor, sub_successor]
                node_data = self.graph.nodes[sub_successor]
                if node_data.get("type") == "Memory":
                    lineage.append({
                        "step_type": self.graph.nodes[successor].get("type"),
                        "operation": edge_data.get("type"),
                        "memory_handle": node_data.get("handle"),
                        "query": edge_data.get("query", None),
                        "content": node_data.get("content", None),
                        "timestamp": self.graph.nodes[successor].get("timestamp")
                    })
        return sorted(lineage, key=lambda x: x["timestamp"])
