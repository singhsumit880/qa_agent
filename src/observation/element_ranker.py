from typing import List, Dict
from src.observation.accessibility_tree import UIDomNode

class ElementRanker:
    """
    Filters and ranks UI nodes so the LLM isn't flooded with irrelevant data
    like generic static text, empty containers, or hidden nodes.
    """
    
    INTERACTIVE_ROLES = {
        "button", "link", "textbox", "checkbox", "combobox", "slider",
        "menuitem", "menuitemcheckbox", "menuitemradio", "radio", "tab",
        "searchbox", "switch", "listbox", "option"
    }

    def __init__(self):
        pass

    def filter_interactive_elements(self, node: UIDomNode) -> List[UIDomNode]:
        """
        Since the JS evaluation already filters for interactive elements, 
        we just return all nodes in the flat tree (skipping the abstract root).
        """
        results = []
        
        if node.id != "root":
            clean_node = UIDomNode(
                id=node.id,
                role=node.role,
                name=node.name,
                description=node.description,
                value=node.value,
                state=node.state,
                bounds=node.bounds
            )
            results.append(clean_node)

        # Process children
        for child in node.children:
            results.extend(self.filter_interactive_elements(child))
            
        return results
        
    def generate_actionable_list_str(self, nodes: List[UIDomNode]) -> str:
        """Formats the flat list of actionable nodes for the LLM prompt"""
        lines = ["[Actionable ID] Role \"Name\" (Value) {State}"]
        for n in nodes:
            line = f"[{n.id}] {n.role}"
            if n.name:
                line += f" \"{n.name}\""
            if n.value:
                line += f" (Value: {n.value})"
            
            states = [f"{k}={v}" if isinstance(v, bool) and not v else k for k,v in n.state.items()]
            if states:
                 line += f" {{{', '.join(states)}}}"
                 
            lines.append(line)
        return "\n".join(lines)
