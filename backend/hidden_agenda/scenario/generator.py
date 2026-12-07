"""Generates the hidden starting state of a run from a seed (docs/05 §3).

One generation attempt picks an anomaly module (the run's uncanny element) and an incident (the
crime planned for the night), assigns the NPCs to the incident's role slots (culprit, accomplice,
and so on), deals secrets and abilities, seeds relationships, plays the night through the real
action rules (`scenario.night`), places the evidence the night left behind, and gives everyone
objectives. `scenario.validator` then checks the result is solvable; failed attempts are retried
with a new attempt number. Not implemented yet: the four forced relationship kinds and the
flavour-text pass.
"""

import numpy as np

from hidden_agenda.content_schemas.models import (
    ContentBundle,
    EvidenceNode,
    IncidentTemplate,
    SecretDef,
)
from hidden_agenda.core.models import (
    DeckState,
    ItemProperty,
    ObjectiveState,
    Proposition,
    PublicIncident,
    Relationship,
)
from hidden_agenda.epistemics.models import Fact, KnowledgeEntry
from hidden_agenda.runtime.ids import next_id
from hidden_agenda.scenario.anomalies import ANOMALIES
from hidden_agenda.scenario.draft import Draft, clock_minutes
from hidden_agenda.scenario.models import (
    AnomalyTruth,
    EvidenceInstance,
    GeneratedScenario,
    GenerationFailed,
    NightResult,
    ScenarioTruth,
)
from hidden_agenda.scenario.night import group_passes, rule_context, run_night
from hidden_agenda.scenario.validator import conflict_count, validate
from hidden_agenda.sim.models import (
    AbilityState,
    Actor,
    ErasedWindow,
    Event,
    Item,
    LogAppended,
    RecordingAdded,
    RuleContext,
    SecretState,
)

CULPRIT = "culprit"
GENERATOR_SALT = 0x5CE7
WAS_AT_PREDICATE = "was_at"
HAS_PROPERTY_PREDICATE = "has_property"
LOVER = "lover"
ERASED_TAG = "erased_footage"
ERASED_PREDICATE = "erased"
ADMIN_TAG = "admin"
CRUSH = "crush"


def scenario_rng(seed: int, attempt: int) -> np.random.Generator:
    """Returns the random generator for one generation attempt, derived only from the seed and attempt number."""
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([seed, attempt, GENERATOR_SALT])))


def anomaly_only_secrets(content: ContentBundle) -> set[str]:
    """Returns the secret ids that only an anomaly module hands out (to the actor its truth drew).

    These are never dealt from the general secret pool.
    """
    return {dealt.secret for module in content.anomalies.values() for dealt in module.secrets}


def dealable(draft: Draft, secret_id: str, module_id: str) -> bool:
    """Checks whether a secret is already dealt, or could still be dealt from the pool under this anomaly module."""
    if secret_id in draft.world.secrets:
        return True
    module = draft.content.secrets[secret_id].module
    return secret_id not in anomaly_only_secrets(draft.content) and module in (None, module_id)


def eligible_for(ctx: RuleContext, actor: Actor, secret: SecretDef) -> bool:
    """Checks whether an actor may hold a pool secret.

    The player may only hold secrets marked `player_eligible`, and the secret's `requires` check
    group must pass for the actor.
    """
    human = actor.controller == "human"
    return (secret.player_eligible or not human) and (
        secret.requires is None or group_passes(ctx, actor.id, secret.requires)
    )


def deal(draft: Draft, secret_id: str, holder: str, self_aware: bool = True) -> None:
    """Gives a secret to its holder in the draft world.

    A partner secret (an affair or a crush) also draws the other actor it is about.

    Args:
        self_aware: False when the holder does not know they hold the secret (an unaware synthetic).
        draft: The scenario draft being built.
        holder: The actor receiving the secret.
        secret_id: The secret definition id.
    """
    definition = draft.content.secrets[secret_id]
    about = None
    if definition.partner is not None:
        world = draft.world
        others = sorted(
            a
            for a in world.actors
            if a != holder and (definition.partner == "one_way" or world.actors[a].controller != "human")
        )
        about = others[int(draft.rng.integers(len(others)))] if others else None
    draft.world.secrets[secret_id] = SecretState(
        id=secret_id,
        holder=holder,
        self_aware=self_aware,
        cover=list(definition.cover_extra),
        about=about,
    )


