import operator
import warnings
from pydantic import BaseModel, Field
from typing import List, Annotated, TypedDict, cast, Dict, Any

from langgraph.graph import MessagesState
from langgraph.types import Send, interrupt
from langchain_core.tools import tool, BaseTool
from langchain.chat_models import init_chat_model
from langgraph.graph import START, END, StateGraph
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.rate_limiters import InMemoryRateLimiter
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage, ToolMessage

from deep_research.multi_agent.prompts import SUPERVISOR_INSTRUCTIONS
from deep_research.multi_agent.configuration import MultiAgentConfiguration, get_config_value



rate_limiter = InMemoryRateLimiter(
    requests_per_second=0.05,  # <-- Can only make a request once every 20 seconds!!
    check_every_n_seconds=0.1,  # Wake up every 100 ms to check whether allowed to make a request,
    max_bucket_size=10,  # Controls the maximum burst size.
)

## Tools factory - will be initialized based on configuration
def get_web_search_tool(config: RunnableConfig):
    """Get the appropriate search tool based on configuration"""
    # Local import to avoid circular dependency
    from deep_research.utils import tavily_search, duckduckgo_search
    
    configurable = MultiAgentConfiguration.from_runnable_config(config)
    search_api = get_config_value(configurable.search_api)

    # Return None if no search tool is requested
    if search_api.lower() == "none":
        return None

    # TODO: Configure other search functions as tools
    if search_api.lower() == "tavily":
        search_tool = tavily_search
    elif search_api.lower() == "duckduckgo":
        search_tool = duckduckgo_search
    else:
        raise NotImplementedError(
            f"The web-search API '{search_api}' is not yet supported in the multi-agent implementation. "
            f"Currently, only Tavily/DuckDuckGo/None is supported. Please use the graph-based implementation in "
            f"src/open_deep_research/graph.py for other search APIs, or set search_api to 'tavily', 'duckduckgo', or 'none'."
        )

    tool_metadata = {**(search_tool.metadata or {}), "type": "web-search"}
    search_tool.metadata = tool_metadata
    return search_tool

class Section(BaseModel):
    """Section of the report."""
    name: str = Field(
        description="Name for this section of the report.",
    )
    description: str = Field(
        description="Research scope for this section of the report.",
    )
    content: str = Field(
        description="The content of the section.",
        default=""
    )

class Sections(BaseModel):
    """List of section topics to be researched for the report."""
    section_topics: List[str] 

class Introduction(BaseModel):
    """Introduction to the report."""
    name: str = Field(
        description="Name for the report.",
    )
    content: str = Field(
        description="The content of the introduction, giving an overview of the report."
    )

class Conclusion(BaseModel):
    """Conclusion to the report."""
    name: str = Field(
        description="Name for the conclusion of the report.",
    )
    content: str = Field(
        description="The content of the conclusion, summarizing the report."
    )

class Question(BaseModel):
    """Ask a follow-up question to clarify the report scope."""
    question: str = Field(
        description="A specific question to ask the user to clarify the scope, focus, or requirements of the report."
    )

# No-op tool to indicate that the research is complete
class FinishResearch(BaseModel):
    """Finish the research."""

# No-op tool to indicate that the report writing is complete
class FinishReport(BaseModel):
    """Finish the report."""

## State
class ReportStateOutput(MessagesState):
    final_report: str # Final report
    # for evaluation purposes only
    # this is included only if configurable.include_source_str is True
    source_str: str # String of formatted source content from web search

class ReportState(MessagesState):
    main_topic: str | None = None # The main topic of the report
    is_topic_stale: bool = False # Whether the topic is stale and needs to be updated
    question_to_user: str | None = None # The question to ask the user
    sections: list[str] # List of report sections 
    completed_sections: Annotated[list[Section], operator.add] # Send() API key
    intro_content: str = "" # Temporary storage for introduction content
    final_report: str = "" # Final complete report
    # for evaluation purposes only
    # this is included only if configurable.include_source_str is True
    source_str: Annotated[str, operator.add] # String of formatted source content from web search

class SectionState(MessagesState):
    section_topic: str  # Report section topic to be researched
    # for evaluation purposes only
    # this is included only if configurable.include_source_str is True
    source_str: str # String of formatted source content from web search

