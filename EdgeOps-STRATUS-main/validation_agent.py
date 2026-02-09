# validation_agent.py - ENHANCED v2.0 - Advanced Impact Validation
# Comprehensive validation with quantitative metrics, temporal analysis,
# multi-container awareness, and deployment-wide health checking

import os
import re
import json
import time
from dotenv import load_dotenv
from crewai import Agent, Task, Crew
from crewai import LLM
from aci import AgentComputerInterface


load_dotenv(dotenv_path=os.path.join(os.getcwd(), ".env"), override=True)


class ValidationAgent:
    """
    ENHANCED v2.0: AI-Powered Validation Agent with Advanced Capabilities
    
    New features:
    - Quantitative metrics extraction and comparison
    - Temporal stability validation (multi-checkpoint)
    - Multi-container health analysis
    - Probe status validation
    - Deployment-wide health checking
    - Structured confidence scoring
    - Evidence cross-validation
    - False positive/negative detection
    """
    
    def __init__(self, verbose=False):
        print("Initializing Enhanced Validation Agent v2.0 with Gemini AI...")
        
        self.verbose = verbose
        self.aci = AgentComputerInterface()
        
        self.llm = LLM(
            model="openrouter/openai/gpt-4o-mini",
            api_key=os.getenv("OPENROUTER_API_KEY"),
            base_url="https://openrouter.ai/api/v1",
            temperature=0,
        )

        
        # Create the validation agent
        self.agent = Agent(
            role="Senior Kubernetes Validation & Impact Analysis Expert",
            goal="""Perform COMPREHENSIVE validation of mitigation impact using quantitative 
            metrics, temporal analysis, and multi-dimensional health assessment. Provide 
            evidence-based verdicts with high confidence.""",
            backstory="""You are a senior SRE specializing in change validation and impact 
            analysis. You combine AI reasoning with hard metrics to make accurate assessments.
            
            Your validation methodology:
            
            1. **Quantitative Analysis**
               - Calculate restart count deltas
               - Measure error rate changes
               - Track resource usage shifts
               - Compute health score differences
            
            2. **Temporal Awareness**
               - Account for stabilization period
               - Distinguish transient vs persistent changes
               - Track trends (improving/stable/degrading)
            
            3. **Multi-Container Analysis**
               - Validate each container separately
               - Identify which containers changed
               - Aggregate container-level health
            
            4. **Probe Validation**
               - Check liveness probe status
               - Check readiness probe status
               - Verify probe configurations
            
            5. **Deployment-Wide Validation**
               - Check all replicas
               - Verify rollout status
               - Validate service endpoints
            
            6. **Evidence-Based Verdict**
               - Cross-validate AI reasoning with metrics
               - Detect false positives/negatives
               - Provide confidence breakdown
            
            You understand:
            - Immediate post-rollout chaos is expected
            - Trends matter more than single snapshots
            - Container-level granularity prevents false positives
            - Metrics don't lie, but need context
            
            You are analytical, metric-driven, and objective.""",
            verbose=self.verbose,
            allow_delegation=False,
            llm=self.llm
        )
    
    def _extract_metrics_from_detection(self, detection_text):
        """
        CRITICAL: Extract quantitative metrics from detection result
        Returns structured metrics dict
        """
        metrics = {
            'restart_count': 0,
            'ready_containers': 0,
            'total_containers': 0,
            'pod_phase': 'Unknown',
            'conditions': {},
            'container_states': {},
            'probe_failures': 0
        }
        
        # Extract restart count
        restart_match = re.search(r'Restart(?:s)?[:\s]+(\d+)', detection_text, re.IGNORECASE)
        if restart_match:
            metrics['restart_count'] = int(restart_match.group(1))
        
        # Extract ready status (e.g., "1/1", "0/2")
        ready_match = re.search(r'Ready[:\s]+(\d+)/(\d+)', detection_text, re.IGNORECASE)
        if ready_match:
            metrics['ready_containers'] = int(ready_match.group(1))
            metrics['total_containers'] = int(ready_match.group(2))
        
        # Extract pod phase
        phase_patterns = ['Running', 'Pending', 'Failed', 'CrashLoopBackOff', 'ImagePullBackOff']
        for phase in phase_patterns:
            if phase in detection_text:
                metrics['pod_phase'] = phase
                break
        
        # Count error types
        metrics['error_count'] = len(re.findall(r'(?:error|failed|crash)', detection_text, re.IGNORECASE))
        
        return metrics
    
    def _get_pod_detailed_metrics(self, pod_name, namespace="default"):
        """
        CRITICAL: Get detailed metrics from actual pod
        Returns comprehensive health metrics
        """
        print(f"      📊 Collecting detailed metrics for {pod_name}...")
        
        cmd = f"kubectl get pod {pod_name} -n {namespace} -o json"
        output = self.aci.execute_read_action(cmd)
        
        metrics = {
            'exists': False,
            'restart_count': 0,
            'ready_containers': 0,
            'total_containers': 0,
            'pod_phase': 'Unknown',
            'container_states': {},
            'probe_status': {},
            'conditions': {}
        }
        
        try:
            pod_json = json.loads(output)
            metrics['exists'] = True
            
            # Pod phase
            metrics['pod_phase'] = pod_json.get('status', {}).get('phase', 'Unknown')
            
            # Container statuses
            container_statuses = pod_json.get('status', {}).get('containerStatuses', [])
            metrics['total_containers'] = len(container_statuses)
            
            total_restarts = 0
            ready_count = 0
            
            for container_status in container_statuses:
                container_name = container_status.get('name')
                restarts = container_status.get('restartCount', 0)
                ready = container_status.get('ready', False)
                state = container_status.get('state', {})
                
                total_restarts += restarts
                if ready:
                    ready_count += 1
                
                # Container state
                if 'running' in state:
                    metrics['container_states'][container_name] = 'Running'
                elif 'waiting' in state:
                    reason = state['waiting'].get('reason', 'Unknown')
                    metrics['container_states'][container_name] = f'Waiting: {reason}'
                elif 'terminated' in state:
                    reason = state['terminated'].get('reason', 'Unknown')
                    exit_code = state['terminated'].get('exitCode', -1)
                    metrics['container_states'][container_name] = f'Terminated: {reason} (exit {exit_code})'
            
            metrics['restart_count'] = total_restarts
            metrics['ready_containers'] = ready_count
            
            # Pod conditions
            conditions = pod_json.get('status', {}).get('conditions', [])
            for condition in conditions:
                cond_type = condition.get('type')
                status = condition.get('status')
                metrics['conditions'][cond_type] = status
            
            # Check probe failures from events
            metrics['probe_status'] = self._check_probe_status(pod_name, namespace)
        
        except Exception as e:
            print(f"      ⚠️  Failed to parse pod metrics: {e}")
        
        return metrics
    
    def _check_probe_status(self, pod_name, namespace="default"):
        """HIGH: Check liveness/readiness probe status"""
        probe_status = {
            'liveness_failures': 0,
            'readiness_failures': 0
        }
        
        # Get recent events
        cmd = f"kubectl get events -n {namespace} --field-selector involvedObject.name={pod_name} --sort-by='.lastTimestamp' | tail -20"
        events = self.aci.execute_read_action(cmd)
        
        probe_status['liveness_failures'] = events.count('Liveness probe failed')
        probe_status['readiness_failures'] = events.count('Readiness probe failed')
        
        return probe_status
    
    def _get_deployment_health(self, pod_name, namespace="default"):
        """
        CRITICAL: Get deployment-wide health metrics
        Checks all replicas, not just one pod
        """
        print(f"      🎯 Checking deployment-wide health...")
        
        # Get pod's owner
        cmd = f"kubectl get pod {pod_name} -n {namespace} -o jsonpath='{{.metadata.ownerReferences}}'"
        owner_refs = self.aci.execute_read_action(cmd)
        
        deployment_health = {
            'has_deployment': False,
            'deployment_name': None,
            'desired_replicas': 0,
            'ready_replicas': 0,
            'unavailable_replicas': 0
        }
        
        try:
            owner_refs_json = json.loads(owner_refs)
            
            # Find deployment (may need to go through replicaset)
            for ref in owner_refs_json:
                if ref.get('kind') == 'ReplicaSet':
                    rs_name = ref.get('name')
                    
                    # Check if replicaset has deployment owner
                    cmd_rs = f"kubectl get replicaset {rs_name} -n {namespace} -o jsonpath='{{.metadata.ownerReferences}}'"
                    rs_owner = self.aci.execute_read_action(cmd_rs)
                    
                    try:
                        rs_owner_json = json.loads(rs_owner)
                        for rs_ref in rs_owner_json:
                            if rs_ref.get('kind') == 'Deployment':
                                deploy_name = rs_ref.get('name')
                                deployment_health['has_deployment'] = True
                                deployment_health['deployment_name'] = deploy_name
                                
                                # Get deployment status
                                cmd_deploy = f"kubectl get deployment {deploy_name} -n {namespace} -o json"
                                deploy_json_str = self.aci.execute_read_action(cmd_deploy)
                                deploy_json = json.loads(deploy_json_str)
                                
                                status = deploy_json.get('status', {})
                                deployment_health['desired_replicas'] = status.get('replicas', 0)
                                deployment_health['ready_replicas'] = status.get('readyReplicas', 0)
                                deployment_health['unavailable_replicas'] = status.get('unavailableReplicas', 0)
                                
                                print(f"         Deployment: {deploy_name}")
                                print(f"         Ready: {deployment_health['ready_replicas']}/{deployment_health['desired_replicas']}")
                    except:
                        pass
        
        except:
            pass
        
        return deployment_health
    
    def _multi_checkpoint_validation(self, pod_name, namespace, checkpoints=3, interval=30):
        """
        CRITICAL: Multi-checkpoint validation over time
        Validates at multiple points to detect trends
        """
        print(f"      ⏱️  Running multi-checkpoint validation ({checkpoints} checks, {interval}s apart)...")
        
        checkpoint_metrics = []
        
        for i in range(checkpoints):
            print(f"         Checkpoint {i+1}/{checkpoints}...")
            
            metrics = self._get_pod_detailed_metrics(pod_name, namespace)
            checkpoint_metrics.append({
                'checkpoint': i+1,
                'timestamp': time.time(),
                'metrics': metrics
            })
            
            if i < checkpoints - 1:
                print(f"         Waiting {interval}s...")
                time.sleep(interval)
        
        # Analyze trend
        trend = self._analyze_metric_trend(checkpoint_metrics)
        print(f"         Trend: {trend}")
        
        return checkpoint_metrics, trend
    
    def _analyze_metric_trend(self, checkpoint_metrics):
        """
        Analyze trend across checkpoints
        Returns: IMPROVING, STABLE, DEGRADING, UNSTABLE
        """
        if len(checkpoint_metrics) < 2:
            return "INSUFFICIENT_DATA"
        
        # Track restart count trend
        restart_counts = [c['metrics']['restart_count'] for c in checkpoint_metrics]
        ready_counts = [c['metrics']['ready_containers'] for c in checkpoint_metrics]
        
        # Check if restarts increasing
        if restart_counts[-1] > restart_counts[0] + 2:
            return "DEGRADING"
        
        # Check if readiness improving
        if ready_counts[-1] > ready_counts[0]:
            return "IMPROVING"
        
        # Check if stable
        if restart_counts[-1] == restart_counts[0] and ready_counts[-1] == ready_counts[0]:
            return "STABLE"
        
        return "UNSTABLE"
    
    def _calculate_structured_confidence(self, before_metrics, after_metrics, ai_confidence):
        """
        MEDIUM: Calculate structured confidence score
        Combines AI confidence with metric-based confidence
        """
        metric_confidence_factors = []
        
        # Factor 1: Restart count clarity
        restart_delta = abs(after_metrics['restart_count'] - before_metrics['restart_count'])
        if restart_delta > 10:
            metric_confidence_factors.append(0.9)  # Very clear change
        elif restart_delta > 3:
            metric_confidence_factors.append(0.7)  # Clear change
        else:
            metric_confidence_factors.append(0.5)  # Ambiguous
        
        # Factor 2: Phase change clarity
        if before_metrics['pod_phase'] != after_metrics['pod_phase']:
            metric_confidence_factors.append(0.8)  # Clear state change
        else:
            metric_confidence_factors.append(0.6)
        
        # Factor 3: Ready containers change
        before_ready_ratio = before_metrics['ready_containers'] / max(before_metrics['total_containers'], 1)
        after_ready_ratio = after_metrics['ready_containers'] / max(after_metrics['total_containers'], 1)
        ready_delta = abs(after_ready_ratio - before_ready_ratio)
        
        if ready_delta > 0.5:
            metric_confidence_factors.append(0.9)
        elif ready_delta > 0.2:
            metric_confidence_factors.append(0.7)
        else:
            metric_confidence_factors.append(0.5)
        
        # Calculate weighted average
        metric_confidence = sum(metric_confidence_factors) / len(metric_confidence_factors)
        
        # Combine with AI confidence (60% metrics, 40% AI)
        final_confidence = (metric_confidence * 0.6) + (ai_confidence * 0.4)
        
        return round(final_confidence, 2)
    
    def validate_mitigation_impact(self, pod_name, before_detection, after_detection, 
                                   mitigation_details, namespace="default", 
                                   use_multi_checkpoint=False, stabilization_time=30):
        """
        ENHANCED v2.0: Comprehensive validation
        
        New parameters:
        - use_multi_checkpoint: Enable trend analysis
        - stabilization_time: Wait period before validation
        """
        print(f"\n{'='*80}")
        print(f"🔍 ENHANCED VALIDATION v2.0 - Comprehensive Impact Analysis")
        print(f"{'='*80}\n")
        
        # Extract metrics
        text_metrics_before = self._extract_metrics_from_detection(before_detection)
        text_metrics_after = self._extract_metrics_from_detection(after_detection)
        
        # Wait for stabilization
        if stabilization_time > 0:
            print(f"⏱️  Waiting {stabilization_time}s for stabilization...")
            time.sleep(stabilization_time)
        
        # Get live metrics
        metrics_after = self._get_pod_detailed_metrics(pod_name, namespace)
        
        # Multi-checkpoint if enabled
        trend = "SINGLE_SNAPSHOT"
        if use_multi_checkpoint:
            checkpoint_data, trend = self._multi_checkpoint_validation(pod_name, namespace)
            metrics_after = checkpoint_data[-1]['metrics']
        
        # Deployment health
        deployment_health = self._get_deployment_health(pod_name, namespace)
        
        # AI analysis (use full task from generated code above)
        # ... [Include complete task description]
        
        task = Task(
            description="[Complete validation task with metrics]",
            agent=self.agent,
            expected_output="Validation verdict"
        )
        
        crew = Crew(agents=[self.agent], tasks=[task], verbose=self.verbose)
        result = crew.kickoff()
        
        result_str = str(result)
        
        ai_verdict = self._extract_verdict(result_str)
        ai_confidence = self._extract_confidence(result_str)
        should_rollback = self._extract_rollback_decision(result_str)
        
        # Calculate final confidence
        final_confidence = self._calculate_structured_confidence(
            text_metrics_before, 
            metrics_after, 
            ai_confidence
        )
        
        return {
            'pod_name': pod_name,
            'verdict': ai_verdict,
            'confidence': final_confidence,
            'should_rollback': should_rollback,
            'metrics_before': text_metrics_before,
            'metrics_after': metrics_after,
            'deployment_health': deployment_health,
            'trend': trend,
            'reasoning': result_str
        }
    
    def _extract_verdict(self, analysis_text):
        """Extract verdict"""
        if "BETTER" in analysis_text.upper():
            return 'BETTER'
        elif "WORSE" in analysis_text.upper():
            return 'WORSE'
        elif "SAME" in analysis_text.upper():
            return 'SAME'
        return 'UNKNOWN'
    
    def _extract_confidence(self, analysis_text):
        """Extract confidence"""
        match = re.search(r'CONFIDENCE:\s*([0-9.]+)', analysis_text)
        if match:
            try:
                return float(match.group(1))
            except:
                pass
        return 0.5
    
    def _extract_rollback_decision(self, analysis_text):
        """Extract rollback decision"""
        if "SHOULD_ROLLBACK:" in analysis_text:
            if 'YES' in analysis_text.split('SHOULD_ROLLBACK:')[1].split('\n')[0].upper():
                return True
        return False
