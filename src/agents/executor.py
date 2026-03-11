from typing import Dict, Any, List
from src.observation.accessibility_tree import UIDomNode

class ExecutorAgent:
    """
    Translates the Planner's logical decisions (e.g., 'click ID 12') 
    into literal Playwright commands using precise coordinate interaction.
    """
    def __init__(self, page_context: Any):
        # We hold a reference to the Playwright page
        self.page = page_context
        # Track recent actions for loop detection
        self._recent_actions: List[str] = []
        self.MAX_REPEAT = 3

    async def execute_action(self, decision: Dict[str, Any], ax_root: UIDomNode) -> Dict[str, Any]:
        """
        Executes the action on the Playwright page.
        Returns a result dict with 'status' and 'message' for the planner to learn from.
        """
        action = decision.get("action")
        target_id = decision.get("element_id")
        value = decision.get("value", "")
        press_enter = decision.get("press_enter", False)

        print(f"-> Executor: {action} on ID: {target_id} | value: '{value}' | enter: {press_enter}")

        if action == "stop":
            print(f"Agent finished testing. Status: {decision.get('status')}")
            return {"status": "stop", "message": f"Agent stopped with status: {decision.get('status')}"}

        if action == "scroll_down":
            await self.page.mouse.wheel(0, 500)
            await self.page.wait_for_timeout(500)
            return {"status": "success", "message": "Scrolled down 500px"}

        # --- Loop Detection ---
        action_key = f"{action}:{target_id}:{value}"
        self._recent_actions.append(action_key)
        repeat_count = self._recent_actions[-self.MAX_REPEAT:].count(action_key)
        
        if repeat_count >= self.MAX_REPEAT:
            msg = f"LOOP DETECTED: Action '{action}' on ID {target_id} repeated {self.MAX_REPEAT}+ times. Forcing skip."
            print(f"⚠ {msg}")
            self._recent_actions.clear()
            return {"status": "failed", "message": msg}

        if not target_id:
            return {"status": "failed", "message": "No target_id provided for action."}

        node = self._find_node_by_id(ax_root, target_id)
        if not node:
            msg = f"Could not find node with ID {target_id} in current tree."
            print(f"Executor Error: {msg}")
            return {"status": "failed", "message": msg}

        # --- Precision Coordinate Interaction ---
        bounds = node.bounds
        if not bounds:
            msg = f"Node {target_id} [{node.role} '{node.name}'] has no bounding box."
            print(f"Executor Error: {msg}")
            return {"status": "failed", "message": msg}
            
        # Offset clicking slightly to left-of-center to avoid overlapping icons
        center_x = bounds["x"] + (bounds["width"] * 0.25)
        center_y = bounds["y"] + (bounds["height"] * 0.5)
        
        # --- Visual Highlighting ---
        try:
            color = 'red' if action == 'click' else 'blue'
            bg_color = 'rgba(255,0,0,0.15)' if action == 'click' else 'rgba(0,100,255,0.15)'
            scroll_y = await self.page.evaluate("window.scrollY")
            top_pos = bounds['y'] + scroll_y
            
            await self.page.evaluate(f"""() => {{
                let div = document.createElement("div");
                div.id = "__qa_highlight__";
                div.style.position = "absolute";
                div.style.left = "{bounds['x']}px";
                div.style.top = "{top_pos}px";
                div.style.width = "{bounds['width']}px";
                div.style.height = "{bounds['height']}px";
                div.style.outline = "3px solid {color}";
                div.style.backgroundColor = "{bg_color}";
                div.style.zIndex = "999999";
                div.style.pointerEvents = "none";
                div.style.borderRadius = "4px";
                div.style.transition = "opacity 0.3s";
                // Add a label showing what the agent is doing
                let label = document.createElement("span");
                label.textContent = "{action.upper()} #{target_id}";
                label.style.position = "absolute";
                label.style.top = "-22px";
                label.style.left = "0";
                label.style.background = "{color}";
                label.style.color = "white";
                label.style.fontSize = "11px";
                label.style.padding = "2px 6px";
                label.style.borderRadius = "3px";
                label.style.fontFamily = "monospace";
                div.appendChild(label);
                document.body.appendChild(div);
                setTimeout(() => {{ div.style.opacity = "0"; setTimeout(() => div.remove(), 300); }}, 1200);
            }}""")
            await self.page.wait_for_timeout(500)
        except Exception:
            pass  # Highlight is non-critical

        try:
            if action == "click":
                print(f"   Clicking at ({center_x:.0f}, {center_y:.0f})")
                await self.page.mouse.click(center_x, center_y)
                await self.page.wait_for_timeout(1000)
                return {"status": "success", "message": f"Clicked [{node.role}] '{node.name}' at ({center_x:.0f},{center_y:.0f})"}
                
            elif action == "type":
                print(f"   Typing '{value}' at ({center_x:.0f}, {center_y:.0f})")
                # Click to focus first
                await self.page.mouse.click(center_x, center_y)
                await self.page.wait_for_timeout(500)
                
                # Clear existing content
                await self.page.keyboard.press("Control+A")
                await self.page.keyboard.press("Backspace")
                
                # Type with delay so JS frameworks register each keystroke
                await self.page.keyboard.type(value, delay=50)
                await self.page.wait_for_timeout(500)
                
                # Only press Enter if the LLM explicitly requested it
                if press_enter:
                    await self.page.keyboard.press("Enter")
                    print("   Pressed Enter after typing.")
                
                # Wait for any potential UI updates to settle
                await self.page.wait_for_timeout(1000)
                enter_msg = " + Enter" if press_enter else ""
                return {"status": "success", "message": f"Typed '{value}'{enter_msg} into [{node.role}] '{node.name}'"}
                    
        except Exception as e:
            msg = f"Failed to interact with node {target_id} [{node.role} '{node.name}']: {e}"
            print(f"Executor Error: {msg}")
            return {"status": "failed", "message": msg}
                
        return {"status": "failed", "message": "Unknown action or missing parameters."}
                
    def _find_node_by_id(self, node: UIDomNode, target_id: str) -> UIDomNode | None:
        if node.id == target_id:
            return node
        for child in node.children:
            result = self._find_node_by_id(child, target_id)
            if result:
                return result
        return None
