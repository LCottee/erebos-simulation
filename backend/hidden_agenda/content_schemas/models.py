"""Pydantic schemas for the YAML game data under `content/` (docs/05 §8) and for `tuning.yaml` (docs/09 §10).

Field names here are the YAML keys, so renaming a field breaks the content files. Models reject
unknown keys, so a typo in a content file fails at startup instead of being silently ignored.
Durations ending in `_min` are game minutes; fields named `t` or ending in `_t` are game times
(minutes since 00:00 on day 1).
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from hidden_agenda.core.ids import (
    ActorId,
    CameraId,
    ContainerId,
    DoorId,
    HolderId,
    IncidentId,
    ItemId,
    LocationId,
    ObjectiveId,
    SecretId,
    SpotId,
)
from hidden_agenda.core.models import (
    ConditionNode,
    ItemProperty,
    Proposition,
    PropositionPattern,
    Skills,
    Traits,
)


class TuningModel(BaseModel):
    """Base class for the sections of `tuning.yaml`: read-only, and an unknown key fails startup."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ContentModel(BaseModel):
    """Base class for content file models: an unknown key fails startup."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class RulesTuning(TuningModel):
    """Core rule numbers (`rules`): tick length, action durations, run start and deadline, limits and cooldowns."""

    tick_min: int
    move_min: int
    outdoor_move_min: int
    start_t: int
    deadline_t: int
    conversation_exchange_min: int
    critical_to_dead_min: int
    item_limit_default: int
    meeting_cooldown_min: int
    backing_expires_min: int
    recording_retention_min: int
    reel_block_min: int
    reel_warning_lead_min: int
    max_seats: int
    brownout_min: int
    pick_open_ticks: int
    pick_retry_min: int
    alarm_cooldown_min: int
    outdoor_safe_min: int
    frostbite_impaired_min: int
    eavesdrop_min: int
    restrain_min: int
    stabilised_min: int
    boarding_walk_min: int
    help_radius_hops: int
    help_min_affinity: float
    help_min_will: float
    min_free_npcs: int
    lockdown_max_min: int
    incapacitate_min: dict[str, int]
    sedative_impaired_min: int
    boarding_pa_lead_min: int
    redetain_guard_min: int
    guard_min: int
    review_min_per_span: int
    review_span_min: int
    obligation_per_favour: float
    obligation_per_commitment: float
    fear_decay_per_hour: float


class RollsTuning(TuningModel):
    """Configures dice-roll chances.

    Dice-roll probabilities (`rolls`): base chances and per-skill modifiers for searching, noticing,
    lock picking, lie tells and leaving traces. Chances other than exactly 0 or 1 are clamped to
    `min_p`..`max_p`.
    """

    min_p: float
    max_p: float
    search_base: float
    search_per_perceptiveness: float
    search_per_concealment: float
    npc_search_penalty: float
    notice_base: float
    notice_per_perceptiveness: float
    notice_per_stealth: float
    overlooked_bonus: float
    npc_notice_bonus: float
    npc_trace_bonus: float
    contest_per_point: float
    means_bonus: dict[str, int]
    critical_chance: float
    pick_base: float
    pick_per_technical: float
    pick_card_bonus: int
    npc_lie_tell: float
    repeat_tell_factor: float
    false_tell_base: float
    false_tell_per_stress: float
    audit_detect_base: float
    audit_detect_per_technical: float
    storm_deadline_shift: float
    remote_detect_factor: float
    impaired_false_reading: float
    flee_base: float
    flee_guarded_penalty: float
    resist_bonus: int
    isolation_pick_penalty: float
    trace: dict[str, float]


class LethalTuning(TuningModel):
    """Configures lethal-action gates.

    Gates on lethal violence (`lethal`): the relationship and trait levels an NPC needs before it may
    attack, plus a per-run death cap and an attack cooldown.
    """

    max_affinity: float
    min_fear: float
    min_volatility: float
    min_stress: float
    ruthless_min_ambition: float
    ruthless_max_empathy: float
    max_deaths_per_run: int
    attack_cooldown_min: int


class BeliefTuning(TuningModel):
    """How belief confidence moves (`belief`) when an actor hears claims, sees evidence or catches a lie."""

    assertion_weight: float
    evidence_bonus: float
    contradiction_factor: float
    contradicted_floor: float
    caught_lie_confidence: float
    corroboration_factor: float
    max_from_hearsay: float
    llm_inference_cap: float
    repeat_factor: float
    persuasion_factor: float


class GossipTuning(TuningModel):
    """Thresholds for an NPC passing on what it believes to another NPC (`gossip`)."""

    min_confidence: float
    min_affinity: float


class SocialTuning(TuningModel):
    """Configures relationship and commitment rules.

    Relationship and commitment numbers (`social`), including the scores NPCs use to accept
    blackmail or a called-in favour.
    """

    max_conversation_delta: float
    commitment_default_min: int
    sentiment_factor: float
    fear_repeat_factor: float
    blackmail_base: float
    blackmail_fear: float
    blackmail_vindictive: float
    favour_base: float
    favour_loyalty: float
    favour_trust: float
    accept_threshold: float


class DisclosureTuning(TuningModel):
    """Configures secret disclosure.

    Trust and fear thresholds that decide whether an NPC keeps, lies about or reveals a secret in
    conversation (`disclosure`, docs/03 §6.1).
    """

    min_trust: float
    lie_below_honesty: float
    reveal_trust: float
    reveal_fear: float


class PlayerModelTuning(TuningModel):
    """Settings for the notes each NPC keeps about the player's behaviour (`player_model`).

    `ema_alpha` is the weight of the newest observation in an exponential moving average.
    """

    ema_alpha: float
    max_notes: int


class StressTuning(TuningModel):
    """How NPC stress rises and decays (`stress`), and when high stress makes an NPC act rashly."""

    per_threat: float
    per_accusation: float
    per_failed_action: float
    per_suspect_step: float
    deadline_floor_per_hour: float
    anxious_above: float
    decay_per_tick: float
    rash_stress: float
    rash_volatility: float
    rash_risk_factor: float
    repeat_factor: float


class SalienceTuning(TuningModel):
    """Configures knowledge salience scores.

    Salience weights (`salience`): how much a new piece of knowledge matters to an NPC, by trigger type
    and by relevance to its objectives (docs/03 §3).
    """

    base: dict[str, float]
    relevant: float
    irrelevant: float
    about_self: float


class CognitionTuning(TuningModel):
    """Configures strategic cognition timing.

    When an NPC makes a strategic model call (`cognition`): salience threshold, minimum and maximum gaps
    between calls, follow-up calls, intention lifetime and reflection interval.
    """

    strategic_threshold: float
    min_gap_min: int
    urgent_gap_min: int
    urgent_causes: list[str]
    followup_gap_min: int
    followup_margin: float
    followup_max_chain: int
    intention_ttl_min: int
    max_gap_min: int
    reflect_every_min: int
    max_situational_objectives: int


class OptionsTuning(TuningModel):
    """Limits on the action options shown to an NPC per decision (`options`)."""

    max_shown: int
    max_bindings_per_def: int


class UtilityTuning(TuningModel):
    """Weights of the rule-based utility score that ranks an NPC's options (`utility`, docs/03 §4.1)."""

    completes: float
    full: float
    partial: float
    none: float
    priority: dict[str, float]
    camera_risk: float
    compliance: float
    vindictive_resist: float
    repeat_penalty: float
    intent_bonus: float
    trait_weight: float
    ally_compliance: float
    ally_affinity: float


