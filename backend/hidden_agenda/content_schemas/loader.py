"""Loads every YAML game-data file under `content/` into one validated `ContentBundle` (docs/09 §5).

Each file is validated against its Pydantic model in `content_schemas.models`. After loading,
`check_references` confirms that every id one file refers to (an ability, secret, room, item...)
is defined somewhere, so broken content fails at startup instead of mid-game.
"""

import hashlib
from pathlib import Path
from typing import get_args

import yaml
from pydantic import BaseModel, TypeAdapter, ValidationError

from hidden_agenda.content_schemas.errors import ContentError
from hidden_agenda.content_schemas.models import (
    AbilityDef,
    ActionDef,
    ActorTemplate,
    ActTarget,
    AnomalyDef,
    ContentBundle,
    DebriefTemplate,
    DeckCard,
    IncidentTemplate,
    InferenceRule,
    ItemDef,
    ItemPropertyDef,
    LlmFile,
    LocationsFile,
    LogTextTemplate,
    MemoryTemplate,
    ObjectiveConflict,
    ObjectiveDef,
    PredicatesFile,
    PromptTemplate,
    RadioScript,
    ReactiveRule,
    RelationshipPrior,
    RelationshipRule,
    RoleDef,
    SecretDef,
    StorytellerTemplate,
    Tuning,
)
from hidden_agenda.core.models import Demand, DemandKind

SCENARIO_ID = "erebus"
CREDITOR_TOKEN = "$creditor"


def read_yaml(path: Path) -> object:
    """Parses one YAML file without validating it.

    Args:
        path: The file to read.

    Returns:
        The parsed YAML document.

    Raises:
        ContentError: If the file cannot be parsed.
    """
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as err:
        raise ContentError(f"{path}: {err}") from err


def parse_file[M: BaseModel](path: Path, model: type[M]) -> M:
    """Validates one YAML file holding a single model.

    Args:
        path: The file to read.
        model: The content model to validate against.

    Returns:
        The validated model.

    Raises:
        ContentError: If the file does not match the model.
    """
    try:
        return model.model_validate(read_yaml(path))
    except ValidationError as err:
        raise ContentError(f"{path}: {err}") from err


def parse_list[M: BaseModel](paths: list[Path], model: type[M]) -> list[M]:
    """Validates YAML files that each hold either a list of entries or a single entry.

    Args:
        paths: The files to read, in order.
        model: The content model each entry must match.

    Returns:
        Every entry from every file, in file order.

    Raises:
        ContentError: If an entry does not match the model.
    """
    adapter = TypeAdapter(list[model])  # type: ignore[valid-type]
    entries: list[M] = []
    for path in paths:
        raw = read_yaml(path)
        try:
            entries.extend(adapter.validate_python(raw if isinstance(raw, list) else [raw]))
        except ValidationError as err:
            raise ContentError(f"{path}: {err}") from err
    return entries


def content_hash(paths: list[Path], root: Path) -> str:
    """Returns a SHA-256 hash of the files' relative paths and bytes, in path order.

    A saved run stores this hash, so resuming it against different content is refused.
    """
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda file: file.relative_to(root).as_posix()):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def index_by_id[M: BaseModel](entries: list[M], id_field: str, kind_name: str) -> dict[str, M]:
    """Builds a dictionary of entries keyed by their id field, rejecting duplicate ids.

    Args:
        entries: The validated entries.
        id_field: The name of the field holding each entry's id (usually `id`).
        kind_name: What the entries are ("action", "secret"), used in error messages.

    Returns:
        The entries keyed by id, in load order.

    Raises:
        ContentError: If two entries share an id.
    """
    index: dict[str, M] = {}
    for entry in entries:
        entry_id = str(getattr(entry, id_field))
        if entry_id in index:
            raise ContentError(f"duplicate {kind_name} id {entry_id}")
        index[entry_id] = entry
    return index


def load_tuning(path: Path) -> Tuning:
    """Loads content/tuning.yaml into the Tuning model."""
    return parse_file(path, Tuning)


