"""Pydantic models for the JSON the LLM must return, and small value types used by NPC logic (docs/03).

Each LLM call uses a "profile": a named role with its own prompt file and sampling settings.
The strategist picks an NPC's next action, the talker voices an NPC in conversation with the
player, the interpreter reads player text, the negotiator plays NPC-to-NPC exchanges, the
scriptwriter writes overheard dialogue and the reflector summarises memories.

The docstrings of the output models are copied into the JSON Schema sent to the model and into
the hash that identifies recorded calls, so editing them changes prompts and invalidates recordings.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from hidden_agenda.core.models import (
    ActionOption,
    DemandRef,
    Proposition,
    PropositionRef,
    TurnDecision,
)

EntityRef = Annotated[str, StringConstraints(max_length=40)]
Emotion = Literal["neutral", "smile", "frown", "fear", "anger", "shock"]
Letter = Literal["A", "B", "C", "D", "E", "F", "G", "H", "none"]
LETTERS = "ABCDEFGH"


class SituationalObjectiveProposal(BaseModel):
    """A situational objective the strategist asks for (docs/04 §15)."""

    model_config = ConfigDict(extra="forbid")

    template_id: EntityRef
    bindings: dict[EntityRef, EntityRef] = Field(default={}, max_length=3)


class StrategicDecision(BaseModel):
    """The strategist's answer: a thought, the intention and one letter."""

    model_config = ConfigDict(extra="forbid")

    thought: str = Field(max_length=200)
    intention: str | None = Field(default=None, max_length=200)
    intention_targets: list[EntityRef] = Field(default=[], max_length=3)
    choice: Letter
    text_param: str | None = Field(default=None, max_length=200)
    text_claims: list[PropositionRef] = Field(default=[], max_length=3)
    new_beliefs: list[PropositionRef] = Field(default=[], max_length=2)
    new_situational_objective: SituationalObjectiveProposal | None = None


class SpeechAct(BaseModel):
    """One thing a line of speech did."""

    model_config = ConfigDict(extra="forbid")

    act: Literal["assert", "ask", "request", "offer", "promise", "threaten", "accuse", "reveal", "small_talk"]
    prop: PropositionRef | None = None
    demand: DemandRef | None = None
    sentiment: float = Field(ge=-1, le=1)


class ConversationTurn(BaseModel):
    """The talker's answer to one player line. `emotion` and `say` come first so they stream early."""

    model_config = ConfigDict(extra="forbid")

    emotion: Emotion
    say: str = Field(max_length=400)
    interpreted_acts: list[SpeechAct] = Field(default=[], max_length=3)
    decisions: list[TurnDecision] = Field(default=[], max_length=2)
    end_conversation: bool = False


class PleaTurn(BaseModel):
    """The attacker's answer to a plea (docs/04 §16)."""

    model_config = ConfigDict(extra="forbid")

    emotion: Emotion
    say: str = Field(max_length=300)
    relent: bool


class InterpretedSpeech(BaseModel):
    """The interpreter's reading of player text not addressed to one NPC."""

    model_config = ConfigDict(extra="forbid")

    acts: list[SpeechAct] = Field(default=[], max_length=4)


class SharedClaim(BaseModel):
    """A claim one side shares in an NPC exchange. Sincerity is derived, never declared."""

    model_config = ConfigDict(extra="forbid")

    prop: PropositionRef


class ConversationIntent(BaseModel):
    """One participant's opening in an NPC-to-NPC exchange (docs/03 §7)."""

    model_config = ConfigDict(extra="forbid")

    goal: str = Field(max_length=120)
    share: list[SharedClaim] = Field(default=[], max_length=3)
    ask: list[PropositionRef] = Field(default=[], max_length=2)
    request: DemandRef | None = None
    offer: DemandRef | None = None
    threat: DemandRef | None = None


class ExchangeResponse(BaseModel):
    """The receiving NPC's answer to a request, offer, threat or touchy question."""

    model_config = ConfigDict(extra="forbid")

    thought: str = Field(max_length=150)
    decision: Literal["accept", "refuse", "counter", "answer"]
    counter: DemandRef | None = None
    answer: PropositionRef | None = None


class ExchangeAnswer(BaseModel):
    """How one NPC answers another NPC's question under the disclosure rule (docs/03 §7 step 2).

    `mode` is "answer" (from belief), "reveal" (tells a secret), "cover" (tells the secret's cover
    story or a lie) or "evade". `touchy` is true when the question touched one of the NPC's secrets.
    """

    mode: Literal["answer", "reveal", "cover", "evade"]
    prop: Proposition | None = None
    touchy: bool = False


class TalkReplyRules(BaseModel):
    """Tuning values used to validate a talker reply."""

    leave_below: float
    accept_words: list[str]
    refuse_words: list[str] = []


class SceneLine(BaseModel):
    """One line of a rendered exchange scene."""

    model_config = ConfigDict(extra="forbid")

    speaker: EntityRef
    text: str = Field(max_length=240)


class ExchangeProse(BaseModel):
    """The scriptwriter's lines for an overheard NPC exchange (docs/03 §7 step 5)."""

    model_config = ConfigDict(extra="forbid")

    lines: list[SceneLine] = Field(max_length=12)


class Reflection(BaseModel):
    """The reflector's summary of recent memories, with [mem:id] citations."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(max_length=700)
    player_notes: list[str] = Field(default=[], max_length=2)


class ScoredOption(BaseModel):
    """A legal action option with its utility score for one NPC.

    `pinned` options (ones that honour an open demand or complete an objective) are always among
    the options shown to the strategist, whatever their score.
    """

    option: ActionOption
    utility: float
    pinned: bool = False


OUTPUT_MODELS: dict[str, type[BaseModel]] = {
    "StrategicDecision": StrategicDecision,
    "ConversationTurn": ConversationTurn,
    "PleaTurn": PleaTurn,
    "InterpretedSpeech": InterpretedSpeech,
    "ConversationIntent": ConversationIntent,
    "ExchangeResponse": ExchangeResponse,
    "Reflection": Reflection,
}
