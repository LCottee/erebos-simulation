"""Turns the strategist's answer into an action proposal the rules can validate (docs/03 §4.3).

The strategist is the LLM call that decides an NPC's next move. It sees up to eight legal
options labelled A to H and answers with one letter (or "none"), a private intention and
optional spoken text. This module checks that letter and builds the matching `Proposal`.
"""

from hidden_agenda.agents.models import LETTERS, StrategicDecision
from hidden_agenda.core.models import ActionOption, Proposal, Proposition, PropositionRef
from hidden_agenda.epistemics.models import KnowledgeView


def invalid_choice_reason(decision: StrategicDecision, shown: list[ActionOption]) -> str | None:
    """Checks that the chosen letter names one of the options shown in the prompt.

    Args:
        decision: The strategist's parsed answer.
        shown: The options listed in the prompt, in letter order (A first).

    Returns:
        An error message to send back to the model in the repair retry, or None if the letter is usable.
    """
    if decision.choice == "none":
        return None
    if LETTERS.index(decision.choice) >= len(shown):
        return f"choice {decision.choice} is not one of the listed options"
    return None


def chosen_option(decision: StrategicDecision, shown: list[ActionOption]) -> ActionOption | None:
    """Returns the shown option the chosen letter refers to, or None if the answer was "none" or out of range."""
    if decision.choice == "none":
        return None
    index = LETTERS.index(decision.choice)
    return shown[index] if index < len(shown) else None


def known_proposition(ref: PropositionRef | None, known_ids: set[str], predicates: set[str]) -> Proposition | None:
    """Converts a statement written by the model into a `Proposition`, if the NPC could have meant it.

    Returns None when there is no statement, or it names an entity the NPC does not know or a
    predicate that does not exist, so the model cannot invent new ids.
    """
    if ref is None:
        return None
    entities = [ref.subject] + ([ref.object] if ref.object else [])
    if ref.predicate not in predicates or any(entity not in known_ids for entity in entities):
        return None
    return Proposition(
        subject=ref.subject, predicate=ref.predicate, object=ref.object, negated=ref.negated
    )


def to_proposal(
    view: KnowledgeView,
    decision: StrategicDecision,
    option: ActionOption,
    has_text: bool,
    predicates: set[str],
) -> Proposal:
    """Builds the action proposal for the option the strategist chose.

    Args:
        view: What the deciding NPC knows.
        decision: The strategist's parsed answer.
        option: The chosen legal option.
        has_text: Whether the option's action takes free text (for example a spoken line); if so,
            the answer's text and claims are attached to the parameters.
        predicates: Every predicate name in the content, used to drop invented claims.

    Returns:
        The proposal. Claims that name entities the NPC does not know are silently dropped.
    """
    known_ids = set(view.names)
    claims = [
        prop
        for prop in (known_proposition(ref, known_ids, predicates) for ref in decision.text_claims)
        if prop is not None
    ]
    params = option.params
    if has_text:
        params = params.model_copy(update={"text": decision.text_param, "claims": claims})
    return Proposal(
        actor=view.actor,
        def_id=option.def_id,
        params=params,
        intent_id=None,
        rationale=decision.thought,
        causes=[],
        source="strategic",
    )
        
