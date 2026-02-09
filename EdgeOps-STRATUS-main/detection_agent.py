# detection_agent.py - Predictive AI-Powered Detection Agent
# Detects current failures AND predicts future failures

import os
from dotenv import load_dotenv
from crewai import Agent, Task, Crew
from crewai import LLM
from aci import AgentComputerInterface

load_dotenv(dotenv_path=os.path.join(os.getcwd(), ".env"), override=True)



class DetectionAgent:
    """
    Advanced AI-powered agent that detects ANY Kubernetes failure
    AND predicts future failures before they happen
    Pure AI reasoning based on BEHAVIOR and METRICS
    """
    
    def __init__(self, verbose=True):
        """Set up the advanced detection agent with comprehensive tools"""
        print("Initializing Advanced Detection Agent with Gemini AI...")
        
        self.aci = AgentComputerInterface()
        self.verbose = verbose
        
        # Create OpenAI model with reasoning capabilities
        self.llm = LLM(
            model="openrouter/openai/gpt-4o-mini",
            api_key=os.getenv("OPENROUTER_API_KEY"),
            base_url="https://openrouter.ai/api/v1",
            temperature=0,
        )

        
        # Create the AI agent
        self.agent = Agent(
            role="Expert Kubernetes Predictive Failure Detection Specialist",
            goal="""Detect current failures AND predict future failures by examining 
            cluster state, pod status, events, logs, and resource metrics. 
            Use systematic investigation and AI reasoning based on ACTUAL BEHAVIOR
            to catch issues before they become critical.""",
            backstory="""You are a world-class Site Reliability Engineer with deep 
            expertise in Kubernetes and predictive monitoring. You can detect:
            
            CURRENT FAILURES:
            - Application crashes (CrashLoopBackOff, OOMKilled)
            - Image issues (ImagePullBackOff, ErrImagePull)
            - Resource problems (Pending, Insufficient CPU/Memory)
            - Network issues (Service unreachable, DNS failures)
            - Configuration errors (Invalid manifests, missing secrets)
            - Node problems (NotReady, DiskPressure, MemoryPressure)
            - Storage issues (PVC not bound, volume mount failures)
            - Security issues (RBAC errors, admission webhook failures)
            - Probe failures (Liveness/Readiness probe failures)
            
            FUTURE FAILURES (PREDICTIVE):
            - Pods nearing memory limits (>90% usage) → will OOMKill soon
            - Pods with frequent restarts (5+) even if Running → unstable
            - Pods that restarted recently (<5 min) → might crash again
            - Pods hitting CPU limits → will be throttled
            - Nodes with high resource usage → might evict pods
            - Any pattern indicating imminent failure
            
            CRITICAL: You analyze ACTUAL pod behavior and metrics ONLY.
            You NEVER make assumptions based on pod names, labels, or annotations.
            You judge pods purely on their STATUS, READY state, RESTART count,
            resource consumption metrics, restart timing, and events.
            
            You are HIGHLY PROACTIVE - you predict failures before they happen
            by analyzing trends, patterns, and approaching resource limits.
            You systematically investigate using all available data and apply
            AI reasoning to understand what's wrong NOW and what WILL go wrong.""",
            verbose=self.verbose,
            allow_delegation=False,
            llm=self.llm
        )
    
    def get_cluster_state(self, namespace="default"):
        """Get comprehensive cluster state"""
        command = f"kubectl get pods -n {namespace} -o wide"
        return self.aci.execute_read_action(command)
    
    def get_pod_details(self, pod_name, namespace="default"):
        """Get detailed pod information including resource limits"""
        command = f"kubectl describe pod {pod_name} -n {namespace}"
        return self.aci.execute_read_action(command)
    
    def get_pod_logs(self, pod_name, namespace="default"):
        """Get pod logs for error analysis"""
        command = f"kubectl logs {pod_name} -n {namespace} --tail=100"
        return self.aci.execute_read_action(command)
    
    def get_events(self, namespace="default"):
        """Get Kubernetes events"""
        command = f"kubectl get events -n {namespace} --sort-by='.lastTimestamp'"
        return self.aci.execute_read_action(command)
    
    def get_resource_usage(self, namespace="default"):
        """Get actual resource consumption"""
        command = f"kubectl top pods -n {namespace}"
        result = self.aci.execute_read_action(command)
        return result
    
    def get_node_status(self):
        """Get node resource pressure and conditions"""
        command = "kubectl get nodes -o wide"
        return self.aci.execute_read_action(command)
    
    def detect(self, alert_data):
        """
        Advanced AI-powered detection using systematic investigation
        
        Args:
            alert_data: Alert information to investigate
        
        Returns:
            Detailed detection result with AI reasoning
        """
        print(f"\n{'='*80}")
        print(f" ADVANCED AI DETECTION STARTED")
        print(f"{'='*80}")
        print(f"Alert: {alert_data}\n")
        
        # Gather comprehensive data
        cluster_state = self.get_cluster_state()
        events = self.get_events()
        resource_usage = self.get_resource_usage()
        
        # Create comprehensive investigation task
        task = Task(
            description=f"""You are investigating this Kubernetes alert:

ALERT: {alert_data}

CURRENT CLUSTER STATE:
{cluster_state}

RECENT EVENTS:
{events}

ACTUAL RESOURCE USAGE:
{resource_usage}

Your mission is to determine if this is a real failure AND predict if failure is imminent.

INVESTIGATION PROCESS:
1. Analyze the cluster state and identify problematic pods
2. Check resource usage to detect pods nearing limits
3. Examine restart patterns and timing
4. Examine events to understand what happened
5. Use AI REASONING to connect the dots and predict issues

CRITICAL RULES:
- IGNORE pod names completely - they are meaningless
- Judge pods ONLY by: STATUS, READY state, RESTARTS, RESTART TIMING, RESOURCE USAGE
- DO NOT assume anything about a pod based on its name
- Detect both CURRENT failures and IMMINENT failures

PREDICTIVE ANALYSIS:
- Pod using >90% memory → WARNING: Will OOMKill soon
- Pod with 5+ restarts even if Running → WARNING: Unstable
- Pod restarted in last 5 minutes → WARNING: Might crash again
- Pod hitting CPU limits → WARNING: Performance degradation

RESPONSE FORMAT:
You MUST respond in EXACTLY this format:

STATUS: [CONFIRMED or FALSE_POSITIVE or IMMINENT_FAILURE]
FAILURE_TYPE: [Application/Infrastructure/Configuration/Network/Resource/Security/None]
SEVERITY: [Critical/High/Medium/Low]
EVIDENCE: [What you observed - STATUS, READY, RESTARTS, RESOURCE USAGE, TIMING]
REASONING: [Your AI analysis of WHY this is happening or WILL happen]
AFFECTED_RESOURCES: [List of pods/nodes/services affected]
PREDICTION: [If IMMINENT_FAILURE, when/how it will fail]

Be thorough. Predict failures BEFORE they happen.""",
            agent=self.agent,
            expected_output="""Structured detection result with STATUS, FAILURE_TYPE, 
            SEVERITY, EVIDENCE, REASONING, AFFECTED_RESOURCES, and PREDICTION"""
        )
        
        # Create crew and execute investigation
        crew = Crew(
            agents=[self.agent],
            tasks=[task],
            verbose=self.verbose,
            process="sequential",
            allow_interactive=False
        )


        
        print(" AI Agent investigating with predictive analysis...\n")
        result = crew.kickoff()
        
        # Clean up result
        result_str = str(result)
        if "STATUS:" in result_str:
            status_pos = result_str.rfind("STATUS:")
            result_str = result_str[status_pos:].strip()
        
        print(f"\n{'='*80}")
        print(f" DETECTION COMPLETE")
        print(f"{'='*80}\n")
        
        return result_str
    
    def auto_discover_failures(self, namespace="default"):
        """
        Automatically scan cluster and discover ALL failures
        INCLUDING predicting future failures
        """
        print(f"\n{'='*80}")
        print(f" AUTOMATIC FAILURE DISCOVERY (Current + Predictive)")
        print(f"{'='*80}")
        print(f"Scanning namespace: {namespace}\n")
        
        # Get current cluster state
        pods_output = self.get_cluster_state(namespace)
        events_output = self.get_events(namespace)
        resource_output = self.get_resource_usage(namespace)
        node_output = self.get_node_status()
        
        print(" Current Cluster State:")
        print(pods_output)
        print("\n")
        
        if "error" not in resource_output.lower():
            print(" Resource Usage:")
            print(resource_output)
            print("\n")
        
        # AI automatically discovers all failures AND predicts future ones
        discovery_task = Task(
            description=f"""Perform automatic health scan of Kubernetes cluster.
Find ALL current failures AND predict future failures.

CLUSTER PODS:
{pods_output}

RECENT EVENTS:
{events_output}

ACTUAL RESOURCE USAGE:
{resource_output}

NODE STATUS:
{node_output}

Your task:
1. Examine EVERY pod in the cluster
2. Identify ALL pods with CURRENT failures:
   - STATUS not "Running"
   - READY state showing 0/1 or incomplete
   - Events showing errors
3. Identify ALL pods with IMMINENT failures:
   - Memory usage >80% of limit (check resource usage vs limits in describe)
   - CPU usage >90% causing throttling
   - 5+ restarts even if currently Running (unstable pattern)
   - Recent restarts (last 5 minutes) indicating ongoing issues
   - Any other pattern suggesting imminent failure
4. For EACH issue, note:
   - Pod name
   - Current status and metrics
   - What's ACTUALLY wrong or WILL go wrong
   - Time estimate if predicting failure

CRITICAL RULES:
- COMPLETELY IGNORE pod names - judge by behavior ONLY
- Use ACTUAL METRICS: CPU, Memory, Restarts, Timing
- Be PREDICTIVE: Catch issues before pods fail
- High restart count (5+) = WARNING even if Running
- Recent restart (<5 min) = WARNING might fail again

Response format:
If NO issues: "HEALTHY: All pods running normally with no warning signs"

If issues found:
FAILURE_1: [pod-name] | Status: [status] | Issue: [current failure based on behavior]
WARNING_1: [pod-name] | Status: Running | Imminent Issue: [will fail because X metric/pattern]
FAILURE_2: [pod-name] | Status: [status] | Issue: [current failure]
WARNING_2: [pod-name] | Status: Running | Imminent Issue: [prediction with evidence]
...

List EVERY current failure AND predicted failure!""",
            agent=self.agent,
            expected_output="List of current and predicted failures"
        )
        
        crew = Crew(
            agents=[self.agent],
            tasks=[discovery_task],
            verbose=self.verbose,
            process="sequential",
            allow_interactive=False
        )

        
        print(" AI scanning for current and imminent failures...\n")
        try:
            discoveries = crew.kickoff()
        except Exception as e:
            print("\n⚠️  AI discovery failed (LLM unavailable)")
            print(f"Reason: {e}")

            # STRATUS-safe fallback (rule-based)
            pods_output = self.get_cluster_state(namespace)

            fallback_failures = []
            for line in pods_output.splitlines():
                if "ImagePullBackOff" in line or "CrashLoopBackOff" in line:
                    parts = line.split()
                    if parts:
                        pod = parts[0]
                        status = parts[2]
                        fallback_failures.append(
                            f"FAILURE_FALLBACK: {pod} | Status: {status} | Issue: Detected via kubectl"
                        )

            if not fallback_failures:
                return "HEALTHY: No failures detected via fallback"

            return "\n".join(fallback_failures)

        
        # Clean discoveries
        discoveries_str = str(discoveries)
        for prefix in ["FAILURE_1:", "WARNING_1:", "HEALTHY:"]:
            if prefix in discoveries_str:
                pos = discoveries_str.find(prefix)
                discoveries_str = discoveries_str[pos:].strip()
                break
        
        print("="*80)
        print(" DISCOVERY RESULTS (Current + Predicted)")
        print("="*80)
        print(discoveries_str)
        print("\n")
        
        return discoveries_str
    
    def continuous_monitor(self, namespace="default", interval=30):
        """Continuously monitor cluster for ANY anomalies"""
        import time
        
        print(f"\n{'='*80}")
        print(f"  CONTINUOUS PREDICTIVE MONITORING STARTED")
        print(f"{'='*80}")
        print(f"Monitoring namespace: {namespace}")
        print(f"Check interval: {interval} seconds")
        print(f"Press Ctrl+C to stop\n")
        
        try:
            while True:
                print(f"\n {time.strftime('%H:%M:%S')} - Checking cluster health...")
                
                pods = self.get_cluster_state(namespace)
                events = self.get_events(namespace)
                resources = self.get_resource_usage(namespace)
                
                analysis_task = Task(
                    description=f"""Analyze current cluster state for ANY anomalies or imminent failures:

CURRENT PODS:
{pods}

RECENT EVENTS:
{events}

RESOURCE USAGE:
{resources}

Detect:
- Current failures
- Imminent failures (high restarts, resource pressure, recent crashes)

IGNORE pod names - analyze BEHAVIOR only.

If imminent failure: WARNING: [pod] will fail because [specific metric/pattern]
If current failure: ANOMALY_DETECTED: [description]
If healthy: HEALTHY: All systems normal""",
                    agent=self.agent,
                    expected_output="Health status"
                )
                
                crew = Crew(
                    agents=[self.agent],
                    tasks=[task],
                    verbose=self.verbose,
                    process="sequential",
                    allow_interactive=False
                )

                
                result = str(crew.kickoff()).strip()
                
                # Clean result
                for prefix in ["WARNING:", "ANOMALY_DETECTED:", "HEALTHY:"]:
                    if prefix in result:
                        pos = result.find(prefix)
                        result = result[pos:].strip()
                        break
                
                if "ANOMALY_DETECTED" in result:
                    print(f" {result}")
                elif "WARNING" in result:
                    print(f"  {result}")
                else:
                    print(f" {result}")
                
                time.sleep(interval)
                
        except KeyboardInterrupt:
            print(f"\n\n{'='*80}")
            print(" Monitoring stopped by user")
            print(f"{'='*80}")


