import uuid
from enum import Enum
from typing import Dict, Any, Optional
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives import serialization

class ProcessState(Enum):
    READY = "READY"
    RUNNING = "RUNNING"
    SUSPENDED = "SUSPENDED"
    BLOCKED = "BLOCKED"
    TERMINATED = "TERMINATED"

class AgentProcess:
    def __init__(self, name: str, parent_apid: Optional[str] = None, system_prompt: str = ""):
        self.apid = f"apid-{name}-{uuid.uuid4().hex[:8]}"
        self.name = name
        self.parent_apid = parent_apid
        self.state = ProcessState.READY
        self.system_prompt = system_prompt
        self.system_prompt_hash = self._calculate_prompt_hash(system_prompt)
        
        # Cryptographic Identity
        self._private_key = ed25519.Ed25519PrivateKey.generate()
        self.public_key = self._private_key.public_key()
        
        # Memory layers
        self.working_memory: list[Dict[str, Any]] = []  # L1 context window
        self.episodic_handles: list[str] = []           # L2 vector memory indexes
        self.semantic_handles: list[str] = []           # L3 graph memory schemas
        
        # Resources & Telemetry
        self.allocated_resources: Dict[str, Any] = {
            "max_tokens": 100000,
            "max_cost_usd": 5.0,
            "timeout_seconds": 60,
        }
        self.metrics: Dict[str, Any] = {
            "tokens_consumed": 0,
            "cost_usd": 0.0,
            "syscall_count": 0,
            "creation_time": None,
        }
        
    def _calculate_prompt_hash(self, prompt: str) -> str:
        import hashlib
        return hashlib.sha256(prompt.encode("utf-8")).hexdigest()

    def get_public_key_bytes(self) -> bytes:
        return self.public_key.public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw
        )

    def sign_payload(self, payload_bytes: bytes) -> bytes:
        """Sign a payload using the process' private Ed25519 key."""
        return self._private_key.sign(payload_bytes)

    def verify_payload(self, payload_bytes: bytes, signature: bytes) -> bool:
        """Verify a payload signed by this process' key."""
        try:
            self.public_key.verify(signature, payload_bytes)
            return True
        except Exception:
            return False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "apid": self.apid,
            "name": self.name,
            "parent_apid": self.parent_apid,
            "state": self.state.value,
            "system_prompt_hash": self.system_prompt_hash,
            "metrics": self.metrics,
        }
