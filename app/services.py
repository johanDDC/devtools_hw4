import os
from datetime import datetime
from pathlib import Path

import httpx
from fastapi import HTTPException
from jinja2 import Environment, FileSystemLoader
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import read_facts, save_facts
from app.models import Fact
from app.schemas import (
    TIMESTAMP_FORMAT,
    ExtractedFacts,
    FactResponse,
    FactsResponse,
    ForwardRequest,
    Message,
)


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
templates = Environment(
    loader=FileSystemLoader(Path(__file__).resolve().parents[1] / "resources")
)


async def extract_facts(messages: list[Message], timestamp: str) -> list[str]:
    api_key = os.getenv("OPENROUTER_API_KEY")
    model = os.getenv("OPENROUTER_MODEL")
    if not api_key or not model:
        raise HTTPException(status_code=502, detail="OpenRouter is not configured")

    template = templates.get_template("extract_facts.jinja")
    prompt = template.render(
        messages=[message.model_dump(mode="json") for message in messages],
        timestamp=timestamp,
    )
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                OPENROUTER_URL,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                },
            )
            response.raise_for_status()
            result = response.json()

        choice = result["choices"][0]
        if (
            result.get("error")
            or choice.get("error")
            or choice.get("finish_reason") == "error"
        ):
            raise HTTPException(status_code=502, detail="OpenRouter request failed")
        content = choice["message"]["content"]
        return ExtractedFacts.model_validate_json(content).facts
    except (httpx.HTTPError, ValueError, TypeError, AttributeError, KeyError, IndexError):
        raise HTTPException(status_code=502, detail="Invalid OpenRouter response") from None


def format_facts(facts: list[Fact]) -> FactsResponse:
    return FactsResponse(
        facts=[
            FactResponse(
                id=fact.id,
                text=fact.text,
                timestamp=fact.timestamp.isoformat(sep=" ", timespec="seconds"),
            )
            for fact in facts
        ]
    )


async def get_facts(session: AsyncSession, user_id: int) -> FactsResponse:
    return format_facts(await read_facts(session, user_id))


async def extract_and_save_facts(
    session: AsyncSession, user_id: int, data: ForwardRequest
) -> FactsResponse:
    texts = await extract_facts(data.messages, data.timestamp)
    timestamp = datetime.strptime(data.timestamp, TIMESTAMP_FORMAT)
    saved_facts = await save_facts(session, user_id, texts, timestamp)
    return format_facts(saved_facts)
