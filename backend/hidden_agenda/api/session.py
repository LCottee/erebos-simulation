"""Live run sessions: the in-memory state of each run the client is playing (docs/08 §5\u2013§8).

A session numbers every WebSocket message it sends (an "envelope") so a reconnecting client can
catch up, accepts each player command only once even when the client retries it, and resolves
actions that cost game time in a background task. In a conversation the NPC's reply streams
first and the game time the exchange costs is spent afterwards; events from that time are held
back until the conversation closes (docs/08 §6). While the player is incapacitated or critically
injured, the server advances time on its own (docs/08 §2). Known simplification: `view.delta`
resends each changed part of the view whole rather than a finer-grained patch.
"""

import asyncio
import contextlib
import hashlib
import logging
import re
import secrets
import time
from collections import deque
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from hidden_agenda.api.dto.commands import Command, CommandAccepted, RunMeta
from hidden_agenda.api.dto.debrief import SectionId
from hidden_agenda.api.dto.player import (
    ActionAcceptedPayload,
    ActionCompletedPayload,
    ActionInterruptedPayload,
    Alert,
    AppendPatch,
    DebriefSectionReadyPayload,
    DialogueLine,
    DialogueTokenPayload,
    Envelope,
    EnvelopePayload,
    EnvelopeType,
    LogLine,
    MeetingResolutionPayload,
    MeetingTurnPayload,
    MeetingVotePayload,
    MessagePayload,
    PlayerMode,
    PlayerNotes,
    PlayerView,
    PlayerViewMeta,
    PlayerViewPatch,
    RunEndedPayload,
    RunProgressPayload,
    RunReadyPayload,
    ViewDelta,
    ViewSince,
)
from hidden_agenda.api.dto.shared import Affordance
from hidden_agenda.api.project import (
    affordance,
    event_alert,
    feed_cues,
    journal,
    new_alerts,
    overheard,
    player_view,
    radio_replies,
    reaction_slice,
)  # fmt: skip
from hidden_agenda.api.settings import ProtocolSettings, RunProvider
from hidden_agenda.content_schemas.models import ContentBundle
from hidden_agenda.core.models import ActionParams, EndReason, Proposal
from hidden_agenda.llm.gateway import Gateway
from hidden_agenda.llm.models import CallRecord
from hidden_agenda.llm.moderation import hard_blocked
from hidden_agenda.persistence.store import RunStore, open_store
from hidden_agenda.runtime.checkpoint import SEED_KEY, checkpoint, resume_run
from hidden_agenda.runtime.cognition import speculate
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.conversation import exchange_proposals, npc_reply
from hidden_agenda.runtime.flavour import fallback_flavour, write_flavour
from hidden_agenda.runtime.interpret import interpret
from hidden_agenda.runtime.models import AdvanceOptions, Speculation
from hidden_agenda.runtime.player import PlayerOption, bind_open, player_mode, player_options
from hidden_agenda.runtime.start import start_run
from hidden_agenda.runtime.thread_prose import write_all_prose
from hidden_agenda.runtime.turn import advance, find_interruption, interrupt_activity, run_instant
from hidden_agenda.scenario.models import GenerationFailed
from hidden_agenda.sim.models import Event
from hidden_agenda.telemetry.tracer import NullTracer, Tracer

CONFLICT = 409
INVALID = 422
REFUSED_TEXT = "The channel rejects the transmission."
FAILED_TEXT = "The station log could not be compiled. Start again."
APPEND_SLICES = ("testimony", "journal", "overheard", "radio_log", "signal_log")
REPLACE_SLICES = (
    "mode", "clock", "me", "station_record", "feeds", "occupancy", "logs_read", "messages",
    "dossiers", "evidence", "affordances", "conversation", "meeting", "alerts", "reels",
)  # fmt: skip
NULLABLE = ("reaction", "conversation", "meeting")
SEED_BITS = 31
EMOTIONS = ("neutral", "smile", "frown", "fear", "anger", "shock")
THREADS_SECTION: SectionId = "threads"
CONVERSE_ACTION = "converse"
RunStatus = Literal["generating", "active", "ended", "abandoned", "failed"]
STATUS_KEY = "status"
NAME_KEY = "player_name"
T_KEY = "t"
UPDATED_KEY = "updated_at"
PROVIDER_KEY = "provider_kind"
MODEL_KEY = "model_label"
NOTES_KEY = "notes"
COMMANDS_KEY = "commands"
RUN_ID_PATTERN = re.compile(r"^run:[0-9a-f]+$")
LOG = logging.getLogger(__name__)


