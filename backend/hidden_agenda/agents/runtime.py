"""Helpers for one NPC's turn: a reactive rule first, then the strategist LLM call, then routine (docs/03 §2).

The strategist is the LLM call that picks an NPC's next action from a short lettered list.
When it is not called or does not produce a usable answer, the NPC falls back to a reactive
rule or its daily routine. Everything here reads only the NPC's KnowledgeView and
content, never the true world state.
"""

from hidden_agenda.agents.prompts import SECTIONS, PromptKit, render_messages
from hidden_agenda.agents.reactive import reactive_option
from hidden_agenda.agents.routine import routine_option
from hidden_agenda.content_schemas.models import ActorTemplate, ContentBundle
from hidden_agenda.core.models import ActionOption, Proposal
from hidden_agenda.epistemics.models import KnowledgeView
from hidden_agenda.llm.models import ChatMessage



def strategist_messages(
    view: KnowledgeView, persona: ActorTemplate, content: ContentBundle, shown: list[ActionOption]
) -> list[ChatMessage]:
    """Builds the strategist prompt messages listing `shown` as lettered options."""
    tuning = content.tuning
    kit = PromptKit(persona, tuning.prompt, tuning.odds, shown)
    return render_messages(content.prompts["strategist"], view, kit, SECTIONS)


def fallback_option(
    view: KnowledgeView, persona: ActorTemplate, content: ContentBundle, home: str
) -> tuple[ActionOption | None, str]:
    """Picks an option without the LLM and says where it came from.

    Returns:
        The option (None if routine has nothing legal to offer) and its source, "reactive" or "routine".
    """
    reactive = reactive_option(view, content.reactive_rules, content.locations, content.tuning)
    if reactive is not None:
        return reactive[0], "reactive"
    return routine_option(view, persona.routine, content.locations, home), "routine"


def option_proposal(
    view: KnowledgeView, option: ActionOption, source: str, rationale: str | None
) -> Proposal:
    """Builds the action proposal for a rule-based option.

    Args:
        view: What the NPC knows.
        option: The chosen legal option.
        source: "reactive" for a reactive rule; any other value is recorded as "routine".
        rationale: A short reason kept for the debrief, if any.
    """
    return Proposal(
        actor=view.actor,
        def_id=option.def_id,
        params=option.params,
        intent_id=None,
        rationale=rationale,
        causes=[],
        source="reactive" if source == "reactive" else "routine",
    )
    
