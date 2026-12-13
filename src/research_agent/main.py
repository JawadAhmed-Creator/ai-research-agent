import asyncio
import json
from pathlib import Path
from .models import ResearchQuery
from .agent import run_agent


async def main():
    # Accept user input
    topic = input("Enter research topic: ")
    # Validate input
    query = ResearchQuery(
        topic=topic,
        max_results=5
    )
    # Run agent
    results = await run_agent(query)
    # Convert Pydantic models to dictionaries
    data = [
        result.model_dump()
        for result in results
    ]
    # Create data directory
    project_root = Path(__file__).resolve().parents[2]
    data_dir = project_root / "data"
    data_dir.mkdir(exist_ok=True)
    # Save JSON results
    with open(data_dir / "research.json", "w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)
    print("Research completed!")
    print("Records saved:", len(data))


if __name__ == "__main__":

    asyncio.run(main())