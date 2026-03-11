import argparse
import asyncio
from src.runners.instruction_mode import InstructionRunner
from src.runners.exploratory_mode import ExploratoryRunner

def main():
    parser = argparse.ArgumentParser(description="AI QA Agent")
    parser.add_argument("--mode", choices=["instruction", "exploratory"], required=True, help="Testing mode to run")
    parser.add_argument("--url", required=True, help="Target URL or local file path to test")
    parser.add_argument("--prompt", type=str, help="The plain-english test instruction (Required for instruction mode)")
    
    args = parser.parse_args()

    if args.mode == "instruction":
        if not args.prompt:
            print("Error: --prompt is required when using instruction mode.")
            return
            
        runner = InstructionRunner(target_url=args.url, goal=args.prompt)
        asyncio.run(runner.run())
        
    elif args.mode == "exploratory":
        runner = ExploratoryRunner(target_url=args.url)
        asyncio.run(runner.run())

if __name__ == "__main__":
    main()
