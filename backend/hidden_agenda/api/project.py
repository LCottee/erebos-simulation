"""Builds the PlayerView, the client's picture of the run, from the live simulation state.

The view holds only what the player perceived plus facts that are public on the station, such as
names, the security board and camera status. Nothing here reads another actor's beliefs,
intentions, secrets or relationships, so the client never receives hidden truth during a run.
"""

from collections import defaultdict
from typing import Literal, cast

from hidden_agenda.agents.prompts import odds_word
from hidden_agenda.api.dto.player import (
    AbilityCard,
    Alert,
    ClockSlice,
    CommitmentCard,
    ConversationSlice,
    DialogueLine,
    Dossier,
    EvidenceCard,
    FeedCue,
    FeedSlice,
    ItemCard,
    JournalEntry,
    LeverageCard,
    LogLine,
    MeetingSlice,
    Message,
    Nomination,
    ObjectiveCard,
    OverheardLine,
    PlayerMode,
    PlayerNotes,
    PlayerView,
    Presence,
    RadioLine,
    ReactionOption,
    ReactionSlice,
    ReelStatus,
    SecretCard,
    SelfSlice,
    SignalFragment,
    StationRecord,
    SuspicionEntry,
    TestimonyEntry,
)
from hidden_agenda.api.dto.shared import (
    Affordance,
    CostSpec,
    DemandSpec,
    ParamName,
    ParamOption,
    ParamSpec,
)
from hidden_agenda.api.settings import PROTOCOL
from hidden_agenda.core.models import Demand, Proposition
from hidden_agenda.epistemics.models import RecordSeenAdded
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.exchange import HEARD_VIA, heard_records
from hidden_agenda.runtime.knowledge import secret_text
from hidden_agenda.runtime.player import (
    OpenParam,
    PlayerOption,
    player_mode,
    player_options,
    reaction_options,
)
from hidden_agenda.runtime.views import build_known_world
from hidden_agenda.sim.derived import meeting_present, voting_crew
from hidden_agenda.sim.models import Event, PlayerWarning, RadioReceived, WarningRecorded
from hidden_agenda.sim.models import Nomination as SimNomination
from hidden_agenda.sim.rules.executors.combat import reaction_odds
from hidden_agenda.sim.rules.validate import STARTED_SUFFIX

ReactionChoice = Literal["flee", "resist", "call_for_help", "plead"]
OddsWord = Literal["low", "medium", "high"]

MINUTES_PER_HOUR = 60
EVIDENCE_KINDS = {"has_property": "item", "scan_shows": "scan"}
JOURNAL_CHANNELS = {"sight", "feed", "audio", "log", "recording"}
CLAIM_TALK_TYPES = {"converse", "say"}
ALERT_PREFIX = "alert_"
WALK_ANIM = "walk"
DEMAND_CHOICES = {"charge", "access_tag"}
OPEN_KINDS: dict[str, Literal["bool", "choice", "int"]] = {
    "bool": "bool",
    "choice": "choice",
    "minutes": "int",
}


def clock_text(t: int) -> str:
    """Formats a game time `t` (minutes since 00:00 on day 1) as a 24-hour `HH:MM` clock string."""
    return f"{t // MINUTES_PER_HOUR % 24:02d}:{t % MINUTES_PER_HOUR:02d}"


def names_by_id(ctx: RunContext) -> dict[str, str]:
    """Returns display names keyed by id for every actor, location and item.

    Names are public knowledge; where an item is kept is not, and is not included.
    """
    world = ctx.state.world
    return {
        **{a.id: a.name for a in world.actors.values()},
        **{loc.id: loc.name for loc in world.locations.values()},
        **{i.id: i.name for i in world.items.values()},
    }


def prop_line(prop: Proposition, display_names: dict[str, str]) -> str:
    """Renders a proposition (subject, predicate, optional object) as a short line, such as "Okafor in Lab B".

    Args:
        prop: The proposition, for example the content of a claim.
        display_names: Display names keyed by id; an id without a name is shown as-is.
    """
    words = [display_names.get(prop.subject, prop.subject), prop.predicate.replace("_", " ")]
    if prop.object:
        words.append(display_names.get(prop.object, prop.object))
    line = " ".join(words)
    return f"not {line}" if prop.negated else line