class ApiError(Exception):
    """An API failure that is safe to show the player, with its HTTP status and stable error code (docs/08 §11)."""

    def __init__(self, status: int, code: str, message: str, affordances: list[Affordance] | None = None) -> None:
        """Creates the error.

        Args:
            status: HTTP status code to respond with.
            code: Stable machine-readable error code, such as `stale_affordance`.
            message: Text the client may show the player.
            affordances: The options the player has now, sent when the chosen one is no longer available.
        """
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.affordances = affordances


class StoredCommand(BaseModel):
    """A command that was already accepted, with a hash of its body, so a retry gets the same answer."""

    body_hash: str
    accepted: CommandAccepted


class StoredCommands(BaseModel):
    """Player command replies keyed by client command id."""

    entries: dict[str, StoredCommand] = {}


def end_reason(ctx: RunContext) -> EndReason:
    """Returns why the run ended, as the client may see it (docs/08 §8).

    A run that ended without a recorded reason reached the deadline.
    """
    return ctx.runtime.end_reason or "deadline"


def view_patch(previous: PlayerView, current: PlayerView) -> PlayerViewPatch:
    """Returns the patch that turns the previous player view into the current one.

    Parts of the view that changed are sent whole, parts that became empty are listed in
    `cleared`, and the append-only lists (testimony, journal and so on) send only their new entries.
    """
    changed = {
        name: getattr(current, name) for name in REPLACE_SLICES if getattr(previous, name) != getattr(current, name)
    }
    cleared = [name for name in NULLABLE if getattr(previous, name) is not None and getattr(current, name) is None]
    appended = {name: getattr(current, name)[len(getattr(previous, name)) :] for name in APPEND_SLICES}
    append = AppendPatch(**appended) if any(appended.values()) else None
    return PlayerViewPatch(**changed, cleared=cleared, append=append)