def deal_anomaly_secrets(draft: Draft, anomaly: AnomalyTruth) -> None:
    """Gives the anomaly module's own secrets to the actors its truth drew (docs/05 §6).

    A holder is aware of the secret only when the truth matches the secret's `aware_when` details,
    so an unaware synthetic crew member holds its secret without knowing it.
    """
    module = draft.content.anomalies.get(anomaly.id)
    for dealt in module.secrets if module else []:
        holder = anomaly.details.get(dealt.to)
        if holder is not None and holder in draft.world.actors:
            aware = all(anomaly.details.get(key) == value for key, value in dealt.aware_when.items())
            deal(draft, dealt.secret, holder, self_aware=aware)


def assign_roles(draft: Draft, incident: IncidentTemplate, module_id: str) -> None:
    """Shuffles the NPCs into a random order, then fills the role slots that need a secret, and the culprit slot.

    This runs before the general secret pool is dealt, so the culprit can later draw a motive
    secret. A slot listed in `requires_secret` goes to the holder of one of those secrets if it is
    already dealt; otherwise it goes to the first free NPC eligible for one, who is dealt it now.
    The player never fills a slot.

    Raises:
        GenerationFailed: If nobody can take a slot's secret.
    """
    npcs = sorted(a.id for a in draft.world.actors.values() if a.controller != "human")
    draft.order = [npcs[int(i)] for i in draft.rng.permutation(len(npcs))]
    draft.roles = {}
    ctx = rule_context(draft, draft.world)
    for slot, secret_ids in incident.requires_secret.items():
        held = [draft.world.secrets[s].holder for s in secret_ids if s in draft.world.secrets]
        free = [a for a in draft.order if a not in draft.roles.values()]
        options = [
            (actor, secret_id) for actor in free for secret_id in secret_ids
            if dealable(draft, secret_id, module_id)
            and eligible_for(ctx, draft.world.actors[actor], draft.content.secrets[secret_id])
        ]  # fmt: skip
        if held:
            draft.roles[slot] = held[0]
        elif options:
            draft.roles[slot] = options[0][0]
            deal(draft, options[0][1], options[0][0])
        else:
            raise GenerationFailed(f"nobody can hold the secret slot {slot} needs")
    free = [a for a in draft.order if a not in draft.roles.values()]
    if CULPRIT in incident.slots and CULPRIT not in draft.roles and CULPRIT not in incident.slot_requires and free:
        draft.roles[CULPRIT] = free[0]


def fill_slots(draft: Draft, incident: IncidentTemplate) -> None:
    """Fills the remaining role slots from the shuffled NPC order.

    Slots with `slot_requires` checks go first, each to the first free NPC who passes them; the
    rest go to the remaining NPCs in order. This runs after secrets are dealt because some checks
    (such as `has_admin`) read them.

    Raises:
        GenerationFailed: If no NPC fits a slot.
    """
    ctx = rule_context(draft, draft.world)
    for slot, group in incident.slot_requires.items():
        taken = set(draft.roles.values())
        fits = [a for a in draft.order if a not in taken and group_passes(ctx, a, group)]
        if not fits:
            raise GenerationFailed(f"no NPC fits slot {slot}")
        draft.roles[slot] = fits[0]
    free = [a for a in draft.order if a not in draft.roles.values()]
    rest = [slot for slot in incident.slots if slot not in draft.roles]
    draft.roles.update(zip(rest, free, strict=False))


def assign_secrets(draft: Draft, module_id: str) -> None:
    """Deals one secret from the general pool to each actor who holds none yet.

    The culprit is offered motive secrets first and the player only player-eligible ones. Only
    secrets tied to no anomaly module or to this run's module are dealt, and only to actors who
    pass the secret's `requires` checks. An actor with no eligible secret gets none.
    """
    anomaly_only = anomaly_only_secrets(draft.content)
    pool = [
        s for s in sorted(draft.content.secrets.values(), key=lambda s: s.id)
        if s.id not in draft.world.secrets and s.id not in anomaly_only and s.module in (None, module_id)
    ]  # fmt: skip
    taken = set(draft.world.secrets)
    held = {s.holder for s in draft.world.secrets.values()}
    ctx = rule_context(draft, draft.world)
    actors = sorted(draft.world.actors.values(), key=lambda a: (a.id != draft.roles.get(CULPRIT), a.id))
    for actor in (a for a in actors if a.id not in held):
        eligible = [s for s in pool if s.id not in taken and eligible_for(ctx, actor, s)]
        eligible = [s for s in eligible if not s.incident_only]
        if actor.id == draft.roles.get(CULPRIT):
            eligible = [s for s in eligible if any(tag.startswith("motive") for tag in s.tags)] or eligible
        if not eligible:
            continue
        secret = eligible[int(draft.rng.integers(len(eligible)))]
        taken.add(secret.id)
        deal(draft, secret.id, actor.id)


