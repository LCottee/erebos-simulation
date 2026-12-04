"""Rules and text helpers for conversations between two NPCs (docs/03 §7).

NPC-to-NPC conversations ("exchanges") are resolved as structured moves rather than free
dialogue. The "negotiator" LLM profile writes each side's opening and replies; this module
holds the deterministic rule for answering questions and turns demands into words for that
prompt. Each side is built from its own KnowledgeView only, so one NPC's private context never
reaches the other's prompt.
"""

from hidden_agenda.agents.models import ExchangeAnswer
from hidden_agenda.agents.prompts import name_of
from hidden_agenda.agents.talker import disclosure_mode
from hidden_agenda.content_schemas.models import DisclosureTuning
from hidden_agenda.core.models import Demand, Proposition, Relationship
from hidden_agenda.epistemics.models import KnowledgeView

BELIEVES_AT = 0.5


def believed(view: KnowledgeView, ask: Proposition) -> Proposition | None:
    """Finds what the NPC knows or believes about a question, or None if it has no answer.

    A held statement answers the question when it has the same subject and predicate, and the
    same object if the question names one. Known facts are preferred over beliefs, and only
    beliefs held with confidence of at least `BELIEVES_AT` count.
    """
    held = [
        *view.known.known_props,
        *(b.prop for b in view.known.beliefs if b.confidence >= BELIEVES_AT),
    ]
    return next(
        (
            prop
            for prop in held
            if prop.subject == ask.subject
            and prop.predicate == ask.predicate
            and ask.object in {None, prop.object}
        ),
        None,
    )


def answer_ask(
    view: KnowledgeView, ask: Proposition, asker: str, tuning: DisclosureTuning
) -> ExchangeAnswer:
    """Decides how an NPC answers another NPC's question, using the same disclosure rule as player talks (§6.1).

    A question touching one of the NPC's own secrets is answered truthfully ("reveal"), with the
    secret's cover story ("cover"), or dodged ("evade"); all three are flagged `touchy`. Any other
    question is answered from what the NPC believes when its trust in the asker reaches
    `min_trust`, and evaded otherwise.

    Args:
        view: What the answering NPC knows.
        ask: The question, as a statement whose truth is being asked about.
        asker: Actor id of the NPC asking, for example `char:okafor`.
        tuning: The disclosure thresholds.
    """
    relationship = view.relationships.get(asker, Relationship())
    entities = {ask.subject, ask.object}
    secret = next((s for s in view.secrets if entities & set(s.entities)), None)
    if secret is None:
        found = believed(view, ask) if relationship.trust >= tuning.min_trust else None
        return ExchangeAnswer(mode="answer" if found else "evade", prop=found)
    mode = disclosure_mode(secret, True, relationship, view.known.me.traits.honesty, tuning)
    if mode == "reveal":
        return ExchangeAnswer(mode="reveal", prop=believed(view, ask), touchy=True)
    if mode == "cover":
        cover = next((prop for prop in secret.cover if prop.subject == ask.subject), None)
        lie = cover or ask.model_copy(update={"negated": not ask.negated})
        return ExchangeAnswer(mode="cover", prop=lie, touchy=True)
    return ExchangeAnswer(mode="evade", touchy=True)


def demand_text(view: KnowledgeView, demand: Demand | None) -> str:
    """Describes a demand in plain words for a prompt, using the names the reading NPC knows.

    Returns "nothing" when there is no demand.
    """
    if demand is None:
        return "nothing"
    named = [
        demand.target,
        demand.item,
        demand.secret,
        demand.access_tag,
        demand.location,
        demand.door,
    ]
    words = " ".join(name_of(view, entity) for entity in named if entity)
    return f"{demand.kind.replace('_', ' ')} {words}".strip()
