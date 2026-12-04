"""Checks that a generated scenario is coherent, solvable by the player and interesting (docs/05 §7).

Coherence: every item has one holder and a culprit is assigned. Solvability: the player can reach
two disjoint sets of evidence against the culprit, each strong enough on its own (an "evidence
path"), one of which needs no NPC's cooperation; no single piece of evidence is decisive alone;
recordings survive long enough to be reviewed and are not erased; and the no-cooperation path is
enough to win a guilty vote. Interest: enough conflicting objectives, fewer seats on the aircraft
than people, a hidden romantic attachment, and a red herring for the false suspect. Night moves
need no separate feasibility check, because the night already ran through the real action rules.
Not implemented yet: "an NPC has motive and means to target the player".
"""

import itertools
from collections import deque

from pydantic import BaseModel

from hidden_agenda.content_schemas.models import ContentBundle, RulesTuning
from hidden_agenda.core.models import Proposition
from hidden_agenda.epistemics.models import KnowledgeAdded, KnowledgeEntry
from hidden_agenda.runtime.committing import system_event
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import minds_step
from hidden_agenda.scenario.models import EvidenceInstance, GeneratedScenario
from hidden_agenda.sim.derived import voting_crew
from hidden_agenda.sim.meeting import vote_of
from hidden_agenda.sim.models import Nomination, StateChange, World
from hidden_agenda.sim.rules.common import Pending, fact_added
from hidden_agenda.sim.rules.executors.interface import show_evidence
from hidden_agenda.sim.rules.executors.talk import spoken_claim_changes

CULPRIT = "culprit"
ACCOMPLICE = "accomplice"
FALSE_SUSPECT = "false_suspect"
RECORDING = "recording"
ACCUSATION = "is_culprit_of"
CASE_EVENT = "validator_case"
FOUND_EVENT = "validator_found"
FOUND_IN = "is_in"
ATTACHMENTS = {"lover", "crush"}
GONE_STATUSES = {"dead", "departed"}


class ValidationReport(BaseModel):
    """The validator's verdict on a scenario.

    `problems` is empty when the scenario is valid. `paths` holds the two evidence paths found,
    each a list of evidence node ids, with the no-cooperation path first.
    """

    problems: list[str] = []
    paths: list[list[str]] = []


def reachable_rooms(world: World, start: str, access: set[str]) -> set[str]:
    """Returns the rooms reachable on foot from `start` through doors the given access levels open.

    Unlike night routing, this treats every door with a `required_access` as closed to someone
    without that access, locked or not.
    """
    doors = {frozenset((d.a, d.b)): d for d in world.doors.values()}
    seen = {start}
    queue = deque([start])
    while queue:
        here = queue.popleft()
        for other in sorted(world.locations[here].adjacent):
            door = doors.get(frozenset((here, other)))
            blocked = (
                door is not None
                and door.required_access is not None
                and door.required_access not in access
            )
            if other not in seen and not blocked:
                seen.add(other)
                queue.append(other)
    return seen


def node_reachable(node: EvidenceInstance, rooms: set[str], access: set[str], world: World) -> bool:
    """Checks whether the player can reach an evidence node (docs/05 §7).

    A witness node is reachable while its witness is in the world, a node that needs an access level
    when the player has it, and any other node when it lies in one of the reachable `rooms`.
    """
    if node.holder is not None:
        return node.holder in world.actors
    if node.requires_access is not None:
        return node.requires_access in access
    return node.location is not None and node.location in rooms


def find_two_evidence_paths(nodes: list[EvidenceInstance], need: float) -> list[list[str]]:
    """Searches every subset of evidence nodes for two disjoint evidence paths.

    Each path's strengths must add up to at least `need`, and the first path must contain no
    witness node (so it needs no NPC's cooperation). The search is exhaustive, which is fine for
    the handful of nodes a scenario has.

    Returns:
        The two paths as lists of node ids, or an empty list when no such pair exists.
    """
    subsets = [
        list(combo)
        for size in range(1, len(nodes) + 1)
        for combo in itertools.combinations(nodes, size)
        if sum(node.strength for node in combo) >= need - 1e-9
    ]
    for first in subsets:
        if any(node.holder for node in first):
            continue
        used = {node.id for node in first}
        second = next(
            (subset for subset in subsets if not used & {node.id for node in subset}), None
        )
        if second is not None:
            return [[node.id for node in first], [node.id for node in second]]
    return []