def deal_incident_secret(draft: Draft, incident: IncidentTemplate) -> None:
    """Protects the culprit's role in the incident when that night event is remembered."""
    culprit = draft.roles.get(CULPRIT)
    if culprit is None or incident.culprit_secret is None:
        return
    take = next((step for step in incident.steps if step.do == "take"), None)
    aware = take is None or take.remembered
    deal(draft, incident.culprit_secret, culprit, self_aware=aware)


def grant(draft: Draft, actor_id: str, ability_id: str, unlocked: bool = True) -> None:
    """Gives an actor an ability with the number of uses on its ability card, unless they already hold it.

    Args:
        unlocked: False for an ability the actor holds but cannot use until something unlocks it.
        ability_id: The ability definition id.
        actor_id: The actor id.
        draft: The scenario draft being built.
    """
    actor = draft.world.actors[actor_id]
    if any(a.ability_id == ability_id for a in actor.abilities):
        return
    uses = draft.content.abilities[ability_id].uses
    actor.abilities.append(AbilityState(ability_id=ability_id, uses_left=uses, unlocked=unlocked))


def grant_abilities(draft: Draft, anomaly: AnomalyTruth) -> None:
    """Gives actors the abilities that come with their role, their secrets and the anomaly (docs/04 §4.2).

    Also adds any item properties the anomaly module defines to the items in the world.
    """
    content = draft.content
    for role in sorted(content.roles.values(), key=lambda r: r.id):
        for ability_id in role.abilities if role.slot in draft.roles else []:
            grant(draft, draft.roles[role.slot], ability_id)
    for state in sorted(draft.world.secrets.values(), key=lambda s: s.id):
        for ability_id in content.secrets[state.id].abilities:
            grant(draft, state.holder, ability_id)
    module = content.anomalies.get(anomaly.id)
    if module is None:
        return
    for module_grant in module.grants:
        matches = all(anomaly.details.get(key) == value for key, value in module_grant.when.items())
        if matches and anomaly.details.get(module_grant.to) in draft.world.actors:
            grant(
                draft,
                anomaly.details[module_grant.to],
                module_grant.ability_id,
                unlocked=not module_grant.locked,
            )
    for added in module.item_properties:
        if added.item in draft.world.items:
            draft.world.items[added.item].properties.append(added.property)


def seed_relationships(draft: Draft) -> None:
    """Sets every actor's starting relationship towards every other actor (docs/05 §3 step 5).

    Each directed pair starts from the pair's prior in content, or the docs/02 §3 defaults, plus
    random noise on trust and affinity. Partner secrets then add a `lover` (mutual) or `crush`
    (one-way) label and raise affinity to at least `generator.affair_affinity`.
    """
    tuning = draft.content.tuning.generator
    priors = {(p.a, p.b): p for p in draft.content.relationship_priors}
    ids = sorted(draft.world.actors)
    for a, b in ((a, b) for a in ids for b in ids if a != b):
        trust_noise, affinity_noise = draft.rng.uniform(-tuning.relationship_noise, tuning.relationship_noise, size=2)
        prior = priors.get((a, b))
        base = Relationship() if prior is None else Relationship(
            trust=prior.trust if prior.trust is not None else Relationship().trust,
            affinity=prior.affinity or 0.0, fear=prior.fear or 0.0, labels=set(prior.labels),
        )  # fmt: skip
        relationship = base.model_copy(
            update={
                "trust": base.trust + float(trust_noise),
                "affinity": base.affinity + float(affinity_noise),
            }
        )
        draft.minds.relationships.setdefault(a, {})[b] = relationship
    for state in sorted(draft.world.secrets.values(), key=lambda s: s.id):
        partner = draft.content.secrets[state.id].partner
        if partner is None or state.about is None:
            continue
        sides = [(state.holder, state.about)] + ([(state.about, state.holder)] if partner == "mutual" else [])
        for a, b in sides:
            relationship = draft.minds.relationships[a][b]
            relationship.labels = relationship.labels | {LOVER if partner == "mutual" else CRUSH}
            relationship.affinity = max(relationship.affinity, tuning.affair_affinity)


