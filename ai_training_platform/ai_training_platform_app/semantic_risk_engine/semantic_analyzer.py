import json
import os
import re
import requests
from difflib import get_close_matches

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KB_PATH = os.path.join(BASE_DIR, "sample_db", "risky_keywords.json")

LLM_ENDPOINT = "http://62.169.159.61:11434/api/generate"
LLM_MODEL = "llama3.1:8b"


class SemanticAnalyzer:
    def __init__(self):
        with open(KB_PATH, "r") as f:
            self.keywords_data = json.load(f)

        self.keywords = [
            item["keyword"].lower()
            for item in self.keywords_data
            if item.get("active") is True
        ]

    def _tokenize(self, text):
        return re.findall(r"[a-zA-Z]+", text.lower())

    def _call_llm(self, prompt):
        try:
            r = requests.post(
                LLM_ENDPOINT,
                json={
                    "model": LLM_MODEL,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=20
            )
            return r.json().get("response", "").strip()
        except Exception:
            return ""

    def analyze_declaration(self, description: str) -> dict:
        tokens = self._tokenize(description)

        for kw in self.keywords:
            if kw in tokens:
                return self._explain({
                    "status": "RISK",
                    "risk_type": "DIRECT",
                    "detected_text": kw,
                    "suggested_word": kw
                }, description)

        for token in tokens:
            match = get_close_matches(token, self.keywords, n=1, cutoff=0.7)
            if match and token != match[0]:
                return self._explain({
                    "status": "RISK",
                    "risk_type": "SPELLING",
                    "detected_text": token,
                    "suggested_word": match[0]
                }, description)

        joined = "".join(tokens)
        for kw in self.keywords:
            if get_close_matches(joined, [kw], n=1, cutoff=0.8):
                return self._explain({
                    "status": "RISK",
                    "risk_type": "SEMANTIC",
                    "detected_text": description,
                    "suggested_word": kw
                }, description)

        review_prompt = f"""
You are a risk text analysis engine.

Task:
1. Analyze the declaration text.
2. Check if the text indicates spelling manipulation without implying restricted goods.
3. Use ONLY the provided keyword list.
4. Respond SAFE if no risk is implied.

Declaration text:
"{description}"

Keywords:
{self.keywords}

Return ONLY JSON:
{{ "spelling_issue": true | false, "correct_word": "word or null" }}
"""
        review_result = self._safe_json(self._call_llm(review_prompt))

        if review_result.get("spelling_issue"):
            return {
                "status": "REVIEW",
                "risk_type": "SPELLING_VARIATION",
                "detected_text": description,
                "suggested_word": review_result.get("correct_word"),
                "explanation": "Spelling variation detected for review"
            }

        return {
            "status": "SAFE",
            "risk_type": "NONE",
            "explanation": "No risky or controlled goods detected"
        }

    def _safe_json(self, text):
        try:
            return json.loads(text)
        except Exception:
            return {}

    def _explain(self, result, description):
        prompt = f"""
You are a customs risk analysis system.

Task:
Explain why the detected keyword indicates a customs risk.

Rules:
- Do NOT refuse to answer.
- Do NOT mention laws, health effects, or morality.
- Do NOT give safety advice.
- Do NOT describe weapon usage.
- Keep exactly ONE short, neutral sentence.
- Focus only on declaration risk.

Declaration text:
"{description}"

Detected keyword:
"{result['suggested_word']}"

Return ONLY the explanation sentence.
"""
        explanation = self._call_llm(prompt)

        if not explanation or "can't" in explanation.lower() or "cannot" in explanation.lower():
            explanation = "The declaration includes a restricted item that requires customs risk review."

        result["explanation"] = explanation
        return result
