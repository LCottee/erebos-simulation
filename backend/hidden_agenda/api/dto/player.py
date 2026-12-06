"""The PlayerView, its updates and the WebSocket messages (docs/08 §7, §8).

The PlayerView is everything the client may show the player.

Player routes import only this package. No model here has a field for hidden facts, beliefs,
other actors' intentions or the reasons behind their choices, whether a statement was sincere,
or relationship scores.
"""

from typing import Literal

from pydantic import BaseModel

from hidden_agenda.api.dto.shared import Affordance, ChargeLiteral
from hidden_agenda.api.dto.system import LlamaStatus
from hidden_agenda.core.models import EndReason

PlayerMode = Literal["generating", "free", "resolving", "in_conversation", "in_meeting", "reacting", "ended"]
LogSource = Literal["door", "camera", "terminal", "radio", "alarm", "environment", "timelapse"]


class PlayerViewMeta(BaseModel):
    """Metadata and transient state included in one PlayerView."""

    run_id: str
    seq: int
    mode: PlayerMode | None = None
    pending_min: int = 0


class ClockSlice(BaseModel):
    """The game clock: the current time, minutes being spent in the background, and the deadline.

    Times are in minutes since 00:00 on day 1; the deadline is when the relief aircraft lands.
    """

    t: int
    pending_min: int
    deadline_t: int
    deadline_label: str


class ItemCard(BaseModel):
    """An item the player holds."""

    id: str
    name: str
    kind: str
    description: str


class SecretCard(BaseModel):
    """One of the player's own secrets."""

    id: str
    text: str
    exposed: bool


class ObjectiveCard(BaseModel):
    """One of the player's own objectives, with its status as far as the player can know it."""

    id: str
    text: str
    kind: Literal["core", "secondary", "situational"]
    status: Literal["open", "succeeded", "failed"]
    currently_met: bool | None


class AbilityCard(BaseModel):
    """A special ability card the player holds."""

    id: str
    name: str
    text: str
    uses_left: int | None
    unlocked: bool


class CommitmentCard(BaseModel):
    """A promise (commitment) between the player and someone else, as the player perceived it."""

    id: str
    debtor_id: str
    creditor_id: str
    text: str
    due_t: int | None
    status: Literal["open", "kept", "broken"]


class LeverageCard(BaseModel):
    """Proof of someone's secret that the player holds and can use as leverage against them."""

    id: str
    about_id: str
    summary: str


class SelfSlice(BaseModel):
    """The player's own state: location, inventory, secrets, objectives, abilities and social obligations."""

    id: str
    name: str
    location: str
    status: str
    access: list[str]
    inventory: list[ItemCard]
    secrets: list[SecretCard]
    objectives: list[ObjectiveCard]
    abilities: list[AbilityCard]
    leverage: list[LeverageCard]
    favours_owed_to_me: list[str]
    commitments: list[CommitmentCard]
    impaired: bool
    briefing: str


class SuspicionEntry(BaseModel):
    """One actor's public suspicion level."""

    actor_id: str
    level: Literal["clear", "suspect", "guilty"]


class StationRecord(BaseModel):
    """The public security board: commander, suspicion levels, detainees, aircraft seat manifest and station flags."""

    commander_id: str
    suspicion: list[SuspicionEntry]
    detained: list[str]
    manifest: list[str]
    lockdown: bool
    martial_law: bool
    meeting_cooldown_until: int | None
    veto_used: bool


class ReactionOption(BaseModel):
    """One way to react to an attack, with a word for its odds of success."""

    choice: Literal["flee", "resist", "call_for_help", "plead"]
    odds: Literal["low", "medium", "high"]


class ReactionSlice(BaseModel):
    """An attack on the player waiting for the player's reaction."""

    attacker_id: str | None
    action: Literal["kill", "incapacitate", "restrain", "detain"]
    location: str
    options: list[ReactionOption]
    flee_destinations: list[str]


class Presence(BaseModel):
    """Where the player last perceived someone; `live` is true while that person is in the player's room."""

    actor_id: str
    location: str
    spot: str | None
    t_seen: int
    channel: Literal["sight", "audio", "feed"]
    live: bool


class FeedSlice(BaseModel):
    """One security camera feed as the player last saw it."""

    camera: str
    location: str
    online: bool
    watching: bool
    audio: bool
    label: str


class LogLine(BaseModel):
    """A station log line the player has read, or a time-lapse line describing an event perceived while time passed."""

    id: str
    t: int
    text: str
    source: LogSource
    forged_known: bool
    unreliable: bool = False


class Dossier(BaseModel):
    """Public information about a crew member."""

    actor_id: str
    name: str
    public_role: str
    public_bio: str
    access_public: list[str]


class EvidenceCard(BaseModel):
    """An item property or medical scan reading the player established; `unreliable` if the player was impaired."""

    id: str
    kind: str
    title: str
    detail: str
    t_found: int
    unreliable: bool = False


class Message(BaseModel):
    """A terminal message to the player."""

    id: str
    t: int
    from_id: str
    text: str
    read: bool