def add_public_item_facts(draft: Draft, counters: dict[str, int]) -> None:
    """Makes every actor know the public item properties from the start (docs/05 §3 step 7 "pre-known" facts).

    For example, everyone knows the name printed on a keycard. New fact ids continue from the
    night's id counters, which this updates.
    """
    public = {key for key, definition in draft.content.item_properties.items() if definition.public}
    start_t = draft.content.tuning.rules.start_t
    for item in sorted(draft.world.items.values(), key=lambda i: i.id):
        for prop in (p for p in item.properties if p.key in public):
            fact_id = next_id(counters, "fact")
            seen = Proposition(subject=item.id, predicate=HAS_PROPERTY_PREDICATE, object=prop.value, t_from=start_t)
            draft.minds.facts[fact_id] = Fact(id=fact_id, prop=seen, created_by="scenario")
            for actor in sorted(draft.world.actors):
                draft.minds.knowledge.setdefault(actor, []).append(
                    KnowledgeEntry(fact_id=fact_id, channel="sight", t=start_t)
                )


def trace_item(draft: Draft, node_id: str, key: str, value: str, holder: str) -> str:
    """Creates a concealed trace item (such as a dropped glove) carrying one implicating property.

    Args:
        node_id: The evidence node id, used to build the item id `item:<node_id>_trace`.
        key: The item property key, for example `owner`.
        value: The property value, usually the implicated actor's id.
        holder: The room or container the item lies in.

        draft: The scenario draft being built.

    Returns:
        The new item's id.
    """
    item_id = f"item:{node_id}_trace"
    label = draft.content.item_properties[key].description if key in draft.content.item_properties else key
    draft.world.items[item_id] = Item(
        id=item_id, kind="trace", name=label, holder=holder, concealment=1,
        properties=[ItemProperty(key=key, value=value)],
    )  # fmt: skip
    return item_id


def node_for_picked_action(node: EvidenceNode, picked_action: str | None) -> EvidenceNode:
    """Returns the evidence node adjusted for the action its script step actually performed.

    A node can override fields per action under `by_do`; when the step's chosen action has no
    override, the node is returned unchanged.
    """
    variant = node.by_do.get(picked_action or "")
    if variant is None:
        return node
    return node.model_copy(update={name: getattr(variant, name) for name in type(variant).model_fields})


def artifact_for(draft: Draft, node: EvidenceNode, culprit: str, events: list[Event], night: NightResult) -> str:
    """Finds the real artifact an evidence node points at, or returns "" when the night left none.

    A log node takes the last matching log line its step wrote (in `at_location` if given). A
    recording node takes the first recording on its camera. A witness node takes its holder, if the
    holder saw the implicated actor. A trace node creates its trace item here.

    Args:
        culprit: The implicated actor's id.
        events: The events of the script step the node is attached to.
        draft: The scenario draft being built.
        night: The generated night record.
        node: The evidence node to resolve.
    """
    match node.kind:
        case "door_log" | "terminal_log":
            source = node.kind.removesuffix("_log")
            records = [change.record for event in events for change in event.changes if isinstance(change, LogAppended)]
            records = [r for r in records if r.source == source and node.at_location in (None, r.prop.object)]
            return records[-1].id if records else ""
        case "recording":
            entries = [
                change.entry for event in events for change in event.changes if isinstance(change, RecordingAdded)
            ]
            return next((entry.event_id for entry in entries if entry.camera == node.camera), "")
        case "item_trace" if node.item_property is not None:
            spot = node.location or night.hiding or night.rooms[node.from_step]
            value = draft.resolve(node.item_property.value) or culprit
            return trace_item(draft, node.id, node.item_property.key, value, spot)
        case "witness":
            holder = draft.resolve(node.holder) or ""
            facts = (draft.minds.facts.get(entry.fact_id) for entry in draft.minds.knowledge.get(holder, []))
            saw = any(
                fact is not None and fact.prop.subject == culprit and fact.prop.predicate == WAS_AT_PREDICATE
                for fact in facts
            )
            return holder if saw else ""
    return ""


