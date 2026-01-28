import json
import os
import re
import requests

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KB_PATH = os.path.join(BASE_DIR, "sample_db", "risky_keywords.json")

LLM_ENDPOINT = "http://62.169.159.61:11434/api/generate"
LLM_MODEL = "llama3.1:8b"


class SemanticAnalyzer:
    def __init__(self):
        with open(KB_PATH, "r") as f:
            data = json.load(f)
        self.risky_words = [i["keyword"].lower() for i in data if i.get("active")]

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
            return r.json().get("response", "")
        except Exception:
            return ""

    def _extract_json(self, text):
        if not text:
            return None

        text = text.replace("```json", "").replace("```", "")
        stack = []
        start = None

        for i, ch in enumerate(text):
            if ch == "{":
                if not stack:
                    start = i
                stack.append(ch)
            elif ch == "}":
                if stack:
                    stack.pop()
                    if not stack and start is not None:
                        try:
                            return json.loads(text[start:i + 1])
                        except Exception:
                            return None
        return None

    def analyze_declaration(self, text):
        words = list(dict.fromkeys(
            re.findall(r"[a-zA-Z0-9\-]+", text)
        ))

        final_risks = []

        for word in words:
            lw = word.lower()

            if lw in self.risky_words:
                final_risks.append({
                    "item": word,
                    "explanation": "Direct match with a risky word from the official database",
                    "suggested_word": None
                })
                continue

            prompt = f"""
You are an assistant helping a customs risk analysis system.

IMPORTANT:
- You are NOT deciding whether a word is risky.
- You are NOT allowed to mark anything as risky or safe.
- You are ONLY providing linguistic and semantic hints.

You are given:
1. ONE declaration word
2. The full declaration text (for context only)
3. A list of risky words from the official risk database

The database is the ONLY source of truth.
You must NOT invent new risky goods or categories.
You must NOT treat context, proximity, or usage as risk.

Your task is ONLY to analyze the declaration word and report:

1. Whether it appears to be a spelling variation of a database word
2. Whether it appears to be an abbreviation of a database word
3. Whether it appears to be a clear member of a CATEGORY that exists in the database

STRICT RULES:
- Do NOT decide if the word is risky or not
- Do NOT use surrounding words to justify risk
- Do NOT mark containers, packaging, actions, verbs, roles, or connectors as goods
- Do NOT infer risk because something may contain, carry, or be associated with risky goods
- Only report direct linguistic or semantic relationships

Category rule:
- If you believe the word is a member of a category, you MUST name the category
- The category MUST be one of the words present in the database
- If no clear category exists in the database, return null

Spelling rule:
- Report spelling variation only if confident
- Do NOT guess
- Never report spelling for single-letter words

Abbreviation rule:
- Report abbreviation only if it clearly expands to a database word
- Never report single-letter abbreviations

OUTPUT FORMAT (MANDATORY JSON ONLY):

{{
  "spelling_of": "database_word_or_null",
  "abbreviation_of": "database_word_or_null",
  "category_member_of": "database_category_or_null"
}}

Rules for output:
- Return ONLY the JSON object
- Use null if no relationship exists
- Do NOT add explanations or extra text

Declaration word:
"{word}"

Full declaration text:
"{text}"

Risky words from database:
{self.risky_words}
"""

            raw = self._call_llm(prompt)
            data = self._extract_json(raw)

            if not data:
                continue

            spelling_of = (data.get("spelling_of") or "").lower()
            abbreviation_of = (data.get("abbreviation_of") or "").lower()
            category_of = (data.get("category_member_of") or "").lower()

            if spelling_of and spelling_of in self.risky_words:
                final_risks.append({
                    "item": word,
                    "explanation": f"Spelling variation of risky database word '{spelling_of}'",
                    "suggested_word": spelling_of
                })
                continue

            if abbreviation_of and abbreviation_of in self.risky_words:
                final_risks.append({
                    "item": word,
                    "explanation": f"Abbreviation of risky database word '{abbreviation_of}'",
                    "suggested_word": abbreviation_of
                })
                continue

            if category_of and category_of in self.risky_words:
                final_risks.append({
                    "item": word,
                    "explanation": f"Member of risky category '{category_of}' from the database",
                    "suggested_word": None
                })
                continue

        if not final_risks:
            return {
                "status": "SAFE",
                "risk_type": "NONE",
                "explanation": "No risky or controlled goods detected"
            }

        return {
            "status": "RISK",
            "risk_type": "MULTIPLE" if len(final_risks) > 1 else "SINGLE",
            "summary": "Risky items detected in the declaration.",
            "risks": final_risks
        }
