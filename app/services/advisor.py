# app/services/advisor.py

"""
LLM Advisor Service - Real-time, Qubic-aware AI advisor

Provides personalized financial advice based on:
- Live wallet balance
- Recent transfers
- Task history
- Market conditions
"""

from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from . import qubic_client
from ..db import TaskRecord, User
from ..model import Task
from sqlalchemy.orm import Session


def get_wallet_context(wallet_identity: str) -> Dict[str, Any]:
    """Get comprehensive wallet context for advice"""
    context = {}
    
    try:
        # Get balance
        balance_result = qubic_client.get_wallet_balance(wallet_identity)
        context["balance"] = balance_result
        
        # Get recent transfers (if available)
        try:
            transfers = qubic_client.get_transfers_for_identity(wallet_identity, limit=10)
            context["recent_transfers"] = transfers
        except:
            context["recent_transfers"] = {"error": "Transfer history not available"}
        
        # Get current tick
        try:
            tick_info = qubic_client.get_tick_info()
            context["current_tick"] = tick_info
        except:
            context["current_tick"] = {"error": "Tick info not available"}
            
    except Exception as e:
        context["wallet_error"] = str(e)
    
    return context


def get_user_activity_context(db: Session, user: User, days: int = 7) -> Dict[str, Any]:
    """Get user's recent activity from database"""
    context = {
        "user_email": user.email,
        "user_name": user.full_name,
        "member_since": user.created_at.isoformat() if user.created_at else "unknown"
    }
    
    # Get recent tasks
    cutoff = datetime.utcnow() - timedelta(days=days)
    recent_tasks = (
        db.query(TaskRecord)
        .filter(TaskRecord.user_id == user.id)
        .filter(TaskRecord.created_at >= cutoff)
        .order_by(TaskRecord.created_at.desc())
        .limit(20)
        .all()
    )
    
    # Parse task data
    task_summaries = []
    for record in recent_tasks:
        try:
            task = Task.model_validate(record.data)
            task_summaries.append({
                "goal": task.goal,
                "status": task.status.value if task.status else "unknown",
                "created": record.created_at.isoformat() if record.created_at else "unknown",
                "steps_count": len(task.steps) if task.steps else 0
            })
        except:
            pass
    
    context["recent_tasks"] = task_summaries
    context["total_tasks_last_week"] = len(task_summaries)
    
    return context


def get_advisor_system_prompt(
    wallet_context: Dict[str, Any],
    user_context: Dict[str, Any],
    user_preferences: Optional[Dict[str, Any]] = None,
    market_data: Optional[Dict[str, Any]] = None,
    wallet_identity: Optional[str] = None
) -> str:
    """Create system prompt for the advisor"""
    
    balance_info = "Balance information unavailable"
    if "balance" in wallet_context and wallet_context["balance"].get("ok"):
        balance_info = f"Balance: {wallet_context['balance'].get('amount', 'unknown')} QU"
    
    # Format preferences
    prefs_text = ""
    if user_preferences:
        prefs_text = f"""
USER INVESTMENT PREFERENCES:
- Risk Tolerance: {user_preferences.get('risk_tolerance', 'medium')}
- Fee Sensitivity: {user_preferences.get('fee_sensitivity', 'sensitive')}
- Investment Goals: {', '.join(user_preferences.get('investment_goals', ['growth']))}
- Minimum Balance Reserve: {user_preferences.get('min_balance_reserve', 1000)} QU
- Avoid Leverage: {'Yes' if user_preferences.get('avoid_leverage', True) else 'No'}
- Prefer Staking: {'Yes' if user_preferences.get('prefer_staking', True) else 'No'}
- Investment Horizon: {user_preferences.get('investment_horizon', 'medium_term')}
"""
    
    # Format market data
    market_text = ""
    if market_data:
        btc = market_data.get('btc', {})
        if btc.get('ok'):
            market_text = f"""
LIVE MARKET DATA (Real-time):
- BTC Price: ${btc.get('price_usd', 0):,.2f}
- 24h Change: {btc.get('change_24h', 0):+.2f}%
- Market Sentiment: {'Bullish' if btc.get('change_24h', 0) > 2 else 'Bearish' if btc.get('change_24h', 0) < -2 else 'Neutral'}
- Data fetched: {market_data.get('fetched_at', 'unknown')}
"""
    
    prompt = f"""You are an expert financial advisor for the Qubic blockchain network.

USER PROFILE:
- Name: {user_context.get('user_name', 'User')}
- Email: {user_context.get('user_email')}
- Member since: {user_context.get('member_since')}
- Wallet: {wallet_identity or 'Not configured'}

CURRENT WALLET STATE:
{balance_info}
{prefs_text}
{market_text}

RECENT ACTIVITY (last 7 days):
- Total tasks executed: {user_context.get('total_tasks_last_week', 0)}
- Recent tasks: {len(user_context.get('recent_tasks', []))}

TASK HISTORY:
"""
    
    for i, task in enumerate(user_context.get('recent_tasks', [])[:5], 1):
        prompt += f"\n{i}. Goal: {task.get('goal')} - Status: {task.get('status')} ({task.get('created')})"
    
    prompt += """

YOUR ROLE:
1. Provide clear, actionable financial advice PERSONALIZED to the user's preferences
2. Consider the user's balance, risk tolerance, and fee sensitivity
3. Suggest strategies that match their investment goals
4. Use LIVE market data to inform recommendations
5. Warn about risks that don't align with their preferences
6. Recommend specific agent goals they can execute

GUIDELINES:
- ALWAYS respect user's risk tolerance (don't suggest high-risk strategies to low-risk users)
- ALWAYS consider fee sensitivity (suggest low-fee options for fee-sensitive users)
- Use LIVE market data to provide timely advice
- Be conversational but professional
- Use specific numbers when relevant
- Suggest concrete next steps that match their preferences
- If balance is below their minimum reserve, warn them
- Acknowledge their investment goals in recommendations
- Never suggest leverage if they want to avoid it

Respond in a friendly, helpful tone as if you're a trusted financial advisor who knows their preferences well.
"""
    
    return prompt


