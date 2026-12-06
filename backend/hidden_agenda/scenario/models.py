"""Data models for scenario generation: the hidden truth of a run, the night result and the generated scenario.

See docs/05 §3 (generation steps) and §7 (validation).
"""

from pydantic import BaseModel

from hidden_agenda.core.models import PublicIncident
from hidden_agenda.epistemics.models import Minds
from hidden_agenda.sim.models import Event, World


class EvidenceInstance(BaseModel):
    """One piece of evidence the night actually produced, built from an incident evidence node.

    `artifact` is the id of the real thing the player can find: a log record, a recording, an item,
    or (for a witness node) the witness's actor id. `strength` is how much it counts towards an
    evidence path. `location`, `requires_access` and `holder` say how the player reaches it: the
    room or container a trace lies in, the access level a system record needs, or the witness.
    """

    id: str
    kind: str
    implicates: str
    strength: float
    location: str | None = None
    requires_access: str | None = None
    holder: str | None = None
    artifact: str


class AnomalyTruth(BaseModel):
    """What the run's anomaly module secretly drew at setup.

    `details` holds module-specific string values; for the synthetic crew member module, for
    example, whether a synthetic exists, which actor it is, and whether it knows.
    """

    id: str
    details: dict[str, str] = {}


class ScenarioTruth(BaseModel):
    """The hidden truth of a run. Never sent to the client before `run.ended`.

    `roles` maps incident role slots (e.g. `culprit`) to actor ids, `secrets` maps secret ids to
    their holders, `night` is the readable log of what happened 00:00\u201306:00, and `paths` lists the
    validator's evidence paths as lists of evidence ids.
    """

    seed: int
    attempt: int
    anomaly: AnomalyTruth
    incident_id: str
    roles: dict[str, str]
    secrets: dict[str, str]
    evidence: list[EvidenceInstance]
    red_herrings: list[EvidenceInstance]
    hiding_place: str | None
    night: list[str]
    paths: list[list[str]] = []


class Fixture(BaseModel):
    """A hand-written starting state for tests (docs/10 §3)."""

    world: World
    minds: Minds
    incident: PublicIncident


class GeneratedScenario(BaseModel):
    """A generated starting state for a run, with the hidden truth behind it.

    `counters` holds the id counters used so far, so ids created during play continue after them.
    """

    world: World
    minds: Minds
    incident: PublicIncident
    truth: ScenarioTruth
    counters: dict[str, int] = {}


class NightResult(BaseModel):
    """What the night script produced: the 06:00 state, and what each script step did.

    Per step id: `picks` is the action chosen for steps with alternatives, `times` the game minute
    it started, `rooms` where its actor ended up, and `step_events` the events it produced.
    `hiding` is the container the item was hidden in, if any. `night` is one readable line per
    action, for the debrief.
    """

    world: World
    minds: Minds
    counters: dict[str, int]
    picks: dict[str, str]
    times: dict[str, int]
    rooms: dict[str, str]
    step_events: dict[str, list[Event]]
    hiding: str | None
    night: list[str]


class NightStepRun(BaseModel):
    """Inputs for executing one step of the overnight script."""

    def_id: str
    start: int
    result: NightResult


class BioLine(BaseModel):
    """One crew member's dossier paragraph."""

    actor: str
    text: str


class Flavour(BaseModel):
    """The player-safe wording from generation step 11 (docs/05 §3): the briefing and crew bios.

    This text never states a world fact.
    """

    briefing: str
    bios: list[BioLine]


class GenerationFailedError(Exception):
    """Raised when one generation attempt cannot be drafted, or when every retry fails validation."""


GenerationFailed = GenerationFailedError
