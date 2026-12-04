"""Scores an NPC's legal action options and picks the few shown to the strategist (docs/03 §4.1).

Each option gets a utility: how much it serves the NPC's objectives, weighted by its chance of
success and the risk of being seen, plus bonuses for the NPC's traits, its current intention,
debts it owes and Storyteller nudges. The strategist (the LLM decision call) then sees only the
top few, labelled with letters.

`completes` is a deliberate approximation: an option counts as completing an objective when it
involves one of the objective's entities and its `utility.advances` tags cover every condition
the NPC believes is still unmet.
"""

from hidden_agenda.agents.models import ScoredOption
from hidden_agenda.content_schemas.models import UtilityTuning
from hidden_agenda.core.models import ActionOption, Commitment, Traits, UtilityTerm
from hidden_agenda.epistemics.conditions import condition_leaves
from hidden_agenda.epistemics.models import KnowledgeView, ObjectiveView

ALLIANCE = "alliance"
AGGRESSION_TAG = "aggression"


def trait_score(tags: list[str], traits: Traits) -> float:
    """Returns how much an NPC's personality favours an action, by summing the trait each utility tag maps to.

    For example an action tagged "helping" scores the NPC's empathy, and "betrays_ally" scores
    minus its loyalty. Tags with no mapped trait add nothing (docs/03 §4.1 trait term).
    """
    weights = {
        "aggression": traits.volatility,
        "helping": traits.empathy,
        "confront": traits.assertiveness,
        "command": traits.ambition,
        "covert": 1.0 - traits.honesty,
        "harms_wrongdoer": traits.vindictiveness,
        "betrays_ally": -traits.loyalty,
    }
    return sum(weights.get(tag, 0.0) for tag in tags)


def completes(option: ActionOption, objective: ObjectiveView, actor: str) -> bool:
    """Checks whether the NPC believes taking the option would make an unmet objective true (docs/03 §4.1)."""
    overlap = bool({*option.entities, actor} & set(objective.entities))
    unmet = set(objective.unmet_predicates)
    return overlap and not objective.believed_met and bool(unmet) and unmet <= set(option.advances)


def relevance(option: ActionOption, view: KnowledgeView, tuning: UtilityTuning) -> float:
    """Returns how much the option serves the NPC's objectives.

    For each objective, the objective's priority is multiplied by a level from tuning: completes
    it, involves its entities and advances one of its conditions, only involves its entities, or
    none of these. The best product over all objectives is returned.
    """
    entities = {*option.entities, view.actor}
    best = 0.0
    for objective in view.objectives:
        overlap = bool(entities & set(objective.entities))
        advances = bool(set(option.advances) & set(objective.predicates))
        if completes(option, objective, view.actor):
            level = tuning.completes
        elif overlap and advances:
            level = tuning.full
        elif overlap:
            level = tuning.partial
        else:
            level = tuning.none
        best = max(best, objective.priority * level)
    return best


def honours_commitment(option: ActionOption, commitment: Commitment) -> bool:
    """Checks whether the option advances one of the commitment's conditions and involves an entity it names."""
    for leaf, _ in [leaf for term in commitment.terms for leaf in condition_leaves(term)]:
        named = {
            value for value in leaf.model_dump().values() if isinstance(value, str) and ":" in value
        }
        if leaf.pred in option.advances and named & set(option.entities):
            return True
    return False


def owed_to(option: ActionOption, view: KnowledgeView) -> list[Commitment]:
    """Returns the open commitments the NPC owes to others (as debtor) that the option would honour."""
    return [
        commitment
        for commitment in view.commitments
        if commitment.debtor == view.actor
        and commitment.status == "open"
        and honours_commitment(option, commitment)
    ]


def is_ally(view: KnowledgeView, other: str, tuning: UtilityTuning) -> bool:
    """Checks whether the NPC counts another actor as an ally.

    That is the case with an open alliance commitment between them, or when the NPC's affinity
    for the other actor is at least `utility.ally_affinity`.
    """
    relationship = view.relationships.get(other)
    allied = any(
        c.kind == ALLIANCE and c.status == "open" and other in {c.debtor, c.creditor}
        for c in view.commitments
    )
    return allied or (relationship is not None and relationship.affinity >= tuning.ally_affinity)


