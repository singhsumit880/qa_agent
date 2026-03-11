import uuid
from typing import Any, Dict, List, Optional
from dataclasses import dataclass, field

@dataclass
class UIDomNode:
    id: str
    role: str
    name: str
    description: str = ""
    value: str = ""
    state: Dict[str, Any] = field(default_factory=dict)
    bounds: Optional[Dict[str, float]] = None
    children: List['UIDomNode'] = field(default_factory=list)
    
    # Internal Playwright/pywinauto reference
    raw_node: Any = field(default=None, repr=False) 

INTERACTIVE_JS_SNIPPET = """
() => {
    const INTERACTIVE_ROLES = new Set(["button", "link", "textbox", "checkbox", "combobox", "slider", "menuitem", "menuitemcheckbox", "menuitemradio", "radio", "tab", "searchbox", "switch", "listbox", "option"]);
    const INTERACTIVE_TAGS = new Set(["a", "button", "input", "select", "textarea"]);
    const MAX_ELEMENTS = 40;

    function getRole(el) {
        if (el.hasAttribute('role')) return el.getAttribute('role');
        const tag = el.tagName.toLowerCase();
        if (tag === 'a' && el.hasAttribute('href')) return 'link';
        if (tag === 'button') return 'button';
        if (tag === 'input') {
            const type = (el.type || 'text').toLowerCase();
            if (['text', 'password', 'email', 'search', 'tel', 'url'].includes(type)) return 'textbox';
            if (type === 'checkbox') return 'checkbox';
            if (type === 'radio') return 'radio';
            if (type === 'submit' || type === 'button' || type === 'reset') return 'button';
            if (type === 'range') return 'slider';
        }
        if (tag === 'textarea') return 'textbox';
        if (tag === 'select') return 'combobox';
        return '';
    }

    function getDirectText(el) {
        // Only get direct text content, not text from nested children
        let text = '';
        for (const child of el.childNodes) {
            if (child.nodeType === Node.TEXT_NODE) {
                text += child.textContent;
            }
        }
        return text.trim();
    }

    function getName(el) {
        if (el.hasAttribute('aria-label')) return el.getAttribute('aria-label').substring(0, 80);
        if (el.hasAttribute('aria-labelledby')) {
            const labelEl = document.getElementById(el.getAttribute('aria-labelledby'));
            if (labelEl) return labelEl.textContent.substring(0, 80);
        }
        if (el.labels && el.labels.length > 0) {
            return el.labels[0].textContent.substring(0, 80);
        }
        // Use direct text first, fallback to value/placeholder
        const directText = getDirectText(el);
        if (directText) return directText.substring(0, 80);
        if (el.value) return el.value.substring(0, 80);
        if (el.placeholder) return el.placeholder.substring(0, 80);
        // Last resort: use full textContent but heavily truncated
        if (el.textContent) return el.textContent.trim().substring(0, 50);
        return '';
    }

    function isVisible(el) {
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
        const rect = el.getBoundingClientRect();
        if (rect.width === 0 || rect.height === 0) return false;
        return true;
    }

    function isInViewport(rect) {
        const vh = window.innerHeight;
        const vw = window.innerWidth;
        // Element is at least partially in viewport
        return rect.bottom > 0 && rect.top < vh && rect.right > 0 && rect.left < vw;
    }

    function isContainedBy(childRect, parentRect) {
        // Check if child element's bounds are fully inside parent's bounds
        return childRect.x >= parentRect.x && 
               childRect.y >= parentRect.y &&
               (childRect.x + childRect.width) <= (parentRect.x + parentRect.width) &&
               (childRect.y + childRect.height) <= (parentRect.y + parentRect.height);
    }

    // Phase 1: Collect all candidate interactive elements
    const candidates = [];
    const allNodes = document.querySelectorAll('*');
    
    for (const el of allNodes) {
        if (!isVisible(el)) continue;
        
        const rect = el.getBoundingClientRect();
        if (!isInViewport(rect)) continue;

        const role = getRole(el);
        const tag = el.tagName.toLowerCase();
        
        let isValuable = false;
        if (INTERACTIVE_ROLES.has(role) || INTERACTIVE_TAGS.has(tag)) {
            isValuable = true;
        } else if (el.onclick || el.hasAttribute('onclick') || el.tabIndex >= 0) {
            isValuable = true;
        }

        if (isValuable) {
            candidates.push({
                el: el,
                role: role || tag,
                rect: rect
            });
        }
    }

    // Phase 2: Deduplicate nested interactive elements
    // If a child interactive element is fully inside a parent interactive element,
    // keep only the more specific (child) element
    const dominated = new Set();
    for (let i = 0; i < candidates.length; i++) {
        for (let j = 0; j < candidates.length; j++) {
            if (i === j) continue;
            const parentRect = candidates[i].rect;
            const childRect = candidates[j].rect;
            // If j is fully contained in i, mark i (the parent) as dominated
            if (isContainedBy(childRect, parentRect) && 
                childRect.width < parentRect.width && childRect.height < parentRect.height) {
                dominated.add(i);
                break;
            }
        }
    }

    // Phase 3: Build final list from non-dominated candidates
    const elements = [];
    for (let i = 0; i < candidates.length; i++) {
        if (dominated.has(i)) continue;
        if (elements.length >= MAX_ELEMENTS) break;
        
        const c = candidates[i];
        const el = c.el;
        const name = getName(el).replace(/[\\n\\r\\t]+/g, ' ').trim();

        elements.push({
            role: c.role,
            name: name,
            description: el.getAttribute('aria-description') || el.title || "",
            value: el.value || "",
            state: {
                disabled: el.disabled || el.getAttribute('aria-disabled') === 'true',
                expanded: el.getAttribute('aria-expanded') === 'true',
                checked: el.checked || el.getAttribute('aria-checked') === 'true',
                pressed: el.getAttribute('aria-pressed') === 'true',
                focusable: el.tabIndex >= 0
            },
            bounds: { x: c.rect.x, y: c.rect.y, width: c.rect.width, height: c.rect.height }
        });
    }
    return elements;
}
"""

