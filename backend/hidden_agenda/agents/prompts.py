"""Renders the sections of an NPC's LLM prompt from what that NPC knows (docs/03 §4.2).

Each section function takes the NPC's KnowledgeView (its knowledge, beliefs, memories and own
secrets, never the true world state) and returns a block of text such as "persona" or
"beliefs". Numbers are turned into words ("certain", "anxious") so small models read them
reliably. Fixed prose (system rules, section headers, the task line) lives in
content/prompts/<profile>.yaml, where a profile is one LLM role such as "strategist".
"""

import re
from collections.abc import Callable

from hidden_agenda.agents.models import LETTERS
from hidden_agenda.content_schemas.models import (
    ActorTemplate,
    OddsTuning,
    PromptTemplate,
    PromptTuning,
)
from hidden_agenda.core.models import ActionOption, Proposition, Relationship
from hidden_agenda.epistemics.models import KnowledgeView
from hidden_agenda.llm.models import ChatMessage

MINUTES_PER_HOUR = 60
REFLECTION_KIND = "reflection"
CITATION_MARK = re.compile(r"\s*\[mem:[^\]\s]+\]")


class PromptKit:
    """The inputs a section renderer needs besides the KnowledgeView.

    Holds the NPC's character sheet (`persona`), the thresholds for turning numbers into words
    (`words`, `odds`) and the options shown in this prompt (`shown`), in letter order.
    """

    def __init__(
        self,
        persona: ActorTemplate,
        words: PromptTuning,
        odds: OddsTuning,
        shown: list[ActionOption],
    ) -> None:
        """Bundles the fixed inputs of one prompt."""
        self.persona = persona
        self.words = words
        self.odds = odds
        self.shown = shown


def clock(t: int) -> str:
    """Formats a game time `t` (minutes since 00:00 on day 1) as "HH:MM"."""
    return f"{t // MINUTES_PER_HOUR % 24:02d}:{t % MINUTES_PER_HOUR:02d}"


def name_of(view: KnowledgeView, entity: str | None) -> str:
    """Returns the display name the NPC knows for an entity id, or the id itself if it knows no name."""
    return view.names.get(entity or "", entity or "")


def prop_text(view: KnowledgeView, prop: Proposition) -> str:
    """Renders a proposition (a subject-predicate-object statement) as a short readable line.

    For example "Okafor was at Lab B (02:10-02:40)", prefixed with "NOT" when negated.
    """
    words = [name_of(view, prop.subject), prop.predicate.replace("_", " ")]
    if prop.object:
        words.append(name_of(view, prop.object))
    if prop.t_from is not None:
        words.append(f"({clock(prop.t_from)}-{clock(prop.t_to or prop.t_from)})")
    text = " ".join(words)
    return f"NOT {text}" if prop.negated else text


def belief_word(confidence: float, words: PromptTuning) -> str:
    """Turns a belief confidence (0 to 1) into "certain", "think", "suspect" or "doubt"."""
    thresholds = words.belief_words
    if confidence >= thresholds.certain:
        return "certain"
    if confidence >= thresholds.think:
        return "think"
    return "suspect" if confidence >= thresholds.suspect else "doubt"


def stress_word(stress: float, words: PromptTuning) -> str:
    """Turns a stress level into "calm", "tense", "anxious" or "desperate"."""
    thresholds = words.stress_words
    if stress >= thresholds.desperate:
        return "desperate"
    if stress >= thresholds.anxious:
        return "anxious"
    return "tense" if stress >= thresholds.tense else "calm"


def relationship_words(relationship: Relationship, words: PromptTuning) -> str:
    """Describes feelings toward another actor in words.

    Trust, affinity and fear become phrases like "trusts, dislikes, wary of", followed by any
    long-standing labels such as "lover" or "crush".
    """
    thresholds = words.rel_words
    if relationship.trust >= thresholds.trust.trusts:
        trust = "trusts"
    else:
        trust = (
            "distrusts" if relationship.trust < thresholds.trust.distrusts_below else "unsure of"
        )
    if relationship.affinity >= thresholds.affinity.likes:
        liking = "likes"
    else:
        liking = (
            "dislikes" if relationship.affinity <= thresholds.affinity.dislikes_below else "neutral"
        )
    fear = ""
    if relationship.fear >= thresholds.fear.afraid_of:
        fear = ", afraid of"
    elif relationship.fear >= thresholds.fear.wary_of:
        fear = ", wary of"
    labels = f"; {', '.join(sorted(relationship.labels))}" if relationship.labels else ""
    return f"{trust}, {liking}{fear}{labels}"


def odds_word(success: float, odds: OddsTuning) -> str:
    """Turns an action's success chance (0 to 1) into "low", "medium" or "high"."""
    if success < odds.low_below:
        return "low"
    return "medium" if success < odds.medium_below else "high"


def persona_section(view: KnowledgeView, kit: PromptKit) -> str:
    """Renders who the NPC is: name, public role, age and speaking voice.

    It never changes during a run, so it stays at the start of the prompt where the model
    server can reuse its cached prefix.
    """
    del view
    persona = kit.persona
    return f"You are {persona.name}, {persona.public_role} ({persona.age_band}).\nVoice: {persona.voice.strip()}"


def goals_section(view: KnowledgeView, kit: PromptKit) -> str:
    """Renders the NPC's own secrets, any intrusive lines from the run's anomaly, and its objectives."""
    del kit
    lines = [f"Secret: {secret.text}" for secret in view.secrets] + view.intrusions
    lines += [
        f"Objective ({o.kind}{', believed met' if o.believed_met else ''}): {o.text}"
        for o in view.objectives
    ]
    return "\n".join(lines) or "No secrets or objectives."