class TestimonyEntry(BaseModel):
    """One claim as the player heard it. Never says whether it is true.

    `tell` is true when the speaker showed a visible sign of lying, which honest speakers sometimes show too.
    """

    id: str
    t: int
    speaker_id: str
    channel: Literal["in_person", "intercom", "radio", "meeting", "pa", "message", "overheard"]
    line: str
    about_ids: list[str]
    claim_text: str
    tell: bool


class JournalEntry(BaseModel):
    """Something the player saw, heard or read about happening."""

    id: str
    t: int
    text: str
    actor_ids: list[str]
    source: Literal["sight", "feed", "audio", "log", "recording"]


class OverheardLine(BaseModel):
    """A line of a conversation between NPCs that the player overheard live, through a hidden bug, or on a recording."""

    conversation_id: str
    t: int
    speaker_id: str
    text: str
    via: Literal["live_audio", "bug", "recording"]


class RadioLine(BaseModel):
    """A scripted radio reply from outside the station: headquarters or the relief aircraft."""

    t: int
    party: Literal["hq", "aircraft"]
    text: str


class SignalFragment(BaseModel):
    """A transcript fragment of the unexplained outside signal; only in runs whose uncanny element is the signal."""

    t: int
    text: str
    frequency_label: str


class ReelStatus(BaseModel):
    """A camera's recording reel: the time span it covers and when it will be overwritten."""

    camera: str
    t_from: int
    t_to: int
    overwrites_t: int


class DialogueLine(BaseModel):
    """A finished conversation line. Unlike the streamed dialogue tokens, its text is final."""

    conversation_id: str
    speaker_id: str
    text: str
    emotion: Literal["neutral", "smile", "frown", "fear", "anger", "shock"] | None
    voice_id: str
    channel: str
    taken_as: list[str] = []


class ConversationSlice(BaseModel):
    """The player's open conversation."""

    id: str
    channel: Literal["in_person", "intercom", "radio"]
    partner_id: str
    partner_name: str
    show_portrait: bool
    lines: list[DialogueLine]
    input_max_chars: int
    partner_patience: Literal["patient", "short", "leaving"] | None


class Nomination(BaseModel):
    """A public nomination at a meeting, such as a charge against someone, with its votes.

    `threshold` is the number of yes votes needed for it to pass.
    """

    nominator_id: str
    nominee_id: str
    charge: ChargeLiteral
    successor_id: str | None
    votes_yes: list[str]
    votes_no: list[str]
    threshold: int


class MeetingSlice(BaseModel):
    """A station meeting as the player sees it."""

    id: str
    location: str
    kind: Literal["briefing", "called", "boarding"]
    phase: Literal["assembling", "open", "nomination", "voting", "resolved", "ended"]
    present: list[str]
    floor: str | None
    awaiting_player: Literal["nominate", "vote", "address"] | None
    nominated_by_me: bool
    nomination: Nomination | None
    passed: list[Nomination]
    resolution: str | None


class Alert(BaseModel):
    """An alarm, PA line or perceived threat."""

    id: str
    t: int
    severity: Literal["info", "warn", "alarm", "threat"]
    text: str
    actor_id: str | None = None


class BoardEdge(BaseModel):
    """A string on the player's evidence board, connecting the entries `a` and `b`."""

    a: str
    b: str


class PlayerNotes(BaseModel):
    """The player's notes and evidence board. NPCs can never learn what is in them."""

    text: str
    board: list[BoardEdge]


class PlayerView(BaseModel):
    """Everything the player knows, built only from the player's own perception and public facts."""

    protocol: int
    seq: int
    run_id: str
    mode: PlayerMode
    clock: ClockSlice
    me: SelfSlice
    station_record: StationRecord
    reaction: ReactionSlice | None
    feeds: list[FeedSlice]
    occupancy: list[Presence]
    logs_read: list[LogLine]
    messages: list[Message]
    dossiers: list[Dossier]
    evidence: list[EvidenceCard]
    testimony: list[TestimonyEntry]
    journal: list[JournalEntry]
    overheard: list[OverheardLine]
    radio_log: list[RadioLine]
    signal_log: list[SignalFragment]
    reels: list[ReelStatus]
    affordances: list[Affordance]
    conversation: ConversationSlice | None
    meeting: MeetingSlice | None
    alerts: list[Alert]
    notes: PlayerNotes


class AppendPatch(BaseModel):
    """New entries for the view's append-only lists: testimony, journal, overheard lines, radio and signal logs."""

    testimony: list[TestimonyEntry] = []
    journal: list[JournalEntry] = []
    overheard: list[OverheardLine] = []
    radio_log: list[RadioLine] = []
    signal_log: list[SignalFragment] = []


class PlayerViewPatch(BaseModel):
    """A partial PlayerView: each part that is set replaces that part in full.

    `cleared` lists parts that became empty, and `append` adds entries to the append-only lists.
    """

    mode: PlayerMode | None = None
    clock: ClockSlice | None = None
    me: SelfSlice | None = None
    station_record: StationRecord | None = None
    reaction: ReactionSlice | None = None
    feeds: list[FeedSlice] | None = None
    occupancy: list[Presence] | None = None
    logs_read: list[LogLine] | None = None
    messages: list[Message] | None = None
    dossiers: list[Dossier] | None = None
    evidence: list[EvidenceCard] | None = None
    affordances: list[Affordance] | None = None
    conversation: ConversationSlice | None = None
    meeting: MeetingSlice | None = None
    alerts: list[Alert] | None = None
    reels: list[ReelStatus] | None = None
    cleared: list[Literal["reaction", "conversation", "meeting"]] = []
    append: AppendPatch | None = None


