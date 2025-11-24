import os 
import openai

import dotenv
dotenv.load_dotenv()


def openai_chat(
    prompt: str, model: str = "gpt-4.1-mini", temperature: float = 0.7, max_tokens: int = 4096
) -> str:

    openai.api_key = os.getenv("OPENAI_API_KEY")

    response = openai.ChatCompletion.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
        max_tokens=max_tokens,
    )

    return response["choices"][0]["message"]["content"].strip()
