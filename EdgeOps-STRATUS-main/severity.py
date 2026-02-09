# severity.py
from dataclasses import dataclass

@dataclass
class SeverityWeights:
    alerts: int = 5
    unhealthy_pods: int = 3
    unhealthy_nodes: int = 4


class SeverityMetric:
    """
    Implements STRATUS µ(s) severity metric
    """

    def compute(self, snapshot: dict) -> int:
        """
        snapshot = {
            "alerts": int,
            "unhealthy_pods": int,
            "unhealthy_nodes": int
        }
        """
        return (
            snapshot["alerts"] * SeverityWeights.alerts +
            snapshot["unhealthy_pods"] * SeverityWeights.unhealthy_pods +
            snapshot["unhealthy_nodes"] * SeverityWeights.unhealthy_nodes
        )