class RunSession:
    """One live run as the API sees it.

    Holds the run context, the run's database, the LLM gateway, a buffer of recent envelopes for
    reconnecting clients, and the queues of the WebSockets subscribed to the run.
    """

    def __init__(
        self,
        run_id: str,
        seed: int,
        player_name: str,
        protocol: ProtocolSettings,
        gateway: Gateway | None,
        tracer: Tracer | None = None,
    ) -> None:
        """Creates a session in the `generating` state; the run context arrives when generation finishes."""
        self.run_id = run_id
        self.provider = RunProvider()
        self.seed = seed
        self.player_name = player_name
        self.protocol = protocol
        self.gateway = gateway.for_run() if gateway is not None else None
        self.tracer = tracer or NullTracer()
        self.status: RunStatus = "generating"
        self.ctx: RunContext | None = None
        self.store: RunStore | None = None
        self.seq = 0
        self.buffer: deque[Envelope] = deque(maxlen=protocol.replay_buffer)
        self.subscribers: list[asyncio.Queue[Envelope]] = []
        self.commands: dict[str, StoredCommand] = {}
        self.notes = PlayerNotes(text="", board=[])
        self.task: asyncio.Task[None] | None = None
        self.speculation: asyncio.Task[dict[str, Speculation]] | None = None
        self.debrief_task: asyncio.Task[None] | None = None
        self.prose: dict[str, str] = {}
        self.last_view: PlayerView | None = None
        self.exchange_in_background = False
        self.pending_min = 0
        self.held_from: int | None = None
        self.actions = 0
        self.updated_at = datetime.now(UTC)

    def run_context(self) -> RunContext:
        """Returns the run context.

        Raises:
            ApiError: `wrong_mode` while the scenario is still being generated.
        """
        if self.ctx is None:
            raise ApiError(CONFLICT, "wrong_mode", "The run is not ready.")
        return self.ctx

    def emit(self, envelope_type: EnvelopeType, payload: EnvelopePayload, sequenced: bool = True) -> Envelope:
        """Sends an envelope to every WebSocket subscriber and returns it.

        A sequenced envelope gets the next sequence number and is kept in the replay buffer so
        `GET /view?since=` can resend it. Unsequenced ones (dialogue tokens) are sent once only.
        """
        if sequenced:
            self.seq += 1
        now = self.ctx.state.world.t if self.ctx is not None else 0
        envelope = Envelope(seq=self.seq if sequenced else None, t=now, type=envelope_type, payload=payload)
        if sequenced:
            self.buffer.append(envelope)
        for queue in self.subscribers:
            queue.put_nowait(envelope)
        return envelope

    def view(self) -> PlayerView:
        """Builds the full PlayerView at the current sequence number.

        The mode shows as `resolving` while a timed action is still running and the player has to wait.
        """
        ctx = self.run_context()
        busy = self.task is not None and not self.task.done() and not self.exchange_in_background
        mode: PlayerMode | None = "resolving" if busy else None
        return player_view(
            ctx,
            PlayerViewMeta(run_id=self.run_id, seq=self.seq, mode=mode, pending_min=self.pending_min),
            self.notes,
        )

    def push_delta(self) -> None:
        """Emits a `view.delta` with what changed since the last view sent.

        A patch over the protocol size limit is replaced by an empty one that tells the client to refetch `logs_read`.
        """
        current = self.view()
        previous = self.last_view
        patch = (
            view_patch(previous, current) if previous is not None
            else PlayerViewPatch(**{name: getattr(current, name) for name in REPLACE_SLICES})
        )  # fmt: skip
        delta = ViewDelta(seq=self.seq + 1, t=current.clock.t, patch=patch)
        if len(delta.model_dump_json()) > self.protocol.delta_limit_bytes:
            delta = ViewDelta(
                seq=self.seq + 1,
                t=current.clock.t,
                patch=PlayerViewPatch(),
                invalidate=["logs_read"],
            )
        self.emit("view.delta", delta)
        self.last_view = current.model_copy(update={"seq": self.seq})

    def since(self, seq: int) -> ViewSince:
        """Returns the envelopes sent after sequence number `seq`.

        When some of them have already dropped out of the replay buffer, returns the full view
        with `gap=True` instead.
        """
        if self.buffer and self.buffer[0].seq is not None and self.buffer[0].seq > seq + 1:
            return ViewSince(gap=True, view=self.view())
        return ViewSince(gap=False, envelopes=[e for e in self.buffer if e.seq is not None and e.seq > seq])

    def meta(self) -> RunMeta:
        """Returns the run's public metadata, with nothing about objectives, secrets or the hidden truth."""
        now = self.ctx.state.world.t if self.ctx is not None else 0
        return RunMeta(
            run_id=self.run_id, seed=self.seed, status=self.status, t=now, player_name=self.player_name,
            updated_at=self.updated_at, provider_kind=self.provider.kind, model_label=self.provider.model_label,
        )  # fmt: skip

    def save(self) -> None:
        """Saves the run to its database.

        Writes new events, a state snapshot, the LLM call records not stored yet and the public
        metadata. Does nothing while the scenario is still being generated.
        """
        if self.ctx is None or self.store is None:
            return
        self.updated_at = datetime.now(UTC)
        meta = self.meta()
        values = {
            STATUS_KEY: meta.status,
            NAME_KEY: meta.player_name,
            T_KEY: str(meta.t),
            UPDATED_KEY: meta.updated_at.isoformat(),
            PROVIDER_KEY: meta.provider_kind,
            MODEL_KEY: meta.model_label or "",
            NOTES_KEY: self.notes.model_dump_json(),
            COMMANDS_KEY: StoredCommands(entries=self.commands).model_dump_json(),
        }
        calls: list[CallRecord] = []
        if self.gateway is not None:
            calls = self.gateway.cassette.records[self.store.call_count() :]
        checkpoint(
            self.ctx,
            self.store,
            calls,
            values,
        )

    def background_done(self, task: asyncio.Task[None]) -> None:
        """Records an unexpected background failure in the run stream."""
        if task.cancelled():
            return
        error = task.exception()
        if error is None:
            return
        LOG.error(
            "Run background task failed",
            exc_info=(type(error), error, error.__traceback__),
            extra={"run_id": self.run_id},
        )
        self.status = "failed"
        self.emit("run.failed", MessagePayload(message=FAILED_TEXT))

    async def close(self) -> None:
        """Cancels outstanding work and saves a consistent state at the next safe boundary."""
        tasks = [
            task for task in (self.task, self.speculation, self.debrief_task) if task is not None and not task.done()
        ]
        for task in tasks:
            task.cancel()
        for task in tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        self.save()

    async def generate(self, content: ContentBundle, path: Path | None) -> None:
        """Generates the scenario in a worker thread, then emits `run.ready`, or `run.failed` if generation gave up.

        Args:
            content: The loaded game content.
            path: The run's SQLite file; None keeps the database in memory.
        """
        self.emit("run.progress", RunProgressPayload(phase="generating", detail="Assigning quarters"))
        trace = self.tracer.start_trace(
            self.run_id,
            "generate",
            {"ha.seed": self.seed, "ha.player_name": self.player_name},
        )
        try:
            ctx = await asyncio.to_thread(
                start_run,
                content,
                self.seed,
                self.player_name,
                self.run_id,
                self.tracer,
            )
        except GenerationFailed:
            self.status = "failed"
            self.tracer.end_trace(trace, error="generation_failed")
            self.emit("run.failed", MessagePayload(message=FAILED_TEXT))
            return
        ctx.flavour = await write_flavour(ctx, self.gateway) if self.gateway is not None else fallback_flavour(ctx)
        self.ctx = ctx
        self.store = open_store(path)
        self.status = "active"
        self.save()
        view = self.view()
        self.last_view = view
        self.tracer.end_trace(trace, output={"ha.status": "active"})
        self.emit("run.ready", RunReadyPayload(view=view))

    def find_option(self, command: Command) -> PlayerOption:
        """Returns the player option whose affordance id the command names.

        Raises:
            ApiError: `action_in_progress` while another action is running, `wrong_mode` after the
                run has ended, or `stale_affordance` (with the current affordances) when the id is
                no longer offered.
        """
        ctx = self.run_context()
        if self.task is not None and not self.task.done():
            raise ApiError(CONFLICT, "action_in_progress", "An action is already in progress.")
        if player_mode(ctx) == "ended":
            raise ApiError(CONFLICT, "wrong_mode", "The run has ended.")
        options = player_options(ctx)
        chosen = next((option for option in options if option.affordance_id == command.affordance_id), None)
        if chosen is None:
            current = [affordance(ctx, option) for option in options]
            raise ApiError(CONFLICT, "stale_affordance", "That option is no longer available.", current)
        return chosen

    def bind(self, option: PlayerOption, command: Command) -> Proposal:
        """Turns a command into an action proposal by filling in the parameters the player chose.

        An option with open parameters takes the player's picks; an option with a text box takes the typed text.

        Raises:
            ApiError: `invalid_params` for a pick that is not available or text that is empty or
                too long, `content_refused` for text the hard content filter blocks.
        """
        text = command.params.text
        params: ActionParams = option.option.params
        if option.open_params:
            player_picks = ActionParams.model_validate(command.params.model_dump(exclude_none=True))
            bound_params = bind_open(self.run_context(), option, player_picks)
            if bound_params is None:
                raise ApiError(INVALID, "invalid_params", "That choice is not available.")
            params = bound_params
        if option.text_max is not None:
            if not text or len(text) > option.text_max:
                raise ApiError(INVALID, "invalid_params", "The message is empty or too long.")
            category = hard_blocked(text, self.run_context().content.llm.hard_block)
            if category is not None:
                guard = self.tracer.start_span(
                    None,
                    "guard:moderation",
                    as_type="guardrail",
                    attributes={"ha.decision": "block", "ha.category": category},
                )
                self.tracer.end_span(
                    guard,
                    attributes={"ha.decision": "block", "ha.category": category},
                )
                raise ApiError(INVALID, "content_refused", REFUSED_TEXT)
            params = params.model_copy(update={"text": text})
        return Proposal(
            actor=self.run_context().player_id, def_id=option.option.def_id, params=params,
            intent_id=None, rationale=None, causes=[], source="player",
        )  # fmt: skip

    async def submit(self, command: Command) -> CommandAccepted:
        """Validates and accepts a command; an action that costs game time resolves in a background task.

        Resending a command with the same `client_cmd_id` and body returns the original acceptance.

        Raises:
            ApiError: `command_mismatch` when the command id was used with a different body, or
                any error from `find_option` and `bind`, checked in the order of docs/08 §6.
        """
        body_hash = hashlib.sha256(command.model_dump_json().encode()).hexdigest()
        previous_command = self.commands.get(command.client_cmd_id)
        if previous_command is not None:
            if previous_command.body_hash != body_hash:
                raise ApiError(CONFLICT, "command_mismatch", "That command id was used with a different body.")
            return previous_command.accepted
        if self.task is not None and self.exchange_in_background:
            await asyncio.wait({self.task})
        option = self.find_option(command)
        proposal = self.bind(option, command)
        self.actions += 1
        action_id = f"action:{self.actions}"
        if option.band == "instant":
            run_instant(self.run_context(), proposal)
            self.release(len(self.run_context().events))
            self.push_delta()
            accepted = CommandAccepted(
                action_id=action_id, client_cmd_id=command.client_cmd_id, status="completed",
                cost_min=0, result_seq=self.seq,
            )  # fmt: skip
        else:
            accepted = CommandAccepted(
                action_id=action_id,
                client_cmd_id=command.client_cmd_id,
                status="accepted",
                cost_min=option.cost_min,
            )
            self.task = asyncio.create_task(self.resolve(action_id, proposal, option.cost_min))
            self.task.add_done_callback(self.background_done)
            self.emit(
                "action.accepted",
                ActionAcceptedPayload(action_id=action_id, cost_min=option.cost_min),
            )
        self.commands[command.client_cmd_id] = StoredCommand(body_hash=body_hash, accepted=accepted)
        if self.store is not None:
            self.store.log_command(self.run_context().state.world.t, proposal)
            self.store.write_meta(
                {
                    COMMANDS_KEY: StoredCommands(entries=self.commands).model_dump_json(),
                }
            )
        return accepted

    async def resolve(self, action_id: str, proposal: Proposal, cost_min: int) -> None:
        """Runs a timed action or a conversation exchange, then streams its results to the client.

        Afterwards it lets the server advance time if the player cannot act, prompts a reaction if
        the player is being attacked, starts the debrief if the run ended, saves the run, and starts
        precomputing the next tick's NPC planning.

        Args:
            action_id: The id given to this action when it was accepted, such as `action:3`.
            proposal: The player's action proposal.
            cost_min: Game minutes the action costs.
        """
        ctx = self.run_context()
        first_new_event = len(ctx.events)
        interruptions: list[Event] = []

        def stop_when(events: list[Event]) -> bool:
            found = find_interruption(ctx, ctx.player_id, events)
            interruptions.extend([found] if found is not None else [])
            return found is not None

        speculated = await self.take_speculation()
        definition = ctx.content.actions[proposal.def_id]
        if definition.interpreted and self.gateway is not None and proposal.params.text:
            claims = await interpret(ctx, self.gateway, proposal.params.text)
            proposal = proposal.model_copy(update={"params": proposal.params.model_copy(update={"claims": claims})})
        talking = proposal.def_id == "say" and ctx.state.world.conversation is not None
        if talking:
            await self.exchange(proposal, interruptions)
        else:
            await advance(
                ctx,
                cost_min,
                command=proposal,
                gateway=self.gateway,
                options=AdvanceOptions(stop_when=stop_when, speculated=speculated),
            )
        refunded_min = (
            interrupt_activity(ctx, ctx.player_id, interruptions[0].id) if interruptions and not talking else 0
        )
        self.exchange_in_background, self.pending_min = False, 0
        self.release(first_new_event)
        self.stream_meeting(first_new_event)
        if interruptions:
            self.emit("action.interrupted", self.interruption(action_id, interruptions[0], refunded_min))
        else:
            committed = next(
                (
                    event
                    for event in reversed(ctx.events[first_new_event:])
                    if event.actor == proposal.actor and event.type in {proposal.def_id, proposal.def_id + ".started"}
                ),
                None,
            )
            outcome = committed.outcome if committed is not None else "partial"
            self.emit(
                "action.completed",
                ActionCompletedPayload(action_id=action_id, t=ctx.state.world.t, outcome=outcome),
            )
        self.push_delta()
        await self.drive()
        reaction = reaction_slice(ctx)
        if reaction is not None:
            self.emit("reaction.prompt", reaction)
        if ctx.runtime.ended:
            self.status = "ended"
            self.emit("run.ended", RunEndedPayload(reason=end_reason(ctx), t=ctx.state.world.t))
            self.start_debrief()
        self.save()
        self.start_speculation()

    def start_debrief(self) -> None:
        """Starts writing the debrief's narrative prose in the background, if a model is configured.

        These are lowest-priority (background) LLM requests, so they never delay the player.
        """
        if self.gateway is not None and self.debrief_task is None:
            self.debrief_task = asyncio.create_task(self.render_debrief())

    async def render_debrief(self) -> None:
        """Writes the prose for each debrief thread, saves the LLM calls and announces the Threads section.

        A thread is one of the most interesting chains of cause and effect the debrief extracts from the event log.
        """
        if self.gateway is None:
            return
        trace = self.tracer.start_trace(
            self.run_id,
            "debrief",
            {"ha.run_id": self.run_id},
        )
        ctx = self.run_context()
        ctx.active_trace = trace
        try:
            self.prose = await write_all_prose(ctx, self.gateway)
            self.tracer.end_trace(trace, output={"ha.thread_count": len(self.prose)})
        finally:
            ctx.active_trace = None
        self.save()
        self.emit("debrief.section_ready", DebriefSectionReadyPayload(section_id=THREADS_SECTION))

    def pending_sections(self) -> set[SectionId]:
        """Returns the debrief sections whose prose is still being written."""
        rendering = self.debrief_task is not None and not self.debrief_task.done()
        return {THREADS_SECTION} if rendering else set()

    def start_speculation(self) -> None:
        """Starts precomputing the next tick's NPC planning LLM calls while the player reads (docs/03 §8.2).

        These are the strategist calls in which each NPC picks its next action. Only runs with a live
        model, not when replaying recorded responses, and only while the player is free to act.
        """
        ctx = self.run_context()
        live = self.gateway is not None and not self.gateway.cassette.replay
        if live and self.gateway is not None and player_mode(ctx) == "free":
            self.speculation = asyncio.create_task(speculate(ctx, self.gateway))

    async def take_speculation(self) -> dict[str, Speculation]:
        """Returns the precomputed NPC planning results for the tick about to run, keyed by actor id.

        Returns an empty dict when nothing was precomputed. A precomputation that has not finished
        is cancelled and discarded.
        """
        task, self.speculation = self.speculation, None
        if task is None:
            return {}
        if task.done():
            return task.result()
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
        return {}

    def interruption(self, action_id: str, event: Event, refunded_min: int) -> ActionInterruptedPayload:
        """Builds the `action.interrupted` payload, with the interrupting event as its alert.

        Args:
            action_id: The interrupted action's id.
            event: The event that interrupted it.
            refunded_min: Game minutes of the action that were not spent and are given back.
        """
        ctx = self.run_context()
        journal_text = next((entry.text for entry in journal(ctx) if entry.id == event.id), event.type)
        alert = event_alert(ctx, event) or Alert(
            id=event.id, t=event.t, severity="warn", text=journal_text, actor_id=event.actor
        )
        return ActionInterruptedPayload(
            action_id=action_id, t=ctx.state.world.t, refunded_min=refunded_min, alert=alert
        )

    async def drive(self) -> None:
        """Advances time on the server, one tick at a time, while the player is incapacitated or critically injured.

        Stops when the player can act again or time can no longer advance (docs/08 §2).
        """
        ctx = self.run_context()
        while player_mode(ctx) == "resolving":
            first_new_event = len(ctx.events)
            if not await advance(ctx, ctx.tuning.rules.tick_min, gateway=self.gateway):
                return
            self.release(first_new_event)
            self.push_delta()

    def end_conversation(self, actor: str) -> None:
        """Closes the open conversation on behalf of the given actor id."""
        run_instant(self.run_context(), Proposal(
            actor=actor, def_id="end_conversation", params=ActionParams(),
            intent_id=None, rationale=None, causes=[], source="strategic",
        ))  # fmt: skip

    async def exchange(self, player_say: Proposal, interruptions: list[Event]) -> None:
        """Plays one conversation exchange.

        Streams the NPC's reply token by token, sends the finished line, then spends the game time
        the exchange costs while the client shows those minutes as pending. A perceived event that
        interrupts a conversation ends it and is appended to `interruptions`.
        """
        ctx = self.run_context()
        conversation = ctx.state.world.conversation
        if conversation is None:
            return
        partner = conversation.partner
        token_index = 0

        def on_say(token: str) -> None:
            nonlocal token_index
            payload = DialogueTokenPayload(
                conversation_id=conversation.id, speaker_id=partner, index=token_index, token=token
            )
            self.emit("dialogue.token", payload, sequenced=False)
            token_index += 1

        def stop_when(events: list[Event]) -> bool:
            found = find_interruption(ctx, ctx.player_id, events, CONVERSE_ACTION)
            interruptions.extend([found] if found is not None else [])
            return found is not None

        outcome = await npc_reply(ctx, self.gateway, player_say.params.text or "", on_say)
        said, replies = exchange_proposals(ctx, player_say, outcome)
        persona = ctx.content.characters[partner]
        line = DialogueLine(
            conversation_id=conversation.id, speaker_id=partner, text=outcome.say,
            emotion=next((e for e in EMOTIONS if e == outcome.emotion), None),
            voice_id=persona.voice_id, channel=conversation.channel,
        )  # fmt: skip
        self.emit("dialogue.line", line)
        minutes = ctx.tuning.rules.conversation_exchange_min
        self.exchange_in_background, self.pending_min = True, minutes
        self.push_delta()
        await advance(
            ctx,
            minutes,
            command=said,
            gateway=self.gateway,
            options=AdvanceOptions(extra=replies, stop_when=stop_when),
        )
        if (outcome.end or interruptions) and ctx.state.world.conversation is not None:
            self.end_conversation(partner)

    def stream_meeting(self, first_new_event: int) -> None:
        """Sends the current meeting's public votes and outcome, and tells the client when the player has the floor.

        Args:
            first_new_event: Index in the event log of the first event not streamed yet.
        """
        ctx = self.run_context()
        meeting = ctx.state.world.meeting
        if meeting is None:
            return
        for event in ctx.events[first_new_event:]:
            if event.type == "vote" and event.actor is not None:
                vote = MeetingVotePayload(meeting_id=meeting.id, voter_id=event.actor, yes=event.outcome == "success")
                self.emit("meeting.vote", vote)
            elif event.type == "meeting_resolved":
                self.emit(
                    "meeting.resolution",
                    MeetingResolutionPayload(meeting_id=meeting.id, text=event.text or ""),
                )
        paused = ctx.state.world.paused_tick
        if paused is not None and paused.reason == "meeting_turn":
            self.emit("meeting.turn", MeetingTurnPayload(meeting_id=meeting.id, floor=ctx.player_id))

    def release(self, first_new_event: int) -> None:
        """Streams new events to the client, or holds them back while a conversation is open.

        Held events are sent together with the next batch once the conversation has closed.

        Args:
            first_new_event: Index in the event log of the first event not streamed yet.
        """
        ctx = self.run_context()
        if ctx.state.world.conversation is not None:
            self.held_from = first_new_event if self.held_from is None else self.held_from
            return
        self.stream_timelapse(first_new_event if self.held_from is None else self.held_from)
        self.held_from = None

    def stream_timelapse(self, first_new_event: int) -> None:
        """Sends the events the player newly perceived as `timelapse.line` messages (docs/08 §8).

        Then sends what those events produce: camera-feed animation cues, alerts, radio replies
        and overheard NPC conversation lines.

        Args:
            first_new_event: Index in the event log of the first event to send.
        """
        ctx = self.run_context()
        events = ctx.events[first_new_event:]
        new_event_ids = {e.id for e in events}
        for entry in journal(ctx):
            if entry.id in new_event_ids:
                self.emit(
                    "timelapse.line",
                    LogLine(
                        id=entry.id,
                        t=entry.t,
                        text=entry.text,
                        source="timelapse",
                        forged_known=False,
                    ),
                )
        for cue in feed_cues(ctx, events):
            self.emit("feed.cue", cue)
        for alert in new_alerts(ctx, events):
            self.emit("alert", alert)
        for reply in radio_replies(events):
            self.emit("radio.reply", reply)
        for line in overheard(ctx, events):
            self.emit("overheard.line", line)


