"""Data models owned by the runtime: per-run bookkeeping, NPC scheduling state, scripted steps and tick results."""

from collections.abc import Callable

from pydantic import BaseModel, ConfigDict

from hidden_agenda.agents.models import Reflection, StrategicDecision
from hidden_agenda.core.ids import ActorId, EventId
from hidden_agenda.core.models import ActionOption, ActionParams, EndReason, Memory, Proposal
from hidden_agenda.epistemics.models import KnowledgeView
from hidden_agenda.llm.models import BudgetState, CallResult
from hidden_agenda.sim.models import Event


class CognitionState(BaseModel):
    """One NPC's scheduling state between strategic LLM decisions (docs/03 §3). Saved in every snapshot.

    A strategic decision is the expensive LLM call where an NPC picks its next action and private
    intention. Salience (how much recent events matter to the NPC) builds up until one is due.

    Attributes:
        salience: Accumulated importance of what the NPC perceived since its last strategic decision.
        last_strategic_t: Game time of the last strategic decision, or None if it has never made one.
        followup_chain: How many follow-through steps it has taken since that decision.
        last_choices: Labels of its last strategic choices, shown to the model to avoid repetition.
        urgent: Whether something urgent happened (e.g. it was attacked), which shortens the wait.
        triggers: Short descriptions of recent salient events, shown in the next prompt.
        trigger_entities: Ids mentioned by those events, used to pick relevant memories.
        following: Whether it is carrying out the plan from its last strategic decision.
        followup_due: Whether a follow-through strategic decision should run soon.
        last_reflection_t: Game time of its last memory reflection, or None.
    """

    salience: float = 0.0
    last_strategic_t: int | None = None
    followup_chain: int = 0
    last_choices: list[str] = []
    urgent: bool = False
    triggers: list[str] = []
    trigger_entities: list[str] = []
    following: bool = False
    followup_due: bool = False
    last_reflection_t: int | None = None


class RuntimeState(BaseModel):
    """Run bookkeeping kept outside the world state. Saved in every snapshot.

    Attributes:
        counters: The next number for each id prefix (see `runtime.ids`).
        rng_states: Saved positions of the named random streams.
        ended: Whether the run is over.
        spotlight_debt: Per NPC, minutes since the player last saw it act (docs/06).
        end_reason: Why the run ended, once it has.
        cognition: Each NPC's scheduling state.
        budget: The LLM call budget for the current time bucket.
        queued: Actions decided earlier (e.g. fulfilling a promise) waiting for the actor's next free tick.
    """

    counters: dict[str, int] = {}
    rng_states: dict[str, str] = {}
    ended: bool = False
    spotlight_debt: dict[str, int] = {}
    end_reason: EndReason | None = None
    cognition: dict[ActorId, CognitionState] = {}
    budget: BudgetState | None = None
    queued: list[Proposal] = []


class ScriptStep(BaseModel):
    """One action a scripted (non-LLM) test actor proposes at a fixed game time.

    Attributes:
        at_t: Game time (minutes since 00:00 day 1) of the tick it is proposed in.
        def_id: The action definition id, e.g. `move`.
    """

    at_t: int
    actor: ActorId
    def_id: str
    params: ActionParams = ActionParams()


class TickResult(BaseModel):
    """The outcome of one tick: the game time reached, the ids of the committed events and whether the run ended."""

    t: int
    event_ids: list[EventId]
    ended: bool


class Speculation(BaseModel):
    """A strategist answer computed before its tick."""

    key: str
    result: CallResult[StrategicDecision]
    trace_id: str | None = None


class CognitionWork(BaseModel):
    """Strategic, reflection and exchange inputs prepared for one tick."""

    views: dict[str, KnowledgeView]
    budget: BudgetState
    affordable: list[str]
    reflecting: dict[str, list[Memory]]
    shown: dict[str, list[ActionOption]]


class CognitionAnswers(BaseModel):
    """Completed strategic and reflection calls for one tick."""

    strategic: dict[str, CallResult[StrategicDecision]]
    reflected: dict[str, CallResult[Reflection]]


class AdvanceOptions(BaseModel):
    """Optional inputs and controls for a multi-tick advance."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    extra: list[Proposal] = []
    stop_when: Callable[[list[Event]], bool] | None = None
    speculated: dict[str, Speculation] | None = None


class ExchangeBatch(BaseModel):
    """Proposals and actor views to resolve in one exchange phase."""

    proposals: list[Proposal]
    views: dict[str, KnowledgeView]


class NegotiatorTask[T: BaseModel](BaseModel):
    """One opening or response task for an NPC negotiator call."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    partner: str
    output: type[T]
    heard: str | None = None


class Trigger(BaseModel):
    """One perceived event worth an NPC's attention, with the kind of cause that sets its salience (docs/03 §3).

    Attributes:
        cause: The salience cause key from tuning, e.g. `accused_self` or `routine`.
        text: A one-line description for the NPC's prompt.
        entities: Ids of the actor and targets of the event.
        about_self: Whether the event was aimed at this NPC.
    """

    cause: str
    text: str
    entities: list[str]
    about_self: bool
