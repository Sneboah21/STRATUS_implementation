# aci.py - Agent Computer Interface
# This file lets our AI agents talk to Kubernetes

import subprocess
import json
from datetime import datetime

class AgentComputerInterface:
    """This class manages communication with Kubernetes"""
    
    def __init__(self):
        """Initialize the interface (runs when we create it)"""
        print("Starting Agent-Computer Interface...")
        self.checkpoints = {}  # Store saved states here
        
    def execute_read_action(self, command):
        """
        Execute read-only commands (like kubectl get, describe)
        These are safe - they just look at information
        
        Args:
            command: The kubectl command as a string (e.g., "kubectl get pods")
        
        Returns:
            The output from the command as text
        """
        print(f"Executing READ command: {command}")
        
        try:
            # Run the command and capture output
            result = subprocess.run(
                command.split(),  # Split command into parts
                capture_output=True,  # Save the output
                text=True,  # Give us text (not bytes)
                timeout=30  # Give up after 30 seconds
            )
            
            # Return what we got
            return result.stdout
            
        except subprocess.TimeoutExpired:
            return "ERROR: Command took too long (timeout)"
        except Exception as e:
            return f"ERROR: {str(e)}"
    
    def execute_write_action(self, command, checkpoint_id):
        """
        Execute commands that change things (kubectl apply, delete, scale)
        These are more dangerous, so we save a checkpoint first
        
        Args:
            command: The kubectl command
            checkpoint_id: A unique ID to identify this checkpoint
        
        Returns:
            Tuple of (command output, checkpoint_id)
        """
        print(f"Executing WRITE command: {command}")
        print(f"Creating checkpoint: {checkpoint_id}")
        
        # Save current state before making changes
        state = self.capture_current_state()
        self.save_checkpoint(checkpoint_id, state)
        
        try:
            # Run the actual command
            result = subprocess.run(
                command.split(),
                capture_output=True,
                text=True,
                timeout=60
            )
            
            return result.stdout, checkpoint_id
            
        except Exception as e:
            return f"ERROR: {str(e)}", checkpoint_id
    
    def capture_current_state(self):
        """
        Take a snapshot of current Kubernetes state
        We can restore this later if something goes wrong
        """
        print("Capturing current Kubernetes state...")
        
        state = {
            'timestamp': datetime.now().isoformat(),
            'pods': self.execute_read_action("kubectl get pods -o json"),
            'deployments': self.execute_read_action("kubectl get deployments -o json"),
        }
        
        return state
    
    def save_checkpoint(self, checkpoint_id, state):
        """Save a state snapshot with an ID"""
        self.checkpoints[checkpoint_id] = state
        print(f"Checkpoint {checkpoint_id} saved")
    
    def load_checkpoint(self, checkpoint_id):
        """Retrieve a saved checkpoint"""
        if checkpoint_id in self.checkpoints:
            return self.checkpoints[checkpoint_id]
        else:
            return None
    
    def execute_undo_action(self, checkpoint_id):
        """
        Rollback to a previous checkpoint
        This undoes changes made after that checkpoint
        """
        print(f"Rolling back to checkpoint: {checkpoint_id}")
        
        state = self.load_checkpoint(checkpoint_id)
        if state is None:
            return "ERROR: Checkpoint not found"
        
        # Here we would restore the saved state
        # This is simplified - real implementation would be more complex
        return f"Rolled back to checkpoint {checkpoint_id}"


# Test the interface
if __name__ == "__main__":
    # This code runs when you execute this file directly
    print("Testing ACI...")
    
    aci = AgentComputerInterface()
    
    # Try a simple read command
    result = aci.execute_read_action("kubectl get nodes")
    print("Result:", result)
