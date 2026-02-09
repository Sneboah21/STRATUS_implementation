import os
import json
from dotenv import load_dotenv
from crewai import Agent, Task, Crew
from crewai import LLM


load_dotenv(dotenv_path=os.path.join(os.getcwd(), ".env"), override=True)


class MitigationAgent:
    """
    STRATUS αM (Mitigation Model)

    Responsibilities:
    - Interpret diagnosis + context
    - Identify problem (I.1)
    - Select mitigation strategy (I.2)
    - Emit a structured MitigationPlan

    MUST NOT:
    - execute kubectl
    - read cluster state
    - verify changes
    - rollback changes
    """

    def __init__(self, verbose=False):
        self.verbose = verbose
        print("Initializing STRATUS αM (MitigationAgent)...")

        self.llm = LLM(
            model="openrouter/openai/gpt-4o-mini",
            api_key=os.getenv("OPENROUTER_API_KEY"),
            base_url="https://openrouter.ai/api/v1",
            temperature=0,
        )


        self.agent = Agent(
            role="STRATUS Mitigation Model (αM)",
            goal="""
                You propose mitigation plans for Kubernetes failures.

                You do NOT execute fixes.
                You do NOT verify outcomes.
                You do NOT rollback changes.

                You ONLY describe:
                - what is broken
                - what strategy should be applied
                - what actions SHOULD happen (abstractly)
                """,
            backstory="""
                You are an expert SRE reasoning model.

                You think in terms of:
                - failure classes
                - abstraction boundaries
                - automation safety
                - operational risk

                You output intent, not commands.
                """,
            verbose=self.verbose,
            allow_delegation=False,
            llm=self.llm
        )

    # ------------------------------------------------------------------
    # I.1 — Diagnosis → Structured Problem
    # ------------------------------------------------------------------
    def _analyze_problem(self, diagnosis, context):
        task = Task(
            description=f"""
                You are STRATUS αM.

                Analyze the diagnosis and restate the PROBLEM in structured form.

                INPUT DIAGNOSIS:
                {diagnosis}

                AVAILABLE CONTEXT:
                {context}

                OUTPUT FORMAT (JSON ONLY):

                {{
                "failure_type": "PROBE_FAILURE | IMAGE_ERROR | RESOURCE_EXHAUSTION | CONFIG_ERROR | UNKNOWN",
                "affected_resource": "Pod | Deployment | StatefulSet | ConfigMap | Secret",
                "confidence": 0.0,
                "automatable": true,
                "explanation": "short explanation"
                }}

                Rules:
                - Do NOT suggest fixes
                - Do NOT generate commands
                """,
            agent=self.agent,
            expected_output="JSON problem description"
        )

        crew = Crew(agents=[self.agent], tasks=[task], verbose=self.verbose)
        result = crew.kickoff()

        try:
            return json.loads(str(result))
        except Exception:
            return {
                "failure_type": "UNKNOWN",
                "affected_resource": "Pod",
                "confidence": 0.3,
                "automatable": False,
                "explanation": "Failed to parse diagnosis"
            }

    # ------------------------------------------------------------------
    # I.2 — Problem → Mitigation Strategy
    # ------------------------------------------------------------------
    def _select_strategy(self, problem):
        failure_type = problem["failure_type"]

        strategy_map = {
            "PROBE_FAILURE": {
                "strategy_type": "MODIFY_PROBE_CONFIGURATION",
                "target_kind": "Deployment",
                "risk": "LOW"
            },
            "IMAGE_ERROR": {
                "strategy_type": "UPDATE_IMAGE_REFERENCE",
                "target_kind": "Deployment",
                "risk": "MEDIUM"
            },
            "RESOURCE_EXHAUSTION": {
                "strategy_type": "ADJUST_RESOURCE_LIMITS",
                "target_kind": "Deployment",
                "risk": "MEDIUM"
            },
            "CONFIG_ERROR": {
                "strategy_type": "FIX_CONFIGURATION_REFERENCE",
                "target_kind": "ConfigMap",
                "risk": "LOW"
            },
            "UNKNOWN": {
                "strategy_type": "ESCALATE_TO_HUMAN",
                "target_kind": "UNKNOWN",
                "risk": "HIGH"
            }
        }

        return strategy_map.get(failure_type, strategy_map["UNKNOWN"])

        # ------------------------------------------------------------------
    # I.3 — Strategy → Abstract Actions
    # ------------------------------------------------------------------
    def _build_actions(self, strategy, context):
        """
        Convert a mitigation strategy into executor-readable actions.
        Still abstract — NO kubectl, NO execution details.
        """

        strategy_type = strategy["strategy_type"]

        if strategy_type == "MODIFY_PROBE_CONFIGURATION":
            return [
                {
                    "action_type": "PATCH_PROBE",
                    "parameters": {
                        "probe_type": "liveness/readiness",
                        "intent": "correct misconfigured probe"
                    },
                    "risk": "LOW"
                }
            ]

        if strategy_type == "UPDATE_IMAGE_REFERENCE":
            return [
                {
                    "action_type": "UPDATE_IMAGE",
                    "parameters": {
                        "intent": "fix invalid or missing image reference"
                    },
                    "risk": "MEDIUM"
                }
            ]

        if strategy_type == "ADJUST_RESOURCE_LIMITS":
            return [
                {
                    "action_type": "UPDATE_RESOURCES",
                    "parameters": {
                        "intent": "increase memory or cpu limits"
                    },
                    "risk": "MEDIUM"
                }
            ]

        if strategy_type == "FIX_CONFIGURATION_REFERENCE":
            return [
                {
                    "action_type": "FIX_CONFIGMAP_REFERENCE",
                    "parameters": {
                        "intent": "ensure referenced config exists"
                    },
                    "risk": "LOW"
                }
            ]

        # Fallback — human escalation
        return [
            {
                "action_type": "ESCALATE",
                "parameters": {
                    "intent": "manual investigation required"
                },
                "risk": "HIGH"
            }
        ]


    # ------------------------------------------------------------------
    # PUBLIC API — STRATUS αM
    # ------------------------------------------------------------------
    def propose(self, diagnosis, context):
        """
        STRATUS αM entry point.

        Returns a MitigationPlan (pure data, executor-ready).
        """

        problem = self._analyze_problem(diagnosis, context)
        strategy = self._select_strategy(problem)

        mitigation_plan = {
            "problem": problem,

            "strategy": {
                "strategy_type": strategy["strategy_type"],
                "target_kind": strategy["target_kind"],
                "target_name": context.get("workload_name", "UNKNOWN"),
                "namespace": context.get("namespace", "default"),
                "rationale": problem["explanation"],
            },

            # Executor-facing, but still abstract
            "actions": self._build_actions(strategy, context),

            "preconditions": [
                "Target resource exists",
                "Controller manages workload"
            ],

            "postconditions": [
                "Workload reaches steady state",
                "No CrashLoopBackOff"
            ],

            "requires_human_approval": (
                not problem["automatable"] or strategy["risk"] == "HIGH"
            )
        }

        return mitigation_plan