def load_content(root: Path) -> ContentBundle:
    """Loads every content file under `root` and checks references between them.

    Shared files come from `root`; each anomaly module folder under `anomalies/` may add
    entries to the same file kinds (actions, secrets, roles...).

    Args:
        root: The repo-root `content/` directory.

    Returns:
        The validated bundle.

    Raises:
        ContentError: If a file is malformed or a reference is broken.
    """
    scenario_dir = root / "scenarios" / SCENARIO_ID
    anomaly_dirs = sorted(folder for folder in (root / "anomalies").glob("*") if folder.is_dir())

    def matching_files(pattern: str) -> list[Path]:
        found = sorted(root.glob(pattern))
        for anomaly_dir in anomaly_dirs:
            found.extend(sorted(anomaly_dir.glob(pattern)))
        return found

    predicates = parse_file(root / "predicates.yaml", PredicatesFile)
    objective_files = [
        path for path in matching_files("objectives/*.yaml") if path.name != "conflicts.yaml"
    ]
    bundle = ContentBundle(
        tuning=load_tuning(root / "tuning.yaml"),
        predicates=index_by_id(predicates.predicates, "id", "predicate"),
        time_slots=predicates.time_slots,
        item_properties=index_by_id(
            parse_list([root / "item_properties.yaml"], ItemPropertyDef), "key", "property"
        ),
        inference_rules=parse_list(matching_files("inference_rules.yaml"), InferenceRule),
        relationship_rules=parse_list([root / "relationship_rules.yaml"], RelationshipRule),
        reactive_rules=parse_list(matching_files("reactive_rules.yaml"), ReactiveRule),
        relationship_priors=parse_list(
            [root / "characters" / "relationship_priors.yaml"], RelationshipPrior
        ),
        memory_templates=index_by_id(
            parse_list([root / "memory_templates.yaml"], MemoryTemplate), "event_type", "memory"
        ),
        actions=index_by_id(
            parse_list(matching_files("actions/*.yaml"), ActionDef), "id", "action"
        ),
        abilities=index_by_id(
            parse_list(matching_files("abilities.yaml"), AbilityDef), "id", "ability"
        ),
        characters=index_by_id(
            parse_list(sorted(root.glob("characters/char_*.yaml")), ActorTemplate), "id", "char"
        ),
        roles=index_by_id(parse_list(matching_files("roles/*.yaml"), RoleDef), "id", "role"),
        anomalies=index_by_id(
            parse_list(matching_files("anomaly.yaml"), AnomalyDef), "id", "anomaly"
        ),
        secrets=index_by_id(
            parse_list(matching_files("secrets/*.yaml"), SecretDef), "id", "secret"
        ),
        debrief_templates=parse_list([root / "debrief" / "templates.yaml"], DebriefTemplate),
        objectives=index_by_id(parse_list(objective_files, ObjectiveDef), "id", "objective"),
        objective_conflicts=parse_list([root / "objectives" / "conflicts.yaml"], ObjectiveConflict),
        prompts=index_by_id(
            parse_list(sorted(root.glob("prompts/*.yaml")), PromptTemplate), "profile", "prompt"
        ),
        llm=parse_file(root / "llm.yaml", LlmFile),
        act_targets=parse_list([root / "storyteller" / "acts.yaml"], ActTarget),
        player_templates=parse_list(
            [root / "storyteller" / "situational_for_player.yaml"], StorytellerTemplate
        ),
        npc_templates=parse_list(
            [root / "storyteller" / "situational_for_npc.yaml"], StorytellerTemplate
        ),
        deck=index_by_id(
            parse_list(
                [scenario_dir / "deck.yaml", root / "storyteller" / "opportunities.yaml"], DeckCard
            ),
            "id",
            "deck card",
        ),
        locations=parse_file(scenario_dir / "locations.yaml", LocationsFile),
        items=index_by_id(parse_list([scenario_dir / "items.yaml"], ItemDef), "id", "item"),
        incidents=index_by_id(
            parse_list(sorted(scenario_dir.glob("incidents/*.yaml")), IncidentTemplate),
            "id",
            "incident",
        ),
        radio=parse_list([scenario_dir / "radio.yaml"], RadioScript),
        log_text=index_by_id(
            parse_list([scenario_dir / "log_text.yaml"], LogTextTemplate), "text_key", "log text"
        ),
        content_hash=content_hash(sorted(root.rglob("*.yaml")), root),
    )
    check_references(bundle)
    return bundle


