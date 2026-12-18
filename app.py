import json
import os
import streamlit as st
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

MODEL_ID = "openai/gpt-oss-120b"

st.set_page_config(page_title="AI Quiz Generator", page_icon="🧠", layout="centered")
st.title("🧠 AI Quiz Generator")
st.caption(f"Powered by Groq (`{MODEL_ID}`)")

# --- Sidebar Configuration ---
with st.sidebar:
    st.header("Settings")
    api_key = st.text_input(
        "Groq API Key",
        value=os.getenv("GROQ_API_KEY", ""),
        type="password",
        help="Get a free API key at console.groq.com",
    )

    st.info(f"**Active Model:** `{MODEL_ID}`")

    reasoning_effort = st.selectbox(
        "Reasoning Effort",
        options=["low", "medium", "high"],
        index=1,
        help="Controls how deeply the model thinks before generating questions.",
    )

    num_questions = st.slider("Number of Questions", min_value=3, max_value=15, value=5)
    difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"], index=1)

# --- Session State Initialization ---
if "quiz_data" not in st.session_state:
    st.session_state.quiz_data = None
if "submitted" not in st.session_state:
    st.session_state.submitted = False

# --- Quiz Generation Function ---
def generate_quiz(
    topic: str, count: int, level: str, effort: str, key: str
) -> list:
    client = Groq(api_key=key)

    system_prompt = (
        "You are an expert educator and assessment designer. "
        "Generate a multiple-choice quiz strictly in valid JSON format. "
        "Return a JSON object with a single key 'questions', containing a list of objects. "
        "Each object must have:\n"
        "- 'question': string\n"
        "- 'options': list of exactly 4 strings\n"
        "- 'answer': string (must match one of the 4 strings in 'options' verbatim)\n"
        "- 'explanation': concise 1-2 sentence explanation of why the answer is correct."
    )

    user_prompt = (
        f"Create {count} {level}-difficulty multiple-choice questions on the topic: '{topic}'."
    )

    response = client.chat.completions.create(
        model=MODEL_ID,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
        reasoning_effort=effort,
        reasoning_format="hidden",
        temperature=0.6,
    )

    content = response.choices[0].message.content
    parsed = json.loads(content)
    return parsed.get("questions", [])

# --- Main Input UI ---
topic = st.text_input(
    "Enter a topic or paste study notes:",
    placeholder="e.g., Quantum Error Correction, React Hooks, Human-Computer Interaction...",
)

if st.button("Generate Quiz", type="primary", use_container_width=True):
    if not api_key:
        st.error("Please enter your Groq API key in the sidebar.")
    elif not topic.strip():
        st.warning("Please enter a topic first.")
    else:
        with st.spinner(f"Generating questions with {MODEL_ID}..."):
            try:
                st.session_state.quiz_data = generate_quiz(
                    topic=topic.strip(),
                    count=num_questions,
                    level=difficulty,
                    effort=reasoning_effort,
                    key=api_key.strip(),
                )
                st.session_state.submitted = False
            except Exception as e:
                st.error(f"Failed to generate quiz: {e}")

# --- Render Interactive Quiz ---
if st.session_state.quiz_data:
    st.divider()
    questions = st.session_state.quiz_data

    with st.form("quiz_form"):
        for idx, q in enumerate(questions):
            st.markdown(f"**{idx + 1}. {q['question']}**")
            st.radio(
                label=f"Select answer for question {idx + 1}",
                options=q["options"],
                key=f"q_{idx}",
                index=None,
                label_visibility="collapsed",
            )
            st.write("")

        if st.form_submit_button("Submit Answers", type="primary"):
            st.session_state.submitted = True

    # --- Evaluation & Feedback ---
    if st.session_state.submitted:
        score = 0
        st.divider()
        st.subheader("Results")

        for idx, q in enumerate(questions):
            selected = st.session_state.get(f"q_{idx}")
            correct = q["answer"]

            if selected == correct:
                score += 1
                st.success(f"**Q{idx + 1}: Correct!** ({correct})\n\n_{q['explanation']}_")
            else:
                st.error(
                    f"**Q{idx + 1}: Incorrect.** You chose: `{selected or 'No answer'}` | "
                    f"Correct answer: **{correct}**\n\n_{q['explanation']}_"
                )

        percentage = round((score / len(questions)) * 100)
        st.metric(label="Final Score", value=f"{score} / {len(questions)} ({percentage}%)")