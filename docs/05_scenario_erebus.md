# 05 — Prototype Scenario: Erebus Deep Field Station
## 1. Premise
Antarctic plateau, alternate 1987. Erebus is a seven-person
deep-field station run by **Halvorsen-Tieu Applied Sciences** under
a government research charter. The team drilled a core from 3 km
below the ice and isolated **ERB-7**, a biological sample of
unclear nature. At 06:00 on the last day of the winter-over, the
cold-store alarm log shows the ERB-7 containment case missing. The
camera covering the cold store went offline in the small hours. The
relief aircraft lands at 18:00, weather permitting. Nobody leaves
until then, and whoever controls the narrative by then controls who
boards and what goes with them.
## 2. Cast (fixed personalities; circumstances dealt per run)
| ID | Name | Public role | Personality core | Access | Notable
skills |
|---|---|---|---|---|---|
| `char:vahl` | Dr. Ingrid Vahl | Station Director | Controlled,
image-conscious, decisive under pressure, hates losing face |
science, cold_store (and command at start, docs/04 §9) | persuasion
3 |
| `char:okafor` | Dr. Tomas Okafor | Lead Scientist (ERB-7 project)
| Brilliant, secretive, ambitious, contemptuous of "bureaucrats" |
science, cold_store | science 3 |
| `char:quinlan` | Mara Quinlan | Security Officer | Rule-bound,
ex-military, suspicious, fiercely loyal once won | security |
combat 3, perceptiveness high |
| `char:brandt` | Dr. Felix Brandt | Station Medic | Warm, charming,
conflict-averse on the surface, quietly calculating | medical |
medical 3, persuasion 3 |
| `char:reyes` | Sol Reyes | Engineer / Mechanic | Cynical, funny,
practical, wants to go home, impulsive under stress | engineering |
technical 3, stealth 2 |
| `char:hale` | June Hale | Junior Research Tech | Curious, anxious,
idealistic, overlooked, wants to matter | science, cold_store |
science 2, technical 2 |
| `char:player` | (player-named) | Comms & Systems Officer | — |
systems, crew, cold_store | technical 2 |
Each character's ability card (fixed powers, limited uses, and the
reveal power unlocked by confessing) is in docs/04 §4.1. Roles and
secrets dealt per run add further abilities (docs/04 §4.2). Every
ability is defined once in `content/abilities.yaml`. Character, role
and secret files only list ability ids.
Each character's ability card (fixed powers, limited uses, and the
reveal power unlocked by confessing) is in docs/04 §4.1. Roles and
secrets dealt per run add further abilities (docs/04 §4.2). Every
ability is defined once in `content/abilities.yaml`. Character, role
and secret files only list ability ids.
**Shorthand in this doc.** Tables write secrets as `S-debt` and
incidents as `I-PAIR` for readability. In content and code they are
`secret:debt` and `incident:pair` (docs/02 §1.1).
The default 2D portrait direction for each is in docs/07 §6.
## 3. Generation pipeline
Run at `POST /runs`. Steps 1–10 depend only on the seed, so the same
seed gives the same culprit, secrets and night. Step 11 (flavour
text) is the only LLM step. It runs only after validation passes, so
a re-roll never wastes model calls. Its wording varies between
generations, it is validated, and it is recorded like every other
LLM call so replay can reproduce it.
```
1. pick anomaly module (rng.scenario) → synthetic | sample
| signal; run the module's truth draws
(does a synthetic exist, is it
aware, signal origin)
2. pick incident template compatible with module and those
draws (table §5)
3. assign roles to cast + player from role pool,
respecting incident slots; the player
is never culprit or accomplice (they
must know they did not do it), and a
slot with `requires_secret` is
filled only by a character eligible for it
4. assign secrets from secret pool, respecting tags/
exclusions (≥1 secret per character,
≥2 secrets that interlock with
another character's); a slot's
`requires_secret` is assigned first
5. generate relationship graph (seeded priors per pair from
personality + interlocking secrets;
at least: 1 pre-existing alliance,
1 rivalry, 1 hidden romance/attachment,
1 debt/obligation)
6. build the night timeline 00:00–06:00 truth events via the
incident template's script:
movements, door logs, camera gaps,
item moves, witnesses
7. distribute initial knowledge each character perceives the
timeline events per perception rules;
apply "pre-known" facts from
secrets (e.g., Brandt knows Reyes's gambling debt)
8. assign objectives from objective pool compatible with
role+secret; ensure ≥3 conflicting pairs,
≥1 objective that directly involves
the player; then seat the manifest
(6 of 7): the player is always
seated, and the NPC left off is drawn from
those whose objectives need a seat
(so the seat fight starts at once),
or from all NPCs if none does
9. cover stories one per secret holder (below),
deterministic
10. validate (§7) coherence + solvability + interest
checks; on failure re-roll from step 2
with a derived seed (max 20
attempts)
11. flavour pass (LLM) backstory paragraphs, personnel
dossier text, notes' wording, signal
transcript text, from public facts
only (below)
12. persist initial snapshot + truth; emit Sealed Orders to player
```
Step details a coder needs:
- **Picks** (steps 1–4, 8) are weighted draws from the `scenario`
stream over the content entries that pass their `requires` /
`excludes` tags. Weights default to 1.
- **Module-gated incidents.** I-DIRECTIVE is eligible only if step
1 created a synthetic. I-COMPULSION's culprit slot has
`requires_secret: secret:exposed`. Every incident template takes
`cam:05` offline in its script, because the premise and the CAMNET
start state depend on it.
- **Relationships** (step 5): each pair starts from the defaults in
docs/02 §3 plus the pair's entry in `content/characters/
relationship_priors.yaml`, if any. Add uniform noise of ±
`generator.relationship_noise` (0.1). Then apply the secrets' label
effects. An affair adds `lover` both ways and raises affinity to at
least `generator.affair_affinity` (0.6) both ways. S-crush adds
`crush` from the holder only, with the same affinity floor on that
side. The four required kinds (alliance, rivalry, hidden
attachment, debt) are forced onto random eligible pairs if they are
still missing.
- **Night timeline** (step 6) runs the incident's steps through the
real executors on a world clock from 00:00, then sets `t = 360`
(`scenario/night.py`). The night is a throwaway run: each step is
validated and executed like play, without the offer filter, and a
step that fails validation fails the attempt. Everyone sleeps in the
map's `night_location` and perceives nothing until their first step
wakes them; at 06:00 everyone wakes in `start_location` for the
briefing. A `hide_item` step walks to its container first, and its
weighted draw only considers containers the actor can reach. A
`window_overlaps` step runs one tick before the step it overlaps.
The run continues the night's id counters. Evidence nodes point at
the artifacts the executors wrote: the step's log line, the camera's
tape entry, a witness who actually perceived the move. An
`item_trace` node's trace item is created after the step, so the
evidence the template promises exists; every roll is normal.
- **Initial knowledge** (step 7) is the perception output of those
night events, plus each secret's `knows` list, plus each role's
knowledge (the culprit role knows the hiding place). A step marked
`remembered: false` (I-DIRECTIVE, I-COMPULSION) gives its own actor
no knowledge of it and overrides the role's knowledge: the culprit
does not know where it hid the sample.
- **Initial knowledge** (step 7) is the perception output of those
night events, plus each secret's `knows` list, plus each role's
knowledge (the culprit role knows the hiding place). A step marked
`remembered: false` (I-DIRECTIVE, I-COMPULSION) gives its own actor
no knowledge of it and overrides the role's knowledge: the culprit
does not know where it hid the sample.
- **Self-awareness**: an unaware synthetic's `secret:synthetic` and
its HTAS directive objective are stored with `self_aware: false`
(docs/02 §1.2, docs/04 §15), so neither appears in its own view or
prompt.
- **Objectives** (step 8): one core objective per character from the
templates compatible with their role and secret, plus 0–2 secondary.
A core objective tagged `passive` in its `ObjectiveDef`
(`keep_secret_until_deadline`, `stay_out_of_detention`-style goals
that are met by doing nothing) always gets at least one secondary
that is not `passive`, so every NPC has a reason to act. If fewer
than `validator.min_conflicts` (3) conflicting pairs result, redraw
objectives only, up to `generator.objective_redraws` (10) times,
before failing to step 10.
- **Cover stories** (step 9). Every `SecretState` gets `cover:
list[Proposition]`, the account its holder gives when it chooses to
lie (docs/03 §6.1). It is built from the holder's own night events
that the secret or the incident role hides:
- for each hidden movement, a `was_at` claim placing the holder
at its scheduled location for that time slot;
- except where the holder knows a record exists that shows it
there (a door log it knows of, a camera it knows was live). There
the cover admits the location and denies the act instead (`not
took(...)`, `not erased(...)`).
- A `SecretDef` may add `cover_extra` propositions (an innocent
reason, written as content).
A cover story never contradicts a record its holder knows exists,
so a liar is caught by records it did not know about or by other
people's testimony, not by its own logs.
- **Flavour** (step 11) has its own `flavour` profile and prompt
(`content/prompts/flavour.yaml`), runs at P1 with
`latency.flavour_timeout_s` (30), and lives in `runtime/flavour.py`
because it is async. Its input is public facts only: crew names,
public roles, ages and voice tags, room names and the briefed
incident. The night's log lines are not passed in the prototype
(Q-26). It never sees secrets, the culprit or hidden events. The
output is `Flavour{briefing, bios}`, one bio per NPC. A bio set
that misses an NPC, names an id or a capitalised word not in the
prompt or the prompt's `accept_words`, or matches any
`SecretDef.keywords` of a secret in this run is rejected. On a
violation it is regenerated up to `generator.flavour_retries` (3)
more times. A timeout or provider error goes straight to the
fallback text in the prompt's `alt_tasks`. The result is shown as
`Dossier.public_bio` and `SelfSlice.briefing`.
## 4. Role, secret and objective pools (prototype)
### 4.1 Incident roles (slots filled per incident template)
`culprit`, `accomplice`, `unwitting_helper`, `witness_partial` (saw
something ambiguous), `false_suspect` (circumstantially
implicated), `buyer_contact` (outside party's insider),
`investigator` (always Quinlan's default unless she is culprit).
### 4.2 Secrets pool (≥ 18 for prototype; tags restrict assignment)
| ID | Secret | Tags / effects |
|---|---|---|
| S-debt | Owes large gambling debts to someone off-station; a
buyer offered to clear them | motive:money; pairs with
`buyer_contact` |
| S-falsified | Has been falsifying ERB-7 results; the sample
disappearing would hide it | science only; motive:cover |
| S-affair | In a secret relationship with X | creates `lover`
truth label; X also gets it |
| S-informant | Reports on the Director to corporate HQ |
player-eligible |
| S-erased | Erased about 40 minutes of camera footage last night
for a personal reason | player-eligible; an NPC holder needs
`systems` access or `S-knows-password`; window placed by the
generator (§5 player interlock); **creates a suspicious gap that
overlaps the incident** |
| S-past-accident | Responsible for a past station death, covered
up by Vahl | creates Vahl↔X mutual leverage |
| S-ill | Has a degenerative illness; believes ERB-7 might help |
motive:desperation |
| S-whistleblower | Intends to leak that ERB-7 is being weaponised
| motive:ideal |
| S-sabotage-orders | Under orders to ensure the project fails |
motive:orders |
| S-synthetic | Is a synthetic (module: synthetic) | aware or
unaware variant |
| S-exposed | Was exposed to ERB-7 two days ago (module: sample) |
hidden status effect |
| S-heard-signal | Has heard the signal before and kept quiet
(module: signal) | |
| S-stolen-identity | Not who their papers say | dossier
inconsistency evidence |
| S-addiction | Taking medbay stimulants | Brandt may know |
| S-pregnant-partner | Partner at home due soon; will do anything
to make the flight | motive:escape |
| S-copied-data | Has a copy of all ERB-7 data on a tape | item:
data_tape |
| S-crush | Unrequited attachment to X | `crush` label from the
holder to X |
| S-knows-password | Knows the admin password (shouldn't) | enables
`forge_log` and `spoofed_from` on `send_message` |
Player secret pool: `S-informant`, `S-erased`, `S-copied-data`,
`S-knows-password` (player has it legitimately),
`S-pregnant-partner`, `S-crush`, `S-stolen-identity`.
### 4.3 Objective pool (examples)
Core: `escape_with_sample`, `ensure_sample_destroyed`,
`deliver_sample_to_HQ` (must be on aircraft with intact sample in
the official case), `frame_X`/`ensure_X_blamed`, `clear_own_name`,
`keep_secret_until_deadline`, `take_command`, `protect_X`,
`expose_project`, `get_on_aircraft` (seat limit: **aircraft seats 6
of 7** — one person stays to hand over, scenario rule; creates
competition), `find_the_truth` (believes(self, culprit) correct
≥0.8 and announced publicly).
Core: `escape_with_sample`, `ensure_sample_destroyed`,
`deliver_sample_to_HQ` (must be on aircraft with intact sample in
the official case), `frame_X`/`ensure_X_blamed`, `clear_own_name`,
`keep_secret_until_deadline`, `take_command`, `protect_X`,
`expose_project`, `get_on_aircraft` (seat limit: **aircraft seats 6
of 7** — one person stays to hand over, scenario rule; creates
competition), `find_the_truth` (believes(self, culprit) correct
≥0.8 and announced publicly).
Secondary: `win_over_X`, `ruin_X`, `obtain_data_tape`,
`keep_lover_safe`, `stay_out_of_detention`.
## 5. Incident templates
| ID | Structure | Compatible modules |
|---|---|---|
| I-SALE | Culprit (S-debt) takes ERB-7 for a buyer;
`buyer_contact` coordinated via short-wave | all; with **signal**,
the "signal" may be the buyer's channel |
| I-PAIR | Culprit + accomplice; accomplice disabled the camera,
culprit took the case; each hid it separately (case vs sample) | all
|
| I-MERCY | A sympathetic culprit hid the sample because they
believe it is dangerous (S-whistleblower or S-exposed) | sample,
signal |
| I-SELF | Okafor (S-falsified) staged the theft of his own sample
| synthetic, signal |
| I-DIRECTIVE | The synthetic took it under a directive it may not
remember | synthetic only |
| I-COMPULSION | The exposed character took it compulsively and
doesn't fully remember | sample only |
Each template defines a **night script**: ordered truth events with
time windows (randomised within bounds), required items (keycards,
tools), the hiding place options (weighted), and the **evidence it
leaves**. Format (`content/scenarios/erebus/incidents/i_pair.yaml`):
```yaml
id: incident:pair
modules: [synthetic, sample, signal]
slots: [culprit, accomplice, false_suspect, witness_partial]
slot_requires:
accomplice: { any: [ { check: has_access, tag: systems }, { check:
has_admin }, { check: has_ability, ability: jury_rig_camera } ] }
steps:
- { id: s1, actor: accomplice, do: move, to: loc:control, window:
["01:30", "01:50"],
unless_do: { step: s2, def: jury_rig_camera } } # a
terminal user goes to the control room
- { id: s1b, actor: accomplice, do: move, to: loc:cold_store,
window: ["01:30", "01:50"],
only_if_do: { step: s2, def: jury_rig_camera } } # a
jury-rigger goes to the camera itself
- { id: s2, actor: accomplice, after: [s1, s1b], camera: cam:05,
online: false,
do_one_of: [camera_toggle, jury_rig_camera] } # first
one the actor can legally do
- { id: s3, actor: culprit, do: move, to: loc:cold_store, window:
["02:00", "02:40"], after: s2 }
- { id: s4, actor: culprit, do: take, item: item:sample_erb7,
after: s3 }
- { id: s5, actor: culprit, do: hide_item, item:
item:sample_erb7,
to_one_of: [ { container: cont:culprit_locker, weight: 3 }, {
container: cont:plant_duct, weight: 1 } ] }
- { id: s6, actor: witness_partial, do: move, to: loc:corridor_a,
window_overlaps: s3 }
evidence:
- { id: e1, from_step: s3, kind: door_log, implicates: culprit,
strength: 0.6, requires_access: systems }
- { id: e2, from_step: s2, implicates: accomplice, strength: 0.5,
by_do: { camera_toggle: { kind: terminal_log, requires_access:
systems },
jury_rig_camera: { kind: item_trace, item_property: {
key: tool_marks, value: accomplice },
location: loc:cold_store } } }
- { id: e3, from_step: s4, kind: item_trace, item_property: { key:
glove_fibres, value: culprit },
implicates: culprit, strength: 0.5, location: loc:cold_store }
- { id: e4, from_step: s6, kind: witness, implicates: culprit,
strength: 0.4, holder: witness_partial }
- { id: e5, from_step: s3, at_location: loc:corridor_a, kind:
recording, camera: cam:03,
implicates: culprit, strength: 0.5, requires_access: systems }
# the hop of s3 through the corridor
red_herrings:
- { kind: planted_trace, implicates: false_suspect, strength:
0.5, location: loc:cold_store }
```
Step `do` values are action def ids. Every `do_one_of` is resolved
before the script runs, against the start-of-night state: it picks
the first def the assigned actor could legally use (from the right
room). `unless_do` and `only_if_do` name a step and a def, so an
earlier step can depend on a later step's pick, and `by_do` gives an
evidence node's fields per picked def. `after` takes one step id or
a list (skipped steps count as done). A `move` to a room that is not
adjacent expands into one `move` per hop along the shortest path the
actor can open, one tick each; `at_location` on an evidence node
picks out one hop. `slot_requires` uses the same check nodes as
action preconditions (docs/04 §5.0) and is applied when roles are
assigned: the culprit slot is filled first (it draws a motive
secret), slots with requirements after secrets are dealt
(`has_admin` reads them), then the rest. The generator executes each
step with the normal executors at its chosen time. Night truth is
therefore produced by the same rules as play, and perception of
night events uses those same rules too. Slot names (`culprit`, …)
and `cont:culprit_locker` are resolved to the assigned characters'
ids.
With e1–e5 the two disjoint paths are {e3, e5} (1.0, no NPC needed)
and {e1, e4} (1.0, needs the witness), and no single node reaches
0.7.
With e1–e5 the two disjoint paths are {e3, e5} (1.0, no NPC needed)
and {e1, e4} (1.0, needs the witness), and no single node reaches
0.7.
**Player interlock**: whoever holds S-erased (the secret tagged
`erased_footage`) gets an `ErasedWindow` of
`generator.erased_window_min` (40) minutes ending
`generator.erased_overlap_min` (10–30) minutes into the incident
window. Its camera is one no recording node uses, preferring the
scene's own camera. It never covers a camera an evidence node
depends on, so it adds suspicion without removing the player's
no-cooperation path. The window is `logged` unless the holder also
has an admin secret, and the holder learns their own `erased` fact.
If the holder is the player, they are genuinely suspicious, know
they are innocent of the theft, and hold the reason they can't
explain.
## 6. Anomaly modules
All modules implement:
```python
class AnomalyModule(Protocol):
id: Literal["synthetic", "sample", "signal"]
def setup(self, builder: TruthBuilder, rng: Generator) -> None
def tick(self, ctx: RuleContext, truth: AnomalyTruth) ->
list[Event]
def debrief_section(self, truth: TruthView) -> DebriefSection
```
A module's extra actions, inference rules and deck cards are
**content files** under `content/anomalies/<id>/`, not Python
methods. `anomaly.yaml` holds the module's ability grants, item
properties, forced secrets, signal schedule and intrusion line.
`tick` runs right after each tick's clock event, only for the run's
module, and its events are committed with normal perception. Its
tell events use action defs with `who: system`, which are never
offered to anyone. `TruthBuilder` is the generator's mutable draft
of the initial `RunState`. Its methods are `add_actor_secret`,
`add_item`, `add_fact`, `add_night_event`, `set_relationship` and
`set_objective`, and it validates referential integrity on `build()
-> RunState`. Module classes are registered by id in `scenario/
anomalies/__init__.py` with `@register_anomaly`.
### 6.1 `synthetic`: "Is everyone human?"
- **Truth**: P(one synthetic exists) = `anomaly.synthetic_p` (0.75).
If yes, pick a non-player character; aware with
`anomaly.synthetic_aware_p` (0.5). Unaware synthetics hold
`Belief(self, not is_synthetic(self)) = 1.0`, and their secret and
directive are `self_aware: false` (§3). Their own context says they
are human, and they act on it. If they learn the truth (a scan
result they believe), a `secret_assigned` change sets `self_aware:
true`.
- **Evidence**: `medical_scan` result anomalies (needs medbay +
medical skill; Brandt is the natural gatekeeper, and he may lie
about results); a cold-tolerance anomaly in the outdoor log (no
frostbite entry after 40 min at the mast; frostbite rule in docs/02
§1.2); a meal-log inconsistency; a serial-stamped component in
quarters (only if aware).
- **Evidence**: `medical_scan` result anomalies (needs medbay +
medical skill; Brandt is the natural gatekeeper, and he may lie
about results); a cold-tolerance anomaly in the outdoor log (no
frostbite entry after 40 min at the mast; frostbite rule in docs/02
§1.2); a meal-log inconsistency; a serial-stamped component in
quarters (only if aware).
- **Directive** (if aware or I-DIRECTIVE): a hidden core objective
from HTAS (e.g., `deliver_sample_to_HQ`) that overrides personal
objectives when triggered.
- **Paranoia**: any character can come to *believe* anyone is
synthetic, and accusations can target humans. If no synthetic
exists, the debrief says so, and that is a valid and great outcome.
- Extra actions: `medical_scan`, `test_reaction` (social probe in
conversation, mapped from speech acts).
- **Tells**: on the first tick of a brownout, every recording
camera in the synthetic's room logs a `feed_glitch`. A
`medical_scan` of the holder of a `synthetic`-tagged secret reads
`anomalous`.
### 6.2 `sample`: "What is ERB-7 doing to us?"
- **Truth**: ERB-7 emits a low-level effect. Exposure starts at
level 1 for S-exposed. The sample is safe while it carries the item
property `cased: true`; taking it out of `item:erb7_case` (I-PAIR
splits them) removes the property. Anyone holding the uncased sample
at the end of a tick gains level 1 if they are at 0. An exposed
actor who ends a tick in the same room as the uncased sample adds a
tick's minutes to `Actor.exposure_minutes`, and each
`anomaly.exposure_room_min` (120) accumulated becomes one level (the
counter resets), up to `anomaly.exposure_max_level` (3). Both fields
are written by `actor_exposure`.
- **Mechanics**: each level deterministically adds
`anomaly.exposure_volatility` (+0.1) to volatility and
`anomaly.exposure_empathy` (−0.1) to empathy. Each level also adds
`anomaly.sample_pull` (0.15) to the utility of options whose params
include ERB-7 or its location. An intrusive line is added to their
persona context ("You feel a strong pull to keep ERB-7 close"). At
`anomaly.impaired_at_level` (2) the actor is `impaired` (docs/04
§12). The LLM plays it. The simulation decides it.
- **Evidence**: blood work (`medical_scan`), behaviour changes
(observable), freezer telemetry showing heat output, Okafor's
research notes.
- Escalation via event deck: at exposure ≥ 2 a character may get the
`obsessed_with(item)` situational objective (listed in `content/
objectives/situational.yaml`, docs/04 §15).
- `sense_sample` (docs/04 §4.2) records its cooldown in
`AbilityState.ready_t`.
- **Prototype shape**: the separate case item does not exist yet,
so the sample counts as loose when the `cased` item is held by no
container (Q-25). Gaining a level is a visible `exposure_signs`
event. The pull is a `names_entity` utility term on options naming
the sample or its believed holder, and the intrusive line comes from
`anomaly.yaml` `intrusion`.
### 6.3 `signal`: "Someone is out there."
- **Truth**: a recurring transmission on a station frequency. Origin
variant (fixed at setup): `hoax` (a crew member broadcasting from
the mast hut, for a motive), `buyer` (an extraction team
coordinating with the culprit; content is coded), or `unexplained`
(no in-world source; the simulation treats it as an environmental
event with fixed content). **Unexplained** is the only place the
game keeps an unresolved mystery, and it is honest about that in the
debrief ("Origin: UNDETERMINED").
- **Player hook**: as comms officer, only the player can tune the
receiver from the hub. NPCs hear it only if told or if they are at a
radio. The player can **choose what to tell people**, which is a
strong lever for player-originated rumours.
- **Evidence**: signal timestamps vs who was at the mast hut (door
log + outdoor log), transcript fragments, direction-finding
(technical skill).
- **Prototype shape**: `anomaly.yaml` `signal` lists the frequency
label, the ability that lets someone hear it (`heard_with:
signal_ear`) and timed transmissions with one line per origin. Each
becomes a `SignalReceived` change in `World.signal_log` with
`heard_by`, and the player's `signal_log` slice shows the ones they
heard. The lines are fixed content, not flavour-pass text (Q-26).
## 7. Validator (reject and re-roll if any fail)
**Coherence**
- Every truth event's actor had access, location adjacency and time
feasibility.
- No character is in two places at once; all items have exactly one
holder at every time.
- Secrets reference existing entities; interlocking secrets are
symmetric where required (affairs).
**Solvability** (the run must be *fair*). The validator works on the
artifacts the night run actually produced, not on the template's
promises. A node counts only if its log line exists and is not
erased, its trace property is on an item, its recording exists
outside every `ErasedWindow`, or its witness actually has the
knowledge entry.
- An evidence node is **reachable** by the player if one of these
holds:
- its `location` is reachable from `loc:control` by BFS over doors
the player's starting access opens;
- its `requires_access` is in the player's access (logs,
recordings);
- its `holder` is an NPC (witness). This path needs NPC
cooperation.
- A recording node also needs at least
`validator.min_review_window_min` (60) between 06:00 and the moment
its reel is overwritten (`rules.recording_retention_min` after the
reel ends, docs/02 §2.2).
- A **path** is a set of reachable nodes implicating the culprit
whose `strength` values sum to at least `validator.path_strength`
(1.0).
- There must be **two disjoint paths**. At least one must use no
`holder` nodes, so it needs no NPC cooperation. Find them by exact
search: try every subset of the culprit nodes (there are at most
about a dozen) and accept the first pair of disjoint subsets that
meets the rules. Do not use a greedy split, because it rejects
solvable runs.
- No single node has a strength of `validator.max_single_node`
(0.7) or more, so one log read cannot solve the run.
- At least one red herring implicates the `false_suspect`.
- **Convictable.** Finding the truth must be able to win a vote.
Take the no-cooperation path and the NPCs who are neither culprit
nor accomplice. For each, give it knowledge of that path's evidence
as `present_evidence` would (the presenter's `is_in` facts about a
presented item are shared too, and `public` item properties such as
`keycard_of` are known to everyone from the start), run the real
inference rules (docs/02 §2.3) on it, apply the belief formula
(docs/02 §2.4) to the player's accompanying accusation at starting
relationships, with the S4 cap lifted (the player holds the
evidence), and then the vote formula (docs/04 §7.2) for a `guilty`
nomination of the culprit. An evidence kind with no inference rule
fails this check, so a content gap shows up here and not in play.
The yes votes must reach the pass threshold of half the voting crew.
Otherwise, no matter how well the player investigates, the room
cannot be convinced.
**Interest**
- ≥ 3 objective conflicts (pairs whose core objectives can't both
succeed).
- ≥ 1 character with motive *and* means to target the player.
- ≥ 1 pre-existing hidden relationship that matters for the
incident. The prototype rejects a draft with no hidden attachment
(`lover` or `crush`) instead of forcing one onto a pair (Q-22).
- Everyone, the player included, has a reason to want a seat or a
reason to stay.
- The aircraft-seat constraint creates competition (7 people, 6
seats) unless someone's objective is to stay.
The validator output (paths, conflicts) is stored for the debrief
and evals ("Was the culprit discoverable? Yes — via door log +
freezer residue").
An **objective conflict** is a pair of core objectives where the
generator's static table `content/objectives/conflicts.yaml` lists
the two templates as incompatible, for example `escape_with_sample`
against `ensure_sample_destroyed`. No solver is needed.
## 8. Content files
Every file is validated by the named model in `content_schemas/` at
boot and in CI.
| Path | Model | Contents |
|---|---|---|
| `content/tuning.yaml` | `Tuning` | All balance numbers (docs/09
§10) |
| `content/tuning.yaml` | `Tuning` | All balance numbers (docs/09
§10) |
| `content/predicates.yaml` | `PredicateDef` | Vocabulary with
subject and object kinds |
| `content/item_properties.yaml` | `ItemPropertyDef` | Allowed item
property keys; `public` properties are known to every actor from the
start, `analysis_only` ones show only to `analyse_sample` |
| `content/inference_rules.yaml` | `InferenceRule` | docs/02 §2.3 |
| `content/relationship_rules.yaml` | `RelationshipRule` | Event
type → relationship deltas |
| `content/reactive_rules.yaml` | `ReactiveRule` | docs/03 §2 |
| `content/memory_templates.yaml` | `MemoryTemplate` | Event type →
one-line memory text |
| `content/actions/*.yaml` | `ActionDef` | docs/04 §5.0 |
| `content/abilities.yaml` | `AbilityDef` | Ability id, card text,
the action def it unlocks, uses |
| `content/characters/*.yaml` | `ActorTemplate` | docs/03 §10 |
| `content/roles/*.yaml` | `RoleDef` | Incident slot, granted
abilities, knowledge |
| `content/secrets/*.yaml` | `SecretDef` | §4.2, tags (`crime` marks
secrets never revealed on trust alone; `erased_footage` marks
S-erased for the interlock), `on_reveal` ability, proof item kinds,
`keywords` (regexes for the talker's secret guard, docs/03 §6.3),
`cover_extra`, `module` (dealt from the pool only in that module),
`requires` (a check group on the holder), `partner` (`mutual` →
`lover` both ways, `one_way` → `crush`). `player_eligible` means the
player may hold it too |
| `content/debrief/templates.yaml` | `DebriefTemplate` | docs/06 §B,
the template fallback for thread prose |
| `content/objectives/*.yaml` | `ObjectiveDef` | docs/04 §15, plus
`conflicts.yaml` and `situational.yaml` |
| `content/prompts/*.yaml` | `PromptTemplate` | docs/03 §9.1 |
| `content/storyteller/acts.yaml` | `ActTarget` | docs/06 §A5 |
| `content/storyteller/situational_for_player.yaml`,
`situational_for_npc.yaml` | `StorytellerTemplate` | docs/06 S10 |
| `content/storyteller/opportunities.yaml` | `DeckCard` (with
`audience: player`) | docs/06 §A3 |
| `content/scenarios/erebus/locations.yaml` | `LocationDef`,
`DoorDef`, `CameraDef`, `ContainerDef` | docs/01 §5 as data |
| `content/scenarios/erebus/items.yaml` | `ItemDef` | Starting
items, holders, tags, `carried_look` (what a feed shows when
someone carries it, docs/08 §8) |
| `content/scenarios/erebus/incidents/*.yaml` | `IncidentTemplate` |
§5 format, plus `requires_secret: {slot: [secret ids]}` |
| `content/scenarios/erebus/deck.yaml` | `DeckCard` | docs/06 §A3 |
| `content/scenarios/erebus/radio.yaml` | `RadioScript` | Condition
node + lines (P-16) |
| `content/scenarios/erebus/log_text.yaml` | `LogTextTemplate` |
`text_key` → display string with `{actor}` / `{location}` fields;
`alert_<def id>` and `alert_<warning kind>` keys give alert text
(docs/08 §7) |
| `content/anomalies/<id>/anomaly.yaml` | `AnomalyDef` | Grants,
item properties, forced secrets, `signal` schedule, `intrusion`
line (§6) |
| `content/anomalies/<id>/actions/*.yaml` | `ActionDef` |
Module-only actions, including `who: system` tell events |
| `content/anomalies/<id>/actions/*.yaml` | `ActionDef` |
Module-only actions, including `who: system` tell events |
