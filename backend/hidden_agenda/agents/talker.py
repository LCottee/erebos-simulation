"""Player-to-NPC conversations: the disclosure gate, the talker prompt and checks on its answer (docs/03 §6).

The "talker" is the LLM profile that voices an NPC replying to the player, one line at a time.
Before the model speaks, the disclosure gate decides for each of the NPC's secrets what the NPC
may do with it on this line ("reveal", "cover", "evade" or "conceal"). A secret's real text
reaches the prompt only in "reveal" mode; otherwise the talker sees the cover story, a note to
dodge the subject, or nothing. After the model answers, deterministic checks cut any slip of a
guarded keyword and keep only claims about entities the NPC knows.
"""

import re

from pydantic import BaseModel

from hidden_agenda.agents.decisions import known_proposition
from hidden_agenda.agents.models import ConversationTurn
from hidden_agenda.agents.prompts import belief_word, clock, name_of, prop_text
from hidden_agenda.content_schemas.models import (
    ActorTemplate,
    DisclosureTuning,
    PromptTemplate,
    PromptTuning,
    TalkerTuning,
)
from hidden_agenda.core.models import DemandRef, Proposition, Relationship
from hidden_agenda.epistemics.models import KnowledgeView, SecretView
from hidden_agenda.epistemics.topics import named_entities
from hidden_agenda.llm.models import ChatMessage

Mode = str
CRIME_TAG = "crime"
CLAIM_ACTS = {"assert", "accuse", "reveal"}
CLAIM_DECISIONS = {"assert_claim", "lie"}


class TranscriptEntry(BaseModel):
    """One line of the current conversation, as the NPC heard it."""

    speaker: str
    text: str


class TalkInput(BaseModel):
    """Everything the talker prompt needs besides the NPC's KnowledgeView.

    `patience` is how much longer the NPC is willing to talk; `modes` maps each of the NPC's
    secret ids to its disclosure mode for this line.
    """

    view: KnowledgeView
    persona: ActorTemplate
    player_text: str
    transcript: list[TranscriptEntry]
    patience: float
    modes: dict[str, Mode]


class TalkOutcome(BaseModel):
    """The result of one player line and NPC reply, after the rules have checked the model's answer.

    `npc_claims` and `player_claims` are statements each side made, `taken_as` lists how the
    NPC understood the player's line, `accepted` holds the player requests the NPC agreed to, and
    `slipped` is true when the reply was cut because it started to give away a guarded secret.
    """

    say: str
    emotion: str
    npc_claims: list[Proposition] = []
    player_claims: list[Proposition] = []
    taken_as: list[str] = []
    accepted: list[DemandRef] = []
    end: bool = False
    slipped: bool = False


def topic_entities(view: KnowledgeView, text: str) -> set[str]:
    """Returns the ids of known entities whose name, or a word of their name, appears in the player's text."""
    return named_entities(view.names, text)


def disclosure_mode(
    secret: SecretView,
    touched: bool,
    relationship: Relationship,
    honesty: float,
    tuning: DisclosureTuning,
) -> Mode:
    """Decides what an NPC does with one secret when talking (docs/03 §6.1).

    Returns "conceal" when the conversation does not touch the secret. Otherwise "reveal" if the
    NPC trusts the listener enough and the secret is not a crime, else "cover" (tell the cover
    story) for a dishonest NPC or "evade" (dodge the subject) for an honest one.

    Args:
        secret: One of the NPC's own secrets.
        touched: Whether the current line is about this secret.
        relationship: The NPC's feelings toward the listener.
        honesty: The NPC's honesty trait.
        tuning: The trust and honesty thresholds.
    """
    if not touched:
        return "conceal"
    if relationship.trust >= tuning.reveal_trust and CRIME_TAG not in secret.tags:
        return "reveal"
    return "cover" if honesty < tuning.lie_below_honesty else "evade"


