import hashlib
from typing import List
from src.observation.accessibility_tree import UIDomNode
from src.observation.element_ranker import ElementRanker

class UIHasher:
    """
    Creates a unique hash for a given UI state to detect if a screen has changed
    or if we are stuck in a loop looking at the same elements.
    """
    
    def __init__(self):
        self.ranker = ElementRanker()
        
    def hash_ui_state(self, root_node: UIDomNode) -> str:
        """
        Hashes the interactive elements on the screen.
        We ignore dynamic volatile non-interactive text (e.g., timestamps) 
        so minor changes don't cause new state explosions.
        """
        # Get just the actionable stuff
        interactive = self.ranker.filter_interactive_elements(root_node)
        
        # Sort them by ID to ensure consistency if the tree order shifts slightly?
        # Actually, tree order matters (it's the reading order).
        # We'll just build a signature string.
        signature_lines = []
        for n in interactive:
            # We don't include the exact coordinates/bounds in the hash because 
            # minor window resizes shouldn't break the state identity.
            # We also ignore volatile states if needed, but for now we include them.
            states = [f"{k}={v}" if isinstance(v, bool) and not v else k for k,v in n.state.items()]
            line = f"{n.role}|{n.name}|{n.value}|{','.join(states)}"
            signature_lines.append(line)
            
        full_signature = "\n".join(signature_lines)
        return hashlib.sha256(full_signature.encode('utf-8')).hexdigest()[:16]