class OddsTuning(TuningModel):
    """Probability cut-offs for describing an option's odds as low, medium or high (`odds`)."""

    low_below: float
    medium_below: float


class MemoryTuning(TuningModel):
    """Configures NPC memory retrieval.

    NPC memory retrieval and retention (`memory`): scoring weights for importance, recency and topic
    overlap, the recency half-life, and how many memories are kept or retrieved.
    """

    w_importance: float
    w_recency: float
    w_overlap: float
    half_life_min: int
    max_retrieved: int
    importance_scale: float
    max_kept: int
    reflect_min_memories: int


class PromptBeliefWordsTuning(TuningModel):
    """Confidence levels at which a belief is worded as "certain", "think" or "suspect" in a prompt."""

    certain: float
    think: float
    suspect: float


class PromptStressWordsTuning(TuningModel):
    """Stress levels at which an NPC is described as tense, anxious or desperate in a prompt (below: calm)."""

    tense: float
    anxious: float
    desperate: float


class PromptRelWordsTrustTuning(TuningModel):
    """Trust levels for the words "trusts" and "distrusts" in a prompt (in between: "unsure of")."""

    trusts: float
    distrusts_below: float


class PromptRelWordsAffinityTuning(TuningModel):
    """Affinity levels for the words "likes" and "dislikes" in a prompt (in between: neutral)."""

    likes: float
    dislikes_below: float


class PromptRelWordsFearTuning(TuningModel):
    """Fear levels for the words "afraid of" and "wary of" in a prompt (below both: no word)."""

    afraid_of: float
    wary_of: float


class PromptRelWordsTuning(TuningModel):
    """Thresholds for describing a relationship in words, one group per dimension (`prompt.rel_words`)."""

    trust: PromptRelWordsTrustTuning
    affinity: PromptRelWordsAffinityTuning
    fear: PromptRelWordsFearTuning


class PromptTuning(TuningModel):
    """How numbers are turned into words in NPC prompts, and how many beliefs a prompt lists (`prompt`)."""

    belief_words: PromptBeliefWordsTuning
    stress_words: PromptStressWordsTuning
    rel_words: PromptRelWordsTuning
    max_beliefs: int
    talker_beliefs: int


class TalkerTuning(TuningModel):
    """Configures player-facing NPC conversations.

    Settings for NPC conversations with the player (`talker`): transcript length, input limits, NPC
    patience, and how many characters of streamed speech are held back so a secret can be cut
    before the player sees it.
    """

    transcript_turns: int
    input_max_chars: int
    catchphrase_cooldown_lines: int
    patience_base: float
    patience_per_affinity: float
    patience_per_exchange: float
    patience_repeat: float
    patience_accuse: float
    leave_below: float
    avoid_min: int
    decline_cooldown_min: int
    stream_holdback_chars: int


class MeetingTuning(TuningModel):
    """Crew meeting rules (`meeting`): assembly time, nomination and guilty-verdict thresholds, quorum."""

    assembly_min: int
    max_floor_min: int
    nominate_threshold: float
    nominate_guilty_threshold: float
    guilty_verdict_belief: float
    veto_trust_cost: float
    quorum: int
    max_nominations: int
    address_min: int
    min_adjourn_min: int


