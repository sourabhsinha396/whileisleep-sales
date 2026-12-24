import json

import pytest

from config import ai

URL = "https://openrouter.ai/api/v1/chat/completions"


@pytest.fixture
def model(fake_web, settings):
    """Answers with each choice in turn, and keeps what it was asked."""
    settings.OPENROUTER_API_KEY = "k"

    def answers(*choices):
        left, asked = list(choices), []

        def reply(request):
            asked.append(json.loads(request.content))
            return json.dumps({"choices": [left.pop(0)]})

        fake_web.add(URL, reply)
        return asked

    return answers


# What the real model sent when thinking used up all it was allowed to write.
CUT_OFF = {"finish_reason": "length", "message": {"content": None}}
GOOD = {"finish_reason": "stop", "message": {"content": '{"a": 1}'}}


def test_the_model_answers_without_thinking_first(model):
    asked = model(GOOD)
    assert ai.ask_json("Do it", "text") == {"a": 1}
    assert asked[0]["reasoning"] == {"enabled": False}


def test_an_answer_that_was_cut_off_is_asked_for_once_more(model):
    asked = model(CUT_OFF, GOOD)
    assert ai.ask_json("Do it", "text") == {"a": 1}
    assert len(asked) == 2


def test_it_gives_up_after_two(model):
    asked = model(CUT_OFF, CUT_OFF)
    assert ai.ask_json("Do it", "text") is None
    assert len(asked) == 2


def test_both_tries_count_towards_the_day(model, settings):
    settings.AI_CALLS_PER_DAY = 1
    asked = model(CUT_OFF, GOOD)
    assert ai.ask_json("Do it", "text") is None
    assert len(asked) == 1


def test_a_better_model_thinks_and_the_cheap_one_steps_in(fake_web, settings):
    settings.OPENROUTER_API_KEY = "k"
    asked = []

    def answer(request):
        body = json.loads(request.content)
        asked.append((body["model"], body["reasoning"]))
        return json.dumps({"choices": [{"message": {"content": "no" if len(asked) == 1 else '{"a": 1}'}}]})

    fake_web.add("https://openrouter.ai/api/v1/chat/completions", answer)
    assert ai.ask_json("Do it", "text", model="better") == {"a": 1}
    assert asked == [("better", {"effort": "low"}), (settings.READING_MODEL, {"enabled": False})]