def review_window(t: int, rules: RulesTuning) -> int:
    """Returns how many minutes after 06:00 the tape reel holding game minute `t` is overwritten (docs/02 §2.2).

    Args:
        t: The recorded game time, in minutes since 00:00 day 1.
    """
    reel_end = (t // rules.reel_block_min + 1) * rules.reel_block_min
    return reel_end + rules.recording_retention_min - rules.start_t


def tape_survives(node: EvidenceInstance, world: World, content: ContentBundle) -> bool:
    """Checks whether a recording node's tape stays reviewable long enough and was not erased.

    The tape must survive at least `validator.min_review_window_min` minutes after 06:00 and must
    not fall inside an erased window on its camera.
    """
    entry = next((r for r in world.recordings if r.event_id == node.artifact), None)
    if entry is None:
        return False
    erased = any(
        window.camera == entry.camera and window.t_from <= entry.t <= window.t_to
        for window in world.erased
    )
    return (
        not erased
        and review_window(entry.t, content.tuning.rules)
        >= content.tuning.validator.min_review_window_min
    )


def conflict_count(world: World, content: ContentBundle) -> int:
    """Counts the pairs of actors whose core objectives are listed as incompatible in `conflicts.yaml`."""
    pairs = {frozenset((conflict.a, conflict.b)) for conflict in content.objective_conflicts}
    cores = sorted(
        (actor, o.objective_id) for actor, held in world.objectives.items() for o in held
        if content.objectives[o.objective_id].kind == "core"
    )  # fmt: skip
    return sum(
        1 for index, (actor_a, objective_a) in enumerate(cores) for actor_b, objective_b in cores[index + 1 :]
        if actor_a != actor_b and frozenset((objective_a, objective_b)) in pairs
    )  # fmt: skip


def path_can_convict(scenario: GeneratedScenario, content: ContentBundle, path: list[str]) -> bool:
    """Checks whether one evidence path alone lets the player win a guilty vote on the culprit (docs/05 §7).

    Simulates the case on a copy of the starting state: the player finds the path's items where
    they lie, shows the path's evidence to every NPC who is neither culprit nor accomplice, and
    accuses the culprit in front of them. The real belief-update step then runs at the starting
    relationships, with the Storyteller's cap on NPC culprit beliefs (S4) lifted, and each voter
    applies the normal vote formula to a `guilty` nomination. The player's own vote counts as yes.

    Returns:
        True when at least half of the voting crew would vote guilty.
    """
    truth = scenario.truth
    culprit = truth.roles[CULPRIT]
    ctx = new_run(
        content, scenario.world.model_copy(deep=True), truth.seed, incident=scenario.incident
    )
    ctx.state.minds = scenario.minds.model_copy(deep=True)
    ctx.runtime.counters = dict(scenario.counters)
    world, player = ctx.state.world, ctx.player_id
    voters = sorted(
        a for a in voting_crew(world) if a not in {culprit, truth.roles.get(ACCOMPLICE), player}
    )
    pending = Pending()
    artifacts = [n.artifact for n in truth.evidence if n.id in path]
    found: list[StateChange] = []
    for item in (a for a in artifacts if a in world.items):
        fact = fact_added(
            Proposition(
                subject=item, predicate=FOUND_IN, object=world.items[item].holder, t_from=world.t
            ),
            pending,
        )
        found += [
            fact,
            KnowledgeAdded(
                actor=player, entry=KnowledgeEntry(fact_id=fact.fact.id, channel="sight", t=world.t)
            ),
        ]
    system_event(ctx, FOUND_EVENT, found, [])
    rules = ctx.rules()
    shown = [
        change
        for artifact in artifacts
        for change in show_evidence(rules, player, artifact, voters, pending)
    ]
    accusation = Proposition(subject=culprit, predicate=ACCUSATION, object=scenario.incident.id)
    case = system_event(
        ctx,
        CASE_EVENT,
        shown + spoken_claim_changes(rules, player, [accusation], voters, None, pending),
        [],
    )
    minds_step(ctx, [case])
    nomination = Nomination(nominator=player, nominee=culprit, charge="guilty")
    yes = 1 + sum(vote_of(ctx.rules(), voter, nomination).yes for voter in voters)
    return 2 * yes >= len(voting_crew(world))


def interest_problems(scenario: GeneratedScenario, content: ContentBundle) -> list[str]:
    """Returns the interest problems: too few objective conflicts, a seat for everyone, or no hidden attachment."""
    world, minds = scenario.world, scenario.minds
    problems: list[str] = []
    conflicts = conflict_count(world, content)
    if conflicts < content.tuning.validator.min_conflicts:
        problems.append(f"only {conflicts} objective conflicts")
    if len(world.manifest) >= len(
        [a for a in world.actors.values() if a.status not in GONE_STATUSES]
    ):
        problems.append("everyone has a seat")
    attached = any(
        rel.labels & ATTACHMENTS for rels in minds.relationships.values() for rel in rels.values()
    )
    if not attached:
        problems.append("no hidden attachment")
    return problems


def validate(scenario: GeneratedScenario, content: ContentBundle) -> ValidationReport:
    """Runs every check on a drafted scenario and returns its problems, plus its evidence paths when solvable."""
    world, truth = scenario.world, scenario.truth
    tuning = content.tuning.validator
    problems: list[str] = []
    culprit = truth.roles.get(CULPRIT)
    if culprit is None:
        return ValidationReport(problems=["no culprit assigned"])
    holders = [i.holder for i in world.items.values()]
    if len(holders) != len(world.items):
        problems.append("an item has no single holder")
    player = next(a for a in world.actors.values() if a.controller == "human")
    rooms = reachable_rooms(world, player.location, set(player.access))
    against = [
        n for n in truth.evidence
        if n.implicates == culprit and node_reachable(n, rooms, set(player.access), world)
        and (n.kind != RECORDING or tape_survives(n, world, content))
    ]  # fmt: skip
    problems += [
        f"evidence {n.id} alone reaches {n.strength}"
        for n in against
        if n.strength >= tuning.max_single_node
    ]
    paths = find_two_evidence_paths(against, tuning.path_strength)
    if not paths:
        problems.append("fewer than two disjoint evidence paths against the culprit")
    elif not path_can_convict(scenario, content, paths[0]):
        problems.append("the no-cooperation path cannot win a guilty vote")
    suspect = truth.roles.get(FALSE_SUSPECT)
    if suspect is not None and not any(h.implicates == suspect for h in truth.red_herrings):
        problems.append("no red herring implicates the false suspect")
    problems += interest_problems(scenario, content)
    return ValidationReport(problems=problems, paths=paths)
