from groq import Groq
from app.config import settings

class GroqAIService:
    def __init__(self):
        self.client = Groq(api_key=settings.groq_token)

    @staticmethod
    def rewrite_stock_report(summary: str) -> str:
        prompt = f"""
Rewrite the following stock analysis into a professional equity research note.
Keep all numbers EXACT. Do not add new data.
Add structure: Investment thesis, valuation view, risks, entry/exit strategy.

Text:
{summary}

Return only the refined report.
"""

        try:
            response = GroqAIService.client.chat.completions.create(
                model="llama-3.1-8b-instant",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=500
            )

            return response.choices[0].message.content
        except Exception as e:
            print("⚠️ Groq error:", e)
            return summary