def place_evidence(draft: Draft, incident: IncidentTemplate, night: NightResult) -> list[EvidenceInstance]:
    """Creates an evidence instance for each incident evidence node whose artifact the night actually produced."""
    instances: list[EvidenceInstance] = []
    for template in incident.evidence:
        node = node_for_picked_action(template, night.picks.get(template.from_step))
        implicated = draft.resolve(node.implicates) or ""
        events = night.step_events.get(node.from_step)
        if events is None or implicated not in draft.world.actors:
            continue
        artifact = artifact_for(draft, node, implicated, events, night)
        if not artifact:
            continue
        instances.append(EvidenceInstance(
            id=node.id, kind=node.kind or "", implicates=implicated, strength=node.strength,
            location=draft.world.items[artifact].holder if node.kind == "item_trace" else None,
            requires_access=node.requires_access, holder=artifact if node.kind == "witness" else None,
            artifact=artifact,
        ))  # fmt: skip
    return instances


def place_red_herrings(draft: Draft, incident: IncidentTemplate) -> list[EvidenceInstance]:
    """Plants the misleading trace items that point at the incident's false suspect."""
    instances: list[EvidenceInstance] = []
    for herring_number, herring in enumerate(incident.red_herrings, 1):
        suspect = draft.resolve(herring.implicates) or ""
        if suspect not in draft.world.actors or herring.location is None:
            continue
        artifact = trace_item(draft, f"rh{herring_number}", "owner", suspect, herring.location)
        instances.append(EvidenceInstance(
            id=f"rh{herring_number}", kind=herring.kind, implicates=suspect, strength=herring.strength,
            location=herring.location, artifact=artifact,
        ))  # fmt: skip
    return instances


def assign_objectives(draft: Draft, incident: IncidentTemplate) -> None:
    """Gives every actor one core objective (docs/05 §3 step 8).

    The culprit gets the first decisive core objective (the incident goal). Everyone else draws
    from the core objectives that take no parameters, plus "keep your secret" if they knowingly
    hold one. The whole draw is repeated up to `generator.objective_redraws` times until at least
    `validator.min_conflicts` pairs of actors have conflicting objectives; the last draw is kept
    either way.
    """
    content = draft.content
    priority = content.tuning.utility.priority["core"]
    secret_by_holder = {
        s.holder: s.id for s in sorted(draft.world.secrets.values(), key=lambda s: s.id) if s.self_aware
    }
    plain = sorted(o.id for o in content.objectives.values() if o.kind == "core" and not o.params and not o.decisive)
    keep_secret = next(
        (o.id for o in content.objectives.values() if [p.kind for p in o.params] == ["secret"]),
        None,
    )
    for _ in range(content.tuning.generator.objective_redraws):
        for actor in sorted(draft.world.actors):
            if actor == draft.roles.get(CULPRIT):
                draft.world.objectives[actor] = [
                    ObjectiveState(
                        objective_id=incident.culprit_objective,
                        priority=priority,
                    )
                ]
                continue
            options = plain + ([keep_secret] if keep_secret is not None and actor in secret_by_holder else [])
            objective_id = options[int(draft.rng.integers(len(options)))] if options else None
            keeps_secret = objective_id == keep_secret and actor in secret_by_holder
            bindings = {"secret": secret_by_holder[actor]} if keeps_secret else {}
            draft.world.objectives[actor] = (
                [ObjectiveState(objective_id=objective_id, bindings=bindings, priority=priority)]
                if objective_id else []
            )  # fmt: skip
        if conflict_count(draft.world, content) >= content.tuning.validator.min_conflicts:
            return


def seat_and_command(draft: Draft) -> None:
    """Gives station command to the first NPC in seat order, and fills the aircraft seat manifest.

    The player always has a seat. When there are more crew than `rules.max_seats`, one randomly
    drawn NPC is left off the manifest.
    """
    world = draft.world
    npcs = sorted((a for a in world.actors.values() if a.controller != "human"), key=lambda a: a.seat_order)
    world.command.commander = npcs[0].id if npcs else None
    seats = draft.content.tuning.rules.max_seats
    player = [a.id for a in world.actors.values() if a.controller == "human"]
    left_off = int(draft.rng.integers(len(npcs))) if len(npcs) + 1 > seats else -1
    world.manifest = player + [a.id for i, a in enumerate(npcs) if i != left_off][: seats - 1]


