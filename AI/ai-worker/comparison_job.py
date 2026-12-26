"""The two jobs behind a comparison in the dashboard. The API starts them through Redis and gets the answer back.

1. `compare` measures two files. Its answer already has a complete text of fixed sentences, and the question for the
   language model. The API asks that question, because the worker calls nobody but Redis and the API.
2. `text` takes the answer of the language model, checks every sentence and returns the final text."""

from collections.abc import Callable
from typing import Any

from describe import describe, messages_for, schema_for
from facts import facts_of
from language_model import Answer
from report import load, report

Payload = dict[str, Any]
FAILED = "The two files could not be compared. The log of the AI worker says why."


def question_for(found: dict) -> Payload | None:
    """What the language model has to put into words. None when there is nothing to say."""
    facts = facts_of(found)
    return {"messages": messages_for(facts), "schema": schema_for(facts)} if facts else None


def compare_files(job: Payload, with_stems: bool) -> Payload:
    found = report(load(job["originalPath"]), load(job["suspectPath"]), with_stems)
    return {"status": "completed", "report": found, "text": describe(found), "question": question_for(found)}


def check_answer(job: Payload) -> Payload:
    return {"text": describe(job["report"], lambda _messages, _schema: Answer(job["answer"], 0, 0, 0))}


def run_comparison_job(job: Payload, with_stems: bool, send: Callable[[str, Payload], None]) -> None:
    """`send` puts the answer to an address below the comparison. A failure is reported too, so nobody waits forever."""
    if job["kind"] == "text":
        send("text", check_answer(job))
        return
    try:
        answer = compare_files(job, with_stems)
    except Exception as error:  # noqa: BLE001 - whatever happens, the API must hear about it
        print(f"The comparison failed: {error}")  # may name internal paths, so it stays in the log
        answer = {"status": "failed", "error": FAILED}
    send("result", answer)
