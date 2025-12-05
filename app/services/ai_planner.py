# app/services/ai_planner.py

import os
import json
from typing import List, Dict, Any
from uuid import uuid4

from typing_extensions import TypedDict
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI

from ..model import Step, StepType


# ----------------------------------------------------
# 1. Define the state for LangGraph
# ----------------------------------------------------

class PlannerState(TypedDict):
    goal: str
    plan: List[Dict[str, Any]]


# ----------------------------------------------------
# 2. Configure OpenAI model
# ----------------------------------------------------

llm = ChatOpenAI(
    model="gpt-4o-mini",   # cheap and powerful
    temperature=0.1,
    api_key=os.environ.get("OPENAI_API_KEY"),
)


# ----------------------------------------------------
# 3. Planner node (calls OpenAI)
# ----------------------------------------------------

def planner_node(state: PlannerState) -> PlannerState:
    goal = state["goal"]
    
    # Import tool registry to get available tools
    from ..tools import registry
    
    # Get tool descriptions for the LLM
    tool_descriptions = registry.get_tool_descriptions()

    system_prompt = (
        "You are a planning module for an autonomous on-chain agent "
        "running on the Qubic network.\\n"
        "Your job is to take a user's goal and return a list of steps.\\n\\n"
        
        "=== AVAILABLE TOOLS ===\\n"
        f"{tool_descriptions}\\n\\n"
        
        "=== STEP TYPES ===\\n"
        "- QUBIC_ORACLE: Fetch on-chain data or oracle prices\\n"
        "- QUBIC_TX: Execute blockchain transactions\\n"
        "- AI_PLAN: Use AI reasoning for complex decisions\\n"
        "- HTTP_REQUEST: Call external APIs or webhooks\\n"
        "- LOG_ONLY: Log information without action\\n"
        "- TOOL_EXECUTION: Execute a registered tool\\n\\n"
        
        "Each step MUST follow this structure:\\n"
        "{\\n"
        '  "type": "TOOL_EXECUTION" | "QUBIC_ORACLE" | "QUBIC_TX" | "AI_PLAN" | "HTTP_REQUEST" | "LOG_ONLY",\\n'
        '  "description": "<human readable>",\\n'
        '  "params": { ... }\\n'
        "}\\n\\n"
        
        "For TOOL_EXECUTION steps, params must include:\\n"
        '  "tool_name": "<name from available tools>",\\n'
        '  "tool_params": { <parameters for that tool> }\\n\\n'
        
        "Return ONLY valid JSON in this exact format:\\n"
        '{ "steps": [ ... ] }'
    )

    user_prompt = f"Goal: {goal}\\nGenerate a valid JSON plan using available tools."

    resp = llm.invoke([
        ("system", system_prompt),
        ("user", user_prompt),
    ])

    raw = resp.content

    try:
        obj = json.loads(raw)
        steps = obj.get("steps", [])
        if not isinstance(steps, list):
            raise ValueError("steps is not a list")
    except Exception as e:
        print("❌ OpenAI JSON parse failed:", e)
        print("Raw LLM Output:", raw)
        print("⚠️ Falling back to static planner.")

        # STATIC FALLBACK → your existing plan
        steps = [
            {
                "type": "AI_PLAN",
                "description": "Derive execution plan from goal using AI",
                "params": {"goal": goal},
            },
            {
                "type": "QUBIC_ORACLE",
                "description": "Fetch relevant on-chain / oracle data",
                "params": {"goal": goal},
            },
            {
                "type": "QUBIC_TX",
                "description": "Execute Qubic transaction",
                "params": {"goal": goal},
            },
            {
                "type": "HTTP_REQUEST",
                "description": "Notify external tools",
                "params": {"goal": goal},
            },
            {
                "type": "LOG_ONLY",
                "description": "Summarize outcome",
                "params": {"goal": goal},
            },
        ]

    return {"goal": goal, "plan": steps}


# ----------------------------------------------------
# 4. Build LangGraph
# ----------------------------------------------------

builder = StateGraph(PlannerState)
builder.add_node("planner", planner_node)
builder.set_entry_point("planner")
builder.add_edge("planner", END)

planner_graph = builder.compile()


# ----------------------------------------------------
# 5. Public API functions (used by task_engine.py)
# ----------------------------------------------------

def generate_plan_from_goal(goal: str) -> List[Dict[str, Any]]:
    """
    Runs LangGraph → OpenAI → returns dict list of steps.
    """
    result: PlannerState = planner_graph.invoke({"goal": goal})
    return result["plan"]


def build_steps_from_plan(plan: List[Dict[str, Any]]) -> List[Step]:
    """
    Convert dict steps → Step Pydantic objects.
    """
    steps: List[Step] = []

    for item in plan:
        # Normalize type string
        type_str = str(item.get("type", "LOG_ONLY"))
        try:
            step_type = StepType(type_str)
        except ValueError:
            step_type = StepType.LOG_ONLY

        steps.append(
            Step(
                id=str(uuid4()),
                description=item.get("description", ""),
                type=step_type,
                params=item.get("params", {}) or {},
            )
        )

    return steps