def state_section(view: KnowledgeView, kit: PromptKit) -> str:
    """Renders the current situation: time, deadline, room, company, status, mood, inventory and access."""
    me = view.known.me
    items = ", ".join(name_of(view, item) for item in me.inventory) or "nothing"
    here = ", ".join(name_of(view, actor) for actor in view.known.occupants) or "nobody"
    return (
        f"Time {clock(view.known.t)}; the aircraft lands at {clock(view.known.deadline_t)}.\n"
        f"You are in {name_of(view, me.location)} with {here}. Status {me.status}, "
        f"feeling {stress_word(me.stress, kit.words)}.\nCarrying {items}. "
        f"Access: {', '.join(sorted(me.access)) or 'none'}."
    )


def beliefs_section(view: KnowledgeView, kit: PromptKit) -> str:
    """Renders the NPC's most confident beliefs, with confidence given as a word."""
    ranked = sorted(view.known.beliefs, key=lambda b: -b.confidence)[: kit.words.max_beliefs]
    lines = [
        f"- You {belief_word(belief.confidence, kit.words)}: {prop_text(view, belief.prop)}"
        for belief in ranked
    ]
    return "\n".join(lines) or "Nothing beyond what you have seen."


def memory_section(view: KnowledgeView, kit: PromptKit) -> str:
    """Renders the latest reflection (a summary of earlier memories), then recent raw memories, oldest first."""
    del kit
    reflections = [m for m in view.memories if m.kind == REFLECTION_KIND]
    raw = sorted((m for m in view.memories if m.kind != REFLECTION_KIND), key=lambda m: m.t)
    lines = [
        f"Your summary so far: {CITATION_MARK.sub('', m.summary).strip()}" for m in reflections[-1:]
    ]
    lines += [f"- {clock(m.t)} {m.summary}" for m in raw]
    return "\n".join(lines) or "Nothing notable yet."


def recent_section(view: KnowledgeView, kit: PromptKit) -> str:
    """Renders the memories a new reflection must summarise, each with the id it must cite as [mem:id]."""
    del kit
    return "\n".join(
        f"[{m.id}] {clock(m.t)} {m.summary}" for m in sorted(view.memories, key=lambda m: m.t)
    )


def social_section(view: KnowledgeView, kit: PromptKit) -> str:
    """Renders feelings toward each known actor, then the open commitments (debts, promises, alliances)."""
    lines = [
        f"- {name_of(view, other)}: {relationship_words(relationship, kit.words)}"
        for other, relationship in sorted(view.relationships.items())
    ]
    lines += [
        f"- Commitment ({c.kind}) between {name_of(view, c.debtor)} and {name_of(view, c.creditor)}"
        for c in view.commitments
        if c.status == "open"
    ]
    return "\n".join(lines) or "No strong feelings about anyone."


def intention_section(view: KnowledgeView, kit: PromptKit) -> str:
    """Renders the NPC's current private intention (its one-sentence plan) and its last two choices."""
    del kit
    current = view.intention.text if view.intention else "none"
    last = "; ".join(view.last_choices[-2:]) or "none"
    return f"Your intention: {current}\nYour last choices: {last}"


def trigger_section(view: KnowledgeView, kit: PromptKit) -> str:
    """Renders the events that prompted this decision."""
    del kit
    return "\n".join(f"- {trigger}" for trigger in view.triggers) or "- Time passes."


def options_section(view: KnowledgeView, kit: PromptKit) -> str:
    """Renders the shown options as lettered lines with their odds of success in words."""
    del view
    return "\n".join(
        f"{LETTERS[index]}. {option.label} (odds {odds_word(option.success, kit.odds)})"
        for index, option in enumerate(kit.shown)
    )


def names_section(view: KnowledgeView, kit: PromptKit) -> str:
    """Renders every entity id the NPC can refer to, with its name, one per line."""
    del kit
    return "\n".join(f"{entity}: {name}" for entity, name in sorted(view.names.items()))


SECTIONS: dict[str, Callable[[KnowledgeView, PromptKit], str]] = {
    "persona": persona_section,
    "goals": goals_section,
    "state": state_section,
    "beliefs": beliefs_section,
    "memory": memory_section,
    "recent": recent_section,
    "social": social_section,
    "intention": intention_section,
    "trigger": trigger_section,
    "options": options_section,
    "names": names_section,
}


def render_messages(
    template: PromptTemplate,
    view: KnowledgeView,
    kit: PromptKit,
    sections: dict[str, Callable[[KnowledgeView, PromptKit], str]],
    task: str | None = None,
    fields: dict[str, str] | None = None,
) -> list[ChatMessage]:
    """Builds the chat messages for one prompt: a system message, then one user message.

    The user message holds the template's sections in order, each under its header, followed by
    the task line. The persona section comes first so the cached prompt prefix stays stable.

    Args:
        template: The profile's prompt file (system text, section order, headers, task).
        view: What the NPC knows.
        kit: The other renderer inputs.
        sections: Renderer function per section name, usually `SECTIONS`.
        task: Replaces the template's task line when given.
        fields: Values for placeholders in the task line, in addition to `{name}`.
    """
    parts = [f"{template.headers[name]}\n{sections[name](view, kit)}" for name in template.sections]
    parts.append((task or template.task).format_map({"name": kit.persona.name, **(fields or {})}))
    return [
        ChatMessage(role="system", content=template.system.strip()),
        ChatMessage(role="user", content="\n\n".join(parts)),
    ]
