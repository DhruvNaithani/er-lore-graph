#!/usr/bin/env python3
"""Diagnostic script to test Groq API connectivity and list available models."""

import asyncio
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from groq import AsyncGroq


async def test_groq():
    print("=" * 60)
    print("🔍 GROQ API DIAGNOSTIC TEST")
    print("=" * 60)

    api_key = settings.GROQ_API_KEY.strip()
    if not api_key:
        print("❌ Error: GROQ_API_KEY is not configured in backend/.env!")
        return

    print(f"API Key detected: {api_key[:8]}...{api_key[-4:]}")
    print(f"Configured GROQ_MODEL: {settings.GROQ_MODEL}")

    try:
        client = AsyncGroq(api_key=api_key)
        print("\nFetching active available models from Groq API...")
        models_response = await client.models.list()
        
        active_models = [m.id for m in models_response.data]
        print("\n✅ Successfully connected to Groq! Available models for your API key:")
        for idx, m_id in enumerate(active_models, 1):
            is_match = " 👈 (Configured)" if m_id == settings.GROQ_MODEL else ""
            print(f"  {idx}. {m_id}{is_match}")

        # Test completion with first available model
        test_model = settings.GROQ_MODEL if settings.GROQ_MODEL in active_models else active_models[0]
        print(f"\nTesting quick completion with model: '{test_model}'...")
        completion = await client.chat.completions.create(
            model=test_model,
            messages=[
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": "Respond with 'Elden Ring Lore Archaeologist Online'"}
            ],
            max_tokens=20
        )
        print(f"✅ Response from Groq: {completion.choices[0].message.content}")
        print("=" * 60)

    except Exception as e:
        print(f"\n❌ Groq API Error: {e}")
        print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_groq())
