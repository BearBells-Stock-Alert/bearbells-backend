import requests
from app.config import settings

class HuggingFaceService:
    # ✅ Use the NEW serverless inference endpoint
    BASE_URL = "https://api-inference.huggingface.co"
    
    @staticmethod
    def format_stock_report(summary_text: str) -> str:
        """
        Format stock report using HuggingFace Inference API.
        Falls back to original text if API fails.
        """
        
        headers = {
            "Authorization": f"Bearer {settings.hf_token}",
            "Content-Type": "application/json"
        }
        
        # Try multiple models in order of preference
        models = [
            "mistralai/Mistral-7B-Instruct-v0.1",
            "google/flan-t5-large",
            "gpt2"
        ]
        
        prompt = f"""Rewrite this stock analysis as a professional investor research note.
Keep all numbers exact. Use clear sections.

{summary_text}

Professional Report:"""
        
        for model in models:
            try:
                url = f"{HuggingFaceService.BASE_URL}/models/{model}"
                print(f"🔄 Trying {model}...")
                
                payload = {
                    "inputs": prompt,
                    "parameters": {
                        "max_new_tokens": 500,
                        "temperature": 0.3,
                        "return_full_text": False
                    },
                    "options": {
                        "wait_for_model": True
                    }
                }
                
                response = requests.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=60  # Longer timeout for model loading
                )
                
                print(f"📡 Status: {response.status_code}")
                
                # Success
                if response.status_code == 200:
                    result = response.json()
                    if isinstance(result, list) and len(result) > 0:
                        generated = result[0].get("generated_text", "")
                        if generated and len(generated) > 50:
                            print(f"✅ Success with {model}")
                            return generated.strip()
                
                # Model loading
                elif response.status_code == 503:
                    print(f"⏳ {model} is loading, trying next...")
                    continue
                
                # Other errors
                else:
                    print(f"⚠️ {response.status_code}: {response.text[:100]}")
                    continue
                    
            except Exception as e:
                print(f"⚠️ {model} failed: {str(e)[:100]}")
                continue
        
        # All models failed, return original
        print("⚠️ All AI models failed, using original format")
        return summary_text