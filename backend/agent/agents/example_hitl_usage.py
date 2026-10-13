"""
Example: How to drive the write_db_agent HITL flow programmatically.

This script is NOT a pytest test; run it directly:

    cd backend
    python -m agent.agents.example_hitl_usage

The script simulates:
  1. User asks the agent to update their profile.
  2. Agent stages the write operation and interrupts -> caller sees the payload.
  3. Caller resumes with "yes" -> agent commits the change.
  4. Caller resumes with "no" -> agent cancels.
"""

import sys
import uuid

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from langchain_core.messages import HumanMessage
from langgraph.types import Command

# Import the compiled graph (includes SqliteSaver checkpointer)
from agent.graph import graph


def run_hitl_example():
    user_id = str(uuid.uuid4())
    thread_id = str(uuid.uuid4())

    # LangGraph uses a config dict to identify the conversation thread
    config = {"configurable": {"thread_id": thread_id}}

    initial_state = {
        "messages": [
            HumanMessage(
                content="Please update my profile: set my target_role to 'Backend Engineer' "
                        "and my skills to ['Python', 'FastAPI', 'PostgreSQL']."
            )
        ],
        "user_id": user_id,
        "user_query": "update profile",
        "hops": 0,
        "pending_action": None,
        "hitl_confirmed": None,
    }

    print("=" * 60)
    print("Step 1 — Invoking the graph (first turn)")
    print("=" * 60)

    # The graph will run until write_db_agent hits interrupt()
    result = graph.invoke(initial_state, config)

    # Inspect the interrupt payload
    # LangGraph surfaces interrupts via graph.get_state(config).tasks
    state_snapshot = graph.get_state(config)
    pending_interrupts = state_snapshot.tasks

    if pending_interrupts:
        # Extract the interrupt value from the first interrupted task
        interrupt_value = pending_interrupts[0].interrupts[0].value
        print("\n--- HITL Interrupt triggered ---")
        print(interrupt_value["message"])
        print()

        # ---- Simulate user saying YES ----
        print("=" * 60)
        print("Step 2a — User confirms: YES")
        print("=" * 60)
        result_yes = graph.invoke(Command(resume="yes"), config)
        last_msg = result_yes["messages"][-1]
        print("Agent response:", last_msg.content)

    else:
        print("No interrupt triggered — agent responded directly:")
        print(result["messages"][-1].content)

    # ---- Now try the cancellation path ----
    print()
    print("=" * 60)
    print("Step 3 — New turn: user asks to save a job, then says NO")
    print("=" * 60)

    thread_id_2 = str(uuid.uuid4())
    config2 = {"configurable": {"thread_id": thread_id_2}}
    fake_job_id = str(uuid.uuid4())

    state2 = {
        "messages": [
            HumanMessage(content=f"Save job {fake_job_id} for me.")
        ],
        "user_id": user_id,
        "user_query": "save job",
        "hops": 0,
        "pending_action": None,
        "hitl_confirmed": None,
    }

    graph.invoke(state2, config2)
    state_snapshot_2 = graph.get_state(config2)

    if state_snapshot_2.tasks:
        interrupt_value_2 = state_snapshot_2.tasks[0].interrupts[0].value
        print("\n--- HITL Interrupt triggered ---")
        print(interrupt_value_2["message"])
        print()

        result_no = graph.invoke(Command(resume="no"), config2)
        print("Agent response:", result_no["messages"][-1].content)
    else:
        print("No interrupt triggered.")


if __name__ == "__main__":
    run_hitl_example()