class PleadTuning(TuningModel):
    """Chance that pleading with an attacker stops the attack (`plead`), by trait, relationship and action."""

    base: float
    per_empathy: float
    per_affinity: float
    per_stress: float
    action_mod: dict[str, float]
    repeat_factor: float


class VoteTuning(TuningModel):
    """Weights of the deterministic formula NPCs use to vote in meetings (`vote`, docs/04 §7.2)."""

    w_belief: float
    w_affinity: float
    w_commitment: float
    w_objective: float
    threshold: float


class StorytellerTensionTuning(TuningModel):
    """Weights of the inputs to the Storyteller's tension score (`storyteller.tension`)."""

    threats: float
    hostile: float
    stress: float
    deadline: float


class StorytellerTuning(TuningModel):
    """Numbers for the Storyteller, the pacing director (`storyteller`, docs/06 §A).

    Keys starting `s1_` and `s11_` belong to Storyteller powers S1 (holding a dramatic NPC action until
    the player can see it) and S11 (choosing which NPC gets the next model call when budget is short).
    """

    max_hold_ticks: int
    camera_route_bonus: int
    npc_culprit_cap: float
    cap_lifts_t: int
    no_attack_before_t: int
    contact_gap_min: int
    gravity_term_min: int
    act_term_min: int
    npc_drift_min: int
    aircraft_call_lead_min: int
    gravity_base: float
    gravity_high: float
    gravity_max_npcs: int
    open_thread_min: int
    stagnation_min: int
    high_tension: float
    high_tension_min: int
    act_warning_min: int
    act_bonus: float
    act2_t: int
    act3_t: int
    live_goal_lead_min: int
    boarding_meeting_lead_min: int
    s11_debt_scale: int
    s11_debt_cap: int
    s11_watched_bonus: float
    s11_player_bonus: float
    s11_urgent: float
    s11_followup: float
    tension: StorytellerTensionTuning
    tension_norm: int
    warning_valid_min: int
    s1_skip_p: float
    s1_holds_per_hour: int


class BudgetTierTuning(TuningModel):
    """Language-model call caps per 15 game-minute budget window, for one hardware tier."""

    strategic: int
    exchanges: int
    reflection: int
    out_tokens: int


class BudgetTuning(TuningModel):
    """Language-model call budgets for the minimum, recommended and developer hardware tiers (`budget`)."""

    min: BudgetTierTuning
    rec: BudgetTierTuning
    dev: BudgetTierTuning


class LatencyTuning(TuningModel):
    """Configures language-model latency limits.

    Wall-clock time limits in seconds (`latency`) for model calls, player replies and the local
    llama-server process. `p0` means the highest-priority request: a player conversation turn.
    """

    commit_cap_s: int
    colocated_commit_cap_s: int
    p0_first_token_s: float
    p0_timeout_s: float
    advance_wall_cap_s: int
    remote_concurrency: int
    llama_restart_backoff_s: list[int]
    llama_stop_timeout_s: float
    llama_ready_timeout_s: float
    flavour_timeout_s: float


class GeneratorTuning(TuningModel):
    """Scenario generator settings (`generator`): reroll limits and random noise for a new run."""

    max_rerolls: int
    relationship_noise: float
    objective_redraws: int
    flavour_retries: int
    affair_affinity: float
    erased_overlap_min: list[int]
    erased_window_min: int


class ValidatorTuning(TuningModel):
    """Solvability checks a generated scenario must pass (`validator`), such as evidence strength."""

    path_strength: float
    min_conflicts: int
    max_single_node: float
    min_review_window_min: int


class AnomalyTuning(TuningModel):
    """Numbers for the uncanny anomaly modules (`anomaly`): synthetic crew odds and sample exposure."""

    synthetic_p: float
    synthetic_aware_p: float
    sense_sample_cooldown_min: int
    impaired_at_level: int
    exposure_handling_min: int
    exposure_room_min: int
    exposure_max_level: int
    exposure_volatility: float
    exposure_empathy: float
    sample_pull: float


class DebriefScoreTuning(TuningModel):
    """Weights for ranking story threads in the debrief (`debrief.score`)."""

    betrayal: float
    false_belief: float
    agent_action: float
    player_unaware: float
    objective_changed: float
    length_penalty: float
    length_free: int


class DebriefTuning(TuningModel):
    """Settings for the post-game debrief (`debrief`): thread selection limits and prose length."""

    believed_at: float
    manipulation_window_min: int
    prose_words: list[int]
    max_thread_events: int
    min_thread_events: int
    max_overlap: float
    min_threads: int
    max_threads: int
    score: DebriefScoreTuning


class LockedPlayerTuning(TuningModel):
    """Locked player decisions (D-16): the player names their character and is dealt an objective."""

    name_mode: Literal["player_named"]
    objective_choice: Literal["dealt"]


class LockedPersistenceTuning(TuningModel):
    """Locked save decisions (D-17): a run can only be continued, with a snapshot every few game minutes."""

    save_mode: Literal["continue_only"]
    snapshot_every_min: int


class LockedViolenceTuning(TuningModel):
    """Locked violence decision (D-18): violence is gated and rare."""

    ceiling: Literal["gated_rare"]


class LockedModerationTuning(TuningModel):
    """Configures the locked moderation behavior.

    Locked moderation decision (D-19): NPCs react to player text in character, and a classifier
    blocks a small set of forbidden content.
    """

    mode: Literal["in_character"]
    classifier: Literal["rules", "rules_and_model"]