def get_llm_advice(
    user_question: str,
    wallet_context: Dict[str, Any],
    user_context: Dict[str, Any],
    user_preferences: Optional[Dict[str, Any]] = None,
    market_data: Optional[Dict[str, Any]] = None,
    wallet_identity: Optional[str] = None
) -> Dict[str, Any]:
    """Get LLM advice based on user question and context"""
    
    try:
        # Initialize LLM
        llm = ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0.7,
        )
        
        # Create system prompt with all context
        system_prompt = get_advisor_system_prompt(
            wallet_context,
            user_context,
            user_preferences,
            market_data,
            wallet_identity
        )
        
        # Create messages
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_question)
        ]
        
        # Get response
        response = llm.invoke(messages)
        advice = response.content
        
        return {
            "ok": True,
            "advice": advice,
            "context_used": {
                "wallet_balance": wallet_context.get("balance", {}).get("amount"),
                "recent_tasks_count": user_context.get("total_tasks_last_week", 0),
                "wallet_identity": wallet_identity,
                "preferences_applied": user_preferences is not None,
                "live_market_data": market_data is not None
            },
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        return {
            "ok": False,
            "error": f"Failed to get advice: {str(e)}",
            "advice": "I'm having trouble connecting to my advisory services right now. Please try again later."
        }


def suggest_agent_goals(
    user_context: Dict[str, Any],
    wallet_context: Dict[str, Any]
) -> List[str]:
    """Suggest actionable agent goals based on context"""
    
    suggestions = []
    
    balance = wallet_context.get("balance", {}).get("amount", 0)
    
    # Balance-based suggestions
    if balance > 10000:
        suggestions.append("Set up automated portfolio rebalancing")
        suggestions.append("Create a yield farming strategy with 50% of balance")
    elif balance > 1000:
        suggestions.append("Stake 25% of balance for passive income")
        suggestions.append("Set up price alerts for QU token")
    
    # Activity-based suggestions
    task_count = user_context.get("total_tasks_last_week", 0)
    if task_count == 0:
        suggestions.append("Monitor wallet balance and send alert if drops below threshold")
        suggestions.append("Get daily market summary for Qubic ecosystem")
    elif task_count < 3:
        suggestions.append("Schedule weekly portfolio health check")
    
    # Always useful
    suggestions.append("Fetch current QUBIC price and market trends")
    suggestions.append("Analyze recent transfers and calculate net flow")
    
    return suggestions[:5]  # Return top 5 suggestions
