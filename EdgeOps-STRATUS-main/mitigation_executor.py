

class MitigationExecutor:
    """
    STRATUS αE (Execution Model)

    Responsibility:
    - Translate MitigationPlan → concrete actions
    - Execute actions via environment interface (ACI)
    - Record rollback steps
    - Return execution trace

    NO reasoning.
    NO LLM.
    """

    def __init__(self, aci):
        self.aci = aci

    def execute(self, mitigation_plan, context):
        """
        Execute a MitigationPlan.

        Args:
            mitigation_plan (dict): Output of MitigationAgent.propose()
            context (dict): Namespace, app name, cluster metadata

        Returns:
            dict: ExecutionResult
        """

        actions = mitigation_plan.get("actions", [])

        result = {
            "actions_executed": [],
            "rollback_stack": [],
            "errors": [],
            "success": True
        }

        for action in actions:
            action_type = action.get("action_type")

            try:
                if action_type == "PATCH_PROBE":
                    self._patch_probe(action, context, result)

                elif action_type == "UPDATE_IMAGE":
                    self._update_image(action, context, result)

                elif action_type == "UPDATE_RESOURCES":
                    self._update_resources(action, context, result)

                elif action_type == "FIX_CONFIGMAP_REFERENCE":
                    self._fix_config_reference(action, context, result)

                elif action_type == "ESCALATE":
                    result["errors"].append(
                        "Human intervention required"
                    )
                    result["success"] = False

                else:
                    raise ValueError(f"Unknown action_type: {action_type}")

            except Exception as e:
                result["errors"].append(str(e))
                result["success"] = False
                break

        return result

    


    # ------------------------------------------------------------
    # Action handlers — STRATUS αE (Execution + Rollback capture)
    # ------------------------------------------------------------

    def _patch_probe(self, action, context, result):
        resource_type = action["resource_type"]
        resource_name = action["resource_name"]
        namespace = action.get("namespace", "default")
        container_index = action["container_index"]
        probe_type = action["probe_type"]
        new_port = action["new_port"]
        previous_port = action["previous_port"]  # MUST be provided by αM context

        patch = [{
            "op": "replace",
            "path": f"/spec/template/spec/containers/{container_index}/{probe_type}Probe/httpGet/port",
            "value": new_port
        }]

        cmd = (
            f"kubectl patch {resource_type} {resource_name} "
            f"-n {namespace} --type='json' -p='{json.dumps(patch)}'"
        )

        self.aci.execute_write_action(cmd)

        result["actions_executed"].append({
            "type": "PATCH_PROBE",
            "resource": f"{resource_type}/{resource_name}",
            "probe": probe_type,
            "new_port": new_port
        })

        result["rollback_stack"].append({
            "type": "PATCH_PROBE",
            "undo": {
                "resource_type": resource_type,
                "resource_name": resource_name,
                "namespace": namespace,
                "container_index": container_index,
                "probe_type": probe_type,
                "port": previous_port
            }
        })


    def _update_image(self, action, context, result):
        resource_type = action["resource_type"]
        resource_name = action["resource_name"]
        namespace = action.get("namespace", "default")
        container_name = action["container_name"]
        new_image = action["new_image"]
        previous_image = action["previous_image"]

        cmd = (
            f"kubectl set image {resource_type}/{resource_name} "
            f"{container_name}={new_image} -n {namespace}"
        )

        self.aci.execute_write_action(cmd)

        result["actions_executed"].append({
            "type": "UPDATE_IMAGE",
            "resource": f"{resource_type}/{resource_name}",
            "container": container_name,
            "image": new_image
        })

        result["rollback_stack"].append({
            "type": "UPDATE_IMAGE",
            "undo": {
                "resource_type": resource_type,
                "resource_name": resource_name,
                "namespace": namespace,
                "container_name": container_name,
                "image": previous_image
            }
        })


    def _update_resources(self, action, context, result):
        resource_type = action["resource_type"]
        resource_name = action["resource_name"]
        namespace = action.get("namespace", "default")
        container_name = action["container_name"]
        new_resources = action["resources"]
        previous_resources = action["previous_resources"]

        limits = new_resources.get("limits", {})
        requests = new_resources.get("requests", {})

        cmd = [
            f"kubectl set resources {resource_type}/{resource_name}",
            f"--containers={container_name}"
        ]

        if limits:
            cmd.append("--limits=" + ",".join(f"{k}={v}" for k, v in limits.items()))
        if requests:
            cmd.append("--requests=" + ",".join(f"{k}={v}" for k, v in requests.items()))

        cmd.append(f"-n {namespace}")
        self.aci.execute_write_action(" ".join(cmd))

        result["actions_executed"].append({
            "type": "UPDATE_RESOURCES",
            "resource": f"{resource_type}/{resource_name}",
            "container": container_name,
            "resources": new_resources
        })

        result["rollback_stack"].append({
            "type": "UPDATE_RESOURCES",
            "undo": {
                "resource_type": resource_type,
                "resource_name": resource_name,
                "namespace": namespace,
                "container_name": container_name,
                "resources": previous_resources
            }
        })


    def _fix_config_reference(self, action, context, result):
        resource_type = action["resource_type"]
        resource_name = action["resource_name"]
        namespace = action.get("namespace", "default")
        env_var = action["env_var"]
        previous_value = action["previous_value"]

        cmd = (
            f"kubectl set env {resource_type}/{resource_name} "
            f"{env_var}={action['new_value']} -n {namespace}"
        )

        self.aci.execute_write_action(cmd)

        result["actions_executed"].append({
            "type": "FIX_CONFIG_REFERENCE",
            "resource": f"{resource_type}/{resource_name}",
            "env": env_var
        })

        result["rollback_stack"].append({
            "type": "FIX_CONFIG_REFERENCE",
            "undo": {
                "resource_type": resource_type,
                "resource_name": resource_name,
                "namespace": namespace,
                "env_var": env_var,
                "value": previous_value
            }
        })




