import sys
import json
import asyncio
import argparse
from typing import Any
from pathlib import Path
from datetime import datetime

from sqlalchemy.exc import SQLAlchemyError

from app.models import Fact
from app.db import Session, close_db, init_db, read_facts

USER_ID = 1
TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"


def parse_facts(data: list[dict[str, Any]]) -> list[tuple[str, datetime]]:
    facts = []
    for fact in data:
        try:
            text = fact.get("text")
            raw_timestamp = fact.get("timestamp")
            timestamp = datetime.strptime(raw_timestamp, TIMESTAMP_FORMAT)
            if timestamp.isoformat(sep=" ") != raw_timestamp:
                raise ValueError
        except Exception as e:
            raise ValueError(f"Невалидный файл со стартовыми фактами", e)
        facts.append((text, timestamp))
    return facts


async def seed_facts(facts: list[tuple[str, datetime]]) -> int:
    try:
        await init_db()
        async with Session() as session:
            existing = await read_facts(session, USER_ID)
            known = {(fact.text, fact.timestamp) for fact in existing}
            new_facts = []
            for text, timestamp in facts:
                if (text, timestamp) in known:
                    continue
                new_facts.append(Fact(user_id=USER_ID, text=text, timestamp=timestamp))
                known.add((text, timestamp))
            session.add_all(new_facts)
            await session.commit()
            return len(new_facts)
    finally:
        await close_db()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", help="JSON file path")
    args = parser.parse_args()

    try:
        with Path(args.source).open(encoding="utf-8") as source:
            data = json.load(source)
        facts = parse_facts(data)
    except Exception as e:
        parser.exit(1, str(e))

    try:
        count = asyncio.run(seed_facts(facts))
    except (OSError, SQLAlchemyError):
        parser.exit(1, "Database import failed\n")

    print(f"Записали в базу {count} фактов. {len(facts) - count} фактов скипнуто (уже есть в базе)")

if __name__ == "__main__":
    main()
