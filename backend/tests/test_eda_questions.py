"""Questions with an exact answer are computed, never sent to the LLM or misrouted."""

import asyncio
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.append(str(Path(__file__).parent.parent))

from src.core.smart_eda_engine import SmartEDAEngine  # noqa: E402


@pytest.fixture
def engine():
    df = pd.DataFrame({
        "age": [20, 30, 40, 50, None],
        "credit_amount": [1000, 2000, 3000, 4000, 5000],
        "purpose": ["car", "car", "tv", "car", "tv"],
    })
    return SmartEDAEngine(df)


def ask(engine, q):
    return asyncio.run(engine.ask_question(q))


def test_row_count_is_computed_not_a_row_dump(engine):
    assert ask(engine, "how many rows?") == "The dataset has 5 rows."
    assert ask(engine, "How many columns are there") == "The dataset has 3 columns."


def test_aggregates_are_exact(engine):
    assert "35" in ask(engine, "what is the average age?")
    assert "over 4 non-missing rows" in ask(engine, "what is the average age?")
    assert "5,000" in ask(engine, "max credit amount")
    assert "3,000" in ask(engine, "median credit_amount")


def test_non_numeric_aggregate_is_explained(engine):
    assert "not numeric" in ask(engine, "average purpose")


def test_llm_unavailable_gives_honest_fallback(engine, monkeypatch):
    from src.core import smart_eda_engine as mod

    async def down(*a, **k):
        return "Ollama Connection Error: refused. Please ensure Ollama is running at http://x"

    monkeypatch.setattr(mod.ollama_client, "generate_response", down)
    answer = ask(engine, "why do people borrow money?")
    assert "not available" in answer and "Ollama" not in answer
