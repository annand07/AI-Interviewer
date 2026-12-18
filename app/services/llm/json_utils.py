import json


def parse_llm_json(text):
    """JSON from a model reply, even if it adds a code fence, reasoning text or chatter around it."""
    text = (text or "").strip()
    try:
        return json.loads(text)
    except ValueError:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("The AI model did not return JSON: " + text[:200])
    return json.loads(text[start:end + 1])