def cover_stories(draft: Draft, incident: IncidentTemplate, night: NightResult) -> None:
    """Adds the culprit's cover story to their secret (docs/05 §3 step 9).

    The cover claims the culprit was in bed at the time of each night step that took them out of
    bed, for at most the first two such steps.
    """
    culprit = draft.roles.get(CULPRIT)
    secret = next(
        (
            state
            for state in draft.world.secrets.values()
            if state.holder == culprit and state.id == incident.culprit_secret
        ),
        next((s for s in draft.world.secrets.values() if s.holder == culprit), None),
    )
    if culprit is None or secret is None:
        return
    bed = draft.content.locations.night_location or draft.content.locations.start_location
    steps_away = [
        s.id for s in incident.steps if draft.resolve(s.actor) == culprit and night.rooms.get(s.id, bed) != bed
    ]
    secret.cover += [
        Proposition(
            subject=culprit,
            predicate="was_at",
            object=bed,
            t_from=night.times[step],
            t_to=night.times[step],
        )
        for step in sorted(steps_away, key=lambda s: night.times[s])
    ][:2]


def erase_footage(
    draft: Draft,
    evidence: list[EvidenceInstance],
    incident: PublicIncident,
    counters: dict[str, int],
) -> None:
    """Adds the stretch of camera footage that the holder of the `erased_footage` secret wiped (docs/05 §5).

    The erased window ends a drawn `generator.erased_overlap_min` minutes into the incident window,
    on a camera that no recording evidence uses, preferring a camera at the incident scene. The
    erasure is logged unless the holder also has an admin secret, and the holder knows what they
    erased. Does nothing when nobody holds the secret.

    Raises:
        GenerationFailed: If every camera is used by recording evidence.
    """
    erased_secret = next(
        (s for _, s in sorted(draft.world.secrets.items()) if ERASED_TAG in draft.content.secrets[s.id].tags),
        None,
    )
    if erased_secret is None:
        return
    tuning = draft.content.tuning.generator
    camera_by_recording = {recording.event_id: recording.camera for recording in draft.world.recordings}
    used_cameras = {camera_by_recording.get(node.artifact) for node in evidence if node.kind == "recording"}
    free_cameras = sorted(c for c in draft.world.cameras if c not in used_cameras)
    if not free_cameras:
        raise GenerationFailed("no camera is free for the erased window")
    at_scene = [c for c in free_cameras if draft.world.cameras[c].location == incident.scene]
    camera = at_scene[0] if at_scene else free_cameras[int(draft.rng.integers(len(free_cameras)))]
    low, high = tuning.erased_overlap_min
    t_to = incident.window_from + int(draft.rng.integers(low, high + 1))
    t_from = max(0, t_to - tuning.erased_window_min)
    holder = erased_secret.holder
    admin = any(
        s.holder == holder and ADMIN_TAG in draft.content.secrets[s.id].tags for s in draft.world.secrets.values()
    )
    draft.world.erased.append(ErasedWindow(camera=camera, t_from=t_from, t_to=t_to, by=holder, logged=not admin))
    fact_id = next_id(counters, "fact")
    erased_fact = Proposition(subject=holder, predicate=ERASED_PREDICATE, object=camera, t_from=t_from, t_to=t_to)
    draft.minds.facts[fact_id] = Fact(id=fact_id, prop=erased_fact, created_by="scenario")
    draft.minds.knowledge.setdefault(holder, []).append(KnowledgeEntry(fact_id=fact_id, channel="sight", t=t_to))


