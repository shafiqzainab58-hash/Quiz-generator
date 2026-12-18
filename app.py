import json
import os

import streamlit as st
from groq import Groq
from groq import APIConnectionError, APIStatusError, RateLimitError


# -------------------- PAGE SETTINGS --------------------
st.set_page_config(
    page_title="AI Quiz Generator",
    page_icon="🧠",
    layout="centered",
)

st.title("🧠 AI Quiz Generator")
st.write("Create a multiple-choice quiz from any topic or your study notes.")


# -------------------- API KEY --------------------
def get_saved_api_key():
    """Read the key from Streamlit Secrets first, then environment variables."""
    try:
        secret_key = st.secrets.get("GROQ_API_KEY", "")
        if secret_key:
            return secret_key
    except Exception:
        # Streamlit Secrets may not be configured locally.
        pass

    return os.getenv("GROQ_API_KEY", "")


# -------------------- SIDEBAR SETTINGS --------------------
with st.sidebar:
    st.header("Quiz Settings")

    api_key = st.text_input(
        "Groq API Key",
        value=get_saved_api_key(),
        type="password",
        help=(
            "Enter your Groq API key here, or save it in "
            "Streamlit Cloud → App settings → Secrets."
        ),
    )

    model_choice = st.selectbox(
        "AI Model",
        [
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
            "openai/gpt-oss-20b",
        ],
        index=0,
    )

    num_questions = st.slider("Number of Questions", 3, 15, 5)
    difficulty = st.selectbox(
        "Difficulty Level",
        ["Easy", "Medium", "Hard"],
        index=1,
    )


# -------------------- SESSION STATE --------------------
if "quiz_data" not in st.session_state:
    st.session_state.quiz_data = []

if "submitted" not in st.session_state:
    st.session_state.submitted = False


# -------------------- QUIZ GENERATION --------------------
def generate_quiz(topic, count, level, model, key):
    """Ask Groq to create and return validated multiple-choice questions."""
    client = Groq(api_key=key)

    system_prompt = """
You are an expert educator and quiz designer.
Return only a valid JSON object with one key named "questions".

"questions" must be a list of objects. Each object must contain:
- "question": a string
- "options": exactly four different strings
- "answer": the exact text of one option
- "explanation": a short explanation

Return exactly the requested number of questions.
Do not include Markdown code fences or text outside the JSON.
"""

    user_prompt = (
        f"Create exactly {count} {level}-difficulty multiple-choice questions "
        f"about this topic or study material:\n{topic}"
    )

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
        temperature=0.5,
    )

    content = response.choices[0].message.content
    if not content:
        raise ValueError("The AI returned an empty response. Please try again.")

    try:
        data = json.loads(content)
    except json.JSONDecodeError as error:
        raise ValueError("The AI response was not valid JSON. Please try again.") from error

    raw_questions = data.get("questions")
    if not isinstance(raw_questions, list):
        raise ValueError("The AI response did not contain a valid questions list.")

    questions = []

    for item in raw_questions:
        if not isinstance(item, dict):
            continue

        question = item.get("question")
        options = item.get("options")
        answer = item.get("answer")
        explanation = item.get("explanation", "")

        valid_question = (
            isinstance(question, str)
            and bool(question.strip())
            and isinstance(options, list)
            and len(options) == 4
            and all(isinstance(option, str) and option.strip() for option in options)
            and len(set(options)) == 4
            and answer in options
        )

        if valid_question:
            questions.append(
                {
                    "question": question.strip(),
                    "options": options,
                    "answer": answer,
                    "explanation": str(explanation),
                }
            )

    if len(questions) < count:
        raise ValueError(
            f"The AI returned only {len(questions)} valid questions. "
            "Please click Generate Quiz to try again."
        )

    return questions[:count]


# -------------------- USER INPUT --------------------
topic = st.text_area(
    "Enter a topic or paste your study notes:",
    placeholder=(
        "For example: Python basics, Data Structures, HTML, "
        "Computer Networks..."
    ),
    height=140,
)

generate_clicked = st.button(
    "Generate Quiz",
    type="primary",
    use_container_width=True,
)

if generate_clicked:
    if not api_key.strip():
        st.error(
            "Please enter your Groq API key in the sidebar, "
            "or add GROQ_API_KEY in Streamlit Secrets."
        )
    elif not topic.strip():
        st.warning("Please enter a topic or some study notes first.")
    else:
        with st.spinner("Generating your quiz. Please wait..."):
            try:
                new_quiz = generate_quiz(
                    topic=topic.strip(),
                    count=num_questions,
                    level=difficulty,
                    model=model_choice,
                    key=api_key.strip(),
                )

                st.session_state.quiz_data = new_quiz
                st.session_state.submitted = False

                # Clear answers from the previous quiz.
                for state_key in list(st.session_state.keys()):
                    if state_key.startswith("answer_"):
                        del st.session_state[state_key]

                st.success("Your quiz has been generated successfully!")

            except RateLimitError:
                st.error(
                    "Groq rate limit reached. Please wait a little and try again."
                )
            except APIConnectionError:
                st.error(
                    "Could not connect to Groq. Check your internet connection "
                    "and try again."
                )
            except APIStatusError as error:
                st.error(
                    f"Groq API returned an error (HTTP {error.status_code}). "
                    "Check your API key and selected model."
                )
            except Exception as error:
                st.error("Could not generate the quiz.")
                st.caption(f"Technical details: {error}")


# -------------------- DISPLAY QUIZ --------------------
if st.session_state.quiz_data:
    st.divider()
    st.subheader("📝 Your Quiz")

    questions = st.session_state.quiz_data

    with st.form("quiz_form"):
        for index, question in enumerate(questions):
            st.markdown(f"**{index + 1}. {question['question']}**")

            st.radio(
                f"Choose your answer for question {index + 1}",
                question["options"],
                key=f"answer_{index}",
                index=None,
            )

        submitted = st.form_submit_button(
            "Submit Answers",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        st.session_state.submitted = True

    # -------------------- SHOW RESULTS --------------------
    if st.session_state.submitted:
        score = 0

        st.divider()
        st.subheader("📊 Quiz Results")

        for index, question in enumerate(questions):
            selected = st.session_state.get(f"answer_{index}")
            correct = question["answer"]

            if selected == correct:
                score += 1
                st.success(f"Question {index + 1}: Correct!")
            else:
                st.error(
                    f"Question {index + 1}: Incorrect. "
                    f"Your answer: {selected or 'Not answered'}"
                )
                st.write(f"Correct answer: **{correct}**")

            if question["explanation"]:
                st.info(f"Explanation: {question['explanation']}")

        percentage = round((score / len(questions)) * 100)

        st.metric(
            "Final Score",
            f"{score} / {len(questions)}",
            f"{percentage}%",
        )

        if percentage == 100:
            st.success("Excellent work! You got every question correct.")
        elif percentage >= 60:
            st.info("Good effort! Review the explanations to improve further.")
        else:
            st.info("Keep practising. Review the correct answers and try again.")

      

             

      
