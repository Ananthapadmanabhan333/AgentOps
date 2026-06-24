import time
import uuid
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field, field_validator

class TraceContext(BaseModel):
    traceId: str = Field(default_factory=lambda: uuid.uuid4().hex)
    spanId: str = Field(default_factory=lambda: uuid.uuid4().hex[:16])
    parentSpanId: Optional[str] = None

class AgentOSEvent(BaseModel):
    eventId: str = Field(default_factory=lambda: str(uuid.uuid4()))
    previousEventHash: str = ""
    timestamp: float = Field(default_factory=time.time)
    apid: str
    traceContext: TraceContext = Field(default_factory=TraceContext)
    eventType: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    confidenceScore: float = Field(default=1.0, ge=0.0, le=1.0)
    signature: str = ""  # Hex-encoded Ed25519 signature of the event hash

    @field_validator("eventType")
    @classmethod
    def validate_event_type(cls, v: str) -> str:
        valid_types = {
            "USER_INPUT",
            "SYSTEM_PROMPT_UPDATE",
            "AGENT_THOUGHT",
            "TOOL_CALL",
            "TOOL_RESPONSE",
            "API_REQUEST",
            "API_RESPONSE",
            "DB_QUERY",
            "DB_RESPONSE",
            "MEMORY_READ",
            "MEMORY_WRITE",
            "DECISION_PROPOSAL",
            "VERIFICATION_STEP",
            "DECISION_COMMIT",
            "COURT_DEBATE",
            "VERDICT",
            "SECURITY_VIOLATION"
        }
        if v not in valid_types:
            raise ValueError(f"Invalid eventType: {v}. Must be one of {valid_types}")
        return v

    def get_signing_representation(self) -> bytes:
        """Helper to create deterministic bytes representation of the event fields for hashing/signing."""
        import json
        payload_str = json.dumps(self.payload, sort_keys=True)
        rep = f"{self.eventId}|{self.previousEventHash}|{self.timestamp}|{self.apid}|{self.eventType}|{payload_str}|{self.confidenceScore}"
        return rep.encode("utf-8")
