import asyncio
from typing import Optional
from playwright.async_api import async_playwright, Page, BrowserContext
from src.config.settings import settings
from src.observation.accessibility_tree import AccessibilityParser, INTERACTIVE_JS_SNIPPET
from src.agents.planner import PlannerAgent
from src.agents.executor import ExecutorAgent

class InstructionRunner:
    """
    Runs a single, plain-English test instruction through a linear flow.
    """
    def __init__(self, target_url: str, goal: str):
        self.target_url = target_url
        self.goal = goal
        self.max_steps = settings.agent.max_steps
        
        self.planner = PlannerAgent(mode="instruction")
        self.parser = AccessibilityParser()

    async def run(self):
        print(f"Starting Instruction Mode.\nGoal: {self.goal}\nURL: {self.target_url}")
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=settings.agent.headless,
                args=['--start-maximized']
            )
            context = await browser.new_context(viewport=None)
            page = await context.new_page()
            
            await page.goto(self.target_url)
            # Give SPA apps a moment to render
            await page.wait_for_load_state('networkidle')
            await page.wait_for_timeout(2000)

            executor = ExecutorAgent(page)
            action_history = []  # List of {"action": "...", "result": "..."}
            should_stop = False
            
            for step in range(self.max_steps):
                print(f"\n--- Step {step+1}/{self.max_steps} ---")
                
                # 1. Observe
                try:
                    elements = await page.evaluate(INTERACTIVE_JS_SNIPPET)
                except Exception as e:
                    print(f"Failed to extract elements via JS: {e}")
                    break
                    
                ui_root = self.parser.build_from_js_elements(elements)
                if not ui_root:
                    print("Empty UI tree returned. Skipping step.")
                    continue
                
                # 2. Plan
                decision = await self.planner.determine_next_step(ui_root, self.goal, action_history)
                reasoning = decision.get("reasoning", "No reasoning provided")
                action_type = decision.get("action", "unknown")
                element_id = decision.get("element_id", "N/A")
                
                print(f"Planner Reasoning: {reasoning}")
                print(f"Chosen Action: {action_type} on ID {element_id}")
                
                # 3. Execute & collect feedback
                result = await executor.execute_action(decision, ui_root)
                
                # Log action WITH result to history 
                action_history.append({
                    "action": f"{action_type} -> ID {element_id}",
                    "result": f"{result['status']}: {result['message']}"
                })
                
                if result["status"] == "stop":
                    should_stop = True
                    print(f"\nTEST CONCLUDED.")
                    print(f"Final Status: {decision.get('status', 'unknown').upper()}")
                    break
                    
            if not should_stop:
                print(f"\nTEST ABORTED: Reached max steps ({self.max_steps}) without conclusion.")
                
            try:
                await browser.close()
            except Exception:
                pass  # Browser may already be closed