def draw_deck(draft: Draft) -> None:
    """Draws the run's Storyteller event cards into `World.deck` (docs/06 §A3).

    Every card is drawn unless it binds an item kind that does not exist in the drafted world. A
    card with a time window and no trigger gets its firing minute drawn now, on the tick grid.
    """
    tick = draft.content.tuning.rules.tick_min
    kinds = {item.kind for item in draft.world.items.values()}
    drawn: list[str] = []
    fire_at: dict[str, int] = {}
    for card in sorted(draft.content.deck.values(), key=lambda c: c.id):
        if any(
            binding.kind == "item" and binding.item_kind is not None and binding.item_kind not in kinds
            for binding in card.bind.values()
        ):
            continue
        drawn.append(card.id)
        if card.window is not None and card.trigger is None:
            low, high = clock_minutes(card.window[0]), clock_minutes(card.window[1])
            fire_at[card.id] = low + tick * int(draft.rng.integers(max(1, (high - low) // tick + 1)))
    draft.world.deck = DeckState(drawn=drawn, fire_at=fire_at)


def draft_scenario(
    content: ContentBundle,
    seed: int,
    attempt: int,
    incident_id: str | None = None,
    module_id: str | None = None,
) -> GeneratedScenario:
    """Runs generation steps 1\u20139 (docs/05 §3) for one attempt, without validating the result.

    Args:
        attempt: The retry number; each attempt uses its own random stream.
        incident_id: Forces this incident template (used by tests). None picks one at random.
        module_id: Forces this anomaly module (used by tests). None picks one at random.

        content: The loaded content bundle.
        seed: The `seed` input.

    Raises:
        GenerationFailed: If this attempt cannot be drafted.
    """
    draft = Draft(content, scenario_rng(seed, attempt))
    allowed_modules = content.incidents[incident_id].modules if incident_id is not None else list(ANOMALIES)
    modules = sorted(m for m in ANOMALIES if m in allowed_modules and module_id in (None, m))
    if not modules:
        raise GenerationFailed(f"no module fits {incident_id} and {module_id}")
    module = ANOMALIES[modules[int(draft.rng.integers(len(modules)))]]
    anomaly = module.setup(draft.world, draft.rng, content.tuning)
    deal_anomaly_secrets(draft, anomaly)
    incidents = sorted(
        (
            i for i in content.incidents.values()
            if module.id in i.modules and incident_id in (None, i.id)
            and all(any(dealable(draft, s, module.id) for s in ids) for ids in i.requires_secret.values())
        ),
        key=lambda i: i.id,
    )  # fmt: skip
    if not incidents:
        raise GenerationFailed(f"no incident fits the {module.id} module")
    incident = incidents[int(draft.rng.integers(len(incidents)))]
    assign_roles(draft, incident, module.id)
    assign_secrets(draft, module.id)
    deal_incident_secret(draft, incident)
    fill_slots(draft, incident)
    grant_abilities(draft, anomaly)
    seed_relationships(draft)
    night = run_night(draft, incident)
    draft.world, draft.minds = night.world, night.minds
    add_public_item_facts(draft, night.counters)
    evidence = place_evidence(draft, incident, night)
    herrings = place_red_herrings(draft, incident)
    assign_objectives(draft, incident)
    seat_and_command(draft)
    cover_stories(draft, incident, night)
    draw_deck(draft)
    take_step = next((s for s in incident.steps if s.do == "take"), None)
    start_location = content.locations.start_location
    scene = night.rooms.get(take_step.id, start_location) if take_step else start_location
    item = draft.resolve(take_step.item) if take_step else None
    times = sorted(night.times.values())
    public = PublicIncident(
        id=incident.id,
        item=item or "",
        scene=scene,
        window_from=times[0] if times else 0,
        window_to=times[-1] if times else 0,
    )
    erase_footage(draft, evidence, public, night.counters)
    truth = ScenarioTruth(
        seed=seed, attempt=attempt, anomaly=anomaly, incident_id=incident.id, roles=draft.roles,
        secrets={s.id: s.holder for s in draft.world.secrets.values()}, evidence=evidence,
        red_herrings=herrings, hiding_place=night.hiding, night=night.night,
    )  # fmt: skip
    return GeneratedScenario(
        world=draft.world, minds=draft.minds, incident=public, truth=truth, counters=night.counters
    )


def generate(
    content: ContentBundle, seed: int, incident_id: str | None = None, module_id: str | None = None
) -> GeneratedScenario:
    """Generates a validated scenario, retrying with a new attempt up to `generator.max_rerolls` times.

    The same seed always gives the same scenario. `incident_id` and `module_id` force one incident
    template or anomaly module (used by tests).

    Returns:
        The first scenario that passes validation, with the validator's evidence paths in its truth.

    Raises:
        GenerationFailed: If no attempt validates.
    """
    problems: list[str] = []
    for attempt in range(content.tuning.generator.max_rerolls):
        try:
            scenario = draft_scenario(content, seed, attempt, incident_id, module_id)
        except GenerationFailed as failed:
            problems = [str(failed)]
            continue
        report = validate(scenario, content)
        if not report.problems:
            truth = scenario.truth.model_copy(update={"paths": report.paths})
            return scenario.model_copy(update={"truth": truth})
        problems = report.problems
    raise GenerationFailed("; ".join(problems))
