from langchain.agents import create_agent
from langchain_core.messages import AIMessage
from langgraph.types import Command

from agent.tools.db_tools import get_job_by_id, get_user_profile_by_id
from app.integrations.llm.llm import model
from agent.state import AgentState

ANALYSIS_PROMPT = """
"""

analysis_agent = create_agent(
    model,
    tools=[get_job_by_id, get_user_profile_by_id],
    system_prompt=ANALYSIS_PROMPT,
)

def analysis_node(state: AgentState, config) -> Command:
    try:
        result = analysis_agent.invoke({"messages": state["messages"]}, config)
        last = result["messages"][-1]
        
        content = last.content[-1].text

        # finish_reason = last.response_metadata.get("finish_reason", None)
        # model_name = last.response_metadata.get("model_name", None)
        # model_provider = last.response_metadata.get("model_provider", None)

        # input_tokens = last.usage_metadata.get("input_tokens", 0)
        # output_tokens = last.usage_metadata.get("output_tokens", 0)
        # total_tokens = last.usage_metadata.get("total_tokens", 0)
        # output_token_details = last.usage_metadata.get("output_token_details", {})
        
        return Command(
            goto="supervisor",
            update={
                "messages": [AIMessage(content=content, name="analysis")],
            },
        )
    except Exception as e:
        return Command(goto="supervisor", update={"error": f"analysis: {e}"})