def affordance(ctx: RunContext, option: PlayerOption) -> Affordance:
    """Converts a player option from the runtime into the affordance sent to the client.

    Each open parameter becomes a picker, and an option that takes typed text gets a text field.
    """
    params = [param_spec(ctx, open_param) for open_param in option.open_params]
    if option.text_max is not None:
        params.append(ParamSpec(name="text", kind="text", max_length=option.text_max))
    risk = "logged" if option.option.risk > 0 else "none"
    return Affordance(
        id=option.affordance_id,
        verb=option.option.def_id,
        label=option.option.label,
        target_id=option.option.entities[0] if option.option.entities else None,
        cost=CostSpec(minutes=option.cost_min),
        params=params,
        risk=risk,
    )


def param_spec(ctx: RunContext, param: OpenParam) -> ParamSpec:
    """Builds the picker for one open parameter of a player option.

    A time window is picked by its start time (`t_from`); other kinds list their legal values with display labels.
    """
    display_names = names_by_id(ctx)
    match param.kind:
        case "window":
            slots_by_name = {slot.name: slot for slot in ctx.content.time_slots}
            options = [
                ParamOption(value=str(slots_by_name[value].t_from), label=value)
                for value in param.values
            ]
            return ParamSpec(name="t_from", kind="int", options=options)
        case "camera":
            options = [ParamOption(value=value, label=value) for value in param.values]
            return ParamSpec(name="cameras", kind="id_list", options=options, max_items=1)
        case "demand":
            return ParamSpec(
                name="demand", kind="demand", demand_kinds=demand_specs(param.values, display_names)
            )
        case "bool" | "choice" | "minutes":
            kind = OPEN_KINDS[param.kind]
            options = [ParamOption(value=value, label=value) for value in param.values]
            return ParamSpec(name=cast(ParamName, param.name), kind=kind, options=options)
    options = [
        ParamOption(value=value, label=display_names.get(value, value)) for value in param.values
    ]
    return ParamSpec(name=cast(ParamName, param.name), kind="id", options=options)


def demand_specs(values: list[str], display_names: dict[str, str]) -> list[DemandSpec]:
    """Groups the legal demands by kind and lists the legal values of each demand field.

    A demand is what one character asks of another as the price of a deal or a threat
    (docs/04 §6), such as handing over an item or voting a certain way.

    Args:
        values: The legal demands, each serialised as `Demand` JSON.
        display_names: Display names keyed by id, used as option labels.
    """
    by_kind: dict[str, dict[str, list[str]]] = {}
    for value in values:
        demand = Demand.model_validate_json(value)
        fields = by_kind.setdefault(demand.kind, {})
        for field_name, field_value in demand.model_dump(
            exclude_none=True, exclude={"kind", "by_t"}
        ).items():
            legal_values = fields.setdefault(field_name, [])
            if str(field_value) not in legal_values:
                legal_values.append(str(field_value))
    return [
        DemandSpec(
            kind=kind,
            label=kind.replace("_", " ").capitalize(),
            fields=[
                ParamSpec(
                    name=cast(ParamName, name),
                    kind="bool"
                    if name == "vote_yes"
                    else "choice"
                    if name in DEMAND_CHOICES
                    else "id",
                    options=[
                        ParamOption(value=value, label=display_names.get(value, value))
                        for value in legal_values
                    ],
                )
                for name, legal_values in fields.items()
            ],
        )
        for kind, fields in by_kind.items()
    ]