class LockedCastTuning(TuningModel):
    """Locked cast size decision (D-20): how many NPCs a run has."""

    max_npcs: int
    hard_max_npcs: int


class LockedMetaTuning(TuningModel):
    """Locked decision (D-21) on whether NPCs remember earlier runs."""

    cross_run_memory: bool


class LockedSocialTuning(TuningModel):
    """Locked decision (D-24) on how far romance with the player can go."""

    player_romance: Literal["attachment_only"]


class LockedTuning(TuningModel):
    """Settings fixed by the decision log (`docs/00_decisions.md`), stored under `locked` in tuning.yaml.

    Most use single-value types, so changing them in YAML fails validation.
    """

    player: LockedPlayerTuning
    persistence: LockedPersistenceTuning
    violence: LockedViolenceTuning
    moderation: LockedModerationTuning
    cast: LockedCastTuning
    meta: LockedMetaTuning
    social: LockedSocialTuning


class EvalTuning(TuningModel):
    """Acceptance thresholds for automated and live evaluation metrics."""

    schema_repair_rate_max: float
    fallback_rate_max: float
    p0_p95_s_max: float
    commit_cap_breach_rate_max: float
    non_top_action_rate_min: float
    distinct_intentions_per_npc_min: float
    surprise_proxy_min: int


class TelemetryTuning(TuningModel):
    """Bounded, opt-in trace export settings."""

    export_queue_size: int
    flush_timeout_s: float
    max_prompt_section_chars: int
    full_detail_kinds: list[str]


class Tuning(TuningModel):
    """Every balance number in the game, loaded from content/tuning.yaml."""

    rules: RulesTuning
    rolls: RollsTuning
    lethal: LethalTuning
    belief: BeliefTuning
    gossip: GossipTuning
    social: SocialTuning
    disclosure: DisclosureTuning
    player_model: PlayerModelTuning
    stress: StressTuning
    salience: SalienceTuning
    cognition: CognitionTuning
    options: OptionsTuning
    utility: UtilityTuning
    odds: OddsTuning
    memory: MemoryTuning
    prompt: PromptTuning
    talker: TalkerTuning
    meeting: MeetingTuning
    plead: PleadTuning
    vote: VoteTuning
    storyteller: StorytellerTuning
    budget: BudgetTuning
    latency: LatencyTuning
    generator: GeneratorTuning
    validator: ValidatorTuning
    anomaly: AnomalyTuning
    debrief: DebriefTuning
    locked: LockedTuning
    eval: EvalTuning
    telemetry: TelemetryTuning


EntityKind = Literal["actor", "item", "location", "secret", "incident", "log_record", "claim", "literal"]
Band = Literal["instant", "protection", "movement", "covert", "aggression", "information", "social"]
ParamKind = Literal[
    "actor",
    "item",
    "location",
    "container",
    "door",
    "camera",
    "secret",
    "leverage",
    "demand",
    "charge",
    "record",
    "bool",
    "minutes",
    "window",
    "text",
    "choice",
    "ability",
]
ParamSource = Literal[
    "own_inventory",
    "items_here",
    "actors_here",
    "actors_reachable",
    "adjacent_locations",
    "locations_all",
    "items_held_here",
    "containers_here",
    "doors_here",
    "doors_all",
    "cameras_all",
    "own_secrets",
    "own_leverage",
    "own_evidence",
    "demand_menu",
    "meeting_present",
    "meeting_present_any",
    "fixed_list",
]
UtilityTag = Literal[
    "aggression",
    "covert",
    "helping",
    "confront",
    "command",
    "betrays_ally",
    "harms_wrongdoer",
]


class TimeSlot(ContentModel):
    """Defines a named game-time range.

    A named stretch of the day (such as "02:00-04:00", alias "small hours") that prompts and claims
    use instead of raw minutes. `t_from` and `t_to` are game times.
    """

    name: str
    t_from: int
    t_to: int
    aliases: list[str] = []


class PredicateDef(ContentModel):
    """Defines one predicate in the fact vocabulary.

    One predicate (relation such as "was in" or "holds") from the fixed vocabulary that claims and
    beliefs are written in, with the kinds of entity allowed as its subject and object.
    """

    id: str
    subject: EntityKind
    object: EntityKind | None = None


class PredicatesFile(ContentModel):
    """The contents of `content/predicates.yaml`: the predicate vocabulary and the named time slots."""

    predicates: list[PredicateDef]
    time_slots: list[TimeSlot]


class ItemPropertyDef(ContentModel):
    """Defines one kind of item property.

    A property key an item may carry (such as `glove_fibres`), what kind of value it holds, and whether
    it implicates someone, needs lab analysis to read, or is visible to everyone.
    """

    key: str
    value_kind: Literal["actor", "literal", "bool"]
    implicates: bool = False
    analysis_only: bool = False
    public: bool = False
    description: str


class InferenceWhen(ContentModel):
    """Defines an inference-rule premise.

    One premise of an inference rule: a pattern matched against what the actor observed, read in a
    log or believes. Strings starting with `?` are variables bound across premises.
    """

    source: Literal["observed", "read_log", "believed"]
    pattern: PropositionPattern


