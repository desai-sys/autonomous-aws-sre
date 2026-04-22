"""
Autonomous CloudOps Command Center — Streamlit Frontend.
"""

import time
import uuid
import streamlit as st
from src.agents.orchestrator import MasterOrchestrator
from src.models.query import Query
from src.services.dynamo_service import DynamoDBService

st.set_page_config(page_title="CloudOps Command Center", layout="wide", page_icon="🛡️")

st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;600&display=swap');

  html, body, [class*="css"] {
    font-family: 'Fira Code', 'Courier New', monospace !important;
    background-color: #0e1117 !important;
    color: #c9d1d9 !important;
  }

  .stChatInputContainer textarea {
    background-color: #161b22 !important;
    color: #39ff14 !important;
    border: 1px solid #39ff14 !important;
    border-radius: 6px !important;
    box-shadow: 0 0 8px #39ff1455 !important;
    font-family: 'Fira Code', monospace !important;
  }

  .stChatMessage {
    background-color: #161b22 !important;
    border: 1px solid #21262d !important;
    border-radius: 8px !important;
    padding: 12px !important;
  }

  .stMetric {
    background-color: #161b22 !important;
    border: 1px solid #30363d !important;
    border-radius: 8px !important;
    padding: 12px !important;
    box-shadow: 0 0 6px #58a6ff33 !important;
  }

  .stMetric label { color: #58a6ff !important; }
  .stMetric [data-testid="stMetricValue"] { color: #39ff14 !important; font-size: 1.4rem !important; }
  .stMetric [data-testid="stMetricDelta"] { color: #3fb950 !important; }

  .hitl-warning {
    border: 2px solid #ff6b35 !important;
    border-radius: 8px !important;
    padding: 14px !important;
    background-color: #1a0f00 !important;
    color: #ff9a5c !important;
    animation: pulse-border 1.5s infinite;
    font-family: 'Fira Code', monospace !important;
  }

  @keyframes pulse-border {
    0%   { box-shadow: 0 0 6px #ff6b35; }
    50%  { box-shadow: 0 0 18px #ff6b35, 0 0 30px #ff6b3566; }
    100% { box-shadow: 0 0 6px #ff6b35; }
  }

  h1, h2, h3 { color: #58a6ff !important; }
  .stButton button {
    background-color: #21262d !important;
    color: #39ff14 !important;
    border: 1px solid #39ff14 !important;
    border-radius: 6px !important;
  }
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def get_orchestrator():
    return MasterOrchestrator()

@st.cache_resource
def get_dynamo():
    return DynamoDBService()


orchestrator = get_orchestrator()
dynamo = get_dynamo()

# ---------------------------------------------------------------------------
# Live System Metrics Dashboard
# ---------------------------------------------------------------------------
st.title("🛡️ CloudOps Command Center")

col1, col2, col3 = st.columns(3)
col1.metric("API Latency", "42 ms", "-5 ms")
col2.metric("Active Nodes", "24", "+2")
col3.metric("Security Status", "SECURE", "✓ All Clear")

st.divider()

# ---------------------------------------------------------------------------
# Chat session state
# ---------------------------------------------------------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg.get("hitl"):
            st.markdown(f'<div class="hitl-warning">⚠️ CONFIRMATION REQUIRED<br><br>{msg["content"]}</div>', unsafe_allow_html=True)
        else:
            st.markdown(msg["content"])

# ---------------------------------------------------------------------------
# Input and response
# ---------------------------------------------------------------------------
user_input = st.chat_input("Enter alert or query... (e.g. 'i-0abc123 SSH is down')")

if user_input:
    with st.chat_message("user"):
        st.markdown(user_input)
    st.session_state.messages.append({"role": "user", "content": user_input})

    prior = st.session_state.messages[:-1]
    recent = prior[-4:] if len(prior) > 4 else prior
    formatted_history = [
        f"{'User' if m['role'] == 'user' else 'Assistant'}: {m['content']}"
        for m in recent
    ]

    query = Query(text=user_input, customer_id="demo-operator-00000000000000000000")
    result = orchestrator.route_query(query, history=formatted_history or None)

    tag = result.resolution_type.upper()
    response_text = f"[{tag}]\n\n{result.text}"
    is_hitl = "[HITL]" in result.text

    # Auto-create DynamoDB ticket when escalated so SRE portal picks it up
    if result.escalate:
        ticket_id = str(uuid.uuid4())[:8]
        dynamo.create_ticket(
            ticket_id=ticket_id,
            query_text=user_input,
            category="Escalated",
            urgency="high",
            status="escalated"
        )
        response_text += f"\n\n🎫 Ticket `{ticket_id}` created — visible in the SRE Portal."

    # Streaming typing effect
    def stream_response(text):
        for char in text:
            yield char
            time.sleep(0.008)

    with st.chat_message("assistant"):
        if is_hitl:
            st.markdown(f'<div class="hitl-warning">⚠️ CONFIRMATION REQUIRED<br><br>{result.text}</div>', unsafe_allow_html=True)
        else:
            st.write_stream(stream_response(response_text))

    st.session_state.messages.append({
        "role": "assistant",
        "content": response_text,
        "hitl": is_hitl
    })
