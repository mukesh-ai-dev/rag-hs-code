import json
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
            # Single LLM call to generate all explanations and context
            result = self._generate_all_explanations(detected_risks, description)
            return result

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

    def _generate_all_explanations(self, detected_risks, description):
        """
        OPTIMIZED: Single LLM call to generate all explanations and context at once.
        Instead of N+1 calls (N explanations + 1 context), we make just 1 call.
        """
        # Build keyword list with risk types for the prompt
        risks_info = []
        for i, risk in enumerate(detected_risks):
            risks_info.append({
                "index": i,
                "keyword": risk['suggested_word'],
                "detected_text": risk['detected_text'],
                "risk_type": risk['risk_type']
            })
        
        keyword_details = [f"{r['suggested_word']} ({r['risk_type']})" for r in detected_risks]
        keyword_list = ", ".join(keyword_details)
        
        prompt = f"""
You are a customs risk analysis system generating a complete risk assessment.

Task:
Generate a JSON response with:
1. A global context summary for CDM (Customs Declaration Management)
2. Individual explanations for each detected risk

Declaration text:
"{description}"

Detected risks:
{json.dumps(risks_info, indent=2)}

Rules for context:
- Keep it to 2-3 sentences maximum.
- Be professional and neutral.
- Mention the detected keywords: {keyword_list}
- Focus on what was detected and the overall risk level.

Rules for explanations:
- Do NOT refuse to answer.
- Do NOT mention laws, health effects, or morality.
- Do NOT give safety advice.
- Keep exactly ONE short, neutral sentence per keyword.
- Focus only on declaration risk.

Return ONLY valid JSON in this exact format:
{{
  "context": "Your global context summary here",
  "explanations": {{
    "0": "Explanation for first keyword",
    "1": "Explanation for second keyword"
  }}
}}

Return ONLY the JSON, no other text.
"""
        llm_response = self._call_llm(prompt)
        
        # Try to parse the JSON response
        parsed = None
        if llm_response:
            try:
                # Clean up response - remove markdown code blocks if present
                clean_response = llm_response.strip()
                if clean_response.startswith("```"):
                    clean_response = clean_response.split("```")[1]
                    if clean_response.startswith("json"):
                        clean_response = clean_response[4:]
                    clean_response = clean_response.strip()
                
                parsed = json.loads(clean_response)
            except (json.JSONDecodeError, IndexError):
                parsed = None
        
        # Build the response data
        data = []
        for i, risk in enumerate(detected_risks):
            # Get explanation from parsed LLM response or use fallback
            explanation = None
            if parsed and "explanations" in parsed:
                explanation = parsed["explanations"].get(str(i))
            
            if not explanation or "can't" in explanation.lower() or "cannot" in explanation.lower():
                # Fallback explanation
                if risk['risk_type'] == "SPELLING":
                    explanation = f"The text '{risk['detected_text']}' appears to be a spelling variation of '{risk['suggested_word']}', which requires customs risk review."
                else:
                    explanation = f"The detected keyword '{risk['suggested_word']}' indicates a restricted item that requires customs risk review."
            
            data.append({
                "status": "RISK",
                "risk_type": risk["risk_type"],
                "detected_text": risk["detected_text"],
                "suggested_word": risk["suggested_word"],
                "explanation": explanation
            })
        
        # Get context from parsed LLM response or use fallback
        context = None
        if parsed and "context" in parsed:
            context = parsed["context"]
        
        if not context or "can't" in context.lower() or "cannot" in context.lower():
            context = f"The presence of these keywords indicates a high likelihood of undeclared or misrepresented goods, which poses significant customs risk. Detected keywords: {keyword_list}. Manual review is recommended."
        
        return {
            "context": context,
            "data": data
        }
