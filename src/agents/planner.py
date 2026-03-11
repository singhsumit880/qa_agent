from typing import Dict, Any, List
import json
from src.llm.provider import llm
from src.observation.accessibility_tree import UIDomNode
from src.observation.element_ranker import ElementRanker
from src.state.state_graph import StateGraph

class PlannerAgent:
    """
    The Strategist. Takes the high-level goal and the current screen state,
    and returns a specific action to take on a specific element ID.
    """
    def __init__(self, mode: str = "instruction"):
        self.ranker = ElementRanker()
        self.state_graph = StateGraph()
        self.mode = mode # "instruction" or "exploratory"

    async def determine_next_step(self, ui_root: UIDomNode, goal: str, previous_actions: List[Dict[str, str]]) -> Dict[str, Any]:
        """
        Ask the LLM what to do next.
        previous_actions is a list of dicts: [{"action": "click -> ID 5", "result": "success: Clicked button"}]
        Returns a dictionary like {"action": "click", "element_id": "12", "value": "", "press_enter": false, "reasoning": "..."}
        """
        # 1. Process Observation
        last_action_str = previous_actions[-1]["action"] if previous_actions else None
        is_new_state = self.state_graph.log_state(ui_root, last_action_str)
        visit_count = self.state_graph.get_visit_count(self.state_graph.current_state)
        
        actionable_nodes = self.ranker.filter_interactive_elements(ui_root)
        ui_string = self.ranker.generate_actionable_list_str(actionable_nodes)
        
        # 2. Format recent action history with results
        recent_history = previous_actions[-5:] if previous_actions else []
        history_str = "\n".join(
            [f"  - {h['action']} => {h['result']}" for h in recent_history]
        ) if recent_history else "None"
        
        # 3. Build Prompt
        system_prompt = f"""You are an expert QA Automation Agent. 
Your current testing mode is: {self.mode.upper()}.
You are looking at a list of ONLY the interactive/actionable UI elements currently visible on screen.
You must choose exactly ONE action to perform to progress towards the Goal.

If Mode is INSTRUCTION: strictly follow the user's test case. If the test case is complete or the goal is reached, choose action="stop" with status="success".
If Mode is EXPLORATORY: your goal is to explore every part of the app. Look for hidden menus, form submissions, and edge cases to trigger bugs.

CRITICAL RULES:
- You have visited this exact screen {visit_count} time(s). If visited 3+ times, you are likely stuck. Try a DIFFERENT action or element.
- If a previous action FAILED, do NOT repeat it. Try a different approach.
- When using action "type", set "press_enter" to true ONLY if you want to submit a search or form. Do NOT press enter when filling individual form fields (like name, email, etc).

AVAILABLE ACTIONS:
- "click": Clicks an element. Requires "element_id".
- "type": Types text into an element. Requires "element_id", "value", and "press_enter" (boolean).
- "scroll_down": Scrolls the page down to reveal more content.
- "stop": Ends the test. Requires "status" ("success" or "fail") and "reasoning".
"""

        user_content = f"""
GOAL / TEST CASE:
{goal}

RECENT ACTION HISTORY (with results):
{history_str}

CURRENT VISIBLE UI ELEMENTS:
{ui_string}

Respond ONLY with a JSON object matching this schema:
{{
  "reasoning": "Brief explanation of why you chose this action",
  "action": "click|type|scroll_down|stop",
  "element_id": "ID of element (if applicable)",
  "value": "Text to type (if applicable)",
  "press_enter": true/false,
  "status": "success|fail (only if action is stop)"
}}
"""
        messages = [{"role": "user", "content": user_content}]

        # 4. Call LLM
        response_text = await llm.generate(
            system_prompt=system_prompt,
            messages=messages,
            temperature=0.1,
            response_format="json"
        )
        
        # 5. Parse & Return
        try:
            decision = llm.validate_json_response(response_text)
            return decision
        except Exception as e:
            # Fallback if parsing fails
            return {"action": "stop", "status": "fail", "reasoning": f"LLM parsing failed: {e}"}