class FilterSpec(ContentModel):
    """Defines an inference-rule filter.

    An extra condition on an inference rule's matched variables, run by the named function in the
    inference filter registry.
    """

    filter: str
    item: str | None = None
    location: str | None = None
    bind: str | None = None
    in_: list[str] | None = Field(default=None, alias="in")
    overlaps_window: bool = False


class InferenceThen(ContentModel):
    """The belief an inference rule produces, and the confidence it is held at."""

    predicate: str
    subject: str
    object: str | None = None
    confidence: float
    time_from_source: bool = False


class InferenceRule(ContentModel):
    """A deterministic rule that turns facts an actor knows into a belief, with no model call (docs/02 §2.3)."""

    id: str
    when: list[InferenceWhen]
    filters: list[FilterSpec] = []
    then: InferenceThen


class RelationshipRule(ContentModel):
    """Defines a relationship change rule.

    How perceiving one event type changes the perceiver's trust, affinity and fear toward the actor
    who caused it.
    """

    id: str
    event_type: str
    perceiver: Literal["target", "witness", "any"]
    trust: float = 0.0
    affinity: float = 0.0
    fear: float = 0.0


class ReactiveProposal(ContentModel):
    """The action a reactive rule proposes: an action definition id and the value of each parameter."""

    def_id: str
    params: dict[str, str] = {}


class ReactiveRule(ContentModel):
    """Defines an immediate NPC reaction.

    An immediate NPC response chosen by rules instead of a model call, such as fleeing an attack
    (docs/03 §2). The highest `priority` matching rule wins.
    """

    id: str
    priority: int
    when_event: str | None = None
    when: ConditionNode | None = None
    before_deadline: str | None = None
    propose: ReactiveProposal


class MemoryTemplate(ContentModel):
    """The one-line memory text an NPC stores when it perceives an event of this type."""

    event_type: str
    kind: Literal["observation", "conversation", "action"]
    text: str


class ParamDef(ContentModel):
    """One parameter of an action definition, its kind, and where candidate values come from.

    An `optional` parameter may be left unbound (for example `react`'s `location`, used only by `flee`).
    """

    name: str
    kind: ParamKind
    source: ParamSource | None = None
    options: list[str] = []
    optional: bool = False


class CheckSpec(ContentModel):
    """Defines an action precondition.

    One precondition of an action definition, named by `check`. Values like `$item` refer to the
    action's bound parameters.
    """

    check: str
    item: str | None = None
    container: str | None = None
    door: str | None = None
    target: str | None = None
    location: str | None = None
    tag: str | None = None
    ability: str | None = None
    skill: str | None = None
    at_least: int | None = None
    statuses: list[str] = []
    flag: str | None = None
    value: str | int | bool | None = None
    field: str | None = None
    level: str | None = None
    any_of: list["CheckSpec"] = []


class CheckGroup(ContentModel):
    """Precondition checks combined with any/all: who may fill an incident slot, or receive a secret."""

    any: list[CheckSpec] = []
    all: list[CheckSpec] = []


class EffectSpec(ContentModel):
    """Defines an action or card effect.

    One effect of an action definition or deck card, named by `effect`, such as moving an item. Only
    the fields that effect uses are set.
    """

    effect: str
    item: str | None = None
    to: str | None = None
    concealment: int | None = None
    chance: str | None = None
    actor: str | None = None
    target: str | None = None
    status: str | None = None
    flag: str | None = None
    value: str | int | bool | None = None
    door: str | None = None
    locked: bool | None = None
    camera: str | None = None
    online: bool | None = None
    location: str | None = None
    property: ItemProperty | None = None
    minutes: int | None = None
    for_min: int | None = None
    text_key: str | None = None
    source: str | None = None
    party: str | None = None
    script_id: str | None = None
    kind: str | None = None
    ability: str | None = None


class TextParam(ContentModel):
    """Declares that an action takes a free-text field (such as spoken words) and its maximum length."""

    max_length: int
    guard_secrets: bool = True


class UsesSpec(ContentModel):
    """The character-card ability that this action uses up one charge of."""

    ability_id: str


class UtilitySpec(ContentModel):
    """Defines option-utility hints.

    Hints for the rule-based utility score that ranks NPC options: which objective predicates the
    action advances, how risky it is, and tags matched against personality traits (docs/03 §4.1).
    """

    advances: list[str] = []
    risk: float = 0.0
    tags: list[UtilityTag] = []
    targets_player_if: list[str] = []


class Fulfils(ContentModel):
    """Defines how an action fulfils a demand.

    The kind of accepted demand (from blackmail or a favour) this action carries out, and how its
    parameters are filled from that demand (docs/04 §6).

    `bind` maps a parameter name to a `Demand` field, or to `$creditor` for whoever made the demand.
    """

    kind: str
    bind: dict[str, str]