def self_slice(ctx: RunContext) -> SelfSlice:
    """Builds the player's own part of the view.

    Covers status, inventory, secrets, objectives with their targets filled in, abilities,
    leverage, favours owed and commitments.
    """
    world, content = ctx.state.world, ctx.content
    me = world.actors[ctx.player_id]
    held = sorted(
        item.id for item in world.items.values() if item.holder == me.id and not item.destroyed
    )
    objectives = []
    for state in world.objectives.get(me.id, []):
        definition = content.objectives[state.objective_id]
        text = definition.text
        for key, value in state.bindings.items():
            text = text.replace("{" + key + "}", names_by_id(ctx).get(value, value))
        objectives.append(
            ObjectiveCard(
                id=state.objective_id,
                text=text,
                kind=definition.kind,
                status=state.status,
                currently_met=None,
            )
        )
    return SelfSlice(
        id=me.id,
        name=me.name,
        location=me.location,
        status=me.status,
        access=sorted(me.access),
        inventory=[
            ItemCard(
                id=item_id,
                name=world.items[item_id].name,
                kind=world.items[item_id].kind,
                description=(
                    content.items[item_id].description
                    if item_id in content.items
                    else world.items[item_id].name
                ),
            )
            for item_id in held
        ],
        secrets=[
            SecretCard(
                id=secret.id,
                text=secret_text(world, content.secrets[secret.id].text, secret),
                exposed=secret.id in world.exposed_secrets,
            )
            for secret in sorted(world.secrets.values(), key=lambda s: s.id)
            if secret.holder == me.id and secret.id in content.secrets
        ],
        objectives=objectives,
        abilities=[
            AbilityCard(
                id=ability.ability_id,
                name=content.abilities[ability.ability_id].name,
                text=content.abilities[ability.ability_id].text,
                uses_left=ability.uses_left,
                unlocked=ability.unlocked,
            )
            for ability in me.abilities
            if ability.ability_id in content.abilities
        ],
        leverage=[
            LeverageCard(
                id=card.id,
                about_id=card.about,
                summary=(
                    f"{names_by_id(ctx).get(card.about, card.about)}: "
                    f"{card.secret_id.partition(':')[2].replace('_', ' ')}"
                ),
            )
            for card in sorted(world.leverage.values(), key=lambda c: c.id)
            if card.holder == me.id and not card.spent
        ],
        favours_owed_to_me=sorted(
            {
                favour.debtor
                for favour in world.favours.values()
                if favour.creditor == me.id and not favour.spent
            }
        ),
        commitments=[
            CommitmentCard(
                id=commitment.id,
                debtor_id=commitment.debtor,
                creditor_id=commitment.creditor,
                text=commitment.kind,
                due_t=commitment.deadline_t,
                status="open" if commitment.status in {"open", "void"} else commitment.status,
            )
            for commitment in world.commitments.values()
            if me.id in {commitment.debtor, commitment.creditor}
        ],
        impaired=me.impaired_until_t is not None and me.impaired_until_t > world.t,
        briefing=ctx.flavour.briefing if ctx.flavour is not None else "",
    )


def station_record(ctx: RunContext) -> StationRecord:
    """Builds the public security board.

    Shows the station commander, everyone's public suspicion level, who is detained, the relief
    aircraft's passenger manifest and the station-wide lockdown and martial-law flags.
    """
    world = ctx.state.world
    return StationRecord(
        commander_id=world.command.commander or "",
        suspicion=[
            SuspicionEntry(actor_id=actor.id, level=actor.suspicion)
            for actor in sorted(world.actors.values(), key=lambda a: a.id)
        ],
        detained=sorted(actor.id for actor in world.actors.values() if actor.status == "detained"),
        manifest=list(world.manifest),
        lockdown=world.flags.lockdown,
        martial_law=world.flags.martial_law,
        meeting_cooldown_until=world.flags.meeting_cooldown_until,
        veto_used=world.command.veto_used,
    )


def occupancy(ctx: RunContext) -> list[Presence]:
    """Lists where the player believes each other actor is, from what the player has perceived.

    `live` is true for actors in the same room as the player right now.
    """
    known = build_known_world(ctx.state, ctx.player_id, ctx.incident)
    in_same_room = set(known.occupants)
    return [
        Presence(
            actor_id=actor_id,
            location=location,
            spot=None,
            t_seen=ctx.state.world.t,
            channel="sight",
            live=actor_id in in_same_room,
        )  # fmt: skip
        for actor_id, location in sorted(known.actor_locations.items())
        if actor_id != ctx.player_id
    ]


def feeds(ctx: RunContext) -> list[FeedSlice]:
    """Lists every camera's public status and whether the player is currently watching it."""
    world = ctx.state.world
    watching = set(world.player_channels.cameras)
    return [
        FeedSlice(
            camera=camera.id,
            location=camera.location,
            online=camera.online and not camera.broken,
            watching=camera.id in watching,
            audio=False,
            label=camera.label,
        )  # fmt: skip
        for camera in sorted(world.cameras.values(), key=lambda c: c.id)
    ]


