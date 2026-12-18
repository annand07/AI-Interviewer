
from app.services.llm.groq_client import get_llm
from app.services.llm.json_utils import parse_llm_json


def evaluate_answer(question: str, answer: str, mode: str) -> dict:
    llm = get_llm()

    prompt = f"""
You are an experienced technical interviewer.

Evaluate the candidate's answer fairly.

Interview Mode: {mode}

Question:
{question}

Candidate Answer:
{answer}

Evaluate these four parameters from 0 to 10:
1. correctness
2. relevance
3. completeness
4. clarity

Calculate overall_score as the average of these four scores.

Return ONLY valid JSON in this exact format:
{{
    "correctness": 8,
    "relevance": 8,
    "completeness": 7,
    "clarity": 9,
    "overall_score": 8.0,
    "feedback": "Short overall feedback",
    "strengths": ["Strength 1", "Strength 2"],
    "improvements": ["Improvement 1", "Improvement 2"]
}}

Do not give full marks without justification.
Be honest and constructive.
"""

    for attempt in (1, 2):  # one retry: a model occasionally answers with something that is not JSON
        try:
            response = llm.bind(response_format={"type": "json_object"}).invoke(prompt)
            result = parse_llm_json(response.content)
            for key in ("correctness", "relevance", "completeness", "clarity"):
                float(result[key])
            break
        except (ValueError, KeyError, TypeError):
            if attempt == 2:
                raise
    keys = ("correctness", "relevance", "completeness", "clarity")
    for key in keys:
        result[key] = max(0, min(10, round(float(result[key]))))
    result["overall_score"] = round(sum(result[k] for k in keys) / 4, 2)
    return result
