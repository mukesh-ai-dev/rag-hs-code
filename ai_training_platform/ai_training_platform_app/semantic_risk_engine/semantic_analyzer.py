import json
import os
import re
import requests
from difflib import get_close_matches
from ..models import RiskyWord

LLM_ENDPOINT = "http://62.169.159.61:11434/api/generate"
LLM_MODEL = "llama3.1:8b"


class SemanticAnalyzer:
    def __init__(self):
        # Load risky words from database
        risky_words = RiskyWord.objects.filter(is_active=True).values_list('name', flat=True)
        self.keywords = [word.lower() for word in risky_words]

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
        
        # Collect all detected risks
        detected_risks = []

        # Check for direct keyword matches
        for kw in self.keywords:
            if kw in tokens:
                detected_risks.append({
                    "risk_type": "DIRECT",
                    "detected_text": kw,
                    "suggested_word": kw
                })

        # Check for spelling variations (fuzzy match)
        for token in tokens:
            match = get_close_matches(token, self.keywords, n=1, cutoff=0.7)
            if match and token != match[0]:
                # Avoid duplicates if already detected as direct match
                if not any(r['detected_text'] == token for r in detected_risks):
                    detected_risks.append({
                        "risk_type": "SPELLING",
                        "detected_text": token,
                        "suggested_word": match[0]
                    })

        # Check for semantic matches (joined text)
        joined = "".join(tokens)
        for kw in self.keywords:
            if get_close_matches(joined, [kw], n=1, cutoff=0.8):
                # Avoid duplicates
                if not any(r['suggested_word'] == kw for r in detected_risks):
                    detected_risks.append({
                        "risk_type": "SEMANTIC",
                        "detected_text": description,
                        "suggested_word": kw
                    })

        # If risks detected, return all of them with individual explanations
        if detected_risks:
            # Generate explanation for each risk
            data = []
            for risk in detected_risks:
                explanation = self._get_explanation(risk, description)
                data.append({
                    "status": "RISK",
                    "risk_type": risk["risk_type"],
                    "detected_text": risk["detected_text"],
                    "suggested_word": risk["suggested_word"],
                    "explanation": explanation
                })
            
            # Generate global context for CDM
            context = self._generate_global_context(detected_risks, description)
            
            return {
                "context": context,
                "data": data
            }

        # LLM-based review for spelling manipulation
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
                "context": "Declaration requires manual review due to potential spelling manipulation that may indicate risk evasion.",
                "data": [{
                    "status": "REVIEW",
                    "risk_type": "SPELLING_VARIATION",
                    "detected_text": description,
                    "suggested_word": review_result.get("correct_word"),
                    "explanation": "Spelling variation detected for review"
                }]
            }

        return {
            "context": "No risk indicators found in the declaration. The declaration appears to be compliant.",
            "data": [{
                "status": "SAFE",
                "risk_type": "NONE",
                "detected_text": None,
                "suggested_word": None,
                "explanation": "No risky or controlled goods detected"
            }]
        }

    def _safe_json(self, text):
        try:
            return json.loads(text)
        except Exception:
            return {}

    def _get_explanation(self, risk, description):
        """Generate explanation for a single detected risk."""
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
"{risk['suggested_word']}"

Risk type: {risk['risk_type']}

Return ONLY the explanation sentence.
"""
        explanation = self._call_llm(prompt)

        if not explanation or "can't" in explanation.lower() or "cannot" in explanation.lower():
            if risk['risk_type'] == "SPELLING":
                explanation = f"The text '{risk['detected_text']}' appears to be a spelling variation of '{risk['suggested_word']}', which requires customs risk review."
            else:
                explanation = f"The detected keyword '{risk['suggested_word']}' indicates a restricted item that requires customs risk review."

        return explanation

    def _generate_global_context(self, detected_risks, description):
        """Generate global context summary for CDM display with keywords and risk types."""
        # Build keyword list with risk types
        keyword_details = [f"{r['suggested_word']} ({r['risk_type']})" for r in detected_risks]
        keyword_list = ", ".join(keyword_details)
        
        prompt = f"""
You are a customs risk analysis system generating a summary for CDM (Customs Declaration Management).

Task:
Generate a brief global context summary explaining the overall risk assessment.

Rules:
- Keep it to 2-3 sentences maximum.
- Be professional and neutral.
- Mention the detected keywords and their risk types.
- Focus on what was detected and the overall risk level.
- This will be displayed to customs officers.

Declaration text:
"{description}"

Detected risky keywords with risk types:
{keyword_list}

Number of risks detected: {len(detected_risks)}

Return ONLY the context summary.
"""
        context = self._call_llm(prompt)

        if not context or "can't" in context.lower() or "cannot" in context.lower():
            context = f"The presence of these keywords indicates a high likelihood of undeclared or misrepresented goods, which poses significant customs risk. Detected keywords: {keyword_list}. Manual review is recommended."

        return context

    def _explain_all(self, result, description):
        """Generate explanations for all detected risks."""
        detected_words = [r['suggested_word'] for r in result['detected_risks']]
        
        prompt = f"""
You are a customs risk analysis system.

Task:
Explain why the detected keywords indicate customs risks.

Rules:
- Do NOT refuse to answer.
- Do NOT mention laws, health effects, or morality.
- Do NOT give safety advice.
- Do NOT describe weapon usage.
- Keep exactly ONE short, neutral sentence.
- Focus only on declaration risk.

Declaration text:
"{description}"

Detected keywords:
{detected_words}

Return ONLY the explanation sentence covering all detected risks.
"""
        explanation = self._call_llm(prompt)

        if not explanation or "can't" in explanation.lower() or "cannot" in explanation.lower():
            explanation = f"The declaration includes {len(detected_words)} restricted item(s) that require customs risk review: {', '.join(detected_words)}."

        result["explanation"] = explanation
        return result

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