def logs_read(ctx: RunContext) -> list[LogLine]:
    """Returns the station system log lines the player has read, rendered from their text templates.

    If the player misread a line while impaired, it shows the actor they wrongly saw named.
    """
    world, content = ctx.state.world, ctx.content
    records = {record.id: record for record in world.logs}
    display_names = names_by_id(ctx)
    lines: list[LogLine] = []
    for seen in ctx.state.minds.records_seen.get(ctx.player_id, []):
        record = records.get(seen.record_id)
        if record is None or seen.kind != "log":
            continue
        template = content.log_text.get(record.text_key)
        prop = (
            record.prop
            if seen.swapped_actor is None
            else record.prop.model_copy(update={"subject": seen.swapped_actor})
        )
        subject = display_names.get(prop.subject, prop.subject)
        values = defaultdict(str, subject=subject, object=display_names.get(prop.object or "", ""))
        text = template.text.format_map(values) if template else prop_line(prop, display_names)
        lines.append(
            LogLine(
                id=record.id,
                t=record.t,
                text=text,
                source=record.source,
                forged_known=False,
                unreliable=seen.unreliable,
            )
        )
    return lines


def journal(ctx: RunContext) -> list[JournalEntry]:
    """Lists the events the player saw, heard, read about or watched, as short lines such as "Brandt: open door".

    A failed action ends in "(failed)".
    """
    display_names = names_by_id(ctx)
    entries: list[JournalEntry] = []
    for event in ctx.events:
        perception = next((p for p in event.perceived_by if p.actor == ctx.player_id), None)
        if perception is None or event.actor is None or perception.channel not in JOURNAL_CHANNELS:
            continue
        actor_name = display_names.get(event.actor, event.actor)
        target_names = ", ".join(display_names.get(target, target) for target in event.targets)
        text = f"{actor_name}: {event.type.replace('_', ' ')}" + (
            f" {target_names}" if target_names else ""
        )
        if event.outcome == "failure":
            text += " (failed)"
        entries.append(
            JournalEntry(
                id=event.id,
                t=event.t,
                text=text,
                actor_ids=[event.actor, *event.targets],
                source=perception.channel,
            )
        )
    return entries


def testimony(ctx: RunContext) -> list[TestimonyEntry]:
    """Lists every claim spoken to the player. Never says whether a claim is true.

    `tell` is true when the speaker showed a visible sign of lying; such signs can also appear on honest statements.
    """
    minds = ctx.state.minds
    display_names = names_by_id(ctx)
    return [
        TestimonyEntry(
            id=assertion.id,
            t=assertion.t,
            speaker_id=assertion.speaker,
            channel="in_person",
            line=assertion.utterance or "",
            about_ids=[
                entity
                for entity in [
                    minds.claims[assertion.claim_id].prop.subject,
                    minds.claims[assertion.claim_id].prop.object,
                ]
                if entity
            ],
            claim_text=prop_line(minds.claims[assertion.claim_id].prop, display_names),
            tell=assertion.tell and not assertion.confabulated,
        )
        for assertion in minds.assertions
        if ctx.player_id in assertion.listeners and assertion.claim_id in minds.claims
    ]


def evidence(ctx: RunContext) -> list[EvidenceCard]:
    """Lists the item properties the player established by inspection, and medical scan readings.

    A reading taken while the player was impaired is flagged unreliable (docs/06 S7).
    """
    minds = ctx.state.minds
    display_names = names_by_id(ctx)
    cards: list[EvidenceCard] = []
    for entry in minds.knowledge.get(ctx.player_id, []):
        prop = minds.facts[entry.fact_id].prop
        if prop.predicate not in EVIDENCE_KINDS:
            continue
        cards.append(
            EvidenceCard(
                id=entry.fact_id, kind=EVIDENCE_KINDS[prop.predicate],
                title=display_names.get(prop.subject, prop.subject), detail=prop.object or "", t_found=entry.t,
                unreliable=entry.unreliable,
            )
        )  # fmt: skip
    return cards


def conversation_slice(ctx: RunContext) -> ConversationSlice | None:
    """Builds the player's open conversation with its transcript, or None when no conversation is open.

    The partner's patience is shown as a word (patient, short or leaving), never as the number.
    """
    world = ctx.state.world
    conversation = world.conversation
    if conversation is None:
        return None
    partner = world.actors[conversation.partner]
    template = ctx.content.characters.get(partner.id)
    talker = ctx.tuning.talker
    patience = (
        "leaving"
        if conversation.patience < talker.leave_below
        else ("short" if conversation.patience < talker.patience_base else "patient")
    )
    return ConversationSlice(
        id=conversation.id,
        channel=conversation.channel,
        partner_id=partner.id,
        partner_name=partner.name,
        show_portrait=conversation.channel == "in_person",
        lines=[
            DialogueLine(
                conversation_id=conversation.id,
                speaker_id=line.speaker,
                text=line.text,
                emotion=None,
                voice_id=template.voice_id if template and line.speaker == partner.id else "",
                channel=conversation.channel,
                taken_as=line.taken_as,
            )
            for line in conversation.transcript
        ],
        input_max_chars=talker.input_max_chars,
        partner_patience=patience,
    )