def compliance(option: ActionOption, view: KnowledgeView, tuning: UtilityTuning) -> float:
    """Returns the pull to honour a request, order or demand that the option would satisfy (docs/03 §4.1).

    The pull is fear of, or obligation to, the actor owed, plus loyalty if that actor is an ally,
    minus the NPC's vindictiveness. The strongest pull over all honoured commitments is returned,
    or 0 if the option honours none.
    """
    traits = view.known.me.traits
    best = 0.0
    for commitment in owed_to(option, view):
        relationship = view.relationships.get(commitment.creditor)
        fear = relationship.fear if relationship else 0.0
        ally = (
            tuning.ally_compliance * traits.loyalty
            if is_ally(view, commitment.creditor, tuning)
            else 0.0
        )
        pull = tuning.compliance * max(fear, view.obligations.get(commitment.creditor, 0.0)) + ally
        best = max(best, pull - tuning.vindictive_resist * traits.vindictiveness)
    return best


def witness_factor(view: KnowledgeView, notice_p: float) -> float:
    """Returns the chance that at least one person in the room notices the NPC: 1 - (1 - notice_p)^occupants."""
    return 1.0 - (1.0 - notice_p) ** len(view.known.occupants)


def term_applies(
    term: UtilityTerm, option: ActionOption, view: KnowledgeView, tags: list[str]
) -> bool:
    """Checks whether a Storyteller utility bonus applies to this option (docs/06 §A5b).

    The Storyteller is the pacing system that nudges NPCs toward the player's part of the story.
    Its "gravity" bonuses never boost aggression against the player unless the term explicitly
    allows it (only after the player has been warned, rule S2).
    """
    if AGGRESSION_TAG in tags and option.targets_player and not term.aggression:
        return False
    match term.applies_to:
        case "targets_player":
            return option.targets_player
        case "visits_player":
            player_room = view.known.actor_locations.get(view.player_id)
            return option.targets_player or (
                player_room is not None and option.params.location == player_room
            )
        case "names_entity":
            return bool(set(option.entities) & set(term.entities))
    return option.def_id in view.act_target_defs


def score_option(
    option: ActionOption,
    view: KnowledgeView,
    tags: list[str],
    tuning: UtilityTuning,
    notice_p: float,
) -> float:
    """Returns the utility of one option for the NPC whose view this is.

    Args:
        option: The legal option to score.
        view: What the NPC knows.
        tags: The utility tags of the option's action definition (for example "covert").
        tuning: The utility weights.
        notice_p: Chance that a single onlooker notices a risky action.
    """
    traits = view.known.me.traits
    risk = option.risk * witness_factor(view, notice_p)
    utility = relevance(option, view, tuning) * option.success * (1.0 - risk * traits.caution)
    targets = set(view.intention.targets) if view.intention else set()
    if targets & set(option.entities):
        utility += tuning.intent_bonus
    utility += tuning.trait_weight * trait_score(tags, traits)
    utility += sum(term.bonus for term in view.terms if term_applies(term, option, view, tags))
    utility += compliance(option, view, tuning)
    repeats = sum(1 for label in view.last_choices[-2:] if label == option.label)
    return utility - tuning.repeat_penalty * repeats


def score_options(
    view: KnowledgeView,
    tags_by_def: dict[str, list[str]],
    tuning: UtilityTuning,
    notice_p: float,
) -> list[ScoredOption]:
    """Scores every option in the view and returns them best first; ties keep their original order.

    An option that honours an open demand or completes an objective gets `pinned=True`, so it is
    always shown to the strategist.

    Args:
        view: What the NPC knows, including its legal options.
        tags_by_def: Utility tags per action definition id (for example `"steal": ["covert"]`).
        tuning: The utility weights.
        notice_p: Chance that a single onlooker notices a risky action.
    """
    scored = [
        ScoredOption(
            option=option,
            utility=score_option(
                option, view, tags_by_def.get(option.def_id, []), tuning, notice_p
            ),
            pinned=bool(owed_to(option, view))
            or any(completes(option, o, view.actor) for o in view.objectives),
        )
        for option in view.options
    ]
    return sorted(scored, key=lambda s: -s.utility)


def shown_options(
    scored: list[ScoredOption], max_shown: int, permutation: list[int]
) -> list[ActionOption]:
    """Returns the options to list in the strategist prompt, in a shuffled order.

    Pinned options take slots first, then the best of the rest. The final order is shuffled with a
    seeded permutation so the model cannot learn that "A" is always the best option.

    Args:
        scored: Options with scores, best first.
        max_shown: How many options (letters) the prompt may list.
        permutation: A permutation of range(max_shown) drawn from the NPC's seeded random stream.
    """
    pinned = [s for s in scored if s.pinned][:max_shown]
    rest = [s for s in scored if not s.pinned][: max_shown - len(pinned)]
    top = [s.option for s in [*pinned, *rest]]
    order = [i for i in permutation if i < len(top)]
    return [top[i] for i in order]
