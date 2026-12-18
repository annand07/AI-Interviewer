from app.services.llm.groq_client import get_llm


def generate_question(mode: str, difficulty: int) -> str:
    llm = get_llm()

    prompt = f"""
    You are an experienced technical interviewer.

    Generate exactly ONE interview question.

    Interview Mode: {mode}
    Difficulty Level: {difficulty}/5

    Rules:
    - Ask a clear and relevant question.
    - Match the requested difficulty.
    - Do not provide the answer.
    - Return only the interview question.
    """

    response = llm.invoke(prompt)

    return response.content.strip()