class SectionOutputState(TypedDict):
    completed_sections: list[Section] # Final key we duplicate in outer state for Send() API
    # for evaluation purposes only
    # this is included only if configurable.include_source_str is True
    source_str: str # String of formatted source content from web search


def is_report_complete(state: ReportState) -> bool:
    """Check if the final report contains all components: intro, body sections, and conclusion"""
    final_report = state.get("final_report", "")
    completed_sections = state.get("completed_sections", [])
    
    if not final_report or not completed_sections:
        return False
    
    # If final_report is set, it should be complete (since we only set it when complete)
    # But let's also verify it contains the body sections as a safety check
    for section in completed_sections:
        if section.content not in final_report:
            return False
    
    return True

async def _load_mcp_tools(
    config: RunnableConfig,
    existing_tool_names: set[str],
) -> list[BaseTool]:
    configurable = MultiAgentConfiguration.from_runnable_config(config)
    if not configurable.mcp_server_config:
        return []

    mcp_server_config = configurable.mcp_server_config
    client = MultiServerMCPClient(mcp_server_config)
    mcp_tools = await client.get_tools()
    filtered_mcp_tools: list[BaseTool] = []
    for tool in mcp_tools:
        # TODO: this will likely be hard to manage
        # on a remote server that's not controlled by the developer
        # best solution here is allowing tool name prefixes in MultiServerMCPClient
        if tool.name in existing_tool_names:
            warnings.warn(
                f"Trying to add MCP tool with a name {tool.name} that is already in use - this tool will be ignored."
            )
            continue

        if configurable.mcp_tools_to_include and tool.name not in configurable.mcp_tools_to_include:
            continue

        filtered_mcp_tools.append(tool)

    return filtered_mcp_tools


# Tool lists will be built dynamically based on configuration
async def get_supervisor_tools(config: RunnableConfig) -> list[BaseTool]:
    """Get supervisor tools based on configuration"""
    configurable = MultiAgentConfiguration.from_runnable_config(config)
    search_tool = get_web_search_tool(config)
    tools = [tool(Sections), tool(Introduction), tool(Conclusion), tool(FinishReport)]
    if configurable.ask_for_clarification:
        tools.append(tool(Question))
    if search_tool is not None:
        tools.append(search_tool) 
    existing_tool_names = {cast(BaseTool, tool).name for tool in tools}
    mcp_tools = await _load_mcp_tools(config, existing_tool_names)
    tools.extend(mcp_tools)
    return tools


async def get_research_tools(config: RunnableConfig) -> list[BaseTool]:
    """Get research tools based on configuration"""
    configurable = MultiAgentConfiguration.from_runnable_config(config)
    tools = [tool(Section), tool(FinishResearch)]
    
    # Add agentic RAG tool if enabled
    if configurable.agentic_rag_tool_enabled:
        # Local import to avoid circular dependency
        from deep_research.tools.agentic_rag_tool import get_agentic_rag_tool
        agentic_rag = get_agentic_rag_tool(configurable.agentic_rag_config)
        tools.append(agentic_rag)
    
    # Add web search tools if enabled
    if configurable.web_search_enabled:
        search_tool = get_web_search_tool(config)
        if search_tool is not None:
            tools.append(search_tool)
    
    existing_tool_names = {cast(BaseTool, tool).name for tool in tools}
    mcp_tools = await _load_mcp_tools(config, existing_tool_names)
    tools.extend(mcp_tools)
    return tools


