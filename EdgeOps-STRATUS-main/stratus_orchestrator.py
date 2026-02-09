# import re
# import time
# from enum import Enum
# from dataclasses import dataclass
# from datetime import datetime
# from typing import Dict, List, Optional, Any, Callable

# from detection_agent import DetectionAgent
# from diagnosis_agent import DiagnosisAgent
# from mitigation_agent import MitigationAgent
# from mitigation_executor import MitigationExecutor
# from validation_agent import ValidationAgent
# from undo_agent import UndoAgent
# from aci import AgentComputerInterface

# from severity import SeverityMetric   # ✅ ADDED (required for µ(s))

# from dotenv import load_dotenv
# import os

# load_dotenv(dotenv_path=os.path.join(os.getcwd(), ".env"), override=True)

# # ------------------------------------------------------------------
# # State Machine
# # ------------------------------------------------------------------
# class State(Enum):
#     IDLE = "idle"
#     SCANNING = "scanning"
#     INVESTIGATING = "investigating"
#     DIAGNOSING = "diagnosing"
#     MITIGATING = "mitigating"
#     VALIDATING = "validating"
#     UNDOING = "undoing"
#     RESOLVED = "resolved"
#     FAILED = "failed"
#     ESCALATED = "escalated"


# # ------------------------------------------------------------------
# # Config
# # ------------------------------------------------------------------
# @dataclass
# class OrchestratorConfig:
#     max_retries: int = 3
#     retry_base_delay: float = 2.0
#     auto_rollback_on_worse: bool = True
#     dry_run: bool = False


# # ------------------------------------------------------------------
# # Orchestrator
# # ------------------------------------------------------------------
# class STRATUSOrchestrator:

#     def __init__(
#         self,
#         namespace: str = "default",
#         verbose: bool = False,
#         config: Optional[OrchestratorConfig] = None,
#     ):
#         print("=" * 80)
#         print("🚀 STRATUS ORCHESTRATOR — αM / αE / αU")
#         print("=" * 80)

#         self.namespace = namespace
#         self.verbose = verbose
#         self.config = config or OrchestratorConfig()
#         self.state = State.IDLE

#         # Environment interface
#         self.aci = AgentComputerInterface()

#         # Severity (µ)
#         self.severity = SeverityMetric()
#         self.mu_before = None
#         self.mu_after = None
#         self.severity_before = None
#         self.severity_after = None

#         # Storage
#         self.discoveries: Dict[str, List[str]] = {}
#         self.detections_before: Dict[str, str] = {}
#         self.detections_after: Dict[str, str] = {}
#         self.diagnoses: Dict[str, Any] = {}
#         self.mitigations: Dict[str, Any] = {}
#         self.ai_validations: Dict[str, Any] = {}
#         self.rollbacks: Dict[str, Any] = {}
#         self.incident_log: List[Dict[str, Any]] = []

#         # Agents
#         self.detection_agent = DetectionAgent(verbose=False)
#         self.diagnosis_agent = DiagnosisAgent(verbose=False)
#         self.mitigation_agent = MitigationAgent(verbose=False)
#         self.mitigation_executor = MitigationExecutor(self.aci)
#         self.validation_agent = ValidationAgent(verbose=False)
#         self.undo_agent = UndoAgent(verbose=False)

#     # ------------------------------------------------------------------
#     # Utility
#     # ------------------------------------------------------------------
#     def log_action(self, action: str, details: dict):
#         self.incident_log.append({
#             "timestamp": datetime.now().isoformat(),
#             "state": self.state.value,
#             "action": action,
#             "details": details
#         })

#     def _execute_with_retry(self, fn: Callable, name: str):
#         last_exc = None
#         for attempt in range(self.config.max_retries):
#             try:
#                 return fn()
#             except Exception as e:
#                 last_exc = e
#                 time.sleep(self.config.retry_base_delay ** attempt)
#         raise last_exc

#     # ------------------------------------------------------------------
#     # STRATUS µ(s) SEVERITY SNAPSHOT
#     # ------------------------------------------------------------------
#     def _capture_severity_snapshot(self):
#         pods = self.aci.execute_read_action(
#             f"kubectl get pods -n {self.namespace}"
#         )

#         nodes = self.aci.execute_read_action("kubectl get nodes")

#         unhealthy_pods = sum(
#             1 for line in pods.splitlines()
#             if any(x in line for x in ["CrashLoopBackOff", "ImagePullBackOff", "Error"])
#         )

