from typing import List, Dict, Tuple
from src.state.ui_hasher import UIHasher
from src.observation.accessibility_tree import UIDomNode

class StateNode:
    def __init__(self, state_hash: str, raw_snapshot: UIDomNode):
        self.state_hash = state_hash
        self.snapshot = raw_snapshot
        self.visit_count = 0
        import time
        self.last_visited_time = time.time()

class StateGraph:
    """
    Tracks the states the agent has visited.
    Crucial for Exploratory Testing to prevent the LLM from getting stuck in 
    "Open Menu -> Close Menu -> Open Menu" loops.
    """
    def __init__(self):
        self.hasher = UIHasher()
        self.nodes: Dict[str, StateNode] = {}
        # edges format: (from_hash, to_hash) -> "Action taken (e.g., Clicked Submit)"
        self.edges: Dict[Tuple[str, str], List[str]] = {}
        
        self.current_state: str | None = None
        
    def log_state(self, root_node: UIDomNode, action_taken_to_get_here: str | None = None) -> bool:
        """
        Registers a new UI state. 
        Returns True if this is a BRAND NEW state, False if we've been here before.
        """
        s_hash = self.hasher.hash_ui_state(root_node)
        
        is_new = False
        if s_hash not in self.nodes:
            self.nodes[s_hash] = StateNode(s_hash, root_node)
            is_new = True
            
        self.nodes[s_hash].visit_count += 1
        import time
        self.nodes[s_hash].last_visited_time = time.time()
        
        if self.current_state and action_taken_to_get_here:
            edge = (self.current_state, s_hash)
            if edge not in self.edges:
                self.edges[edge] = []
            self.edges[edge].append(action_taken_to_get_here)
            
        self.current_state = s_hash
        return is_new
        
    def get_visit_count(self, state_hash: str) -> int:
        return self.nodes[state_hash].visit_count if state_hash in self.nodes else 0
