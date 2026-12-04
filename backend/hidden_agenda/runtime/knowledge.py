"""Builds an NPC's `KnowledgeView`, the only input its prompts may use (docs/02 §8, docs/03 §4.2).

This is the gate of the epistemic firewall: everything an NPC prompt can mention passes through
here, and it comes only from the NPC's own knowledge and senses, its own secrets and objectives,
and the actions it is legally allowed to take. The true world state never reaches a prompt.
"""

from hidden_agenda.content_schemas.models import ContentBundle, RulesTuning
from hidden_agenda.core.models import KnownWorld, ObjectiveState, PlayerProfile, UtilityTerm
from hidden_agenda.epistemics.conditions import EvalContext, KnownSource, evaluate, unmet_predicates
from hidden_agenda.epistemics.models import KnowledgeView, ObjectiveView, SecretView
from hidden_agenda.runtime.content_check import predicate_names
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.director_inputs import act_bounds, act_target_defs
from hidden_agenda.runtime.memory import retrieve
from hidden_agenda.runtime.models import CognitionState
from hidden_agenda.runtime.views import build_known_world, perceived_events
from hidden_agenda.sim.models import Event, RunState, SecretState, World
from hidden_agenda.sim.rules.legal import legal_actions

MAX_PERCEIVED = 40
ACT_TERM = "meets_act_target"
PARTNER = "{partner}"
CASED = "cased"
PULL_TERM = "names_entity"


def known_names(state: RunState, actor_id: str, entity_ids: set[str]) -> dict[str, str]:
    """Returns the display names the actor may use, by id.

    These are every crew member (names are public), every location (the station map is public) and
    the items in `entity_ids`, which should be the items the actor knows about.
    """
    world = state.world
    names = {actor.id: actor.name for actor in world.actors.values()}
    names |= {loc.id: loc.name for loc in world.locations.values()}
    names |= {
        item_id: world.items[item_id].name
        for item_id in sorted(entity_ids)
        if item_id in world.items
    }
    names[actor_id] = world.actors[actor_id].name
    return names


def secret_text(world: World, text: str, secret: SecretState) -> str:
    """Returns a secret's text with `{partner}` replaced by the name of the character the secret is about."""
    if secret.about is None or secret.about not in world.actors:
        return text
    return text.replace(PARTNER, world.actors[secret.about].name)


def secret_views(state: RunState, content: ContentBundle, actor_id: str) -> list[SecretView]:
    """Returns the secrets the actor holds and knows it holds, each with its text and cover story."""
    views: list[SecretView] = []
    for secret in sorted(state.world.secrets.values(), key=lambda s: s.id):
        definition = content.secrets.get(secret.id)
        if secret.holder != actor_id or not secret.self_aware or definition is None:
            continue
        about = [secret.about] if secret.about else []
        entities = sorted(
            {prop.subject for prop in secret.cover}
            | {prop.object for prop in secret.cover if prop.object}
            | set(about)
        )
        views.append(
            SecretView(
                id=secret.id,
                text=secret_text(state.world, definition.text, secret),
                tags=definition.tags,
                cover=secret.cover,
                entities=entities,
            )
        )
    return views


def objective_view(
    content: ContentBundle, known: KnownWorld, player_id: str, state: ObjectiveState
) -> ObjectiveView:
    """Describes one open objective as the actor sees it.

    The objective text has its `{name}` placeholders filled from the objective's bindings. Whether
    the objective is met, and which of its predicates are unmet, are judged against what the actor
    believes, not against the truth.
    """
    actor_id = known.actor
    definition = content.objectives[state.objective_id]
    belief = EvalContext(
        owner=actor_id,
        bindings=state.bindings,
        player_id=player_id,
        source=KnownSource(known=known),
    )
    text = definition.text
    for name, value in state.bindings.items():
        text = text.replace("{" + name + "}", value)
    return ObjectiveView(
        id=state.objective_id,
        text=text,
        kind=definition.kind,
        priority=state.priority,
        entities=sorted({actor_id, *state.bindings.values()}),
        predicates=sorted(set(predicate_names(definition.condition))),
        believed_met=evaluate(definition.condition, belief),
        unmet_predicates=unmet_predicates(definition.condition, belief),
    )


def obligations(world: World, rules: RulesTuning, actor_id: str) -> dict[str, float]:
    """Returns how obliged the actor feels to each creditor, from 0 to 1 (docs/02 §3).

    Obligation adds up from unspent favours and open commitments the actor owes that creditor. It is
    computed on demand and never stored.
    """
    owed: dict[str, float] = {}
    for favour in world.favours.values():
        if favour.debtor == actor_id and not favour.spent:
            owed[favour.creditor] = owed.get(favour.creditor, 0.0) + rules.obligation_per_favour
    for commitment in world.commitments.values():
        if commitment.debtor == actor_id and commitment.status == "open":
            owed[commitment.creditor] = (
                owed.get(commitment.creditor, 0.0) + rules.obligation_per_commitment
            )
    return {creditor: min(1.0, value) for creditor, value in sorted(owed.items())}