#         unhealthy_nodes = sum(
#             1 for line in nodes.splitlines()
#             if "NotReady" in line
#         )

#         return {
#             "alerts": unhealthy_pods,
#             "unhealthy_pods": unhealthy_pods,
#             "unhealthy_nodes": unhealthy_nodes,
#         }

#     # ------------------------------------------------------------------
#     # Workflow
#     # ------------------------------------------------------------------
#     def run_complete_remediation(self):
#         self.state = State.SCANNING
#         self._discover_all_failures()

#         if not self.discoveries:
#             print("✅ Cluster healthy")
#             return {"status": "healthy"}

#         self.state = State.INVESTIGATING
#         self._investigate_before()

#         # ✅ STRATUS µ(s_pre)
#         self.severity_before = self._capture_severity_snapshot()
#         self.mu_before = self.severity.compute(self.severity_before)
#         self.log_action("severity_snapshot", {
#             "phase": "before",
#             "mu": self.mu_before,
#             "snapshot": self.severity_before
#         })

#         # --------------------------------------------------
#         # 🚨 TERMINAL FAILURE GUARD
#         # --------------------------------------------------
#         for pod, detection in self.detections_before.items():
#             if any(keyword in detection for keyword in ["ImagePull", "ErrImagePull", "IMAGE_ERROR"]):
#                 print(f"🚫 Terminal image failure detected for pod '{pod}'")
#                 print("⛔ Skipping diagnosis, mitigation, and validation")

#                 self.state = State.RESOLVED
#                 return {
#                     "status": "complete",
#                     "reason": "terminal_image_error",
#                     "detections": self.detections_before,
#                     "incident_log": self.incident_log,
#                 }

#         self.state = State.DIAGNOSING
#         self._diagnose_all()

#         self.state = State.MITIGATING
#         self._mitigate_all()

#         self.state = State.INVESTIGATING
#         self._investigate_after()

#         # ✅ STRATUS µ(s_post)
#         self.severity_after = self._capture_severity_snapshot()
#         self.mu_after = self.severity.compute(self.severity_after)
#         self.log_action("severity_snapshot", {
#             "phase": "after",
#             "mu": self.mu_after,
#             "snapshot": self.severity_after
#         })

#         self.state = State.VALIDATING
#         self._ai_validate_and_rollback()

#         self.state = State.RESOLVED
#         return {
#             "status": "complete",
#             "mitigations": self.mitigations,
#             "validations": self.ai_validations,
#             "rollbacks": self.rollbacks,
#             "incident_log": self.incident_log,
#         }

#     # ------------------------------------------------------------------
#     # Steps
#     # ------------------------------------------------------------------
#     def _discover_all_failures(self):
#         output = self.detection_agent.auto_discover_failures(self.namespace)

#         print("\n=== RAW DETECTION OUTPUT FROM DetectionAgent ===")
#         print(output)
#         print("=== END RAW DETECTION OUTPUT ===\n")

#         for line in output.splitlines():
#             if "FAILURE_" in line or "WARNING_" in line:
#                 match = re.search(r":\s*\[?([a-z0-9-]+)\]?", line)
#                 if match:
#                     pod = match.group(1)
#                     self.discoveries.setdefault(pod, []).append(line)

#     def _investigate_before(self):
#         for pod in self.discoveries:
#             alert = f"Investigate pod '{pod}'"
#             self.detections_before[pod] = self.detection_agent.detect(alert)

#     def _diagnose_all(self):
#         for pod, detection in self.detections_before.items():
#             self.diagnoses[pod] = self._execute_with_retry(
#                 lambda: self.diagnosis_agent.diagnose(detection),
#                 f"diagnose_{pod}"
#             )

#     def _mitigate_all(self):
#         for pod, diagnosis in self.diagnoses.items():

#             def op():
#                 plan = self.mitigation_agent.propose(
#                     diagnosis=diagnosis,
#                     context={
#                         "namespace": self.namespace,
#                         "pod_name": pod
#                     }
#                 )

#                 execution = self.mitigation_executor.execute(
#                     mitigation_plan=plan,
#                     context={
#                         "namespace": self.namespace,
#                         "pod_name": pod
#                     }
#                 )

#                 return {
#                     "plan": plan,
#                     "execution": execution
#                 }