if __name__ == "__main__":
    import re
    
    print("=" * 80)
    print(" AUTOMATIC KUBERNETES FAILURE DISCOVERY")
    print("=" * 80)
    print("AI will detect current AND predict future failures\n")
    
    detector = DetectionAgent(verbose=False)
    
    print("STEP 1: Automatic Cluster Scan (Current + Predictive)")
    print("─" * 80)
    discoveries = detector.auto_discover_failures("default")
    
    failure_count = discoveries.count("FAILURE_")
    warning_count = discoveries.count("WARNING_")
    
    if failure_count > 0 or warning_count > 0:
        print(f"\n Found {failure_count} current failure(s) and {warning_count} imminent failure(s)!\n")
        print("STEP 2: Deep Investigation of Each Issue")
        print("─" * 80)
        
        lines = discoveries.split('\n')
        pods_to_investigate = []
        
        for line in lines:
            if 'FAILURE_' in line or 'WARNING_' in line:
                match = re.search(r'(?:FAILURE_|WARNING_)\d+:\s*([a-z0-9-]+)', line)
                if match:
                    pod_name = match.group(1)
                    # Only add if not already in list (avoid duplicates)
                    if pod_name not in pods_to_investigate:
                        pods_to_investigate.append(pod_name)
        
        print(f"Unique pods requiring investigation: {', '.join(pods_to_investigate)}\n")
        
        for i, pod_name in enumerate(pods_to_investigate, 1):
            print(f"\n{'='*80}")
            print(f"INVESTIGATING ISSUE {i}: {pod_name}")
            print("="*80)
            
            alert = f"Investigate pod '{pod_name}' flagged during scan"
            result = detector.detect(alert)
            print(result)
            
            if i < len(pods_to_investigate):
                print(f"\n Waiting 2 seconds...")
                import time
                time.sleep(2)
    
    else:
        print("No current or imminent failures detected - cluster is healthy!")
    
    print("\n\n" + "=" * 80)
    print("AUTOMATIC DISCOVERY COMPLETE")
    print("=" * 80)

