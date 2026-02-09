from aci import AgentComputerInterface


class UndoAgent:
    """
    STRATUS αU (Undo Agent)

    Responsibilities:
    - Execute rollback actions in reverse order
    - NO reasoning
    - NO LLM
    - NO cluster inspection beyond execution
    """

    def __init__(self, verbose=False):
        self.aci = AgentComputerInterface()
        self.verbose = verbose

    def undo(self, rollback_stack, reason, context):
        result = {
            "status": "rolled_back",
            "reason": reason,
            "actions_reverted": [],
            "errors": []
        }

        for entry in reversed(rollback_stack):
            try:
                undo = entry["undo"]
                action_type = entry["type"]

                if action_type == "PATCH_PROBE":
                    self._undo_probe(undo)

                elif action_type == "UPDATE_IMAGE":
                    self._undo_image(undo)

                elif action_type == "UPDATE_RESOURCES":
                    self._undo_resources(undo)

                elif action_type == "FIX_CONFIG_REFERENCE":
                    self._undo_config(undo)

                result["actions_reverted"].append(action_type)

            except Exception as e:
                result["errors"].append(str(e))
                result["status"] = "partial_failure"

        return result

    # --------------------------------------------------
    # Undo handlers
    # --------------------------------------------------

    def _undo_probe(self, undo):
        patch = [{
            "op": "replace",
            "path": f"/spec/template/spec/containers/{undo['container_index']}/{undo['probe_type']}Probe/httpGet/port",
            "value": undo["port"]
        }]

        cmd = (
            f"kubectl patch {undo['resource_type']} {undo['resource_name']} "
            f"-n {undo['namespace']} --type='json' -p='{patch}'"
        )

        self.aci.execute_write_action(cmd)

    def _undo_image(self, undo):
        cmd = (
            f"kubectl set image {undo['resource_type']}/{undo['resource_name']} "
            f"{undo['container_name']}={undo['image']} -n {undo['namespace']}"
        )

        self.aci.execute_write_action(cmd)

    def _undo_resources(self, undo):
        limits = undo["resources"].get("limits", {})
        requests = undo["resources"].get("requests", {})

        cmd = [
            f"kubectl set resources {undo['resource_type']}/{undo['resource_name']}",
            f"--containers={undo['container_name']}"
        ]

        if limits:
            cmd.append("--limits=" + ",".join(f"{k}={v}" for k, v in limits.items()))
        if requests:
            cmd.append("--requests=" + ",".join(f"{k}={v}" for k, v in requests.items()))

        cmd.append(f"-n {undo['namespace']}")
        self.aci.execute_write_action(" ".join(cmd))

    def _undo_config(self, undo):
        cmd = (
            f"kubectl set env {undo['resource_type']}/{undo['resource_name']} "
            f"{undo['env_var']}={undo['value']} -n {undo['namespace']}"
        )

        self.aci.execute_write_action(cmd)
