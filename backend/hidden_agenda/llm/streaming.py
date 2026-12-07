"""Shows an NPC's spoken line on screen while the model is still writing its JSON answer (docs/03 §6, §6.3).

The talker answers with a JSON object whose `say` field is the spoken line. `FieldStreamer`
extracts the characters of that field from the partial JSON as it streams in. `HoldbackStreamer`
then keeps the last few characters unreleased, so if the line starts to spell out a guarded
secret keyword it can be cut before any of it reaches the player.
"""

import re

ESCAPES = {'"': '"', "\\": "\\", "/": "/", "n": "\n", "t": "\t", "r": "", "b": "", "f": ""}


class FieldStreamer:
    r"""Decodes the value of one string field from JSON text that arrives in pieces.

    Each call to `feed` returns the newly decoded characters of the field. Handles the common
    backslash escapes; a `\\uXXXX` escape is emitted as its character once all four hex digits arrive.
    """

    def __init__(self, field: str) -> None:
        """Creates a streamer for the JSON string field named `field`."""
        self.key = f'"{field}"'
        self.buffer = ""
        self.start: int | None = None
        self.pos = 0
        self.done = False

    def feed(self, chunk: str) -> str:
        """Adds a piece of raw JSON text and returns the field characters it completed."""
        self.buffer += chunk
        if self.done:
            return ""
        if self.start is None:
            self.start = self.value_start()
            if self.start is None:
                return ""
            self.pos = self.start
        return self.decode()

    def value_start(self) -> int | None:
        """Returns the buffer index just after the opening quote of the field's value, or None if not yet arrived."""
        key_index = self.buffer.find(self.key)
        if key_index < 0:
            return None
        colon = self.buffer.find(":", key_index + len(self.key))
        if colon < 0:
            return None
        quote = self.buffer.find('"', colon + 1)
        return None if quote < 0 else quote + 1

    def decode(self) -> str:
        """Decodes from `pos` up to the closing quote or the end of the text received so far."""
        decoded: list[str] = []
        text = self.buffer
        while self.pos < len(text):
            char = text[self.pos]
            if char == '"':
                self.done = True
                break
            if char != "\\":
                decoded.append(char)
                self.pos += 1
                continue
            step, escaped = self.escape(text, self.pos)
            if step == 0:
                break
            decoded.append(escaped)
            self.pos += step
        return "".join(decoded)

    @staticmethod
    def escape(text: str, pos: int) -> tuple[int, str]:
        """Decodes the backslash escape at `pos`.

        Returns:
            The escape's length in characters and the character it stands for, or `(0, "")` if the
            escape has not fully arrived yet.
        """
        if pos + 1 >= len(text):
            return 0, ""
        kind = text[pos + 1]
        if kind != "u":
            return 2, ESCAPES.get(kind, kind)
        if pos + 6 > len(text):
            return 0, ""
        return 6, chr(int(text[pos + 2 : pos + 6], 16))


class HoldbackStreamer:
    """Releases streamed text with a delay, and never past a blocked pattern.

    Text is released only once it is at least `hold` characters behind the end of what has
    arrived, and only up to the start of the first match of any blocked pattern. After a match,
    nothing more is released.
    """

    def __init__(self, hold: int, blocked: list[str]) -> None:
        """Creates a streamer that keeps back the last `hold` characters and stops at any `blocked` regex."""
        self.hold = hold
        self.blocked = [re.compile(pattern) for pattern in blocked]
        self.buffer = ""
        self.released = 0

    def safe_end(self, limit: int) -> int:
        """Returns the end index of the text that may be released: `limit`, or the start of the first blocked match."""
        starts = [match.start() for pattern in self.blocked if (match := pattern.search(self.buffer))]
        return min([limit, *starts])

    def feed(self, text: str) -> str:
        """Adds decoded text and returns the part that is now safe to show."""
        self.buffer += text
        end = max(self.released, self.safe_end(len(self.buffer) - self.hold))
        newly_released, self.released = self.buffer[self.released : end], end
        return newly_released

    def flush(self) -> str:
        """Returns the remaining held-back text at the end of the stream, stopping at any blocked match."""
        end = max(self.released, self.safe_end(len(self.buffer)))
        newly_released, self.released = self.buffer[self.released : end], end
        return newly_released