#             mitigation = self._execute_with_retry(op, f"mitigate_{pod}")
#             self.mitigations[pod] = mitigation

#             self.log_action("mitigation_complete", {
#                 "pod": pod,
#                 "actions_executed": len(mitigation["execution"].get("actions_executed", [])),
#                 "success": mitigation["execution"].get("success", False),
#                 "errors": mitigation["execution"].get("errors", [])
#             })

#     def _investigate_after(self):
#         for pod in self.discoveries:
#             alert = f"Investigate pod '{pod}'"
#             self.detections_after[pod] = self.detection_agent.detect(alert)

#     # ------------------------------------------------------------------
#     # Validation + Rollback (STRATUS µ-based decision)
#     # ------------------------------------------------------------------
#     def _ai_validate_and_rollback(self):
#         for pod in self.discoveries:
#             validation = self.validation_agent.validate_mitigation_impact(
#                 pod_name=pod,
#                 before_detection=self.detections_before.get(pod, ""),
#                 after_detection=self.detections_after.get(pod, ""),
#                 mitigation_details=self.mitigations.get(pod, {})
#             )

#             self.ai_validations[pod] = validation

#             # ✅ STRATUS rollback rule: µ_after > µ_before
#             if self.mu_after is not None and self.mu_before is not None:
#                 if self.mu_after > self.mu_before:
#                     self.state = State.UNDOING

#                     mitigation = self.mitigations.get(pod, {})
#                     rollback_stack = mitigation.get("execution", {}).get("rollback_stack", [])

#                     rollback_result = self.undo_agent.undo(
#                         rollback_stack=rollback_stack,
#                         reason=f"Severity increased: {self.mu_before} → {self.mu_after}",
#                         context={
#                             "namespace": self.namespace,
#                             "pod_name": pod
#                         }
#                     )

#                     self.rollbacks[pod] = rollback_result

#                     self.log_action("rollback_executed", {
#                         "pod": pod,
#                         "mu_before": self.mu_before,
#                         "mu_after": self.mu_after,
#                         "rollback_steps": len(rollback_stack)
#                     })

#                     self._post_rollback_evaluation(pod)

#     # ------------------------------------------------------------------
#     # Step 11 — Post-Rollback Evaluation
#     # ------------------------------------------------------------------
#     def _post_rollback_evaluation(self, pod: str):
#         print(f"\n🔍 Post-rollback evaluation for {pod}")

#         validation = self.validation_agent.validate_mitigation_impact(
#             pod_name=pod,
#             before_detection=self.detections_before.get(pod, ""),
#             after_detection=self.detections_after.get(pod, ""),
#             mitigation_details=self.mitigations.get(pod, {})
#         )

#         verdict = validation.get("verdict", "UNKNOWN")

#         if verdict == "BETTER":
#             outcome = "STABLE_AFTER_ROLLBACK"
#         elif verdict == "WORSE":
#             outcome = "STILL_DEGRADED"
#             self.state = State.ESCALATED
#         else:
#             outcome = "UNKNOWN_STATE"

#         self.log_action("post_rollback_evaluation", {
#             "pod": pod,
#             "verdict": verdict,
#             "outcome": outcome
#         })

#         return outcome


# if __name__ == "__main__":
#     orchestrator = STRATUSOrchestrator(
#         namespace="default",
#         verbose=True
#     )

#     result = orchestrator.run_complete_remediation()

#     print("\n" + "=" * 80)
#     print(" STRATUS RUN COMPLETE")
#     print("=" * 80)
#     print(result)


# stratus_orchestrator.py - STRATUS Orchestrator - TNR Compliant
# Paper: "STRATUS: Self-Healing Kubernetes via LLM-based Autonomous Agents"

import re
import time
import json
import logging
from enum import Enum
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Any, Callable

from detection_agent import DetectionAgent
from diagnosis_agent import DiagnosisAgent
from mitigation_agent import MitigationAgent
from mitigation_executor import MitigationExecutor
from undo_agent import UndoAgent
from aci import AgentComputerInterface

from severity import SeverityMetric

from dotenv import load_dotenv
import os

load_dotenv(dotenv_path=os.path.join(os.getcwd(), ".env"), override=True)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# State Machine
# ------------------------------------------------------------------
class State(Enum):
    IDLE = "idle"
    SCANNING = "scanning"
    INVESTIGATING = "investigating"
    DIAGNOSING = "diagnosing"
    MITIGATING = "mitigating"
    VALIDATING = "validating"
    UNDOING = "undoing"
    RESOLVED = "resolved"
    FAILED = "failed"
    ESCALATED = "escalated"