def disclosure_modes(
    view: KnowledgeView, text: str, keywords: dict[str, list[str]], tuning: DisclosureTuning
) -> dict[str, Mode]:
    """Returns the disclosure mode of each of the NPC's secrets for one player line.

    A secret counts as touched when the line names one of its entities or matches one of its
    keyword patterns.

    Args:
        view: What the NPC knows.
        text: The player's line.
        keywords: Regular expressions per secret id that signal the secret is being discussed.
        tuning: The disclosure thresholds.
    """
    topic = topic_entities(view, text)
    relationship = view.relationships.get(view.player_id, Relationship())
    honesty = view.known.me.traits.honesty
    return {
        secret.id: disclosure_mode(
            secret,
            bool(topic & set(secret.entities))
            or any(re.search(k, text) for k in keywords.get(secret.id, [])),
            relationship,
            honesty,
            tuning,
        )
        for secret in view.secrets
    }


def guard_lines(talk: TalkInput, headers: dict[str, str]) -> list[str]:
    """Renders the "guard" prompt section: one instruction per secret, worded for its disclosure mode."""
    view = talk.view
    lines: list[str] = []
    for secret in view.secrets:
        mode = talk.modes.get(secret.id, "conceal")
        cover = (
            "; ".join(prop_text(view, prop) for prop in secret.cover) or "you were where you said"
        )
        entity = name_of(view, secret.entities[0]) if secret.entities else "that"
        lines.append(
            headers[f"guard_{mode}"].format_map(
                {"text": secret.text, "cover": cover, "entity": entity}
            )
        )
    return lines or [headers["guard_conceal"]]


def patience_word(patience: float, headers: dict[str, str], tuning: TalkerTuning) -> str:
    """Describes the NPC's remaining patience with a phrase from the prompt file (patient, short or leaving)."""
    if patience < tuning.leave_below:
        return headers["patience_leaving"]
    return (
        headers["patience_short"]
        if patience < tuning.patience_base
        else headers["patience_patient"]
    )


def talker_sections(
    talk: TalkInput, headers: dict[str, str], words: PromptTuning, talker: TalkerTuning
) -> dict[str, str]:
    """Renders the text of every talker prompt section, keyed by section name.

    The NPC's intention is replaced by a placeholder when it targets an entity tied to a secret
    the NPC is not revealing, so the plan cannot leak through the reply.
    """
    view = talk.view
    hidden = {
        entity for s in view.secrets if talk.modes.get(s.id) != "reveal" for entity in s.entities
    }
    intention = view.intention
    shown_intention = (
        intention.text
        if intention and not hidden & set(intention.targets)
        else headers["intention_hidden"]
    )
    relationship = view.relationships.get(view.player_id, Relationship())
    beliefs = sorted(view.known.beliefs, key=lambda b: -b.confidence)[: words.talker_beliefs]
    return {
        "persona": f"You are {talk.persona.name}, {talk.persona.public_role}. {talk.persona.voice.strip()}",
        "did": "\n".join(f"{e.slot}: {name_of(view, e.location)}" for e in view.timeline) or "-",
        "intention": shown_intention if intention else "none",
        "player": f"trust {relationship.trust:.1f}, affinity {relationship.affinity:.1f}",
        "guard": "\n".join(guard_lines(talk, headers)),
        "beliefs": "\n".join(
            f"- {belief_word(b.confidence, words)}: {prop_text(view, b.prop)}" for b in beliefs
        )
        or "-",
        "known": ", ".join(f"{k}={v}" for k, v in sorted(view.names.items())),
        "state": f"{clock(view.known.t)} in {name_of(view, view.known.me.location)}; "
        f"you are {patience_word(talk.patience, headers, talker)}.",
        "transcript": "\n".join(
            f"{e.speaker}: {e.text}" for e in talk.transcript[-talker.transcript_turns :]
        )
        or "-",
        "player_says": talk.player_text,
    }


