import json
import re
from pathlib import Path
from typing import List, Dict, Any

import streamlit as st

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

BASE_DIR = Path(__file__).parent
PLAYBOOK_PATH = BASE_DIR / "fraud_playbook.md"
SAMPLE_EVENTS_PATH = BASE_DIR / "sample_events.json"


def load_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def chunk_text(text: str, chunk_size: int = 700) -> List[str]:
    text = re.sub(r"\n{3,}", "\n\n", text.strip())
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start = end
    return chunks


def score_chunk(chunk: str, query: str) -> int:
    chunk_words = set(re.findall(r"\w+", chunk.lower()))
    query_words = set(re.findall(r"\w+", query.lower()))
    return sum(1 for word in query_words if word in chunk_words)


def retrieve_context(playbook_text: str, transaction_json: str, top_k: int = 3) -> str:
    chunks = chunk_text(playbook_text)
    scored = sorted(((score_chunk(chunk, transaction_json), chunk) for chunk in chunks), key=lambda x: x[0], reverse=True)
    top_chunks = [chunk for score, chunk in scored[:top_k] if score > 0]
    if not top_chunks:
        top_chunks = chunks[:2]
    return "\n\n---\n\n".join(top_chunks)


def build_prompt(retrieved_context: str, transaction_json: str) -> str:
    return f"""You are an AI fraud analyst assistant.

Your task is to analyze the transaction data and return:
1. risk_level
2. risk_score from 0 to 100
3. top_factors as a list
4. explanation in 2-4 sentences
5. recommended_action

Rules:
- Use the fraud policy context if relevant.
- Be concise, structured, and business-friendly.
- Do not invent fields not grounded in the input.
- Return valid JSON only.

Fraud policy context:
{retrieved_context}

Transaction data:
{transaction_json}
""".strip()


def call_openai(prompt: str, api_key: str, model: str = "gpt-4.1-mini") -> Dict[str, Any]:
    if OpenAI is None:
        raise RuntimeError("openai package is not installed. Please run: pip install -r requirements.txt")
    client = OpenAI(api_key=api_key)
    response = client.responses.create(model=model, input=prompt)
    output_text = response.output_text
    try:
        return json.loads(output_text)
    except json.JSONDecodeError:
        cleaned = output_text.strip().removeprefix("```json").removesuffix("```").strip()
        return json.loads(cleaned)


def fallback_local_reasoning(transaction: Dict[str, Any]) -> Dict[str, Any]:
    score = 0
    top_factors = []

    amount = float(transaction.get("amount", 0) or 0)
    device_age_days = int(transaction.get("device_age_days", 999) or 999)
    email_age_days = int(transaction.get("email_age_days", 999) or 999)
    failed_login_count_24h = int(transaction.get("failed_login_count_24h", 0) or 0)
    ip_risk = str(transaction.get("ip_risk", "")).lower()
    payment_method = str(transaction.get("payment_method", "")).lower()

    if amount >= 1500:
        score += 20
        top_factors.append("High transaction amount")
    if device_age_days <= 3:
        score += 20
        top_factors.append("New device")
    if email_age_days <= 7:
        score += 15
        top_factors.append("Recently created email")
    if failed_login_count_24h >= 5:
        score += 20
        top_factors.append("Multiple failed logins")
    if ip_risk == "high":
        score += 20
        top_factors.append("High-risk IP")
    if payment_method in {"new_card", "gift_card", "crypto"}:
        score += 10
        top_factors.append("Risky or new payment method")

    score = min(score, 100)
    if score >= 75:
        risk_level = "High"
        action = "Step-up verification or manual review"
    elif score >= 45:
        risk_level = "Medium"
        action = "Additional checks recommended"
    else:
        risk_level = "Low"
        action = "Approve with standard monitoring"

    explanation = (
        "This transaction shows a combination of behavioral and account signals that may "
        "indicate fraud risk. The strongest drivers are listed in the top risk factors."
    )

    return {
        "risk_level": risk_level,
        "risk_score": score,
        "top_factors": top_factors[:5],
        "explanation": explanation,
        "recommended_action": action,
    }


st.set_page_config(page_title="Fraud Explanation Assistant", page_icon="🛡️", layout="wide")
st.title("🛡️ Fraud Explanation Assistant")
st.caption("A lightweight GenAI demo using structured prompting + simple retrieval to simulate fraud decision workflows.")

with st.sidebar:
    st.header("Configuration")
    mode = st.radio("Mode", ["LLM API", "Local fallback"], index=1)
    api_key = st.text_input("OpenAI API Key", type="password", help="Only needed for LLM API mode.")
    model_name = st.text_input("Model", value="gpt-4.1-mini")
    st.markdown("---")
    st.subheader("Sample event")
    samples = json.loads(load_text(SAMPLE_EVENTS_PATH))
    sample_names = list(samples.keys())
    selected_sample = st.selectbox("Load a sample", sample_names)

sample_event = samples[selected_sample]
default_json = json.dumps(sample_event, indent=2)

col1, col2 = st.columns([1.1, 1])

with col1:
    st.subheader("Transaction / Event Input")
    transaction_text = st.text_area("Paste JSON input", value=default_json, height=360)
    analyze = st.button("Analyze transaction", type="primary")

with col2:
    st.subheader("Retrieved policy context")
    playbook_text = load_text(PLAYBOOK_PATH)
    retrieved_context = retrieve_context(playbook_text, transaction_text)
    st.code(retrieved_context, language="markdown")

if analyze:
    try:
        transaction_dict = json.loads(transaction_text)
    except json.JSONDecodeError as e:
        st.error(f"Invalid JSON: {e}")
        st.stop()

    with st.spinner("Analyzing..."):
        if mode == "LLM API":
            if not api_key:
                st.error("Please enter your OpenAI API key or switch to Local fallback mode.")
                st.stop()
            prompt = build_prompt(retrieved_context, transaction_text)
            try:
                result = call_openai(prompt, api_key=api_key, model=model_name)
            except Exception as e:
                st.error(f"LLM call failed: {e}")
                st.stop()
        else:
            result = fallback_local_reasoning(transaction_dict)

    st.markdown("## Analysis Result")
    c1, c2 = st.columns(2)
    with c1:
        st.metric("Risk level", result.get("risk_level", "N/A"))
    with c2:
        st.metric("Risk score", result.get("risk_score", "N/A"))

    st.markdown("### Top risk factors")
    for factor in result.get("top_factors", []):
        st.write(f"- {factor}")

    st.markdown("### Explanation")
    st.write(result.get("explanation", ""))

    st.markdown("### Recommended action")
    st.write(result.get("recommended_action", ""))

    st.markdown("### Raw JSON output")
    st.json(result)

st.markdown("---")
st.markdown("""For collaborations, opportunities, or a quick chat, feel free to reach out at yufwan18@gmail.com
 — I’d love to connect!
""")
