"""Questions with an exact answer are computed, never sent to the LLM or misrouted."""

import asyncio

import pandas as pd
import pytest


from trustara_engine.data.eda import SmartEDAEngine  # noqa: E402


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


def test_llm_unavailable_gives_honest_fallback(engine):
    async def down(*a, **k):
        return "Ollama Connection Error: refused. Please ensure Ollama is running at http://x"

    answer = asyncio.run(engine.ask_question("why do people borrow money?", llm=down))
    assert "not available" in answer and "Ollama" not in answer
    # and with no LLM at all
    answer = ask(engine, "why do people borrow money?")
    assert "not available" in answer and "Ollama" not in answer