async def supervisor(state: ReportState, config: RunnableConfig):
    """LLM decides whether to call a tool or not"""
    # Local imports to avoid circular dependency
    from deep_research.utils import get_today_str, extract_topic_llm

    # Messages
    messages = state["messages"]

    # Get configuration
    configurable = MultiAgentConfiguration.from_runnable_config(config)
    supervisor_model = get_config_value(configurable.supervisor_model)

    # Extract the main topic of the report if it is stale or not set
    if state.get("is_topic_stale"):
        main_topic = await extract_topic_llm(tuple(messages), configurable.topic_extractor_model)
    elif state.get("main_topic") is None:
        main_topic = messages[0].content
    else:
        main_topic = state.get("main_topic")
    

    supervisor_tools = await get_supervisor_tools(config)

    # Initialize the model
    llm = init_chat_model(model=supervisor_model)

    # Check if report is complete and determine tool choice
    if is_report_complete(state):
        # Report is complete - force FinishReport tool
        allowed_tools = [tool(FinishReport)]
        tool_choice = "FinishReport"
        print("📄 State: Report complete → Forcing FinishReport tool")
    elif state.get("intro_content") and not is_report_complete(state):
        # Introduction exists but report not complete - force Conclusion tool
        allowed_tools = [tool(Conclusion)]
        tool_choice = "Conclusion"
        print("📄 State: Introduction complete → Forcing Conclusion tool")
    elif state.get("completed_sections") and not state.get("intro_content"):
        # Research complete but no introduction - force Introduction tool
        allowed_tools = [tool(Introduction)]
        tool_choice = "Introduction"
        print("📄 State: Research complete → Forcing Introduction tool")
    else:
        # Normal flow - allow all tools
        allowed_tools = supervisor_tools
        tool_choice = "any"
        print("🔄 State: Normal flow → Allowing all tools")

    # Configure LLM with determined tools and choice
    llm_with_tools = llm.bind_tools(
        allowed_tools,
        parallel_tool_calls=True,
        tool_choice=tool_choice
    )

    # Create system message with current context
    system_message = SUPERVISOR_INSTRUCTIONS.format(
        main_topic=main_topic,
        ask_for_clarification=configurable.ask_for_clarification,
        today=get_today_str(),
    )

    if configurable.mcp_prompt:
        system_message += f"\n\n{configurable.mcp_prompt}"

    # Invoke
    return {
        "messages": [
            await llm_with_tools.ainvoke(
                [SystemMessage(content=system_message)]
                + messages
            )
        ],
        "main_topic": main_topic,
        "is_topic_stale": False,
    }


def human_in_the_loop_node(state: ReportState):
    question = state.get("question_to_user")
    if not question:
        # Defensive: nothing to clarify, just continue
        return {}
    
    user_answer = interrupt(question)
    
    messages = state.get("messages", [])
    if not (messages and messages[-1].content == user_answer):
        messages.append(HumanMessage(content=user_answer))

    return {
        "messages": messages,
        "is_topic_stale": True,
        "question_to_user": None,
    }


async def supervisor_tools(state: ReportState, config: RunnableConfig):
    """Performs the tool call and sends to the research agent or HIL node via state update only."""
    configurable = MultiAgentConfiguration.from_runnable_config(config)

    # Initialize a dictionary to hold the updates
    updates: Dict[str, Any] = {}
    
    messages = state["messages"]
    sections = []
    intro_content = None
    conclusion_content = None
    source_str = ""

    # Get tools based on configuration
    supervisor_tool_list = await get_supervisor_tools(config)
    supervisor_tools_by_name = {tool.name: tool for tool in supervisor_tool_list}
    search_tool_names = {
        tool.name
        for tool in supervisor_tool_list
        if tool.metadata is not None and tool.metadata.get("type") == "web-search"
    }

    # First process all tool calls to ensure we respond to each one (required for OpenAI)
    for tool_call in state["messages"][-1].tool_calls:
        tool = supervisor_tools_by_name[tool_call["name"]]
        try:
            observation = await tool.ainvoke(tool_call["args"], config)
        except NotImplementedError:
            observation = tool.invoke(tool_call["args"], config)

        messages.append(ToolMessage(content=str(observation), name=tool_call["name"], tool_call_id=tool_call["id"]))
        
        if tool_call["name"] == "Question":
            question_obj = cast(Question, observation)
            messages.append(AIMessage(content=question_obj.question))
            updates["question_to_user"] = question_obj.question

        elif tool_call["name"] == "Sections":
            sections = cast(Sections, observation).section_topics
        
        elif tool_call["name"] == "Introduction":
            observation = cast(Introduction, observation)
            if not observation.content.startswith("# "):
                intro_content = f"# {observation.name}\n\n{observation.content}"
            else:
                intro_content = observation.content
        
        elif tool_call["name"] == "Conclusion":
            observation = cast(Conclusion, observation)
            if not observation.content.startswith("## "):
                conclusion_content = f"## {observation.name}\n\n{observation.content}"
            else:
                conclusion_content = observation.content
        
        elif tool_call["name"] in search_tool_names and configurable.include_source_str:
            source_str += cast(str, observation)
    
    if sections:   # Send the sections to the research agents
        updates["sections"] = sections

    elif intro_content:
        # Introduction completed - state machine will force Conclusion tool next
        messages.append(HumanMessage(content="✅ Introduction completed successfully. The supervisor will now generate the conclusion section to complete the report."))
        # Store introduction in temporary field, don't set final_report yet
        updates["intro_content"] = intro_content
    elif conclusion_content:
        intro = state.get("intro_content", "")
        body_sections = "\n\n".join([s.content for s in state["completed_sections"]])
        complete_report = f"{intro}\n\n{body_sections}\n\n{conclusion_content}"
        messages.append(HumanMessage(content="✅ Report generation completed successfully! The report now contains introduction, body sections, and conclusion. The supervisor will now finalize the report."))
        updates["final_report"] = complete_report
    
    updates["messages"] = messages
    # if source_str:
    #     updates["source_str"] = source_str
        
    return updates


