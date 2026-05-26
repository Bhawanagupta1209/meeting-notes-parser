import streamlit as st
from groq import Groq
import json

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Meeting Notes Parser",
    page_icon="📋",
    layout="wide",
)

# ── Custom CSS ─────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Syne:wght@400;600;700&display=swap');

html, body, [class*="css"] { font-family: 'Syne', sans-serif; }
#MainMenu, footer, header { visibility: hidden; }

.stApp { background: #0d0f14; color: #e8e6e0; }

.hero-title {
    font-family: 'Syne', sans-serif;
    font-size: 2.4rem; font-weight: 700;
    color: #f0ede6; letter-spacing: -0.5px;
    line-height: 1.2; margin-bottom: 0.2rem;
}
.hero-sub { font-size: 1rem; color: #6b7280; margin-bottom: 2rem; }
.badge {
    display: inline-block;
    background: #1a2a1a; color: #4ade80;
    border: 1px solid #166534; border-radius: 20px;
    font-size: 0.75rem; padding: 3px 12px;
    font-family: 'DM Mono', monospace;
    margin-bottom: 1.5rem; letter-spacing: 0.03em;
}
.section-label {
    font-size: 0.72rem; font-weight: 600;
    letter-spacing: 0.12em; text-transform: uppercase;
    color: #6b7280; margin-bottom: 0.5rem;
}
.metric-grid {
    display: grid; grid-template-columns: repeat(4, 1fr);
    gap: 12px; margin-bottom: 1.5rem;
}
.metric-card {
    background: #161a22; border: 1px solid #1f2937;
    border-radius: 12px; padding: 16px 18px;
}
.metric-card .val {
    font-size: 1.8rem; font-weight: 700; color: #f0ede6;
    line-height: 1; margin-bottom: 4px; font-family: 'Syne', sans-serif;
}
.metric-card .lbl {
    font-size: 0.72rem; color: #6b7280;
    text-transform: uppercase; letter-spacing: 0.08em;
}
.summary-block {
    background: #111827; border-left: 3px solid #3b82f6;
    border-radius: 0 10px 10px 0; padding: 16px 20px;
    margin-bottom: 1.5rem; font-size: 1rem;
    color: #d1d5db; line-height: 1.7;
}
.item-list { display: flex; flex-direction: column; gap: 8px; margin-bottom: 1.5rem; }
.decision-item {
    background: #161a22; border: 1px solid #1f2937;
    border-radius: 8px; padding: 12px 16px;
    font-size: 0.92rem; color: #e2e8f0;
    display: flex; align-items: flex-start; gap: 10px; line-height: 1.5;
}
.decision-dot {
    width: 7px; height: 7px; border-radius: 50%;
    background: #3b82f6; margin-top: 7px; flex-shrink: 0;
}
.action-item {
    background: #161a22; border: 1px solid #1f2937;
    border-radius: 8px; padding: 12px 16px;
    font-size: 0.92rem; color: #e2e8f0;
}
.action-task { font-weight: 500; margin-bottom: 6px; color: #f0ede6; }
.action-meta { display: flex; gap: 16px; font-size: 0.78rem; font-family: 'DM Mono', monospace; }
.action-owner { color: #a78bfa; }
.action-deadline { color: #f59e0b; }
.action-null { color: #374151; }
.pill-grid { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 1.5rem; }
.pill {
    background: #1e1b2e; border: 1px solid #312e5a;
    color: #c4b5fd; border-radius: 20px; padding: 4px 14px;
    font-size: 0.82rem; font-family: 'DM Mono', monospace;
}
.json-block {
    background: #0a0c10; border: 1px solid #1f2937;
    border-radius: 10px; padding: 20px;
    font-family: 'DM Mono', monospace; font-size: 0.8rem;
    color: #9ca3af; overflow-x: auto; white-space: pre;
    line-height: 1.8; max-height: 420px; overflow-y: auto;
}
.divider { border: none; border-top: 1px solid #1f2937; margin: 1.5rem 0; }
textarea {
    font-family: 'DM Mono', monospace !important;
    font-size: 0.82rem !important; background: #0d0f14 !important;
    color: #d1d5db !important; border: 1px solid #1f2937 !important;
    border-radius: 10px !important;
}
.stButton > button {
    background: #1d4ed8 !important; color: #fff !important;
    border: none !important; border-radius: 8px !important;
    font-family: 'Syne', sans-serif !important; font-weight: 600 !important;
    font-size: 0.95rem !important; padding: 0.6rem 2rem !important;
}
.stButton > button:hover { background: #2563eb !important; }
</style>
""", unsafe_allow_html=True)

# ── Prompts ────────────────────────────────────────────────────────────────────
SYSTEM_PROMPT = (
    "You are a meeting notes parser. "
    "You always respond with valid JSON only. "
    "No markdown, no backticks, no preamble, no explanation — pure JSON."
)

USER_PROMPT = """Convert the raw meeting notes below into a structured JSON object.

Extract these fields:
- meeting_title: short title for the meeting (string)
- date: date if mentioned (string or null)
- participants: list of attendee names with roles (array of strings)
- executive_summary: 1-2 sentence summary of key outcomes (string)
- key_decisions: list of decisions made (array of strings)
- action_items: array of objects, each with:
    - task (string): what needs to be done
    - owner (string or null): person responsible; use "Team" if shared
    - deadline (string or null): when it is due

Rules:
- Use null for any missing information
- Be concise and factual
- Return ONLY a valid JSON object, nothing else

Meeting notes:
{notes}"""

# ── Parser function ────────────────────────────────────────────────────────────
def parse_meeting_notes(notes: str, api_key: str) -> dict:
    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": USER_PROMPT.format(notes=notes.strip())},
        ],
        temperature=0.1,
        max_tokens=1024,
    )
    raw = response.choices[0].message.content.strip()
    # Strip accidental markdown fences
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    return json.loads(raw)

# ── Render helpers ─────────────────────────────────────────────────────────────
def render_results(data: dict):
    participants = data.get("participants", [])
    decisions    = data.get("key_decisions", [])
    actions      = data.get("action_items", [])
    summary      = data.get("executive_summary", "")
    title        = data.get("meeting_title", "Untitled")
    date         = data.get("date", "—")

    st.markdown(f"""
    <div class="metric-grid">
      <div class="metric-card"><div class="val">{len(participants)}</div><div class="lbl">Participants</div></div>
      <div class="metric-card"><div class="val">{len(decisions)}</div><div class="lbl">Key decisions</div></div>
      <div class="metric-card"><div class="val">{len(actions)}</div><div class="lbl">Action items</div></div>
      <div class="metric-card"><div class="val" style="font-size:1.1rem;padding-top:4px;">{date}</div><div class="lbl">Meeting date</div></div>
    </div>
    """, unsafe_allow_html=True)

    if summary:
        st.markdown(f'<div class="summary-block">{summary}</div>', unsafe_allow_html=True)

    col1, col2 = st.columns(2)

    with col1:
        st.markdown('<div class="section-label">👥 Participants</div>', unsafe_allow_html=True)
        pills = "".join(f'<span class="pill">{p}</span>' for p in participants)
        st.markdown(f'<div class="pill-grid">{pills}</div>', unsafe_allow_html=True)

        st.markdown('<div class="section-label">✅ Key decisions</div>', unsafe_allow_html=True)
        items = "".join(
            f'<div class="decision-item"><div class="decision-dot"></div>{d}</div>'
            for d in decisions
        )
        st.markdown(f'<div class="item-list">{items}</div>', unsafe_allow_html=True)

    with col2:
        st.markdown('<div class="section-label">📌 Action items</div>', unsafe_allow_html=True)
        cards = ""
        for a in actions:
            owner    = a.get("owner")
            deadline = a.get("deadline")
            owner_html    = f'<span class="action-owner">👤 {owner}</span>'    if owner    else '<span class="action-null">owner: —</span>'
            deadline_html = f'<span class="action-deadline">⏰ {deadline}</span>' if deadline else '<span class="action-null">deadline: —</span>'
            cards += f"""
            <div class="action-item">
              <div class="action-task">{a.get("task","")}</div>
              <div class="action-meta">{owner_html}{deadline_html}</div>
            </div>"""
        st.markdown(f'<div class="item-list">{cards}</div>', unsafe_allow_html=True)

    st.markdown('<hr class="divider">', unsafe_allow_html=True)
    st.markdown('<div class="section-label">{ } Raw JSON output</div>', unsafe_allow_html=True)
    pretty = json.dumps(data, indent=2)
    st.markdown(f'<div class="json-block">{pretty}</div>', unsafe_allow_html=True)

    st.download_button(
        label="⬇ Download JSON",
        data=pretty,
        file_name=f"{title.lower().replace(' ', '_')}_summary.json",
        mime="application/json",
    )

# ── Sample notes ───────────────────────────────────────────────────────────────
SAMPLE = """Product sync - Jan 30
Attendees: Arjun (PM), Priya (Eng), Rahul (Design), Sneha (QA)

Arjun: Launch date pushed to Feb 15 due to payment gateway issues
Priya: Will fix the Razorpay integration by Friday
Rahul: New onboarding screens ready, need review
Sneha: Found 3 critical bugs in checkout - shared in Slack
Arjun: Let's do daily standups until launch
Everyone agreed on Feb 15 as final deadline"""

# ── UI ─────────────────────────────────────────────────────────────────────────
st.markdown('<div class="badge">● Groq · LLaMA 3.3 70B · JSON</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-title">Meeting Notes Parser</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-sub">Paste messy notes → get clean structured JSON with decisions, action items & summaries</div>', unsafe_allow_html=True)

with st.sidebar:
    st.markdown("### ⚙️ Configuration")
    api_key = st.text_input(
        "Groq API Key",
        type="password",
        placeholder="gsk_...",
        help="Get your free key at console.groq.com",
    )
    st.caption("Free at console.groq.com — no credit card needed.")
    st.markdown("---")
    st.markdown("**How it works**")
    st.markdown("""
1. Enter your free Groq API key  
2. Paste your meeting notes  
3. Click **Parse Notes**  
4. Get structured JSON with:
   - Participants list
   - Key decisions
   - Action items + owners
   - Executive summary
   - Download button
""")
    st.markdown("---")
    st.markdown("**Model:** LLaMA 3.3 70B Versatile")
    st.markdown("**Speed:** ~200 tokens/sec on Groq")
    if st.button("Load sample notes"):
        st.session_state["notes_input"] = SAMPLE

notes = st.text_area(
    "Raw meeting notes",
    value=st.session_state.get("notes_input", SAMPLE),
    height=240,
    placeholder="Paste your meeting notes here...",
    label_visibility="collapsed",
)

parse_clicked = st.button("🔍 Parse Notes")

if parse_clicked:
    if not api_key:
        st.error("Please enter your Groq API key in the sidebar. Get one free at console.groq.com")
    elif not notes.strip():
        st.warning("Notes are empty — please paste some meeting notes first.")
    else:
        with st.spinner("Calling Groq API (LLaMA 3.3 70B)..."):
            try:
                result = parse_meeting_notes(notes, api_key)
                st.success("Parsed successfully!")
                render_results(result)
            except json.JSONDecodeError as e:
                st.error(f"JSON parsing failed: {e}")
            except Exception as e:
                if "401" in str(e) or "authentication" in str(e).lower() or "api_key" in str(e).lower():
                    st.error("Invalid API key. Check your key at console.groq.com")
                else:
                    st.error(f"Error: {e}")
