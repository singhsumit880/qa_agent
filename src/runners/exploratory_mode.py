import asyncio
import os
import json
from datetime import datetime
from typing import Optional
from playwright.async_api import async_playwright
from src.config.settings import settings
from src.config.logger import setup_logger
from src.observation.accessibility_tree import AccessibilityParser, INTERACTIVE_JS_SNIPPET
from src.agents.planner import PlannerAgent
from src.agents.executor import ExecutorAgent

logger = setup_logger("exploratory")

class ExploratoryRunner:
    """
    Runs the agent in an open-ended loop to discover unique states and hunt bugs.
    """
    def __init__(self, target_url: str):
        self.target_url = target_url
        self.goal = "Explore the application fully. Try to find hidden functionality, edge cases, and unexpected errors. Click unique buttons and submit forms with edge-case data. DO NOT repeat the same actions endlessly."
        self.max_steps = settings.agent.max_steps
        
        self.planner = PlannerAgent(mode="exploratory")
        self.parser = AccessibilityParser()

    async def run(self):
        logger.info(f"Starting Exploratory Bug Hunt")
        logger.info(f"Target URL: {self.target_url}")
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=settings.agent.headless,
                args=['--start-maximized']
            )
            context = await browser.new_context(viewport=None)
            page = await context.new_page()
            
            await page.goto(self.target_url)
            await page.wait_for_load_state('networkidle')
            await page.wait_for_timeout(2000)

            executor = ExecutorAgent(page)
            action_history = []  # List of {"action": "...", "result": "..."}
            should_stop = False
            
            for step in range(self.max_steps):
                logger.info(f"--- Exploration Step {step+1}/{self.max_steps} ---")
                
                # 1. Check for obvious errors (Crashes, 500 pages, Alerts)
                page_title = await page.title()
                if "error" in page_title.lower() or "exception" in page_title.lower():
                    await self._generate_bug_report(page, action_history, "Suspected Server/Application Error based on title.")
                    break

                try:
                    elements = await page.evaluate(INTERACTIVE_JS_SNIPPET)
                except Exception as e:
                    logger.error(f"Failed to extract elements via JS: {e}")
                    await self._generate_bug_report(page, action_history, f"Crash extracting UI via JS: {e}")
                    break
                    
                ui_root = self.parser.build_from_js_elements(elements)
                if not ui_root:
                    logger.warning("Empty UI tree returned. Skipping step.")
                    continue
                
                # Check for error modals
                error_nodes_exist = any(
                    child for child in ui_root.children 
                    if "error" in child.name.lower() or child.role == "alert" or child.role == "dialog"
                )
                if error_nodes_exist:
                    logger.warning("! POTENTIAL BUG DETECTED IN UI !")
                    await self._generate_bug_report(page, action_history, "Error Modal or Output detected in UI Tree.")

                # 2. Plan
                decision = await self.planner.determine_next_step(ui_root, self.goal, action_history)
                reasoning = decision.get("reasoning", "No reasoning provided")
                action_type = decision.get("action", "unknown")
                element_id = decision.get("element_id", "N/A")
                
                logger.info(f"Planner Reasoning: {reasoning}")
                logger.info(f"Chosen Action: {action_type} on ID {element_id}")
                
                # 3. Execute & collect feedback
                result = await executor.execute_action(decision, ui_root)
                
                action_history.append({
                    "action": f"{action_type} -> ID {element_id}",
                    "result": f"{result['status']}: {result['message']}",
                    # Keep extra fields for report generation
                    "step": step + 1,
                    "element_id": element_id,
                    "value": decision.get("value", ""),
                    "reasoning": reasoning
                })
                
                if result["status"] == "stop":
                    should_stop = True
                    logger.info("EXPLORATION CONCLUDED VOLUNTARILY.")
                    break
                    
            logger.info("Exploration session finished. Generating report...")
            await self._generate_exploration_report(action_history)
            
            try:
                await browser.close()
            except Exception:
                pass  # Browser may already be closed
            
    async def _generate_bug_report(self, page, action_history, reason):
        logger.info("Generating Bug Report...")
        os.makedirs("bug_reports", exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Take screenshot
        screenshot_path = f"bug_reports/bug_{timestamp}.png"
        await page.screenshot(path=screenshot_path)
        
        report = f"# Bug Report - {timestamp}\n\n## Reason for Trigger\n{reason}\n\n## Steps to Reproduce\n"
        for item in action_history:
            report += f"{item.get('step', '?')}. {item['action']} (Value: {item.get('value', '')})\n"
            report += f"   Result: {item.get('result', 'N/A')}\n"
            report += f"   Reasoning: {item.get('reasoning', 'N/A')}\n"
            
        report += f"\n## URL\n{page.url}\n\n"
        report += f"## Screenshot\n![Screenshot](./bug_{timestamp}.png)\n"
        
        report_path = f"bug_reports/report_{timestamp}.md"
        with open(report_path, "w") as f:
            f.write(report)
            
        logger.info(f"Saved Bug Report and Screenshot to ./bug_reports/")

    async def _generate_exploration_report(self, action_history):
        os.makedirs(settings.agent.logs_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = os.path.join(settings.agent.logs_dir, f"exploration_report_{timestamp}.md")
        
        report = f"# Exploration Report - {timestamp}\n\n"
        report += f"**Target URL:** {self.target_url}\n"
        report += f"**Total Steps Taken:** {len(action_history)}\n\n"
        report += "## Action History\n\n"
        
        for item in action_history:
            report += f"### Step {item.get('step', '?')}: {item['action']}\n"
            if item.get('value'):
                report += f"**Value:** {item['value']}\n"
            report += f"**Result:** {item.get('result', 'N/A')}\n"
            report += f"**Reasoning:** {item.get('reasoning', 'N/A')}\n\n"
            
        with open(report_path, "w") as f:
            f.write(report)
            
        logger.info(f"Saved Exploration Report to {report_path}")
