
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

# Load API key from .env file
ENV_PATH = Path(__file__).resolve().parent / "backend" / ".env"
load_dotenv(ENV_PATH)

api_key = os.getenv("LLM_API_KEY")

if not api_key:
    raise RuntimeError(
        "LLM_API_KEY not found. Check backend/backend/.env"
    )

client = genai.Client(api_key=api_key)

try:
    print("Connecting to Gemini...")

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents="Hello! Reply with a short greeting."
    )

    print("\nGemini response:")
    print(response.text)

    print("\nGemini API test successful!")

except Exception as error:
    print("\nGemini API test failed:")
    print(type(error).__name__, str(error))

finally:
    client.close()
