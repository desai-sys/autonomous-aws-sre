"""
SRE Resolution Portal — Human-in-the-Loop ticketing dashboard.
Used by SREs to resolve AI-escalated tickets and trigger the learning loop.
"""

import streamlit as st
from datetime import datetime
from src.services.dynamo_service import DynamoDBService
from learning_loop import sync_closed_tickets

st.set_page_config(
    page_title="SRE Resolution Portal 🛡️",
    layout="wide",
    page_icon="🛡️"
)

st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;600&display=swap');
  html, body, [class*="css"] {
    font-family: 'Fira Code', 'Courier New', monospace !important;
    background-color: #0e1117 !important;
    color: #c9d1d9 !important;
  }
  .stExpander { border: 1px solid #30363d !important; border-radius: 8px !important; }
  .stTextArea textarea {
    background-color: #161b22 !important;
    color: #c9d1d9 !important;
    border: 1px solid #30363d !important;
    font-family: 'Fira Code', monospace !important;
  }
  .stButton button {
    background-color: #21262d !important;
    color: #39ff14 !important;
    border: 1px solid #39ff14 !important;
    border-radius: 6px !important;
    font-family: 'Fira Code', monospace !important;
  }
  .stSelectbox div { background-color: #161b22 !important; }
  .urgency-critical { color: #ff4444; font-weight: bold; }
  .urgency-high     { color: #ff8c00; font-weight: bold; }
  .urgency-medium   { color: #ffd700; }
  .urgency-low      { color: #39ff14; }
  .stMetric { background-color: #161b22 !important; border: 1px solid #30363d !important;
              border-radius: 8px !important; padding: 12px !important; }
  .stMetric label { color: #58a6ff !important; }
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Mock Authentication
# ---------------------------------------------------------------------------
st.sidebar.title("🛡️ SRE Portal")
sre_user = st.sidebar.selectbox(
    "Select SRE Profile",
    ["— Select User —", "SRE-OnCall-1", "SRE-OnCall-2", "Admin"],
    key="sre_user"
)

if sre_user == "— Select User —":
    st.title("🛡️ SRE Resolution Portal")
    st.info("Please select your SRE profile from the sidebar to continue.")
    st.stop()

st.sidebar.success(f"Logged in as **{sre_user}**")
st.sidebar.markdown("---")

# ---------------------------------------------------------------------------
# Admin Controls — Learning Loop Trigger
# ---------------------------------------------------------------------------
if sre_user == "Admin":
    st.sidebar.subheader("⚙️ Admin Controls")
    if st.sidebar.button("🔄 Trigger AI Knowledge Sync", use_container_width=True):
        with st.sidebar:
            with st.spinner("Vectorizing closed tickets & updating Bedrock Knowledge Base..."):
                try:
                    sync_closed_tickets()
                    st.success("✅ AI Knowledge Base updated successfully.")
                    st.metric("Status", "Synced", "Knowledge Base updated")
                except Exception as e:
                    st.error(f"Sync failed: {str(e)}")
    st.sidebar.markdown("---")

st.sidebar.caption("Autonomous CloudOps Command Center")

# ---------------------------------------------------------------------------
# Main Dashboard
# ---------------------------------------------------------------------------
st.title("🛡️ SRE Resolution Portal")
st.caption(f"Resolving AI-escalated tickets · Logged in as {sre_user}")

dynamo = DynamoDBService()

# ---------------------------------------------------------------------------
# Metrics Header
# ---------------------------------------------------------------------------
tickets = dynamo.get_open_tickets()

critical = sum(1 for t in tickets if t.get('urgency') == 'critical')
high     = sum(1 for t in tickets if t.get('urgency') == 'high')
other    = sum(1 for t in tickets if t.get('urgency') not in ('critical', 'high'))

col1, col2, col3, col4 = st.columns(4)
col1.metric("Open Tickets", len(tickets))
col2.metric("Critical", critical, delta=None)
col3.metric("High", high, delta=None)
col4.metric("Other", other, delta=None)

st.divider()

# ---------------------------------------------------------------------------
# Open Tickets View
# ---------------------------------------------------------------------------
if not tickets:
    st.success("✅ No open or escalated tickets. All clear.")
    st.stop()

URGENCY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
tickets_sorted = sorted(tickets, key=lambda t: URGENCY_ORDER.get(t.get('urgency', 'low'), 4))

URGENCY_EMOJI = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}

st.subheader(f"📋 Open Tickets ({len(tickets)})")

for ticket in tickets_sorted:
    tid      = ticket.get('ticket_id', 'N/A')
    urgency  = ticket.get('urgency', 'low')
    category = ticket.get('category', 'General')
    query    = ticket.get('query_text', '')
    created  = ticket.get('created_at', '')[:19].replace('T', ' ') if ticket.get('created_at') else 'N/A'
    emoji    = URGENCY_EMOJI.get(urgency, '⚪')

    label = f"{emoji} [{urgency.upper()}] {tid} — {category}"

    with st.expander(label, expanded=(urgency == 'critical')):
        col_a, col_b = st.columns([2, 1])

        with col_a:
            st.markdown("**Original Query (what confused the AI):**")
            st.code(query, language=None)

        with col_b:
            st.markdown(f"**Ticket ID:** `{tid}`")
            st.markdown(f"**Category:** {category}")
            st.markdown(f"**Urgency:** {emoji} {urgency.upper()}")
            st.markdown(f"**Created:** {created}")
            st.markdown(f"**Status:** {ticket.get('status', 'open')}")

        st.markdown("---")
        resolution_key = f"resolution_{tid}"
        resolution = st.text_area(
            "📝 Provide the Resolution (This will train the AI)",
            key=resolution_key,
            height=120,
            placeholder="Describe the exact steps taken to resolve this issue. This text will be vectorized into the AI knowledge base."
        )

        close_key = f"close_{tid}"
        if st.button(f"✅ Close Ticket {tid}", key=close_key, type="primary"):
            if not resolution or not resolution.strip():
                st.error("⚠️ Resolution is required before closing. This text trains the AI — don't skip it.")
            else:
                try:
                    dynamo.table.update_item(
                        Key={'ticket_id': tid},
                        UpdateExpression='SET #s = :closed, resolution = :res, updated_at = :ts, vectorized = :false',
                        ExpressionAttributeNames={'#s': 'status'},
                        ExpressionAttributeValues={
                            ':closed': 'closed',
                            ':res': resolution.strip(),
                            ':ts': datetime.utcnow().isoformat(),
                            ':false': False
                        }
                    )
                    st.success(f"✅ Ticket {tid} closed. Resolution saved and queued for AI training.")
                    st.balloons()
                    st.rerun()
                except Exception as e:
                    st.error(f"Failed to close ticket: {str(e)}")