# Routing function for supervisor_tools
def supervisor_tools_should_continue(state: ReportState):
    if state.get("question_to_user"):
        print("Routing to: human_in_the_loop_node")
        return "human_in_the_loop_node"

    if state.get("sections") and not state.get("completed_sections"):
        print("Routing to: research_team")
        return [Send("research_team", {"section_topic": s}) for s in state.get("sections")]
    
    print("Routing to: supervisor")
    return "supervisor"


# Routing function for HIL node
def hil_should_continue(state: ReportState):
    if state.get("question_to_user"):
        print("Clarification needed from user - routing to HIL")
        return "human_in_the_loop_node"
    else:
        print("Routing to: supervisor (from HIL)")
        return "supervisor"

async def supervisor_should_continue(state: ReportState) -> str:
    """Decide if we should continue the loop or stop based upon whether the LLM made a tool call"""

    messages = state["messages"]
    last_message = messages[-1]
    # End if report is complete
    if not last_message.tool_calls or (len(last_message.tool_calls) == 1 and last_message.tool_calls[0]["name"] == "FinishReport"):
        return END

    return "supervisor_tools"

async def research_agent(state: SectionState, config: RunnableConfig):
    """LLM decides whether to call a tool or not"""
    # Local import to avoid circular dependency
    from deep_research.utils import get_today_str
    from deep_research.multi_agent.prompts import (
        RESEARCH_INSTRUCTIONS, 
        WEB_SEARCH_INSTRUCTIONS, 
        AGENTIC_RAG_INSTRUCTIONS,
        EXHAUSTIVE_SEARCH_INSTRUCTIONS
    )
    
    # Get configuration
    configurable = MultiAgentConfiguration.from_runnable_config(config)
    researcher_model = get_config_value(configurable.researcher_model)
    
    # Initialize the model
    llm = init_chat_model(model=researcher_model, rate_limiter=rate_limiter,)

    # Get tools and determine search instructions based on available tools
    research_tool_list = await get_research_tools(config)
    
    # Dynamic prompt selection based on enabled tools
    agentic_rag_enabled = configurable.agentic_rag_tool_enabled
    web_search_enabled = configurable.web_search_enabled
    
    if agentic_rag_enabled and web_search_enabled:
        # Both tools available - use exhaustive search instructions
        search_instructions = EXHAUSTIVE_SEARCH_INSTRUCTIONS.format(number_of_queries=configurable.number_of_queries)
    elif agentic_rag_enabled and not web_search_enabled:
        # Only agentic RAG available - use RAG-only instructions
        search_instructions = AGENTIC_RAG_INSTRUCTIONS.format(number_of_queries=configurable.number_of_queries)
    elif not agentic_rag_enabled and web_search_enabled:
        # Only web search available - use web search instructions
        search_instructions = WEB_SEARCH_INSTRUCTIONS.format(number_of_queries=configurable.number_of_queries)
    else:
        # No search tools available - fallback to basic instructions
        search_instructions = "Use available tools to research the topic."
    
    # Build system prompt with dynamic search instructions
    system_prompt = RESEARCH_INSTRUCTIONS.format(
        section_description=state.get("section_topic"),
        search_instructions=search_instructions,
        today=get_today_str(),
    )
    
    if configurable.mcp_prompt:
        system_prompt += f"\n\n{configurable.mcp_prompt}"

    # Ensure we have at least one user message (required by Anthropic)
    messages = state.get("messages", [])
    if not messages:
        messages = [HumanMessage(content=f"Please research and write the section: {state.get('section_topic')}")]

    return {
        "messages": [
            await llm.bind_tools(research_tool_list,             
                                 parallel_tool_calls=True,
                                 tool_choice="any"  # force at least one tool call
                                 ).ainvoke( [SystemMessage(content=system_prompt)]  + messages )
        ]
    }

