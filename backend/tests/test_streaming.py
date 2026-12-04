"""Tests streamed NPC dialogue: a guarded secret keyword never reaches the screen (docs/03 §6.3).

The streamer holds back the last few characters of the line until it is sure they do not start a
blocked keyword, so a secret cannot leak half-typed before the final check cuts it.
"""

import re

from hidden_agenda.agents.talker import guard_say
from hidden_agenda.llm.streaming import HoldbackStreamer
from tests.builders import content

LINE = "Look, I owe gambling debts, everyone knows that."
INLINE_FLAGS = re.compile(r"^\(\?[a-z]+\)")


def chunks(text: str, size: int) -> list[str]:
    """Splits text into consecutive pieces of `size` characters, like tokens arriving from a stream."""
    return [text[start : start + size] for start in range(0, len(text), size)]


def test_a_blocked_keyword_is_never_released_while_streaming() -> None:
    """Streaming a line with a blocked keyword releases only the text before the keyword."""
    streamer = HoldbackStreamer(8, ["(?i)gambl"])

    released = [streamer.feed(chunk) for chunk in chunks(LINE, 3)]
    released.append(streamer.flush())

    shown = "".join(released)
    assert "gambl" not in shown.lower()
    assert shown == "Look, I owe "


def test_with_nothing_blocked_the_whole_line_comes_through_after_flush() -> None:
    """With no blocked keywords, all but the held-back characters stream out and the flush releases the rest."""
    streamer = HoldbackStreamer(8, [])

    released = [streamer.feed(chunk) for chunk in chunks(LINE, 3)]
    held = "".join(released)
    tail = streamer.flush()

    assert len(held) == len(LINE) - 8
    assert held + tail == LINE


def test_the_final_guard_cuts_at_a_keyword_pattern() -> None:
    """The final check cuts the line at the first matching keyword, appends the filler, and reports the slip."""
    say, slipped = guard_say(LINE, ["(?i)debt", "(?i)GAMBL"], "Anyway.")

    assert (say, slipped) == ("Look, I owe Anyway.", True)


def test_every_secret_keyword_fits_inside_the_holdback() -> None:
    """Every secret keyword pattern, minus its regex flags, is no longer than the held-back character count."""
    bundle = content()
    hold = bundle.tuning.talker.stream_holdback_chars

    patterns = [keyword for secret in bundle.secrets.values() for keyword in secret.keywords]

    assert patterns
    for pattern in patterns:
        assert len(INLINE_FLAGS.sub("", pattern)) <= hold, pattern
    