class ViewDelta(BaseModel):
    """A numbered change to the PlayerView; `invalidate` names parts the client should fetch again in full."""

    seq: int
    t: int
    patch: PlayerViewPatch
    invalidate: list[str] = []


class FeedCue(BaseModel):
    """An animation cue for a camera feed the player is watching.

    Never names an item; `carry_desc` only describes how a carried item looks.
    """

    t: int
    camera: str
    actor_id: str
    spot: str | None
    anim: Literal[
        "idle",
        "walk",
        "talk",
        "gesture",
        "sit",
        "work",
        "search",
        "carry",
        "struggle",
        "lie_down",
        "die",
    ]
    carry_desc: str | None = None


class RunProgressPayload(BaseModel):
    """Scenario generation progress, worded so it reveals nothing about the hidden scenario."""

    phase: str
    detail: str


class RunReadyPayload(BaseModel):
    """The first view of a new run, shown with the opening briefing."""

    view: PlayerView


class MessagePayload(BaseModel):
    """A single message safe to show the player, sent with `run.failed` or `system.resync`."""

    message: str


class ActionAcceptedPayload(BaseModel):
    """Sent when a command that costs game time has been accepted and started."""

    action_id: str
    cost_min: int


class ActionCompletedPayload(BaseModel):
    """Sent when a command has finished."""

    action_id: str
    t: int
    outcome: Literal["success", "failure", "partial", "interrupted"]


class ActionInterruptedPayload(BaseModel):
    """Sent when an event interrupted a command; the minutes not yet spent are given back."""

    action_id: str
    t: int
    refunded_min: int
    alert: Alert


class DialogueTokenPayload(BaseModel):
    """One streamed piece of an NPC reply, so it can be shown as it is written. Not final: the `dialogue.line` is."""

    conversation_id: str
    speaker_id: str
    index: int
    token: str


class DialogueEmotionPayload(BaseModel):
    """A change of the speaker's portrait expression."""

    conversation_id: str
    speaker_id: str
    emotion: str


class MeetingTurnPayload(BaseModel):
    """Who has the floor at a meeting."""

    meeting_id: str
    floor: str | None


class MeetingVotePayload(BaseModel):
    """One public vote."""

    meeting_id: str
    voter_id: str
    yes: bool


class MeetingResolutionPayload(BaseModel):
    """A meeting's public outcome."""

    meeting_id: str
    text: str


class RunEndedPayload(BaseModel):
    """Why and when the run ended."""

    reason: EndReason
    t: int


class DebriefSectionReadyPayload(BaseModel):
    """Sent when a debrief section has finished rendering."""

    section_id: str


class PingPayload(BaseModel):
    """Keep-alive message carrying the latest sequence number."""

    seq: int


class SystemStatusPayload(BaseModel):
    """Sent when the local model's status changes."""

    llama: LlamaStatus


EnvelopeType = Literal[
    "run.progress",
    "run.ready",
    "run.failed",
    "view.delta",
    "action.accepted",
    "timelapse.line",
    "feed.cue",
    "action.completed",
    "action.interrupted",
    "dialogue.token",
    "dialogue.line",
    "dialogue.emotion",
    "meeting.turn",
    "meeting.nomination",
    "meeting.vote",
    "meeting.resolution",
    "reaction.prompt",
    "radio.reply",
    "overheard.line",
    "alert",
    "run.ended",
    "debrief.section_ready",
    "system.ping",
    "system.status",
    "system.resync",
]
EnvelopePayload = (
    RunProgressPayload
    | RunReadyPayload
    | MessagePayload
    | ViewDelta
    | ActionAcceptedPayload
    | LogLine
    | FeedCue
    | ActionCompletedPayload
    | ActionInterruptedPayload
    | DialogueTokenPayload
    | DialogueLine
    | DialogueEmotionPayload
    | MeetingTurnPayload
    | Nomination
    | MeetingVotePayload
    | MeetingResolutionPayload
    | ReactionSlice
    | RadioLine
    | OverheardLine
    | Alert
    | RunEndedPayload
    | DebriefSectionReadyPayload
    | PingPayload
    | SystemStatusPayload
)


class Envelope(BaseModel):
    """One WebSocket message.

    `seq` numbers messages so a reconnecting client can catch up; it is None only for pings and dialogue tokens.
    """

    seq: int | None
    t: int
    type: EnvelopeType
    payload: EnvelopePayload


class ViewSince(BaseModel):
    """Response of `GET /view?since=`: the envelopes sent after that sequence number.

    When some of them have left the replay buffer, `gap` is true and the full view is sent instead.
    """

    gap: bool
    envelopes: list[Envelope] = []
    view: PlayerView | None = None