def talker_messages(
    template: PromptTemplate,
    talk: TalkInput,
    words: PromptTuning,
    talker: TalkerTuning,
    example: str,
) -> list[ChatMessage]:
    """Builds the talker chat messages, with unchanging sections first and the player's line last.

    That order lets the model server reuse its cache of the prompt prefix between lines.

    Args:
        template: The talker prompt file.
        talk: The conversation inputs.
        words: Thresholds for turning numbers into words.
        talker: Talker tuning (transcript length, patience thresholds).
        example: A sample reply in the NPC's voice, filled into the task line.
    """
    sections = talker_sections(talk, template.headers, words, talker)
    parts = [f"{template.headers[name]}\n{sections[name]}" for name in template.sections]
    task = template.task.format_map(
        {
            "name": talk.persona.name,
            "voice_tags": ", ".join(talk.persona.voice_tags),
            "example": example,
        }
    )
    return [
        ChatMessage(role="system", content=template.system.strip()),
        ChatMessage(role="user", content="\n\n".join([*parts, task])),
    ]


def guard_say(say: str, guarded: list[str], deflect: str) -> tuple[str, bool]:
    """Cuts a reply before the first match of any guarded keyword pattern and ends it with a deflecting line.

    Returns:
        The possibly shortened reply, and whether it was cut.
    """
    hits = [match.start() for pattern in guarded if pattern and (match := re.search(pattern, say))]
    if not hits:
        return say, False
    return f"{say[: min(hits)].rstrip()} {deflect}".strip(), True


def accepted_requests(turn: ConversationTurn, accept_words: list[str]) -> list[DemandRef]:
    """Returns the player requests the NPC's reply agrees to.

    A reply that plainly agrees (its first word is in `accept_words`, such as "yes") counts as
    accepting even when the model's structured `decisions` say it refused.
    """
    first = re.match(r"\W*(\w+)", turn.say.lower())
    says_yes = first is not None and first.group(1) in accept_words
    kinds = {"accept_request"} | ({"refuse_request"} if says_yes else set())
    acts = turn.interpreted_acts
    accepted: list[DemandRef] = []
    for decision in turn.decisions:
        asked = (
            acts[decision.request_index]
            if decision.request_index is not None and 0 <= decision.request_index < len(acts)
            else None
        )
        demand = decision.demand or (asked.demand if asked is not None else None)
        if decision.kind in kinds and demand is not None:
            accepted.append(demand)
    return accepted


def check_talker_reply(
    turn: ConversationTurn,
    talk: TalkInput,
    keywords: dict[str, list[str]],
    predicates: set[str],
    leave_below: float,
    accept_words: list[str],
) -> TalkOutcome:
    """Applies the deterministic checks of docs/03 §6.3 to the talker's answer.

    Cuts any slip of a secret that is not being revealed, keeps only claims about known entities
    with real predicates, works out which player requests were accepted, and lets the NPC end
    the conversation only when its patience is below `leave_below`.

    Args:
        turn: The talker's parsed answer.
        talk: The inputs the prompt was built from.
        keywords: Regular expressions per secret id that would give the secret away.
        predicates: Every predicate name in the content.
        leave_below: Patience below which the NPC may walk away.
        accept_words: First words that count as agreeing to a request.
    """
    known = set(talk.view.names)
    guarded = [
        pattern
        for secret_id, mode in talk.modes.items()
        if mode != "reveal"
        for pattern in keywords.get(secret_id, [])
    ]
    deflect = talk.persona.deflect_lines[0] if talk.persona.deflect_lines else ""
    say, slipped = guard_say(turn.say, guarded, deflect)
    player_claims: list[Proposition] = []
    taken_as: list[str] = []
    for act in turn.interpreted_acts:
        prop = known_proposition(act.prop, known, predicates)
        taken_as.append(f"{act.act}: {prop_text(talk.view, prop)}" if prop else act.act)
        if prop is not None and act.act in CLAIM_ACTS:
            player_claims.append(prop)
    npc_claims = [
        prop
        for decision in turn.decisions
        if decision.kind in CLAIM_DECISIONS
        and (prop := known_proposition(decision.prop, known, predicates)) is not None
    ]
    return TalkOutcome(
        say=say,
        emotion=turn.emotion,
        npc_claims=npc_claims,
        player_claims=player_claims,
        taken_as=taken_as,
        accepted=accepted_requests(turn, accept_words),
        end=turn.end_conversation and talk.patience < leave_below,
        slipped=slipped,
    )