class AccessibilityParser:
    def __init__(self):
        # We assign a unique short ID to every active element so the LLM can reference it
        self.node_map: Dict[str, UIDomNode] = {}
        self._current_index = 0

    def build_tree_from_cdp(self, cdp_nodes: List[Dict[str, Any]]) -> Optional[UIDomNode]:
        """Entry point for parsing the CDP accessibility tree (getFullAXTree)."""
        self.node_map.clear()
        self._current_index = 0
        
        node_by_id = {str(node['nodeId']): node for node in cdp_nodes}
        
        # Root is typically the node with role RootWebArea
        root_cdp = None
        for n in cdp_nodes:
            if n.get('role', {}).get('value') == 'RootWebArea':
                root_cdp = n
                break
        if not root_cdp and cdp_nodes:
            root_cdp = cdp_nodes[0]
            
        if not root_cdp:
            return None
            
        return self._parse_cdp_node(root_cdp, node_by_id)

    def build_from_js_elements(self, js_elements: List[Dict[str, Any]]) -> Optional[UIDomNode]:
        """Entry point for parsing the simpler DOM representation from Javascript evaluation."""
        self.node_map.clear()
        self._current_index = 0
        
        # Create a dummy root node
        ui_root = UIDomNode(
            id="root",
            role="RootWebArea",
            name="Document",
            children=[]
        )
        
        for el in js_elements:
            node_id = str(self._current_index)
            self._current_index += 1
            
            ui_node = UIDomNode(
                id=node_id,
                role=el.get("role", ""),
                name=el.get("name", ""),
                value=str(el.get("value", "")) if el.get("value") else "",
                description=str(el.get("description", "")) if el.get("description") else "",
                bounds=el.get("bounds"),
                raw_node=el
            )
            
            # Clean up state dictionary (remove false/None values to match logic)
            raw_state = el.get("state", {})
            ui_node.state = {k: v for k, v in raw_state.items() if v}
            
            self.node_map[node_id] = ui_node
            ui_root.children.append(ui_node)
            
        return ui_root

    def _parse_cdp_node(self, cdp_node: Dict[str, Any], node_by_id: Dict[str, Any]) -> Optional[UIDomNode]:
        role = cdp_node.get("role", {}).get("value", "")
        name = cdp_node.get("name", {}).get("value", "")
        
        # If ignored, give it 'none' and erase name
        if cdp_node.get('ignored', False):
            role = "none"
            name = ""
            
        props = {p['name']: p.get('value', {}).get('value') for p in cdp_node.get('properties', [])}

        node_id = str(self._current_index)
        self._current_index += 1

        ui_node = UIDomNode(
            id=node_id,
            role=role,
            name=name,
            value=str(props.get("value", "")) if props.get("value") else "",
            description=str(props.get("description", "")) if props.get("description") else "",
            raw_node=cdp_node
        )

        ui_node.state = {
            "disabled": props.get("disabled", False),
            "expanded": props.get("expanded"),
            "checked": props.get("checked"),
            "pressed": props.get("pressed"),
            "focusable": props.get("focusable")
        }
        ui_node.state = {k: v for k, v in ui_node.state.items() if v is not None}

        self.node_map[node_id] = ui_node

        for raw_child_id in cdp_node.get("childIds", []):
            child_id = str(raw_child_id)
            if child_id in node_by_id:
                parsed_child = self._parse_cdp_node(node_by_id[child_id], node_by_id)
                if parsed_child:
                    # Flatten ignored pass-through nodes
                    if parsed_child.role == "none" and not parsed_child.name:
                        ui_node.children.extend(parsed_child.children)
                    else:
                        ui_node.children.append(parsed_child)

        # Don't capture absolutely empty invisible nodes unless they have a struct role
        if ui_node.role == "none" and not ui_node.name and not ui_node.children:
            return None

        return ui_node

    def generate_llm_string(self, node: UIDomNode, indent: int = 0) -> str:
        """Converts the parsed tree into a concise text representation for the LLM."""
        lines = []
        prefix = "  " * indent
        
        # Format elements cleanly: [ID] Role "Name" {state}
        element_str = f"{prefix}[{node.id}] {node.role}"
        if node.name:
            element_str += f" \"{node.name}\""
        if node.value:
            element_str += f" (Value: {node.value})"
        
        state_strs = []
        for k, v in node.state.items():
            if v is True:
                state_strs.append(k)
            elif v is not False:
                state_strs.append(f"{k}={v}")
        
        if state_strs:
            element_str += f" {{{', '.join(state_strs)}}}"

        lines.append(element_str)

        for child in node.children:
            lines.append(self.generate_llm_string(child, indent + 1))

        return "\n".join(lines)
