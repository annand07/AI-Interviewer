
import json

from app.services.llm.groq_client import get_llm
from app.services.llm.json_utils import parse_llm_json


def create_interview_plan(
    candidate_name: str,
    mode: str,
    difficulty: int,
    total_questions: int,
    resume_text: str = None,
) -> dict:

    llm = get_llm()

    resume_section = ""

    if resume_text and resume_text.strip():
        # Limit prompt size while retaining useful resume information
        resume_text = resume_text.strip()[:15000]

        resume_section = f"""
CANDIDATE RESUME:
{resume_text}

RESUME-BASED INSTRUCTIONS:
- Carefully analyze the candidate's actual skills, projects,
  technologies, education, and experience.
- Generate questions based on information actually present
  in the resume.
- Include questions about the candidate's projects and
  technical decisions.
- Ask practical questions about technologies listed in
  the resume.
- Do not assume skills, experience, or achievements that
  are not mentioned in the resume.
- Do not invent project details.
- Include relevant resume-based questions throughout
  the interview.
"""

    else:
        resume_section = """
No resume was uploaded.
Generate relevant questions based on the selected
interview mode and difficulty.
"""

    prompt = f"""
You are an expert technical interviewer.

Create an interview plan for the following candidate.

Candidate Name: {candidate_name}
Interview Mode: {mode}
Difficulty: {difficulty}/5
Total Questions: {total_questions}

{resume_section}

INTERVIEW RULES:
- Generate exactly {total_questions} questions.
- Match the selected interview mode.
- Arrange questions from easier to harder.
- Avoid duplicate questions.
- Include a short topic for every question.
- Questions must be clear, realistic, and relevant.
- Do not provide answers.
- Return only valid JSON.

Return JSON in this format:

{{
    "candidate_name": "{candidate_name}",
    "mode": "{mode}",
    "total_questions": {total_questions},
    "questions": [
        {{
            "question_number": 1,
            "topic": "Python",
            "question": "Explain the difference between a list and a tuple.",
            "difficulty": 2
        }}
    ]
}}
"""

    response = llm.bind(
        response_format={"type": "json_object"}
    ).invoke(prompt)

    plan = parse_llm_json(response.content)

    if len(plan["questions"]) != total_questions:
        raise ValueError(
            "LLM generated an incorrect number of questions"
        )

    return plan