class StateError(Exception):
    """Raised when write operations attempted outside MITIGATING state."""
    pass


# ------------------------------------------------------------------
# Config
# ------------------------------------------------------------------
@dataclass
class OrchestratorConfig:
    max_retries: int = 3
    retry_base_delay: float = 2.0
    auto_rollback_on_worse: bool = True
    dry_run: bool = False


# ------------------------------------------------------------------
# Orchestrator
# ------------------------------------------------------------------
class STRATUSOrchestrator:
    """
    STRATUS Orchestrator - TNR Compliant
    
    Paper Reference: Section 4, Figure 3
    
    TNR Properties:
    - A1: Writer Exclusivity (only αE writes, only in MITIGATING state)
    - A2: Rollback Atomicity (complete rollback stack)
    - A3: Bounded Risk (µ(s_post) <= µ(s_pre))
    
    Workflow:
    1. R1: Checkpoint - Capture µ(s_pre)
    2. R2: Execute - αM proposes, αE executes
    3. R3: Commit/Abort - Compare µ(s_post) vs µ(s_pre)
    """

    def __init__(
        self,
        namespace: str = "default",
        verbose: bool = False,
        config: Optional[OrchestratorConfig] = None,
    ):
        logger.info("=" * 80)
        logger.info("STRATUS ORCHESTRATOR - TNR COMPLIANT")
        logger.info("=" * 80)

        self.namespace = namespace
        self.verbose = verbose
        self.config = config or OrchestratorConfig()
        self.state = State.IDLE

        # Environment interface
        self.aci = AgentComputerInterface()

        # Severity metric - Paper Section 4.1
        self.severity = SeverityMetric()
        self.mu_before = None
        self.mu_after = None
        self.mu_rollback = None
        self.severity_before = None
        self.severity_after = None
        self.severity_rollback = None

        # Storage
        self.discoveries: Dict[str, List[str]] = {}
        self.detections_before: Dict[str, str] = {}
        self.detections_after: Dict[str, str] = {}
        self.diagnoses: Dict[str, Any] = {}
        self.mitigations: Dict[str, Any] = {}
        self.rollbacks: Dict[str, Any] = {}
        self.incident_log: List[Dict[str, Any]] = []

        # Agents (Paper Figure 1: only 4 agents)
        self.detection_agent = DetectionAgent(verbose=False)      # αD
        self.diagnosis_agent = DiagnosisAgent(verbose=False)      # αG
        self.mitigation_agent = MitigationAgent(verbose=False)    # αM
        self.mitigation_executor = MitigationExecutor(self.aci)   # αE
        self.undo_agent = UndoAgent(verbose=False)                # αU

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------
    def log_action(self, action: str, details: dict):
        """Log orchestrator actions for audit trail."""
        self.incident_log.append({
            "timestamp": datetime.now().isoformat(),
            "state": self.state.value,
            "action": action,
            "details": details
        })
        logger.info(f"ACTION: {action} | STATE: {self.state.value}")

    def _execute_with_retry(self, fn: Callable, name: str):
        """Execute function with exponential backoff retry."""
        last_exc = None
        for attempt in range(self.config.max_retries):
            try:
                return fn()
            except Exception as e:
                last_exc = e
                logger.warning(f"Retry {attempt + 1}/{self.config.max_retries} for {name}: {e}")
                time.sleep(self.config.retry_base_delay ** attempt)
        
        logger.error(f"Failed after {self.config.max_retries} retries: {name}")
        raise last_exc

    # ------------------------------------------------------------------
    # STRATUS Severity Snapshot (Paper Section 4.1)
    # ------------------------------------------------------------------
    def _capture_severity_snapshot(self) -> Dict[str, int]:
        """
        Capture cluster severity snapshot.
        
        Paper: µ(s) = severity metric over cluster state s
        
        Returns:
            Dict with unhealthy_pods, unhealthy_nodes, alerts
        """
        pods = self.aci.execute_read_action(
            f"kubectl get pods -n {self.namespace}"
        )

        nodes = self.aci.execute_read_action("kubectl get nodes")

        unhealthy_pods = sum(
            1 for line in pods.splitlines()
            if any(x in line for x in ["CrashLoopBackOff", "ImagePullBackOff", "Error", "Pending"])
        )

        unhealthy_nodes = sum(
            1 for line in nodes.splitlines()
            if "NotReady" in line
        )

        snapshot = {
            "alerts": unhealthy_pods,
            "unhealthy_pods": unhealthy_pods,
            "unhealthy_nodes": unhealthy_nodes,
        }
        
        logger.info(f"Severity snapshot: {snapshot}")
        return snapshot

    # ------------------------------------------------------------------
    # Cluster State Collection (for TNR A2)
    # ------------------------------------------------------------------
    def _get_cluster_state_for_pod(self, pod_name: str) -> dict:
        """
        Get current deployment state for rollback data.
        
        TNR A2: Complete rollback stack requires current state snapshot.
        """
        logger.info(f"Collecting cluster state for pod: {pod_name}")
        
        cmd = f"kubectl get pod {pod_name} -n {self.namespace} -o json"
        pod_json_str = self.aci.execute_read_action(cmd)
        
        try:
            pod_json = json.loads(pod_json_str)
            owner_refs = pod_json.get("metadata", {}).get("ownerReferences", [])
            
            for ref in owner_refs:
                if ref.get("kind") == "ReplicaSet":
                    rs_name = ref.get("name")
                    
                    # Get deployment from ReplicaSet
                    rs_cmd = f"kubectl get rs {rs_name} -n {self.namespace} -o json"
                    rs_json = json.loads(self.aci.execute_read_action(rs_cmd))
                    
                    for rs_ref in rs_json.get("metadata", {}).get("ownerReferences", []):
                        if rs_ref.get("kind") == "Deployment":
                            deploy_name = rs_ref.get("name")
                            deploy_cmd = f"kubectl get deployment {deploy_name} -n {self.namespace} -o json"
                            deployment = json.loads(self.aci.execute_read_action(deploy_cmd))
                            
                            logger.info(f"Found deployment: {deploy_name}")
                            return {
                                "workload_name": deploy_name,
                                "deployment": deployment
                            }
        
        except Exception as e:
            logger.warning(f"Failed to get cluster state for {pod_name}: {e}")
        
        return {"workload_name": pod_name, "deployment": {}}

    # ------------------------------------------------------------------
    # Main Workflow (Paper Figure 3)
    # ------------------------------------------------------------------
    def run_complete_remediation(self):
        """
        Complete STRATUS remediation workflow.
        
        Paper Reference: Algorithm 1, Figure 3
        
        Steps:
        1. Discovery (αD)
        2. Investigation (αD deep)
        3. R1: Checkpoint - µ(s_pre)
        4. Diagnosis (αG)
        5. R2: Execute - αM proposes, αE executes
        6. R3: Validate - µ(s_post) vs µ(s_pre)
        7. Commit or Rollback (αU)
        """
        
        # Step 1: Discovery
        self.state = State.SCANNING
        self._discover_all_failures()

        if not self.discoveries:
            logger.info("Cluster healthy - no failures detected")
            return {"status": "healthy"}

        # Step 2: Investigation (before)
        self.state = State.INVESTIGATING
        self._investigate_before()

        # Step 3: R1 Checkpoint - Capture µ(s_pre)
        logger.info("=" * 80)
        logger.info("TNR R1: CHECKPOINT - Capturing µ(s_pre)")
        logger.info("=" * 80)
        
        self.severity_before = self._capture_severity_snapshot()
        self.mu_before = self.severity.compute(self.severity_before)
        
        self.log_action("severity_snapshot", {
            "phase": "before",
            "mu": self.mu_before,
            "snapshot": self.severity_before
        })
        
        logger.info(f"µ(s_pre) = {self.mu_before}")

        # Terminal failure guard (image errors are not automatable)
        for pod, detection in self.detections_before.items():
            if any(keyword in detection for keyword in ["ImagePull", "ErrImagePull", "IMAGE"]):
                logger.warning(f"Terminal image failure detected for pod: {pod}")
                logger.warning("Skipping diagnosis, mitigation, and validation")

                self.state = State.ESCALATED
                return {
                    "status": "escalated",
                    "reason": "terminal_image_error",
                    "detections": self.detections_before,
                    "incident_log": self.incident_log,
                }

        # Step 4: Diagnosis (αG)
        self.state = State.DIAGNOSING
        self._diagnose_all()

        # Step 5: R2 Execute - Mitigation (αM + αE)
        logger.info("=" * 80)
        logger.info("TNR R2: EXECUTE - Running mitigations")
        logger.info("=" * 80)
        
        self.state = State.MITIGATING
        self._mitigate_all()

        # Wait for cluster to stabilize
        logger.info("Waiting 5 seconds for cluster to stabilize...")
        time.sleep(5)

        # Step 6: Investigation (after)
        self.state = State.INVESTIGATING
        self._investigate_after()

        # Step 7: Capture µ(s_post)
        logger.info("=" * 80)
        logger.info("TNR R3: VALIDATE - Capturing µ(s_post)")
        logger.info("=" * 80)
        
        self.severity_after = self._capture_severity_snapshot()
        self.mu_after = self.severity.compute(self.severity_after)
        
        self.log_action("severity_snapshot", {
            "phase": "after",
            "mu": self.mu_after,
            "snapshot": self.severity_after
        })
        
        logger.info(f"µ(s_post) = {self.mu_after}")

        # Step 8: R3 Commit/Abort Decision
        self.state = State.VALIDATING
        self._validate_and_rollback()

        self.state = State.RESOLVED
        return {
            "status": "complete",
            "mu_before": self.mu_before,
            "mu_after": self.mu_after,
            "mu_rollback": self.mu_rollback,
            "mitigations": self.mitigations,
            "rollbacks": self.rollbacks,
            "incident_log": self.incident_log,
        }

    # ------------------------------------------------------------------
    # Steps
    # ------------------------------------------------------------------
    def _discover_all_failures(self):
        """
        Step 1: Discovery (αD auto-scan)
        
        Uses DetectionAgent.auto_discover_failures()
        """
        logger.info("Starting failure discovery...")
        
        result = self.detection_agent.auto_discover_failures(self.namespace)
        
        logger.info("\n=== RAW DETECTION OUTPUT ===")
        logger.info(result)
        logger.info("=== END RAW DETECTION OUTPUT ===\n")
        
        # Handle structured output (new format)
        if isinstance(result, dict):
            failures = result.get("failures", [])
            warnings = result.get("warnings", [])
            
            for failure in failures:
                pod = failure.get("pod")
                if pod:
                    self.discoveries.setdefault(pod, []).append(f"FAILURE: {failure}")
            
            for warning in warnings:
                pod = warning.get("pod")
                if pod:
                    self.discoveries.setdefault(pod, []).append(f"WARNING: {warning}")
        
        # Handle string output (legacy format)
        else:
            for line in str(result).splitlines():
                if "FAILURE_" in line or "WARNING_" in line:
                    match = re.search(r":\s*\[?([a-z0-9-]+)\]?", line)
                    if match:
                        pod = match.group(1)
                        self.discoveries.setdefault(pod, []).append(line)
        
        logger.info(f"Discovered {len(self.discoveries)} pod(s) with issues")

    def _investigate_before(self):
        """
        Step 2: Deep investigation before mitigation (αD)
        """
        logger.info("Deep investigation of detected failures...")
        
        for pod in self.discoveries:
            alert = f"Investigate pod '{pod}'"
            self.detections_before[pod] = self.detection_agent.detect(alert)
        
        logger.info(f"Completed investigation of {len(self.detections_before)} pod(s)")

    def _diagnose_all(self):
        """
        Step 4: Root cause analysis (αG)
        """
        logger.info("Starting diagnosis for all detected failures...")
        
        for pod, detection in self.detections_before.items():
            logger.info(f"Diagnosing pod: {pod}")
            
            self.diagnoses[pod] = self._execute_with_retry(
                lambda p=pod, d=detection: self.diagnosis_agent.diagnose(d),
                f"diagnose_{pod}"
            )
        
        logger.info(f"Completed diagnosis for {len(self.diagnoses)} pod(s)")

    def _mitigate_all(self):
        """
        Step 5: Execute mitigations with TNR compliance checks (αM + αE)
        
        TNR Compliance:
        - A1: Writer Exclusivity (only in MITIGATING state)
        - A2: Rollback Atomicity (collect cluster state for rollback)
        - A3: Bounded Risk (check risk assessment before execution)
        """
        logger.info("Starting mitigation execution...")
        
        for pod, diagnosis in self.diagnoses.items():
            logger.info(f"Planning mitigation for pod: {pod}")
            
            # TNR A2: Get cluster state for rollback data
            cluster_state = self._get_cluster_state_for_pod(pod)
            
            def op():
                # αM: Propose mitigation plan
                plan = self.mitigation_agent.propose(
                    diagnosis=diagnosis,
                    context={
                        "namespace": self.namespace,
                        "pod_name": pod,
                        "workload_name": cluster_state.get("workload_name", pod)
                    },
                    cluster_state=cluster_state
                )
                
                # TNR A3: Bounded Risk Check
                risk_assessment = plan.get("risk_assessment", {})
                if not risk_assessment.get("bounded_risk_valid", True):
                    logger.warning(f"TNR A3 VIOLATION: Bounded risk exceeded for {pod}")
                    logger.warning(f"   Total risk: {risk_assessment.get('total_risk_score')}")
                    logger.warning(f"   k_max threshold: {risk_assessment.get('k_max_threshold')}")
                    
                    self.log_action("bounded_risk_violation", {
                        "pod": pod,
                        "total_risk": risk_assessment.get("total_risk_score"),
                        "k_max": risk_assessment.get("k_max_threshold"),
                        "violations": risk_assessment.get("violations")
                    })
                    
                    # Skip execution if risk too high
                    return {
                        "plan": plan,
                        "execution": {
                            "success": False,
                            "skipped": True,
                            "reason": "bounded_risk_violation",
                            "rollback_stack": []
                        }
                    }
                
                # TNR A1: Writer Exclusivity Check
                if self.state != State.MITIGATING:
                    raise StateError("Write operations only allowed in MITIGATING state")
                
                # αE: Execute mitigation plan
                execution = self.mitigation_executor.execute(
                    mitigation_plan=plan,
                    context={
                        "namespace": self.namespace,
                        "pod_name": pod
                    }
                )
                
                return {
                    "plan": plan,
                    "execution": execution
                }
            
            mitigation = self._execute_with_retry(op, f"mitigate_{pod}")
            self.mitigations[pod] = mitigation
            
            self.log_action("mitigation_complete", {
                "pod": pod,
                "actions_executed": len(mitigation["execution"].get("actions_executed", [])),
                "success": mitigation["execution"].get("success", False),
                "skipped": mitigation["execution"].get("skipped", False),
                "errors": mitigation["execution"].get("errors", [])
            })
        
        logger.info(f"Completed mitigation for {len(self.mitigations)} pod(s)")

    def _investigate_after(self):
        """
        Step 6: Investigation after mitigation (αD)
        """
        logger.info("Re-investigating cluster after mitigation...")
        
        for pod in self.discoveries:
            alert = f"Investigate pod '{pod}' after mitigation"
            self.detections_after[pod] = self.detection_agent.detect(alert)
        
        logger.info("Completed post-mitigation investigation")

    # ------------------------------------------------------------------
    # Validation and Rollback (Paper Section 4.1, TNR R3)
    # ------------------------------------------------------------------
    def _validate_and_rollback(self):
        """
        TNR R3: Commit/Abort decision based on severity comparison.
        
        Paper Reference: Section 4.1, Algorithm 1
        
        Rule: IF µ(s_post) > µ(s_pre) THEN rollback (TNR A3 violated)
        """
        
        logger.info("=" * 80)
        logger.info("TNR R3: COMMIT/ABORT DECISION")
        logger.info("=" * 80)
        
        # Global severity check
        if self.mu_after > self.mu_before:
            logger.warning(
                f"TNR A3 VIOLATION DETECTED\n"
                f"   µ(s_pre)  = {self.mu_before}\n"
                f"   µ(s_post) = {self.mu_after}\n"
                f"   Severity INCREASED by {self.mu_after - self.mu_before}\n"
                f"   Decision: ROLLBACK all mitigations"
            )
            
            self.state = State.UNDOING
            
            # Rollback ALL pods (transaction semantics from paper)
            for pod in self.discoveries:
                self._rollback_pod(pod, reason="global_severity_increase")
            
            # Post-rollback evaluation
            self._post_rollback_evaluation()
        
        else:
            logger.info(
                f"TNR A3 SATISFIED\n"
                f"   µ(s_pre)  = {self.mu_before}\n"
                f"   µ(s_post) = {self.mu_after}\n"
                f"   Severity DECREASED by {self.mu_before - self.mu_after}\n"
                f"   Decision: COMMIT (mitigation successful)"
            )
            
            self.log_action("commit", {
                "mu_before": self.mu_before,
                "mu_after": self.mu_after,
                "severity_improvement": self.mu_before - self.mu_after,
                "mitigations_committed": len(self.mitigations)
            })

    def _rollback_pod(self, pod: str, reason: str = "severity_regression"):
        """
        Execute rollback for a single pod using αU.
        
        TNR A2: Use complete rollback stack from execution phase.
        """
        logger.info(f"Rolling back pod: {pod}")
        logger.info(f"   Reason: {reason}")
        
        mitigation = self.mitigations.get(pod, {})
        rollback_stack = mitigation.get("execution", {}).get("rollback_stack", [])
        
        if not rollback_stack:
            logger.warning(f"No rollback stack for {pod} - nothing to undo")
            self.rollbacks[pod] = {
                "status": "skipped",
                "reason": "no_rollback_stack"
            }
            return
        
        logger.info(f"   Rollback stack has {len(rollback_stack)} step(s)")
        
        # αU: Execute rollback
        rollback_result = self.undo_agent.undo(
            rollback_stack=rollback_stack,
            reason=f"{reason}: severity increased from {self.mu_before} to {self.mu_after}",
            context={
                "namespace": self.namespace,
                "pod_name": pod
            }
        )
        
        self.rollbacks[pod] = rollback_result
        
        logger.info(f"   Rollback result: {rollback_result.get('status')}")
        
        self.log_action("rollback_executed", {
            "pod": pod,
            "mu_before": self.mu_before,
            "mu_after": self.mu_after,
            "rollback_steps": len(rollback_stack),
            "rollback_status": rollback_result.get("status")
        })

    def _post_rollback_evaluation(self):
        """
        Step 8: Capture severity after rollback to verify restoration.
        
        Paper: If µ(s_rollback) > µ(s_pre), escalate to human operator.
        """
        logger.info("=" * 80)
        logger.info("POST-ROLLBACK EVALUATION")
        logger.info("=" * 80)
        
        # Wait for cluster to stabilize after rollback
        logger.info("Waiting 5 seconds for cluster to stabilize after rollback...")
        time.sleep(5)
        
        # Capture severity after rollback
        self.severity_rollback = self._capture_severity_snapshot()
        self.mu_rollback = self.severity.compute(self.severity_rollback)
        
        self.log_action("severity_snapshot", {
            "phase": "post_rollback",
            "mu": self.mu_rollback,
            "snapshot": self.severity_rollback
        })
        
        logger.info(f"µ(s_rollback) = {self.mu_rollback}")
        
        if self.mu_rollback > self.mu_before:
            logger.error(
                f"ROLLBACK FAILED\n"
                f"   µ(s_pre)      = {self.mu_before}\n"
                f"   µ(s_post)     = {self.mu_after}\n"
                f"   µ(s_rollback) = {self.mu_rollback}\n"
                f"   System still degraded by {self.mu_rollback - self.mu_before}\n"
                f"   ESCALATING TO HUMAN OPERATOR"
            )
            
            self.state = State.ESCALATED
            
            self.log_action("escalation", {
                "reason": "rollback_failed_to_restore_severity",
                "mu_before": self.mu_before,
                "mu_after": self.mu_after,
                "mu_rollback": self.mu_rollback
            })
        
        else:
            logger.info(
                f"ROLLBACK SUCCESSFUL\n"
                f"   µ(s_pre)      = {self.mu_before}\n"
                f"   µ(s_post)     = {self.mu_after}\n"
                f"   µ(s_rollback) = {self.mu_rollback}\n"
                f"   System restored (improvement: {self.mu_before - self.mu_rollback})"
            )


if __name__ == "__main__":
    orchestrator = STRATUSOrchestrator(
        namespace="default",
        verbose=True
    )

    result = orchestrator.run_complete_remediation()

    print("\n" + "=" * 80)
    print(" STRATUS RUN COMPLETE")
    print("=" * 80)
    print(f"Status: {result.get('status')}")
    print(f"µ(s_pre):      {result.get('mu_before')}")
    print(f"µ(s_post):     {result.get('mu_after')}")
    print(f"µ(s_rollback): {result.get('mu_rollback')}")
    print(f"Mitigations:   {len(result.get('mitigations', {}))}")
    print(f"Rollbacks:     {len(result.get('rollbacks', {}))}")
    print("=" * 80)
