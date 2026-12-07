"""Defines `RunContext`, the object that holds everything one live run needs (docs/09 §1)."""

from pydantic import BaseModel, ConfigDict, Field

from hidden_agenda.content_schemas.models import ContentBundle, Tuning
from hidden_agenda.core.models import PublicIncident
from hidden_agenda.runtime.models import RuntimeState, ScriptStep
from hidden_agenda.scenario.models import Flavour, ScenarioTruth
from hidden_agenda.sim.models import Event, RuleContext, RunState
from hidden_agenda.sim.rolls import Rolls
from hidden_agenda.telemetry.models import SpanHandle, TraceHandle
from hidden_agenda.telemetry.tracer import NullTracer, Tracer


class RunContext(BaseModel):
    """Holds the state and services for one live run.

    One live run: loaded content and tuning, the world and minds state, the seeded dice, the
    event log, and runtime bookkeeping.

    Attributes:
        seed: The run seed every random stream derives from.
        state: The authoritative world plus every character's mind (knowledge, beliefs, memories).
        rolls: The named, seeded random number streams.
        runtime: Bookkeeping kept outside the world, such as id counters and NPC scheduling state.
        player_id: The player's actor id, e.g. `char:player`.
        incident: What the morning briefing tells the crew about the incident, if there is one.
        truth: The scenario's hidden truth (culprit, evidence, anomaly); never sent to the client.
        flavour: The generated briefing text and crew bios.
        scripts: Pre-written proposals for scripted test actors.
        events: The committed event log, oldest first.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    seed: int
    content: ContentBundle
    tuning: Tuning
    state: RunState
    rolls: Rolls
    runtime: RuntimeState
    player_id: str
    incident: PublicIncident | None = None
    truth: ScenarioTruth | None = None
    flavour: Flavour | None = None
    scripts: list[ScriptStep] = []
    events: list[Event] = []
    run_id: str = ""
    tracer: Tracer = Field(default_factory=NullTracer, exclude=True)
    active_trace: TraceHandle | None = None
    active_tick_span: SpanHandle | None = None
    active_actor_spans: dict[str, SpanHandle] = {}

    def rules(self) -> RuleContext:
        """Returns a read-only rule context over the current state, for validating and executing actions."""
        return RuleContext(
            world=self.state.world,
            minds=self.state.minds,
            content=self.content,
            tuning=self.tuning,
            rolls=self.rolls,
        )