async def research_agent_tools(state: SectionState, config: RunnableConfig):
    """Performs the tool call and route to supervisor or continue the research loop"""
    configurable = MultiAgentConfiguration.from_runnable_config(config)

    # Initialize a dictionary to hold the updates
    updates: Dict[str, Any] = {}
    
    messages = state["messages"]
    completed_section = None
    source_str = ""
    
    # Get tools based on configuration
    research_tool_list = await get_research_tools(config)
    research_tools_by_name = {tool.name: tool for tool in research_tool_list}
    search_tool_names = {
        tool.name
        for tool in research_tool_list
        if tool.metadata is not None and tool.metadata.get("type") == "web-search"
    }
    
    # Process all tool calls first
    for tool_call in state["messages"][-1].tool_calls:
        tool = research_tools_by_name[tool_call["name"]]
        try:
            observation = await tool.ainvoke(tool_call["args"], config)
        except NotImplementedError:
            observation = tool.invoke(tool_call["args"], config)


        messages.append(ToolMessage(content=str(observation), 
                                           name=tool_call["name"], 
                                           tool_call_id=tool_call["id"]))
        
        # Store the section observation if a Section tool was called
        if tool_call["name"] == "Section":
            completed_section = cast(Section, observation)

        # Store the source string if a search tool was called
        if tool_call["name"] in search_tool_names and configurable.include_source_str:
            source_str += cast(str, observation)
    
    # After processing all tools, decide what to do next
    updates["messages"] = messages
    if completed_section:
        # Write the completed section to state and return to the supervisor
        updates["completed_sections"] = [completed_section]
    if configurable.include_source_str and source_str:
        updates["source_str"] = source_str

    return updates

async def research_agent_should_continue(state: SectionState) -> str:
    """Decide if we should continue the loop or stop based upon whether the LLM made a tool call"""

    messages = state["messages"]
    last_message = messages[-1]

    if last_message.tool_calls[0]["name"] == "FinishResearch":
        # Research is done - return to supervisor
        return END
    else:
        return "research_agent_tools"
    
"""Build the multi-agent workflow"""

# Research agent workflow
research_builder = StateGraph(SectionState, output=SectionOutputState, config_schema=MultiAgentConfiguration)
research_builder.add_node("research_agent", research_agent)
research_builder.add_node("research_agent_tools", research_agent_tools)
research_builder.add_edge(START, "research_agent") 
research_builder.add_conditional_edges(
    "research_agent",
    research_agent_should_continue,
    ["research_agent_tools", END]
)
research_builder.add_edge("research_agent_tools", "research_agent")

# Supervisor workflow
supervisor_builder = StateGraph(ReportState, input=MessagesState, output=ReportStateOutput, config_schema=MultiAgentConfiguration)
supervisor_builder.add_node("supervisor", supervisor)
supervisor_builder.add_node("supervisor_tools", supervisor_tools)
supervisor_builder.add_node("research_team", research_builder.compile())
supervisor_builder.add_node("human_in_the_loop_node", human_in_the_loop_node)

# Flow of the supervisor agent
supervisor_builder.add_edge(START, "supervisor")
supervisor_builder.add_conditional_edges(
    "supervisor",
    supervisor_should_continue,
    ["supervisor_tools", END]
)
supervisor_builder.add_conditional_edges(
    "supervisor_tools",
    supervisor_tools_should_continue,
    ["human_in_the_loop_node", "research_team", "supervisor"]
)
supervisor_builder.add_conditional_edges(
    "human_in_the_loop_node",
    hil_should_continue,
    ["supervisor"]
)
supervisor_builder.add_edge("research_team", "supervisor")

# Compile the graph with a checkpointer for HIL support
checkpointer = InMemorySaver()
graph = supervisor_builder.compile(checkpointer=checkpointer)

if __name__ == "__main__":
    graph.get_graph().draw_mermaid_png(output_file_path="multi_agent_flow.png")