class RunManager:
    """Owns the sessions loaded in this process and allows only one run in progress at a time (D-17)."""

    def __init__(
        self,
        content: ContentBundle,
        data_dir: Path | None,
        protocol: ProtocolSettings,
        gateway: Gateway | None,
        tracer: Tracer | None = None,
    ) -> None:
        """Creates the manager.

        Args:
            content: The loaded game content.
            data_dir: Folder for run databases; None keeps every run in memory only.
            protocol: Protocol limits passed to each session.
            gateway: The LLM gateway, or None for rule-based NPCs.
        """
        self.content = content
        self.data_dir = data_dir
        self.protocol = protocol
        self.gateway = gateway
        self.tracer = tracer or NullTracer()
        self.provider = RunProvider()
        self.sessions: dict[str, RunSession] = {}

    def active(self) -> RunSession | None:
        """Returns the loaded run that is generating or in progress, if any."""
        return next((s for s in self.sessions.values() if s.status in {"generating", "active"}), None)

    async def close(self) -> None:
        """Stops every loaded run and saves its last committed state."""
        for session in self.sessions.values():
            await session.close()

    def stored_active(self) -> RunMeta | None:
        """Returns a run saved as in progress in `data_dir` but not loaded, such as one left behind by a restart."""
        if self.data_dir is None or not self.data_dir.exists():
            return None
        for path in sorted(self.data_dir.glob("*.sqlite")):
            run_id = f"run:{path.stem}"
            meta = open_store(path).read_meta()
            if run_id not in self.sessions and meta.get(STATUS_KEY) == "active":
                return RunMeta(
                    run_id=run_id, seed=int(meta[SEED_KEY]), status="active", t=int(meta[T_KEY]),
                    player_name=meta[NAME_KEY], updated_at=datetime.fromisoformat(meta[UPDATED_KEY]),
                    provider_kind=RunProvider.model_validate({"kind": meta[PROVIDER_KEY]}).kind,
                    model_label=meta[MODEL_KEY] or None,
                )  # fmt: skip
        return None

    def resumable(self) -> RunMeta | None:
        """Returns the one run the continue screen offers (D-17): the loaded run in progress, else one saved on disk."""
        loaded = self.active()
        return loaded.meta() if loaded is not None else self.stored_active()

    def path_for(self, run_id: str) -> Path | None:
        """Returns the run's SQLite file path, creating the data folder if needed (docs/08 §5).

        The file is named after the run id without its `run:` prefix. Returns None when there is no data folder.
        """
        if self.data_dir is None:
            return None
        if RUN_ID_PATTERN.fullmatch(run_id) is None:
            raise ApiError(404, "not_found", "Not found.")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        return self.data_dir / f"{run_id.split(':', 1)[1]}.sqlite"

    def get(self, run_id: str) -> RunSession:
        """Returns the loaded session for a run id such as `run:18f3a2c4e1`.

        Raises:
            ApiError: `not_found` if no loaded run has that id.
        """
        session = self.sessions.get(run_id)
        if session is None:
            raise ApiError(404, "not_found", "Not found.")
        return session

    def create(self, seed: int | None, player_name: str, abandon_active: bool) -> RunSession:
        """Creates a new run and starts generating its scenario in the background.

        A run already in progress, loaded or saved on disk, is set to `abandoned` when
        `abandon_active` is true.

        Args:
            seed: Scenario seed; None picks a random one.
            player_name: The name the player chose.
            abandon_active: Whether to abandon a run already in progress.

        Raises:
            ApiError: `run_active` if a run is in progress and `abandon_active` is false.
        """
        loaded_run, saved_run = self.active(), self.stored_active()
        if (loaded_run is not None or saved_run is not None) and not abandon_active:
            raise ApiError(CONFLICT, "run_active", "A run is already in progress.")
        if loaded_run is not None:
            loaded_run.status = "abandoned"
            loaded_run.save()
        saved_path = self.path_for(saved_run.run_id) if saved_run is not None else None
        if saved_path is not None:
            open_store(saved_path).write_meta({STATUS_KEY: "abandoned"})
        run_id = f"run:{int(time.time() * 1000):x}{secrets.token_hex(5)}"
        run_seed = seed if seed is not None else secrets.randbits(SEED_BITS)
        session = RunSession(
            run_id,
            run_seed,
            player_name,
            self.protocol,
            self.gateway,
            self.tracer,
        )
        session.provider = self.provider
        self.sessions[run_id] = session
        session.task = asyncio.create_task(session.generate(self.content, self.path_for(run_id)))
        session.task.add_done_callback(session.background_done)
        return session

    def resume(self, run_id: str) -> RunSession:
        """Returns the loaded session for the run, or loads the run from its latest snapshot on disk.

        Raises:
            ApiError: `not_found` if there is no such run, or `run_incompatible` if it was saved by
                a different version of the game.
        """
        if run_id in self.sessions:
            return self.sessions[run_id]
        active = self.active()
        if active is not None and active.run_id != run_id:
            raise ApiError(CONFLICT, "run_active", "A run is already in progress.")
        path = self.path_for(run_id)
        if path is None or not path.exists():
            raise ApiError(404, "not_found", "Not found.")
        store = open_store(path)
        meta = store.read_meta()
        if meta.get(STATUS_KEY) not in {"active", "ended"}:
            raise ApiError(404, "not_found", "Not found.")
        try:
            ctx = resume_run(self.content, store)
        except ValueError as error:
            raise ApiError(CONFLICT, "run_incompatible", "This run was saved by a different version.") from error
        player_name = ctx.state.world.actors[ctx.player_id].name
        played_with = RunProvider.model_validate(
            {"kind": meta.get(PROVIDER_KEY, "none"), "model_label": meta.get(MODEL_KEY) or None}
        )
        session = RunSession(
            run_id,
            ctx.seed,
            player_name,
            self.protocol,
            self.gateway,
            self.tracer,
        )
        ctx.run_id = run_id
        ctx.tracer = self.tracer
        session.provider = played_with
        if self.gateway is not None:
            session.gateway = self.gateway.for_run(store.load_calls())
        if NOTES_KEY in meta:
            session.notes = PlayerNotes.model_validate_json(meta[NOTES_KEY])
        if COMMANDS_KEY in meta:
            session.commands = StoredCommands.model_validate_json(meta[COMMANDS_KEY]).entries
            session.actions = len(session.commands)
        session.ctx, session.store, session.status = (
            ctx,
            store,
            "ended" if ctx.runtime.ended else "active",
        )
        session.seq = store.event_count()
        session.last_view = session.view()
        self.sessions[run_id] = session
        return session