FeedAnim = Literal[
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


class ActionDef(ContentModel):
    """One primitive action definition, the only kind of move any actor can make (docs/04 §5.0).

    `cost_min` is game minutes, or a name for a computed cost such as `travel`. `who` limits which
    actors may use it; `band` sets the order in which simultaneous actions resolve (docs/04 §11).
    """

    id: str
    band: Band
    cost_min: int | str
    who: Literal["any", "npc", "player", "ability", "commander", "storyteller", "system"] = "any"
    allowed_statuses: list[str] = ["free"]
    params: list[ParamDef] = []
    preconditions: list[CheckSpec] = []
    effects: list[EffectSpec] = []
    executor: str | None = None
    perception_scope: Literal["local", "station_audio", "target", "log", "none"] = "local"
    stealthy: bool = False
    dramatic: bool = False
    text_param: TextParam | None = None
    interruptible_by: list[str] = []
    uses: UsesSpec | None = None
    utility: UtilitySpec = UtilitySpec()
    label: str
    partial: Literal["none", "proportional"] = "none"
    reaction: bool = False
    warns: Literal["threat", "accusation"] | None = None
    target_trigger: str | None = None
    anim: FeedAnim = "work"
    target_anim: FeedAnim | None = None
    interpreted: bool = False
    fulfils: Fulfils | None = None


class AbilityDef(ContentModel):
    """Defines a character ability card.

    A character-card ability: its text, the action definition it unlocks, and how many uses it has
    (None means unlimited).
    """

    id: str
    name: str
    text: str
    def_id: str | None = None
    uses: int | None = None
    passive: bool = False


class AbilityGrant(ContentModel):
    """An ability listed on a character card, with an optional override of its number of uses."""

    ability_id: str
    uses: int | None = None


class RoutineEntry(ContentModel):
    """One block of a character's daily schedule: from and to clock times and the room they spend it in."""

    from_: str = Field(alias="from")
    to: str
    loc: LocationId


class MeetingLines(ContentModel):
    """Template lines a character says in a crew meeting, grouped by the main reason behind their vote."""

    belief: list[str] = []
    debt: list[str] = []
    dislike: list[str] = []
    objective: list[str] = []
    defence: list[str] = []


class ActorTemplate(ContentModel):
    """Defines a character template.

    A character's fixed persona and starting setup: voice, sample lines, traits, skills, schedule,
    access, abilities and starting items (docs/03 §10).
    """

    id: ActorId
    name: str
    public_role: str
    age_band: str
    voice: str
    voice_tags: list[str] = []
    catchphrases: list[str] = []
    example_lines: list[str] = []
    stall_lines: list[str] = []
    exit_lines: list[str] = []
    deflect_lines: list[str] = []
    meeting_lines: MeetingLines = MeetingLines()
    idle_variants: list[Literal["pace", "seek_company", "stay_in_cabin", "avoid"]] = []
    traits: Traits
    portrait_set: str
    voice_id: str
    routine: list[RoutineEntry] = []
    skills: Skills = Skills()
    seat_order: int
    item_limit: int
    access: list[str] = []
    abilities: list[AbilityGrant] = []
    starting_items: list[ItemId] = []
    player: bool = False


class AnomalyGrant(ContentModel):
    """An ability an anomaly module gives to one actor, depending on the hidden truth chosen for the run."""

    to: str
    when: dict[str, str] = {}
    ability_id: str
    locked: bool = False


class AnomalyItemProperty(ContentModel):
    """A property an anomaly module adds to an item when the run is set up."""

    item: ItemId
    property: ItemProperty


class AnomalyDef(ContentModel):
    """Setup content for one anomaly module, the uncanny element woven into a run (docs/05 §6).

    The module picks hidden truth details at setup (for example which actor is synthetic). A grant's
    `to` names the detail that holds the receiving actor's id; `when` lists details that must match.
    """

    id: str
    grants: list[AnomalyGrant] = []
    item_properties: list[AnomalyItemProperty] = []
    secrets: list["AnomalySecret"] = []
    signal: "SignalSchedule | None" = None
    intrusion: str | None = None


class SignalTransmission(ContentModel):
    """Defines one scheduled signal transmission.

    One scheduled signal transmission: its clock time and the line heard for each possible origin of
    the signal.
    """

    at: str
    lines: dict[str, str]


class SignalSchedule(ContentModel):
    """Defines the signal anomaly schedule.

    The signal anomaly's scheduled transmissions, the frequency they arrive on, and the ability
    needed to hear them (docs/05 §6.3).
    """

    frequency_label: str
    heard_with: str
    transmissions: list[SignalTransmission]


class AnomalySecret(ContentModel):
    """Defines one anomaly secret.

    A secret an anomaly module deals to one actor. Unless the `aware_when` truth details match,
    the holder has the secret without knowing it (docs/02 §1.2).
    """

    to: str
    secret: SecretId
    aware_when: dict[str, str] = {}


class RoleDef(ContentModel):
    """Defines one incident role.

    A role in the incident (such as culprit or accomplice): the incident slot it fills, the abilities
    it grants, and whether its holder knows where the missing item is hidden.
    """

    id: str
    slot: str
    abilities: list[str] = []
    knows_hiding_place: bool = False
    text: str


class SecretDef(ContentModel):
    """Defines one character secret.

    A secret that can be dealt to a character, with its abilities, proof items and the keywords that
    guard it in conversation (docs/05 §4.2).
    """

    id: SecretId
    text: str
    tags: list[str] = []
    player_eligible: bool = False
    on_reveal: str | None = None
    abilities: list[str] = []
    proof_item_kinds: list[str] = []
    keywords: list[str] = []
    cover_extra: list[Proposition] = []
    module: Literal["synthetic", "sample", "signal"] | None = None
    incident_only: bool = False
    requires: "CheckGroup | None" = None
    partner: Literal["mutual", "one_way"] | None = None


class DebriefTemplate(ContentModel):
    """Template prose for one debrief section, optionally gated by a condition (docs/06 §B)."""

    id: str
    section: Literal["outcome", "night", "anomaly", "personnel", "threads", "you", "missed", "share"]
    condition: ConditionNode | None = None
    text: str


class ObjectiveParam(ContentModel):
    """A parameter of an objective template, filled with a concrete entity when the objective is dealt."""

    name: str
    kind: Literal["actor", "item", "location", "secret"]


class ObjectiveDef(ContentModel):
    """Defines one objective template.

    An objective template: its text, the condition that makes it succeed, and an optional condition
    that makes it fail (docs/04 §15).
    """

    id: ObjectiveId
    kind: Literal["core", "secondary", "situational"]
    decisive: bool = False
    passive: bool = False
    params: list[ObjectiveParam] = []
    text: str
    condition: ConditionNode
    fail_if: ConditionNode | None = None


class ObjectiveConflict(ContentModel):
    """Two objective templates that cannot both succeed, used to create conflict between characters."""

    a: ObjectiveId
    b: ObjectiveId


class PromptTemplate(ContentModel):
    """Defines one language-model prompt template.

    Fixed prompt text for one kind of language-model call, such as the NPC strategist or talker
    (docs/03 §9.1). `schema` names the JSON output schema the reply must match.
    """

    profile: str
    schema_name: str = Field(alias="schema")
    system: str
    sections: list[str]
    headers: dict[str, str]
    task: str
    alt_tasks: dict[str, str] = {}
    accept_words: list[str] = []
    refuse_words: list[str] = []


class SamplingProfile(ContentModel):
    """Sampling settings for one kind of language-model call (docs/03 §9)."""

    temperature: float
    top_p: float = 1.0
    repeat_penalty: float = 1.0
    max_tokens: int


class HardwareTier(ContentModel):
    """Context window size and number of parallel request slots for a local llama-server process."""

    ctx: int
    parallel: int


class ModerationRule(ContentModel):
    """Defines one blocked-text rule.

    One pattern of forbidden player text that is always blocked (D-19). Matched case-insensitively
    as a regular expression.
    """

    id: str
    pattern: str


class LlmFile(ContentModel):
    """Defines the language-model content file.

    The contents of `content/llm.yaml`: sampling per call kind, hardware tiers, the message sent to
    ask a model to fix invalid JSON, and the blocked text patterns.
    """

    profiles: dict[str, SamplingProfile]
    hardware: dict[str, HardwareTier]
    repair_message: str
    hard_block: list[ModerationRule] = []


class ActTarget(ContentModel):
    """Something the Storyteller wants to have happened by the end of an act (docs/06 §A5)."""

    id: str
    act: int
    condition: ConditionNode


class StorytellerTemplate(ContentModel):
    """Defines one situational objective.

    A situational objective the Storyteller may deal when its condition holds, so the player or an
    NPC always has a live goal (docs/06 S10).
    """

    id: str
    condition: ConditionNode
    objective_id: ObjectiveId
    bindings: dict[str, str] = {}


class DeckTrigger(ContentModel):
    """Extra conditions for a deck card that may fire at any point within its time window."""

    min_quiet_minutes: int | None = None
    tension_below: float | None = None
    player_stagnation_min: int | None = None


class BindSpec(ContentModel):
    """A named deck-card parameter, filled from the true world state when the card fires."""

    kind: Literal["actor", "item", "location"]
    not_: str | None = Field(default=None, alias="not")
    item_kind: str | None = None


class DeckCard(ContentModel):
    """Defines one Storyteller card.

    A scripted station event (event deck) or a player clue (opportunity card) the Storyteller can
    play, with its timing, conditions and effects (docs/06 §A3).
    """

    id: str
    audience: Literal["all", "player"] = "all"
    kind: Literal["dropped_item", "overheard", "misfiled_log", "note"] | None = None
    window: list[str] | None = None
    at: str | None = None
    before_deadline_min: int | str | None = None
    trigger: DeckTrigger | None = None
    bind: dict[str, BindSpec] = {}
    requires: ConditionNode | None = None
    effects: list[EffectSpec] = []
    observable: list[str] = []
    repeats: bool = False
    critical: bool = False


class LocationDef(ContentModel):
    """A room or outdoor area of the station, with its neighbours, camera and fixtures."""

    id: LocationId
    name: str
    adjacent: list[LocationId]
    spots: list[SpotId] = []
    camera: CameraId | None = None
    audio_pickup: bool = False
    outdoor: bool = False
    has_terminal: bool = False
    boarding: bool = False


class DoorDef(ContentModel):
    """A door between two adjacent locations. A `fail_safe` door unlocks during a power brownout."""

    id: DoorId
    a: LocationId
    b: LocationId
    locked: bool = False
    required_access: str | None = None
    logged: bool = False
    fail_safe: bool = False
    restricted: bool = False
    cell: bool = False


class CameraDef(ContentModel):
    """A CCTV camera covering one location."""

    id: CameraId
    location: LocationId
    label: str
    online: bool = True


class ContainerDef(ContentModel):
    """A place an item can be stored or hidden."""

    id: ContainerId
    location: LocationId
    name: str
    required_access: str | None = None


class LocationsFile(ContentModel):
    """The contents of `content/scenarios/<id>/locations.yaml`: the station map."""

    start_location: LocationId
    night_location: LocationId | None = None
    locations: list[LocationDef]
    doors: list[DoorDef]
    cameras: list[CameraDef]
    containers: list[ContainerDef]


class ItemDef(ContentModel):
    """Defines one starting item.

    An item present at the start of the run and who or what holds it. `remnant` names what is left
    when it is destroyed; `carried_look` is how it looks when someone carries it.
    """

    id: ItemId
    kind: str
    name: str
    description: str
    holder: HolderId
    concealment: int = 0
    properties: list[ItemProperty] = []
    tags: list[str] = []
    remnant: str | None = None
    carried_look: str | None = None


class IncidentStep(ContentModel):
    """Defines one overnight incident step.

    One step of the incident's night script, run with the real action rules before the game
    starts (docs/05 §5). A step marked `remembered: false` is forgotten by its actor afterwards.
    """

    id: str
    actor: str
    do: str | None = None
    do_one_of: list[str] = []
    to: str | None = None
    item: str | None = None
    camera: CameraId | None = None
    online: bool | None = None
    window: list[str] | None = None
    window_overlaps: str | None = None
    after: str | list[str] | None = None
    to_one_of: list["WeightedTarget"] = []
    remembered: bool = True
    unless_do: "StepPick | None" = None
    only_if_do: "StepPick | None" = None


class StepPick(ContentModel):
    """References a prior step choice.

    Refers to the action another step picked from its `do_one_of` list, to make this step
    conditional on that pick.
    """

    step: str
    def_id: str = Field(alias="def")


class WeightedTarget(ContentModel):
    """One candidate hiding place for an incident step, with its relative weight."""

    container: str
    weight: int = 1


class EvidenceNode(ContentModel):
    """A piece of evidence an incident step leaves, the role it points to, and how strongly."""

    id: str
    from_step: str
    kind: Literal["door_log", "terminal_log", "item_trace", "witness", "recording"] | None = None
    implicates: str
    strength: float
    requires_access: str | None = None
    item_property: ItemProperty | None = None
    location: str | None = None
    holder: str | None = None
    camera: CameraId | None = None
    at_location: str | None = None
    by_do: dict[str, "EvidenceVariant"] = {}


class EvidenceVariant(ContentModel):
    """The evidence fields to use when the step picked a particular action (keyed in `by_do`)."""

    kind: Literal["door_log", "terminal_log", "item_trace", "witness", "recording"]
    requires_access: str | None = None
    item_property: ItemProperty | None = None
    location: str | None = None
    camera: CameraId | None = None
    at_location: str | None = None


class RedHerring(ContentModel):
    """Misleading evidence planted against an innocent character."""

    kind: str
    implicates: str
    strength: float
    location: str | None = None


class IncidentTemplate(ContentModel):
    """Defines an incident template.

    An incident template: the plan for the night's crime, with its roles, night script and the
    evidence it leaves (docs/05 §5).
    """

    id: IncidentId
    modules: list[Literal["synthetic", "sample", "signal"]]
    slots: list[str]
    slot_requires: dict[str, CheckGroup] = {}
    requires_secret: dict[str, list[SecretId]] = {}
    culprit_objective: ObjectiveId
    culprit_secret: SecretId | None = None
    steps: list[IncidentStep]
    evidence: list[EvidenceNode]
    red_herrings: list[RedHerring] = []


class RadioScript(ContentModel):
    """Defines one scripted radio reply.

    A scripted radio reply from HQ or the relief aircraft. These are content, not model-driven
    characters (P-16).
    """

    id: str
    party: Literal["hq", "aircraft"]
    condition: ConditionNode | None = None
    lines: list[str]


class LogTextTemplate(ContentModel):
    """The display text for a station log record, looked up by its `text_key`."""

    text_key: str
    text: str


class RelationshipPrior(ContentModel):
    """Defines one starting relationship.

    How actor `a` starts out feeling about actor `b`, before the generator adds random noise
    (docs/05 §3 step 5). Unset numbers keep the default relationship values (docs/02 §3).
    """

    a: ActorId
    b: ActorId
    trust: float | None = None
    affinity: float | None = None
    fear: float | None = None
    labels: list[str] = []


class ContentBundle(ContentModel):
    """All validated game content for a run, with most collections keyed by id. Built by `load_content`."""

    tuning: Tuning
    predicates: dict[str, PredicateDef]
    time_slots: list[TimeSlot]
    item_properties: dict[str, ItemPropertyDef]
    inference_rules: list[InferenceRule]
    relationship_rules: list[RelationshipRule]
    reactive_rules: list[ReactiveRule]
    relationship_priors: list[RelationshipPrior] = []
    memory_templates: dict[str, MemoryTemplate]
    actions: dict[str, ActionDef]
    abilities: dict[str, AbilityDef]
    characters: dict[ActorId, ActorTemplate]
    roles: dict[str, RoleDef]
    anomalies: dict[str, AnomalyDef]
    secrets: dict[SecretId, SecretDef]
    debrief_templates: list[DebriefTemplate]
    objectives: dict[ObjectiveId, ObjectiveDef]
    objective_conflicts: list[ObjectiveConflict]
    prompts: dict[str, PromptTemplate]
    llm: LlmFile
    act_targets: list[ActTarget]
    player_templates: list[StorytellerTemplate]
    npc_templates: list[StorytellerTemplate]
    deck: dict[str, DeckCard]
    locations: LocationsFile
    items: dict[ItemId, ItemDef]
    incidents: dict[IncidentId, IncidentTemplate]
    radio: list[RadioScript]
    log_text: dict[str, LogTextTemplate]
    content_hash: str


IncidentStep.model_rebuild()
