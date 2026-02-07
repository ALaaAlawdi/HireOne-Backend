import os
from openai import OpenAI
from django.conf import settings
import requests


def openai_chat(
    prompt: str,
    model: str = "gpt-4.1-mini",
    temperature: float = 0.7,
    max_tokens: int = 4096
) -> str:
    # initialize client
    client = OpenAI(api_key=settings.OPENAI_API_KEY)

    # create a chat completion
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=temperature,
        max_tokens=max_tokens,
    )

    # extract the text
    return response.choices[0].message.content.strip()




def deepseek_chat(
    prompt: str, model: str = "deepseek-chat", temperature: float = 0.7, max_tokens: int = 4096
) -> str:

    DEEPSEEK_API_KEY = settings.DEEPSEEK_API_KEY
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
    }

    data = {
        "model": model,
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False
    }

    response = requests.post(
        "https://api.deepseek.com/chat/completions",
        headers=headers,
        json=data,
    )
    response.raise_for_status()

    response_json = response.json()

    return response_json["choices"][0]["message"]["content"].strip()