def recent_perceived(ctx: RunContext, actor_id: str, since_t: int) -> list[Event]:
    """Returns the events the actor perceived at or after game time `since_t`, oldest first, at most `MAX_PERCEIVED`."""
    picked = [
        event
        for event in ctx.events[-MAX_PERCEIVED * 4 :]
        if event.t >= since_t
        and any(perception.actor == actor_id for perception in event.perceived_by)
    ]
    return picked[-MAX_PERCEIVED:]


def sample_pull(
    ctx: RunContext, actor_id: str, known: KnownWorld
) -> tuple[list[UtilityTerm], list[str]]:
    """Returns the pull an actor exposed to the anomalous sample feels toward it (docs/05 §6.2).

    In the "anomalous sample" variant, exposure makes an NPC drawn to sample ERB-7. This returns a
    utility bonus of `anomaly.sample_pull` per exposure level on options that name the sample or the
    place the actor believes it is, plus the anomaly module's intrusive thought line, if any. Both
    are empty for an unexposed actor or when there is no scenario truth.
    """
    level = ctx.state.world.actors[actor_id].exposure_level
    if level == 0 or ctx.truth is None:
        return [], []
    world = ctx.state.world
    samples = sorted(
        item.id
        for item in world.items.values()
        if any(prop.key == CASED for prop in item.properties)
    )
    places = sorted(
        {known.item_holders[sample] for sample in samples if sample in known.item_holders}
    )
    term = UtilityTerm(
        applies_to=PULL_TERM,
        bonus=level * ctx.tuning.anomaly.sample_pull,
        entities=samples + places,
    )
    intrusion = ctx.content.anomalies[ctx.truth.anomaly.id].intrusion
    return [term], [intrusion] if intrusion else []


def build_knowledge_view(
    ctx: RunContext, actor_id: str, cognition: CognitionState, since_t: int
) -> KnowledgeView:
    """Returns one actor's `KnowledgeView` at the start of the current tick.

    Args:
        ctx: The live run context.
        actor_id: The NPC, e.g. `char:okafor`.
        cognition: The NPC's scheduling state, which supplies its last choices and recent triggers.
        since_t: Game time from which perceived events are included.
    """
    state = ctx.state
    known = build_known_world(state, actor_id, ctx.incident)
    world, minds = state.world, state.minds
    entity_ids = {*known.item_holders, *known.item_kinds}
    perceived = [
        perceived_event
        for perceived_event in perceived_events(recent_perceived(ctx, actor_id, since_t), minds)
        if perceived_event.perceiver == actor_id
    ]
    memories = retrieve(
        minds.memories.get(actor_id, []), world.t, cognition.trigger_entities, ctx.tuning.memory
    )
    terms = [
        active.term
        for active in world.director.terms
        if active.actor == actor_id and active.until_t > world.t
    ]
    act_term = any(term.applies_to == ACT_TERM for term in terms)
    pull, intrusions = sample_pull(ctx, actor_id, known)
    return KnowledgeView(
        actor=actor_id,
        known=known,
        options=legal_actions(ctx.rules(), actor_id, known),
        names=known_names(state, actor_id, entity_ids),
        secrets=secret_views(state, ctx.content, actor_id),
        objectives=[
            objective_view(ctx.content, known, ctx.player_id, objective)
            for objective in world.objectives.get(actor_id, [])
            if objective.status == "open" and objective.self_aware
        ],
        relationships={
            other: relationship
            for other, relationship in sorted(minds.relationships.get(actor_id, {}).items())
            if other != actor_id
        },
        memories=memories,
        intention=world.intentions.get(actor_id),
        last_choices=cognition.last_choices[-2:],
        triggers=cognition.triggers,
        trigger_entities=cognition.trigger_entities,
        commitments=[c for c in world.commitments.values() if actor_id in {c.debtor, c.creditor}],
        obligations=obligations(world, ctx.tuning.rules, actor_id),
        terms=terms + pull,
        intrusions=intrusions,
        act_target_defs=sorted(act_target_defs(ctx, act_bounds(ctx)[1])) if act_term else [],
        player_id=ctx.player_id,
        player_profile=minds.player_profiles.get(actor_id, PlayerProfile()),
        perceived=perceived,
    )