def meeting_slice(ctx: RunContext) -> MeetingSlice | None:
    """Builds the current station meeting as anyone present sees it, or None when there is no meeting.

    A nomination needs yes votes from at least half the voting crew, rounded up.
    """
    world = ctx.state.world
    meeting = world.meeting
    if meeting is None:
        return None
    votes_needed = -(-len(voting_crew(world)) // 2)

    def nomination(sim_nomination: SimNomination) -> Nomination:
        return Nomination(
            nominator_id=sim_nomination.nominator, nominee_id=sim_nomination.nominee, charge=sim_nomination.charge,
            successor_id=sim_nomination.successor, votes_yes=sim_nomination.votes_yes,
            votes_no=sim_nomination.votes_no, threshold=votes_needed,
        )  # fmt: skip

    paused = world.paused_tick
    awaiting = paused.awaiting if paused is not None and paused.reason == "meeting_turn" else None
    return MeetingSlice(
        id=meeting.id,
        location=meeting.location,
        kind=meeting.kind,
        phase=meeting.phase,
        present=meeting_present(world),
        floor=ctx.player_id if awaiting is not None else None,
        awaiting_player=awaiting,
        nominated_by_me=ctx.player_id in meeting.nominated_by,
        nomination=nomination(meeting.current) if meeting.current else None,
        passed=[nomination(candidate) for candidate in meeting.passed if candidate.passed],
        resolution=meeting.resolution,
    )


def dossiers(ctx: RunContext) -> list[Dossier]:
    """Lists public information about every other crew member.

    Uses the bio from the flavour pass (the run-start step that writes the briefing and the bios)
    when there is one, otherwise the character's voice description from content.
    """
    bios = {bio.actor: bio.text for bio in ctx.flavour.bios} if ctx.flavour is not None else {}
    return [
        Dossier(
            actor_id=character.id,
            name=character.name,
            public_role=character.public_role,
            public_bio=bios.get(character.id, character.voice.strip()),
            access_public=list(character.access),
        )  # fmt: skip
        for character in ctx.content.characters.values()
        if character.id in ctx.state.world.actors and character.id != ctx.player_id
    ]


def reaction_slice(ctx: RunContext) -> ReactionSlice | None:
    """Builds the attack waiting for the player's reaction, or None unless the player must react now.

    Each reaction choice (flee, resist, call for help, plead) comes with a word for its odds: low, medium or high.
    """
    if player_mode(ctx) != "reacting":
        return None
    reaction = ctx.state.world.pending_reactions[0]
    odds = reaction_odds(ctx.rules(), reaction)
    choices = [
        cast(ReactionChoice, option.option.params.choice) for option in reaction_options(ctx)
    ]
    return ReactionSlice(
        attacker_id=reaction.attacker,
        action=reaction.action,
        location=reaction.location,
        options=[
            ReactionOption(
                choice=choice, odds=cast(OddsWord, odds_word(odds[choice], ctx.tuning.odds))
            )
            for choice in choices
        ],
        flee_destinations=reaction.flee_destinations,
    )


def overheard(ctx: RunContext, events: list[Event] | None = None) -> list[OverheardLine]:
    """Returns the lines of every NPC conversation among `events` that the player overheard.

    The player may have heard it live, through a hidden bug, or on a recording.

    Args:
        events: The events to look through; None means the whole event log.
    """
    heard_via: dict[str, Literal["live_audio", "bug", "recording"]] = {}
    for event, record in heard_records(ctx, ctx.events if events is None else events):
        channel = next(
            p.channel
            for p in event.perceived_by
            if p.actor == ctx.player_id and p.channel in HEARD_VIA
        )
        heard_via[record.id] = HEARD_VIA[channel]
    return [
        OverheardLine(
            conversation_id=record.id,
            t=record.t_start,
            speaker_id=line.speaker,
            text=line.text,
            via=heard_via[record.id],
        )  # fmt: skip
        for record in ctx.state.world.conversation_records
        if record.id in heard_via
        for line in record.prose
    ]


def carried_look(ctx: RunContext, actor: str) -> str | None:
    """Describes what the actor visibly carries on a camera feed, such as "a metal case".

    Never reveals the item's name or id. Returns None if the actor carries nothing visible.
    """
    looks = [
        definition.carried_look
        for item in sorted(ctx.state.world.items.values(), key=lambda i: i.id)
        if item.holder == actor
        and not item.destroyed
        and (definition := ctx.content.items.get(item.id)) is not None
    ]
    return next((look for look in looks if look), None)


def event_cues(ctx: RunContext, event: Event, camera: str, t: int) -> list[FeedCue]:
    """Returns the animation cues one event plays on a camera feed.

    There is one cue for the acting character, plus one per target when the action definition
    has a target animation. A walking character who carries something visible gets `carry`.

    Args:
        camera: Id of the camera the cues play on.
        t: Game time the cues play at, in minutes since 00:00 on day 1.
    """
    world = ctx.state.world
    definition = ctx.content.actions.get(event.type.removesuffix(STARTED_SUFFIX))
    if definition is None or event.actor is None:
        return []
    look = carried_look(ctx, event.actor)
    anim = "carry" if look and definition.anim == WALK_ANIM else definition.anim
    animated = [(event.actor, anim, look)]
    if definition.target_anim is not None:
        animated += [
            (target, definition.target_anim, None)
            for target in event.targets
            if target in world.actors
        ]
    return [
        FeedCue(
            t=t,
            camera=camera,
            actor_id=actor_id,
            spot=world.actors[actor_id].spot,
            anim=animation,
            carry_desc=carry_desc,
        )  # fmt: skip
        for actor_id, animation, carry_desc in animated
    ]


def feed_cues(ctx: RunContext, events: list[Event]) -> list[FeedCue]:
    """Returns animation cues for events the player saw on a watched camera feed.

    Also returns cues for recorded footage the player reviewed in these events, played on the
    camera that recorded it at the time it was recorded.
    """
    world = ctx.state.world
    watched = set(world.player_channels.cameras)
    events_by_id = {e.id: e for e in ctx.events}
    recorded = {(recording.event_id, recording.camera) for recording in world.recordings}
    cues: list[FeedCue] = []
    for event in events:
        if any(p.actor == ctx.player_id and p.channel == "feed" for p in event.perceived_by):
            places = [
                place for place in [event.location, *event.targets] if place in world.locations
            ]
            camera = next(
                (
                    camera_id
                    for place in places
                    if (camera_id := world.locations[place].camera) in watched
                ),
                None,
            )
            cues += event_cues(ctx, event, camera, event.t) if camera is not None else []
        reviewed = [
            change.seen.record_id
            for change in event.changes
            if isinstance(change, RecordSeenAdded)
            and change.actor == ctx.player_id
            and change.seen.kind == "recording"
        ]
        for record_id in [r for r in reviewed if r in events_by_id]:
            camera = next(
                (camera_id for event_id, camera_id in sorted(recorded) if event_id == record_id),
                None,
            )
            reviewed_event = events_by_id[record_id]
            cues += (
                event_cues(ctx, reviewed_event, camera, reviewed_event.t)
                if camera is not None
                else []
            )
    return cues


def alert_line(ctx: RunContext, key: str, actor: str | None) -> str:
    """Renders an alert's text from the `alert_{key}` log template, naming the actor when one is given.

    Without a template, returns the key with underscores turned into spaces.
    """
    template = ctx.content.log_text.get(ALERT_PREFIX + key)
    subject = names_by_id(ctx).get(actor or "", "")
    return (
        template.text.format_map(defaultdict(str, subject=subject))
        if template
        else key.replace("_", " ")
    )


def warning_alert(ctx: RunContext, warning: PlayerWarning) -> Alert:
    """Builds a `threat` alert for a threat, accusation or attack the player perceived (docs/07 §5.5 Threats)."""
    return Alert(
        id=f"warning:{warning.attacker}:{warning.t}", t=warning.t, severity="threat",
        text=alert_line(ctx, warning.kind, warning.attacker), actor_id=warning.attacker,
    )  # fmt: skip


def event_alert(ctx: RunContext, event: Event) -> Alert | None:
    """Builds an `alarm` alert for an event audible across the station that the player heard, or None.

    The alert names the actor only if the player also saw them, in person or on a camera feed.
    """
    definition = ctx.content.actions.get(event.type)
    heard_channels = {p.channel for p in event.perceived_by if p.actor == ctx.player_id}
    if definition is None or definition.perception_scope != "station_audio" or not heard_channels:
        return None
    seen_actor = event.actor if "sight" in heard_channels or "feed" in heard_channels else None
    return Alert(
        id=event.id,
        t=event.t,
        severity="alarm",
        text=alert_line(ctx, definition.id, seen_actor),
        actor_id=seen_actor,
    )


def alerts(ctx: RunContext) -> list[Alert]:
    """Returns threat alerts for warnings still inside their validity window; older warnings drop out."""
    world = ctx.state.world
    valid_min = ctx.tuning.storyteller.warning_valid_min
    return [
        warning_alert(ctx, warning)
        for warning in world.warnings
        if world.t - warning.t <= valid_min
    ]


def new_alerts(ctx: RunContext, events: list[Event]) -> list[Alert]:
    """Returns the alerts to push for these events: alarms the player heard, then new warnings."""
    alarms = [alert for alert in (event_alert(ctx, event) for event in events) if alert is not None]
    warnings = [
        warning_alert(ctx, change.warning)
        for event in events
        for change in event.changes
        if isinstance(change, WarningRecorded)
    ]
    return alarms + warnings


def radio_replies(events: list[Event]) -> list[RadioLine]:
    """Returns the radio replies from outside the station (HQ or the aircraft) received in these events."""
    return [
        RadioLine(t=change.entry.t, party=change.entry.party, text=change.entry.text)
        for event in events
        for change in event.changes
        if isinstance(change, RadioReceived)
    ]


def reels(ctx: RunContext) -> list[ReelStatus]:
    """Lists each camera's recording reels so far that have not been overwritten yet (D-35).

    Footage is stored in fixed-length blocks; a block is overwritten when the retention period after its end has passed.
    """
    world, rules = ctx.state.world, ctx.tuning.rules
    block = rules.reel_block_min
    return [
        ReelStatus(
            camera=camera,
            t_from=block_start,
            t_to=block_start + block,
            overwrites_t=block_start + block + rules.recording_retention_min,
        )  # fmt: skip
        for camera in sorted(world.cameras)
        for block_start in range(0, world.t + 1, block)
        if block_start + block + rules.recording_retention_min > world.t
    ]


def player_view(
    ctx: RunContext,
    run_id: str,
    seq: int,
    notes: PlayerNotes,
    mode: PlayerMode | None = None,
    pending_min: int = 0,
) -> PlayerView:
    """Builds the whole PlayerView for the current state.

    Args:
        run_id: The run's id, such as `run:18f3a2c4e1`.
        seq: Sequence number of the last envelope this view includes.
        notes: The player's own notes and evidence board.
        mode: Overrides the computed player mode, for example `resolving` while an action runs.
        pending_min: Game minutes being spent in the background, shown on the clock.
    """
    world = ctx.state.world
    messages = [
        Message(
            id=message.id,
            t=message.t,
            from_id=message.shown_sender,
            text=message.text,
            read=message.read,
        )
        for message in world.messages
        if message.recipient == ctx.player_id
    ]
    return PlayerView(
        protocol=PROTOCOL,
        seq=seq,
        run_id=run_id,
        mode=mode or player_mode(ctx),
        clock=ClockSlice(
            t=world.t,
            pending_min=pending_min,
            deadline_t=world.deadline_t,
            deadline_label=clock_text(world.deadline_t),
        ),
        me=self_slice(ctx),
        station_record=station_record(ctx),
        reaction=reaction_slice(ctx),
        feeds=feeds(ctx),
        occupancy=occupancy(ctx),
        logs_read=logs_read(ctx),
        messages=messages,
        dossiers=dossiers(ctx),
        evidence=evidence(ctx),
        testimony=testimony(ctx),
        journal=journal(ctx),
        overheard=overheard(ctx),
        radio_log=[
            RadioLine(t=entry.t, party=entry.party, text=entry.text) for entry in world.radio_log
        ],
        signal_log=[
            SignalFragment(
                t=fragment.t, text=fragment.text, frequency_label=fragment.frequency_label
            )
            for fragment in world.signal_log
            if ctx.player_id in fragment.heard_by
        ],
        reels=reels(ctx),
        affordances=[affordance(ctx, option) for option in player_options(ctx)],
        conversation=conversation_slice(ctx),
        meeting=meeting_slice(ctx),
        alerts=alerts(ctx),
        notes=notes,
    )
