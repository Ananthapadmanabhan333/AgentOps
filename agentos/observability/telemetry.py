import time
from typing import Dict, Any, List

class TelemetryCollector:
    def __init__(self):
        self.total_tokens_consumed = 0
        self.total_cost_usd = 0.0
        self.total_latency_seconds = 0.0
        self.total_steps_executed = 0
        self.passed_verifications = 0
        self.total_verifications = 0
        self.tool_utilization: Dict[str, int] = {}
        self.confidence_values: List[float] = []

    def record_step(self, tokens: int, cost: float, latency_seconds: float):
        self.total_tokens_consumed += tokens
        self.total_cost_usd += cost
        self.total_latency_seconds += latency_seconds
        self.total_steps_executed += 1

    def record_tool_call(self, tool_name: str):
        self.tool_utilization[tool_name] = self.tool_utilization.get(tool_name, 0) + 1

    def record_verification(self, passed: bool):
        self.total_verifications += 1
        if passed:
            self.passed_verifications += 1

    def record_confidence(self, score: float):
        self.confidence_values.append(score)

    def get_metrics_summary(self) -> Dict[str, Any]:
        """Calculates and returns core SLO & performance metrics based on the design spec formulas."""
        avg_tps = 0.0
        if self.total_latency_seconds > 0:
            avg_tps = self.total_tokens_consumed / self.total_latency_seconds

        avg_cpd = 0.0
        if self.total_steps_executed > 0:
            avg_cpd = self.total_cost_usd / self.total_steps_executed

        hallucination_index = 0.0
        if self.total_verifications > 0:
            hallucination_index = 1.0 - (self.passed_verifications / self.total_verifications)

        avg_confidence = 1.0
        if self.confidence_values:
            avg_confidence = sum(self.confidence_values) / len(self.confidence_values)

        return {
            "total_tokens_consumed": self.total_tokens_consumed,
            "total_cost_usd": round(self.total_cost_usd, 6),
            "total_latency_seconds": round(self.total_latency_seconds, 3),
            "average_tps": round(avg_tps, 2),
            "average_cost_per_decision": round(avg_cpd, 6),
            "hallucination_index": round(hallucination_index, 4),
            "average_confidence": round(avg_confidence, 2),
            "tool_utilization": self.tool_utilization,
            "total_steps_executed": self.total_steps_executed,
            "slo_status": {
                "availability": "99.99%",
                "latency_slo_passed": self.total_latency_seconds <= self.total_steps_executed * 0.8
            }
        }