def check_references(bundle: ContentBundle) -> None:
    """Checks that every id one content file refers to is defined in another.

    Raises:
        ContentError: If any reference is broken. The message lists every broken reference found.
    """
    problems = map_problems(bundle) + item_problems(bundle) + action_problems(bundle)
    grants = [
        (character.id, grant.ability_id)
        for character in bundle.characters.values()
        for grant in character.abilities
    ]
    grants += [
        (role.id, ability_id) for role in bundle.roles.values() for ability_id in role.abilities
    ]
    grants += [
        (secret.id, ability_id)
        for secret in bundle.secrets.values()
        for ability_id in secret.abilities
    ]
    grants += [
        (module.id, grant.ability_id)
        for module in bundle.anomalies.values()
        for grant in module.grants
    ]
    problems += [
        f"{owner} grants unknown ability {ability_id}"
        for owner, ability_id in grants
        if ability_id not in bundle.abilities
    ]
    problems += [
        f"relationship prior names unknown {actor_id}"
        for prior in bundle.relationship_priors
        for actor_id in (prior.a, prior.b)
        if actor_id not in bundle.characters
    ]
    problems += [
        f"anomaly {module.id} deals unknown {dealt.secret}"
        for module in bundle.anomalies.values()
        for dealt in module.secrets
        if dealt.secret not in bundle.secrets
    ]
    problems += [
        f"{incident.id} requires unknown {secret_id}"
        for incident in bundle.incidents.values()
        for secret_ids in incident.requires_secret.values()
        for secret_id in secret_ids
        if secret_id not in bundle.secrets
    ]
    problems += [
        f"{action.id} target_trigger {action.target_trigger} has no salience.base entry"
        for action in bundle.actions.values()
        if action.target_trigger is not None
        and action.target_trigger not in bundle.tuning.salience.base
    ]
    demand_fields = set(Demand.model_fields) | {CREDITOR_TOKEN}
    problems += [
        f"{action.id} fulfils binds {param} from unknown {source}"
        for action in bundle.actions.values()
        if action.fulfils is not None
        for param, source in action.fulfils.bind.items()
        if source not in demand_fields or param not in {declared.name for declared in action.params}
    ]
    problems += [
        f"{action.id} fulfils unknown demand kind {action.fulfils.kind}"
        for action in bundle.actions.values()
        if action.fulfils is not None and action.fulfils.kind not in get_args(DemandKind)
    ]
    problems += [
        f"ability {ability.id} unlocks unknown action {ability.def_id}"
        for ability in bundle.abilities.values()
        if ability.def_id is not None and ability.def_id not in bundle.actions
    ]
    for conflict in bundle.objective_conflicts:
        problems += [
            f"conflict names unknown objective {objective_id}"
            for objective_id in (conflict.a, conflict.b)
            if objective_id not in bundle.objectives
        ]
    if problems:
        raise ContentError("; ".join(problems))


def map_problems(bundle: ContentBundle) -> list[str]:
    """Returns inconsistencies in the station map.

    Covers unknown start or night rooms, adjacency that is one-way or has no door, cameras
    whose room does not list them, and containers placed in unknown rooms.
    """
    locations = {location.id: location for location in bundle.locations.locations}
    problems: list[str] = []
    if bundle.locations.start_location not in locations:
        problems.append(f"start location {bundle.locations.start_location} is unknown")
    night_location = bundle.locations.night_location
    if night_location is not None and night_location not in locations:
        problems.append(f"night location {night_location} is unknown")
    door_pairs = {frozenset((door.a, door.b)) for door in bundle.locations.doors}
    for location in locations.values():
        for neighbour in location.adjacent:
            if neighbour not in locations:
                problems.append(f"{location.id} is adjacent to unknown {neighbour}")
            elif location.id not in locations[neighbour].adjacent:
                problems.append(f"{location.id} -> {neighbour} adjacency is one-way")
            elif frozenset((location.id, neighbour)) not in door_pairs:
                problems.append(f"no door between {location.id} and {neighbour}")
    for camera in bundle.locations.cameras:
        if camera.location not in locations or locations[camera.location].camera != camera.id:
            problems.append(f"{camera.id} and its location disagree")
    problems += [
        f"{container.id} is in unknown {container.location}"
        for container in bundle.locations.containers
        if container.location not in locations
    ]
    return problems


def item_problems(bundle: ContentBundle) -> list[str]:
    """Returns items whose holder is not a known character, room or container, and characters
    whose starting items do not exist.
    """
    holders = {
        *bundle.characters,
        *(location.id for location in bundle.locations.locations),
        *(container.id for container in bundle.locations.containers),
    }
    problems = [
        f"{item.id} is held by unknown {item.holder}"
        for item in bundle.items.values()
        if item.holder not in holders
    ]
    problems += [
        f"{character.id} starts with unknown {item_id}"
        for character in bundle.characters.values()
        for item_id in character.starting_items
        if item_id not in bundle.items
    ]
    return problems


def action_problems(bundle: ContentBundle) -> list[str]:
    """Returns action effects whose `chance` does not name a probability in `tuning.rolls`.

    A chance is either a top-level key (`critical_chance`) or `group.key` for an entry inside
    a dictionary-valued key (`trace.plant_item`).
    """
    rolls = bundle.tuning.rolls.model_dump()
    problems: list[str] = []
    for action in bundle.actions.values():
        for effect in action.effects:
            if effect.chance is None:
                continue
            group, _, key = effect.chance.partition(".")
            group_value = rolls.get(group)
            if not (isinstance(group_value, dict) and key in group_value) and not (
                not key and group in rolls
            ):
                problems.append(f"{action.id} uses unknown chance {effect.chance}")
    return problems
