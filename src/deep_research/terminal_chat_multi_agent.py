import logging
from dotenv import load_dotenv

load_dotenv()

# from langchain.globals import set_debug

# set_debug(True)

# Set up a file handler for LangChain logs
log_file = "langchain_debug.log"
lc_logger = logging.getLogger("langchain")
lc_logger.setLevel(logging.DEBUG)  # Ensure debug logs are captured

file_handler = logging.FileHandler(log_file)
file_handler.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s %(levelname)s %(name)s %(message)s')
file_handler.setFormatter(formatter)

# Add the file handler to the LangChain logger
lc_logger.addHandler(file_handler)

# (Optional) Also log langchain_core events
core_logger = logging.getLogger("langchain_core")
core_logger.setLevel(logging.DEBUG)
core_logger.addHandler(file_handler)

# (Optional) If you want logs ONLY in the file, uncomment the following:
lc_logger.propagate = False
lc_logger.handlers = [file_handler]
core_logger.propagate = False
core_logger.handlers = [file_handler]

import asyncio
import os
import uuid
import traceback
import argparse

from langgraph.types import Command
from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig

from deep_research.multi_agent.flow import graph

os.environ["LANGCHAIN_TRACING_V2"] = "true"
# os.environ["LANGCHAIN_API_KEY"] = "<your-langsmith-api-key>"  # Optional

def main():
    parser = argparse.ArgumentParser(description="Open Deep Research Multi-Agent Terminal Chat")
    parser.add_argument("topic", nargs="?", default="Give me list of presidents of India and their term details since 1947.", help="The research topic.")
    args = parser.parse_args()
    asyncio.run(run_multi_agent_workflow(args.topic))

async def run_multi_agent_workflow(topic: str):

    print("Welcome to the Open Deep Research Multi-Agent Terminal Chat!")

    # --- Prepare initial state ---
    print(f"[INFO] Using topic: {topic}")

    thread_id = str(uuid.uuid4())
    runnable_config = RunnableConfig(configurable={"thread_id": thread_id})
    state = {"messages": [HumanMessage(content=topic)]}

    # --- Main event loop ---
    while True:
        try:
            async for event in graph.astream(state, runnable_config, stream_mode="debug"):                
                payload = event.get("payload", {})
                interrupts = payload.get("interrupts", [])
                final_report = payload.get("values", {}).get("final_report")

                if interrupts:
                    interrupt_payload = interrupts[0].get('value')
                    if interrupt_payload:
                        user_input = input(f"Agent: {interrupt_payload}\nYou: ")
                        state = Command(resume=user_input)
                        break

                if final_report:
                    print("\n\n\n=== FINAL REPORT ===\n\n\n")
                    print(final_report)
                    return
                # Log all other events at debug level
                # print(f"[DEBUG] Workflow event: {event}")
            else:
                # If the for loop completes without break, exit
                break
        except Exception as e:
            print(traceback.print_exc())
            break

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(traceback.print_exc())