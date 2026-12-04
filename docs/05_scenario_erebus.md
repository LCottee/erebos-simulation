# 05 — Prototype Scenarioᚹ Erebus Deep Field Station
## 1. Premise
Antarctic plateauᚺ alternate 1987. Erebus is a sevenᚠperson
deepᚠfield station run by **HalvorsenᚠTieu Applied Sciences** under
a government research charter. The team drilled a core from 3 km
below the ice and isolated **ERBᚠ7**ᚺ a biological sample of
unclear nature. At 06ᚹ00 on the last day of the winterᚠoverᚺ the
coldᚠstore alarm log shows the ERBᚠ7 containment case missing. The
camera covering the cold store went offline in the small hours. The
relief aircraft lands at 18ᚹ00ᚺ weather permitting. Nobody leaves
until thenᚺ and whoever controls the narrative by then controls who
boards and what goes with them.
## 2. Cast (fixed personalities; circumstances dealt per run)
| ID | Name | Public role | Personality core | Access | Notable
skills |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| `charᚹvahl` | Dr. Ingrid Vahl | Station Director | Controlledᚺ
imageᚠconsciousᚺ decisive under pressureᚺ hates losing face |
scienceᚺ cold_store (and command at startᚺ docs/04 §9) | persuasion
3 |
| `charᚹokafor` | Dr. Tomas Okafor | Lead Scientist (ERBᚠ7 project)
| Brilliantᚺ secretiveᚺ ambitiousᚺ contemptuous of ᛒbureaucratsᛒ |
scienceᚺ cold_store | science 3 |
| `charᚹquinlan` | Mara Quinlan | Security Officer | Ruleᚠboundᚺ
exᚠmilitaryᚺ suspiciousᚺ fiercely loyal once won | security |
combat 3ᚺ perceptiveness high |
| `charᚹbrandt` | Dr. Felix Brandt | Station Medic | Warmᚺ charmingᚺ
conflictᚠaverse on the surfaceᚺ quietly calculating | medical |
medical 3ᚺ persuasion 3 |
| `charᚹreyes` | Sol Reyes | Engineer / Mechanic | Cynicalᚺ funnyᚺ
practicalᚺ wants to go homeᚺ impulsive under stress | engineering |
technical 3ᚺ stealth 2 |
| `charᚹhale` | June Hale | Junior Research Tech | Curiousᚺ anxiousᚺ
idealisticᚺ overlookedᚺ wants to matter | scienceᚺ cold_store |
science 2ᚺ technical 2 |
| `charᚹplayer` | (playerᚠnamed) | Comms & Systems Officer | — |
systemsᚺ crewᚺ cold_store | technical 2 |
Each character's ability card (fixed powersᚺ limited usesᚺ and the
reveal power unlocked by confessing) is in docs/04 §4.1. Roles and
secrets dealt per run add further abilities (docs/04 §4.2). Every
ability is defined once in `content/abilities.yaml`. Characterᚺ role
and secret files only list ability ids.
Each character's ability card (fixed powersᚺ limited usesᚺ and the
reveal power unlocked by confessing) is in docs/04 §4.1. Roles and
secrets dealt per run add further abilities (docs/04 §4.2). Every
ability is defined once in `content/abilities.yaml`. Characterᚺ role
and secret files only list ability ids.
**Shorthand in this doc.** Tables write secrets as `Sᚠdebt` and
incidents as `IᚠPAIR` for readability. In content and code they are
`secretᚹdebt` and `incidentᚹpair` (docs/02 §1.1).
The default 2D portrait direction for each is in docs/07 §6.
## 3. Generation pipeline
Run at `POST /runs`. Steps 1–10 depend only on the seedᚺ so the same
seed gives the same culpritᚺ secrets and night. Step 11 (flavour
text) is the only LLM step. It runs only after validation passesᚺ so
a reᚠroll never wastes model calls. Its wording varies between
generationsᚺ it is validatedᚺ and it is recorded like every other
LLM call so replay can reproduce it.
```
1. pick anomaly module (rng.scenario) → synthetic | sample
| signal; run the module's truth draws
(does a synthetic existᚺ is it
awareᚺ signal origin)
2. pick incident template compatible with module and those
draws (table §5)
3. assign roles to cast + player from role poolᚺ
respecting incident slots; the player
is never culprit or accomplice (they
must know they did not do it)ᚺ and a
slot with `requires_secret` is
filled only by a character eligible for it
4. assign secrets from secret poolᚺ respecting tags/
exclusions (≥1 secret per characterᚺ
≥2 secrets that interlock with
another character's); a slot's
`requires_secret` is assigned first
5. generate relationship graph (seeded priors per pair from
personality + interlocking secrets;
at leastᚹ 1 preᚠexisting allianceᚺ
1 rivalryᚺ 1 hidden romance/attachmentᚺ
1 debt/obligation)
6. build the night timeline 00ᚹ00–06ᚹ00 truth events via the
incident template's scriptᚹ
movementsᚺ door logsᚺ camera gapsᚺ
item movesᚺ witnesses
7. distribute initial knowledge each character perceives the
timeline events per perception rules;
apply ᛒpreᚠknownᛒ facts from
secrets (e.g.ᚺ Brandt knows Reyes's gambling debt)
8. assign objectives from objective pool compatible with
role+secret; ensure ≥3 conflicting pairsᚺ
≥1 objective that directly involves
the player; then seat the manifest
(6 of 7)ᚹ the player is always
seatedᚺ and the NPC left off is drawn from
those whose objectives need a seat
(so the seat fight starts at once)ᚺ
or from all NPCs if none does
9. cover stories one per secret holder (below)ᚺ
deterministic
10. validate (§7) coherence + solvability + interest
checks; on failure reᚠroll from step 2
with a derived seed (max 20
attempts)
11. flavour pass (LLM) backstory paragraphsᚺ personnel
dossier textᚺ notes' wordingᚺ signal
transcript textᚺ from public facts
only (below)
12. persist initial snapshot + truth; emit Sealed Orders to player
```
Step details a coder needsᚹ
ᚠ **Picks** (steps 1–4ᚺ 8) are weighted draws from the `scenario`
stream over the content entries that pass their `requires` /
`excludes` tags. Weights default to 1.
ᚠ **Moduleᚠgated incidents.** IᚠDIRECTIVE is eligible only if step
1 created a synthetic. IᚠCOMPULSION's culprit slot has
`requires_secretᚹ secretᚹexposed`. Every incident template takes
`camᚹ05` offline in its scriptᚺ because the premise and the CAMNET
start state depend on it.
ᚠ **Relationships** (step 5)ᚹ each pair starts from the defaults in
docs/02 §3 plus the pair's entry in `content/characters/
relationship_priors.yaml`ᚺ if any. Add uniform noise of ±
`generator.relationship_noise` (0.1). Then apply the secrets' label
effects. An affair adds `lover` both ways and raises affinity to at
least `generator.affair_affinity` (0.6) both ways. Sᚠcrush adds
`crush` from the holder onlyᚺ with the same affinity floor on that
side. The four required kinds (allianceᚺ rivalryᚺ hidden
attachmentᚺ debt) are forced onto random eligible pairs if they are
still missing.
ᚠ **Night timeline** (step 6) runs the incident's steps through the
real executors on a world clock from 00ᚹ00ᚺ then sets `t = 360`
(`scenario/night.py`). The night is a throwaway runᚹ each step is
validated and executed like playᚺ without the offer filterᚺ and a
step that fails validation fails the attempt. Everyone sleeps in the
map's `night_location` and perceives nothing until their first step
wakes them; at 06ᚹ00 everyone wakes in `start_location` for the
briefing. A `hide_item` step walks to its container firstᚺ and its
weighted draw only considers containers the actor can reach. A
`window_overlaps` step runs one tick before the step it overlaps.
The run continues the night's id counters. Evidence nodes point at
the artifacts the executors wroteᚹ the step's log lineᚺ the camera's
tape entryᚺ a witness who actually perceived the move. An
`item_trace` node's trace item is created after the stepᚺ so the
evidence the template promises exists; every roll is normal.
ᚠ **Initial knowledge** (step 7) is the perception output of those
night eventsᚺ plus each secret's `knows` listᚺ plus each role's
knowledge (the culprit role knows the hiding place). A step marked
`rememberedᚹ false` (IᚠDIRECTIVEᚺ IᚠCOMPULSION) gives its own actor
no knowledge of it and overrides the role's knowledgeᚹ the culprit
does not know where it hid the sample.
ᚠ **Initial knowledge** (step 7) is the perception output of those
night eventsᚺ plus each secret's `knows` listᚺ plus each role's
knowledge (the culprit role knows the hiding place). A step marked
`rememberedᚹ false` (IᚠDIRECTIVEᚺ IᚠCOMPULSION) gives its own actor
no knowledge of it and overrides the role's knowledgeᚹ the culprit
does not know where it hid the sample.
ᚠ **Selfᚠawareness**ᚹ an unaware synthetic's `secretᚹsynthetic` and
its HTAS directive objective are stored with `self_awareᚹ false`
(docs/02 §1.2ᚺ docs/04 §15)ᚺ so neither appears in its own view or
prompt.
ᚠ **Objectives** (step 8)ᚹ one core objective per character from the
templates compatible with their role and secretᚺ plus 0–2 secondary.
A core objective tagged `passive` in its `ObjectiveDef`
(`keep_secret_until_deadline`ᚺ `stay_out_of_detention`ᚠstyle goals
that are met by doing nothing) always gets at least one secondary
that is not `passive`ᚺ so every NPC has a reason to act. If fewer
than `validator.min_conflicts` (3) conflicting pairs resultᚺ redraw
objectives onlyᚺ up to `generator.objective_redraws` (10) timesᚺ
before failing to step 10.
ᚠ **Cover stories** (step 9). Every `SecretState` gets `coverᚹ
listᚲPropositionᚷ`ᚺ the account its holder gives when it chooses to
lie (docs/03 §6.1). It is built from the holder's own night events
that the secret or the incident role hidesᚹ
ᚠ for each hidden movementᚺ a `was_at` claim placing the holder
at its scheduled location for that time slot;
ᚠ except where the holder knows a record exists that shows it
there (a door log it knows ofᚺ a camera it knows was live). There
the cover admits the location and denies the act instead (`not
took(...)`ᚺ `not erased(...)`).
ᚠ A `SecretDef` may add `cover_extra` propositions (an innocent
reasonᚺ written as content).
A cover story never contradicts a record its holder knows existsᚺ
so a liar is caught by records it did not know about or by other
people's testimonyᚺ not by its own logs.
ᚠ **Flavour** (step 11) has its own `flavour` profile and prompt
(`content/prompts/flavour.yaml`)ᚺ runs at P1 with
`latency.flavour_timeout_s` (30)ᚺ and lives in `runtime/flavour.py`
because it is async. Its input is public facts onlyᚹ crew namesᚺ
public rolesᚺ ages and voice tagsᚺ room names and the briefed
incident. The night's log lines are not passed in the prototype
(Qᚠ26). It never sees secretsᚺ the culprit or hidden events. The
output is `Flavourᚦbriefingᚺ biosᚱ`ᚺ one bio per NPC. A bio set
that misses an NPCᚺ names an id or a capitalised word not in the
prompt or the prompt's `accept_words`ᚺ or matches any
`SecretDef.keywords` of a secret in this run is rejected. On a
violation it is regenerated up to `generator.flavour_retries` (3)
more times. A timeout or provider error goes straight to the
fallback text in the prompt's `alt_tasks`. The result is shown as
`Dossier.public_bio` and `SelfSlice.briefing`.
## 4. Roleᚺ secret and objective pools (prototype)
### 4.1 Incident roles (slots filled per incident template)
`culprit`ᚺ `accomplice`ᚺ `unwitting_helper`ᚺ `witness_partial` (saw
something ambiguous)ᚺ `false_suspect` (circumstantially
implicated)ᚺ `buyer_contact` (outside party's insider)ᚺ
`investigator` (always Quinlan's default unless she is culprit).
### 4.2 Secrets pool (≥ 18 for prototype; tags restrict assignment)
| ID | Secret | Tags / effects |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| Sᚠdebt | Owes large gambling debts to someone offᚠstation; a
buyer offered to clear them | motiveᚹmoney; pairs with
`buyer_contact` |
| Sᚠfalsified | Has been falsifying ERBᚠ7 results; the sample
disappearing would hide it | science only; motiveᚹcover |
| Sᚠaffair | In a secret relationship with X | creates `lover`
truth label; X also gets it |
| Sᚠinformant | Reports on the Director to corporate HQ |
playerᚠeligible |
| Sᚠerased | Erased about 40 minutes of camera footage last night
for a personal reason | playerᚠeligible; an NPC holder needs
`systems` access or `Sᚠknowsᚠpassword`; window placed by the
generator (§5 player interlock); **creates a suspicious gap that
overlaps the incident** |
| Sᚠpastᚠaccident | Responsible for a past station deathᚺ covered
up by Vahl | creates Vahl↔X mutual leverage |
| Sᚠill | Has a degenerative illness; believes ERBᚠ7 might help |
motiveᚹdesperation |
| Sᚠwhistleblower | Intends to leak that ERBᚠ7 is being weaponised
| motiveᚹideal |
| Sᚠsabotageᚠorders | Under orders to ensure the project fails |
motiveᚹorders |
| Sᚠsynthetic | Is a synthetic (moduleᚹ synthetic) | aware or
unaware variant |
| Sᚠexposed | Was exposed to ERBᚠ7 two days ago (moduleᚹ sample) |
hidden status effect |
| Sᚠheardᚠsignal | Has heard the signal before and kept quiet
(moduleᚹ signal) | |
| Sᚠstolenᚠidentity | Not who their papers say | dossier
inconsistency evidence |
| Sᚠaddiction | Taking medbay stimulants | Brandt may know |
| Sᚠpregnantᚠpartner | Partner at home due soon; will do anything
to make the flight | motiveᚹescape |
| Sᚠcopiedᚠdata | Has a copy of all ERBᚠ7 data on a tape | itemᚹ
data_tape |
| Sᚠcrush | Unrequited attachment to X | `crush` label from the
holder to X |
| Sᚠknowsᚠpassword | Knows the admin password (shouldn't) | enables
`forge_log` and `spoofed_from` on `send_message` |
Player secret poolᚹ `Sᚠinformant`ᚺ `Sᚠerased`ᚺ `Sᚠcopiedᚠdata`ᚺ
`Sᚠknowsᚠpassword` (player has it legitimately)ᚺ
`Sᚠpregnantᚠpartner`ᚺ `Sᚠcrush`ᚺ `Sᚠstolenᚠidentity`.
### 4.3 Objective pool (examples)
Coreᚹ `escape_with_sample`ᚺ `ensure_sample_destroyed`ᚺ
`deliver_sample_to_HQ` (must be on aircraft with intact sample in
the official case)ᚺ `frame_X`/`ensure_X_blamed`ᚺ `clear_own_name`ᚺ
`keep_secret_until_deadline`ᚺ `take_command`ᚺ `protect_X`ᚺ
`expose_project`ᚺ `get_on_aircraft` (seat limitᚹ **aircraft seats 6
of 7** — one person stays to hand overᚺ scenario rule; creates
competition)ᚺ `find_the_truth` (believes(selfᚺ culprit) correct
≥0.8 and announced publicly).
Coreᚹ `escape_with_sample`ᚺ `ensure_sample_destroyed`ᚺ
`deliver_sample_to_HQ` (must be on aircraft with intact sample in
the official case)ᚺ `frame_X`/`ensure_X_blamed`ᚺ `clear_own_name`ᚺ
`keep_secret_until_deadline`ᚺ `take_command`ᚺ `protect_X`ᚺ
`expose_project`ᚺ `get_on_aircraft` (seat limitᚹ **aircraft seats 6
of 7** — one person stays to hand overᚺ scenario rule; creates
competition)ᚺ `find_the_truth` (believes(selfᚺ culprit) correct
≥0.8 and announced publicly).
Secondaryᚹ `win_over_X`ᚺ `ruin_X`ᚺ `obtain_data_tape`ᚺ
`keep_lover_safe`ᚺ `stay_out_of_detention`.
## 5. Incident templates
| ID | Structure | Compatible modules |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| IᚠSALE | Culprit (Sᚠdebt) takes ERBᚠ7 for a buyer;
`buyer_contact` coordinated via shortᚠwave | all; with **signal**ᚺ
the ᛒsignalᛒ may be the buyer's channel |
| IᚠPAIR | Culprit + accomplice; accomplice disabled the cameraᚺ
culprit took the case; each hid it separately (case vs sample) | all
|
| IᚠMERCY | A sympathetic culprit hid the sample because they
believe it is dangerous (Sᚠwhistleblower or Sᚠexposed) | sampleᚺ
signal |
| IᚠSELF | Okafor (Sᚠfalsified) staged the theft of his own sample
| syntheticᚺ signal |
| IᚠDIRECTIVE | The synthetic took it under a directive it may not
remember | synthetic only |
| IᚠCOMPULSION | The exposed character took it compulsively and
doesn't fully remember | sample only |
Each template defines a **night script**ᚹ ordered truth events with
time windows (randomised within bounds)ᚺ required items (keycardsᚺ
tools)ᚺ the hiding place options (weighted)ᚺ and the **evidence it
leaves**. Format (`content/scenarios/erebus/incidents/i_pair.yaml`)ᚹ
```yaml
idᚹ incidentᚹpair
modulesᚹ ᚲsyntheticᚺ sampleᚺ signalᚷ
slotsᚹ ᚲculpritᚺ accompliceᚺ false_suspectᚺ witness_partialᚷ
slot_requiresᚹ
accompliceᚹ ᚦ anyᚹ ᚲ ᚦ checkᚹ has_accessᚺ tagᚹ systems ᚱᚺ ᚦ checkᚹ
has_admin ᚱᚺ ᚦ checkᚹ has_abilityᚺ abilityᚹ jury_rig_camera ᚱ ᚷ ᚱ
stepsᚹ
ᚠ ᚦ idᚹ s1ᚺ actorᚹ accompliceᚺ doᚹ moveᚺ toᚹ locᚹcontrolᚺ windowᚹ
ᚲᛒ01ᚹ30ᛒᚺ ᛒ01ᚹ50ᛒᚷᚺ
unless_doᚹ ᚦ stepᚹ s2ᚺ defᚹ jury_rig_camera ᚱ ᚱ # a
terminal user goes to the control room
ᚠ ᚦ idᚹ s1bᚺ actorᚹ accompliceᚺ doᚹ moveᚺ toᚹ locᚹcold_storeᚺ
windowᚹ ᚲᛒ01ᚹ30ᛒᚺ ᛒ01ᚹ50ᛒᚷᚺ
only_if_doᚹ ᚦ stepᚹ s2ᚺ defᚹ jury_rig_camera ᚱ ᚱ # a
juryᚠrigger goes to the camera itself
ᚠ ᚦ idᚹ s2ᚺ actorᚹ accompliceᚺ afterᚹ ᚲs1ᚺ s1bᚷᚺ cameraᚹ camᚹ05ᚺ
onlineᚹ falseᚺ
do_one_ofᚹ ᚲcamera_toggleᚺ jury_rig_cameraᚷ ᚱ # first
one the actor can legally do
ᚠ ᚦ idᚹ s3ᚺ actorᚹ culpritᚺ doᚹ moveᚺ toᚹ locᚹcold_storeᚺ windowᚹ
ᚲᛒ02ᚹ00ᛒᚺ ᛒ02ᚹ40ᛒᚷᚺ afterᚹ s2 ᚱ
ᚠ ᚦ idᚹ s4ᚺ actorᚹ culpritᚺ doᚹ takeᚺ itemᚹ itemᚹsample_erb7ᚺ
afterᚹ s3 ᚱ
ᚠ ᚦ idᚹ s5ᚺ actorᚹ culpritᚺ doᚹ hide_itemᚺ itemᚹ
itemᚹsample_erb7ᚺ
to_one_ofᚹ ᚲ ᚦ containerᚹ contᚹculprit_lockerᚺ weightᚹ 3 ᚱᚺ ᚦ
containerᚹ contᚹplant_ductᚺ weightᚹ 1 ᚱ ᚷ ᚱ
ᚠ ᚦ idᚹ s6ᚺ actorᚹ witness_partialᚺ doᚹ moveᚺ toᚹ locᚹcorridor_aᚺ
window_overlapsᚹ s3 ᚱ
evidenceᚹ
ᚠ ᚦ idᚹ e1ᚺ from_stepᚹ s3ᚺ kindᚹ door_logᚺ implicatesᚹ culpritᚺ
strengthᚹ 0.6ᚺ requires_accessᚹ systems ᚱ
ᚠ ᚦ idᚹ e2ᚺ from_stepᚹ s2ᚺ implicatesᚹ accompliceᚺ strengthᚹ 0.5ᚺ
by_doᚹ ᚦ camera_toggleᚹ ᚦ kindᚹ terminal_logᚺ requires_accessᚹ
systems ᚱᚺ
jury_rig_cameraᚹ ᚦ kindᚹ item_traceᚺ item_propertyᚹ ᚦ
keyᚹ tool_marksᚺ valueᚹ accomplice ᚱᚺ
locationᚹ locᚹcold_store ᚱ ᚱ ᚱ
ᚠ ᚦ idᚹ e3ᚺ from_stepᚹ s4ᚺ kindᚹ item_traceᚺ item_propertyᚹ ᚦ keyᚹ
glove_fibresᚺ valueᚹ culprit ᚱᚺ
implicatesᚹ culpritᚺ strengthᚹ 0.5ᚺ locationᚹ locᚹcold_store ᚱ
ᚠ ᚦ idᚹ e4ᚺ from_stepᚹ s6ᚺ kindᚹ witnessᚺ implicatesᚹ culpritᚺ
strengthᚹ 0.4ᚺ holderᚹ witness_partial ᚱ
ᚠ ᚦ idᚹ e5ᚺ from_stepᚹ s3ᚺ at_locationᚹ locᚹcorridor_aᚺ kindᚹ
recordingᚺ cameraᚹ camᚹ03ᚺ
implicatesᚹ culpritᚺ strengthᚹ 0.5ᚺ requires_accessᚹ systems ᚱ
# the hop of s3 through the corridor
red_herringsᚹ
ᚠ ᚦ kindᚹ planted_traceᚺ implicatesᚹ false_suspectᚺ strengthᚹ
0.5ᚺ locationᚹ locᚹcold_store ᚱ
```
Step `do` values are action def ids. Every `do_one_of` is resolved
before the script runsᚺ against the startᚠofᚠnight stateᚹ it picks
the first def the assigned actor could legally use (from the right
room). `unless_do` and `only_if_do` name a step and a defᚺ so an
earlier step can depend on a later step's pickᚺ and `by_do` gives an
evidence node's fields per picked def. `after` takes one step id or
a list (skipped steps count as done). A `move` to a room that is not
adjacent expands into one `move` per hop along the shortest path the
actor can openᚺ one tick each; `at_location` on an evidence node
picks out one hop. `slot_requires` uses the same check nodes as
action preconditions (docs/04 §5.0) and is applied when roles are
assignedᚹ the culprit slot is filled first (it draws a motive
secret)ᚺ slots with requirements after secrets are dealt
(`has_admin` reads them)ᚺ then the rest. The generator executes each
step with the normal executors at its chosen time. Night truth is
therefore produced by the same rules as playᚺ and perception of
night events uses those same rules too. Slot names (`culprit`ᚺ …)
and `contᚹculprit_locker` are resolved to the assigned characters'
ids.
With e1–e5 the two disjoint paths are ᚦe3ᚺ e5ᚱ (1.0ᚺ no NPC needed)
and ᚦe1ᚺ e4ᚱ (1.0ᚺ needs the witness)ᚺ and no single node reaches
0.7.
With e1–e5 the two disjoint paths are ᚦe3ᚺ e5ᚱ (1.0ᚺ no NPC needed)
and ᚦe1ᚺ e4ᚱ (1.0ᚺ needs the witness)ᚺ and no single node reaches
0.7.
**Player interlock**ᚹ whoever holds Sᚠerased (the secret tagged
`erased_footage`) gets an `ErasedWindow` of
`generator.erased_window_min` (40) minutes ending
`generator.erased_overlap_min` (10–30) minutes into the incident
window. Its camera is one no recording node usesᚺ preferring the
scene's own camera. It never covers a camera an evidence node
depends onᚺ so it adds suspicion without removing the player's
noᚠcooperation path. The window is `logged` unless the holder also
has an admin secretᚺ and the holder learns their own `erased` fact.
If the holder is the playerᚺ they are genuinely suspiciousᚺ know
they are innocent of the theftᚺ and hold the reason they can't
explain.
## 6. Anomaly modules
All modules implementᚹ
```python
class AnomalyModule(Protocol)ᚹ
idᚹ Literalᚲᛒsyntheticᛒᚺ ᛒsampleᛒᚺ ᛒsignalᛒᚷ
def setup(selfᚺ builderᚹ TruthBuilderᚺ rngᚹ Generator) ᚠ> None
def tick(selfᚺ ctxᚹ RuleContextᚺ truthᚹ AnomalyTruth) ᚠ>
listᚲEventᚷ
def debrief_section(selfᚺ truthᚹ TruthView) ᚠ> DebriefSection
```
A module's extra actionsᚺ inference rules and deck cards are
**content files** under `content/anomalies/<id>/`ᚺ not Python
methods. `anomaly.yaml` holds the module's ability grantsᚺ item
propertiesᚺ forced secretsᚺ signal schedule and intrusion line.
`tick` runs right after each tick's clock eventᚺ only for the run's
moduleᚺ and its events are committed with normal perception. Its
tell events use action defs with `whoᚹ system`ᚺ which are never
offered to anyone. `TruthBuilder` is the generator's mutable draft
of the initial `RunState`. Its methods are `add_actor_secret`ᚺ
`add_item`ᚺ `add_fact`ᚺ `add_night_event`ᚺ `set_relationship` and
`set_objective`ᚺ and it validates referential integrity on `build()
ᚠ> RunState`. Module classes are registered by id in `scenario/
anomalies/__init__.py` with `@register_anomaly`.
### 6.1 `synthetic`ᚹ ᛒIs everyone human?ᛒ
ᚠ **Truth**ᚹ P(one synthetic exists) = `anomaly.synthetic_p` (0.75).
If yesᚺ pick a nonᚠplayer character; aware with
`anomaly.synthetic_aware_p` (0.5). Unaware synthetics hold
`Belief(selfᚺ not is_synthetic(self)) = 1.0`ᚺ and their secret and
directive are `self_awareᚹ false` (§3). Their own context says they
are humanᚺ and they act on it. If they learn the truth (a scan
result they believe)ᚺ a `secret_assigned` change sets `self_awareᚹ
true`.
ᚠ **Evidence**ᚹ `medical_scan` result anomalies (needs medbay +
medical skill; Brandt is the natural gatekeeperᚺ and he may lie
about results); a coldᚠtolerance anomaly in the outdoor log (no
frostbite entry after 40 min at the mast; frostbite rule in docs/02
§1.2); a mealᚠlog inconsistency; a serialᚠstamped component in
quarters (only if aware).
ᚠ **Evidence**ᚹ `medical_scan` result anomalies (needs medbay +
medical skill; Brandt is the natural gatekeeperᚺ and he may lie
about results); a coldᚠtolerance anomaly in the outdoor log (no
frostbite entry after 40 min at the mast; frostbite rule in docs/02
§1.2); a mealᚠlog inconsistency; a serialᚠstamped component in
quarters (only if aware).
ᚠ **Directive** (if aware or IᚠDIRECTIVE)ᚹ a hidden core objective
from HTAS (e.g.ᚺ `deliver_sample_to_HQ`) that overrides personal
objectives when triggered.
ᚠ **Paranoia**ᚹ any character can come to *believe* anyone is
syntheticᚺ and accusations can target humans. If no synthetic
existsᚺ the debrief says soᚺ and that is a valid and great outcome.
ᚠ Extra actionsᚹ `medical_scan`ᚺ `test_reaction` (social probe in
conversationᚺ mapped from speech acts).
ᚠ **Tells**ᚹ on the first tick of a brownoutᚺ every recording
camera in the synthetic's room logs a `feed_glitch`. A
`medical_scan` of the holder of a `synthetic`ᚠtagged secret reads
`anomalous`.
### 6.2 `sample`ᚹ ᛒWhat is ERBᚠ7 doing to us?ᛒ
ᚠ **Truth**ᚹ ERBᚠ7 emits a lowᚠlevel effect. Exposure starts at
level 1 for Sᚠexposed. The sample is safe while it carries the item
property `casedᚹ true`; taking it out of `itemᚹerb7_case` (IᚠPAIR
splits them) removes the property. Anyone holding the uncased sample
at the end of a tick gains level 1 if they are at 0. An exposed
actor who ends a tick in the same room as the uncased sample adds a
tick's minutes to `Actor.exposure_minutes`ᚺ and each
`anomaly.exposure_room_min` (120) accumulated becomes one level (the
counter resets)ᚺ up to `anomaly.exposure_max_level` (3). Both fields
are written by `actor_exposure`.
ᚠ **Mechanics**ᚹ each level deterministically adds
`anomaly.exposure_volatility` (+0.1) to volatility and
`anomaly.exposure_empathy` (−0.1) to empathy. Each level also adds
`anomaly.sample_pull` (0.15) to the utility of options whose params
include ERBᚠ7 or its location. An intrusive line is added to their
persona context (ᛒYou feel a strong pull to keep ERBᚠ7 closeᛒ). At
`anomaly.impaired_at_level` (2) the actor is `impaired` (docs/04
§12). The LLM plays it. The simulation decides it.
ᚠ **Evidence**ᚹ blood work (`medical_scan`)ᚺ behaviour changes
(observable)ᚺ freezer telemetry showing heat outputᚺ Okafor's
research notes.
ᚠ Escalation via event deckᚹ at exposure ≥ 2 a character may get the
`obsessed_with(item)` situational objective (listed in `content/
objectives/situational.yaml`ᚺ docs/04 §15).
ᚠ `sense_sample` (docs/04 §4.2) records its cooldown in
`AbilityState.ready_t`.
ᚠ **Prototype shape**ᚹ the separate case item does not exist yetᚺ
so the sample counts as loose when the `cased` item is held by no
container (Qᚠ25). Gaining a level is a visible `exposure_signs`
event. The pull is a `names_entity` utility term on options naming
the sample or its believed holderᚺ and the intrusive line comes from
`anomaly.yaml` `intrusion`.
### 6.3 `signal`ᚹ ᛒSomeone is out there.ᛒ
ᚠ **Truth**ᚹ a recurring transmission on a station frequency. Origin
variant (fixed at setup)ᚹ `hoax` (a crew member broadcasting from
the mast hutᚺ for a motive)ᚺ `buyer` (an extraction team
coordinating with the culprit; content is coded)ᚺ or `unexplained`
(no inᚠworld source; the simulation treats it as an environmental
event with fixed content). **Unexplained** is the only place the
game keeps an unresolved mysteryᚺ and it is honest about that in the
debrief (ᛒOriginᚹ UNDETERMINEDᛒ).
ᚠ **Player hook**ᚹ as comms officerᚺ only the player can tune the
receiver from the hub. NPCs hear it only if told or if they are at a
radio. The player can **choose what to tell people**ᚺ which is a
strong lever for playerᚠoriginated rumours.
ᚠ **Evidence**ᚹ signal timestamps vs who was at the mast hut (door
log + outdoor log)ᚺ transcript fragmentsᚺ directionᚠfinding
(technical skill).
ᚠ **Prototype shape**ᚹ `anomaly.yaml` `signal` lists the frequency
labelᚺ the ability that lets someone hear it (`heard_withᚹ
signal_ear`) and timed transmissions with one line per origin. Each
becomes a `SignalReceived` change in `World.signal_log` with
`heard_by`ᚺ and the player's `signal_log` slice shows the ones they
heard. The lines are fixed contentᚺ not flavourᚠpass text (Qᚠ26).
## 7. Validator (reject and reᚠroll if any fail)
**Coherence**
ᚠ Every truth event's actor had accessᚺ location adjacency and time
feasibility.
ᚠ No character is in two places at once; all items have exactly one
holder at every time.
ᚠ Secrets reference existing entities; interlocking secrets are
symmetric where required (affairs).
**Solvability** (the run must be *fair*). The validator works on the
artifacts the night run actually producedᚺ not on the template's
promises. A node counts only if its log line exists and is not
erasedᚺ its trace property is on an itemᚺ its recording exists
outside every `ErasedWindow`ᚺ or its witness actually has the
knowledge entry.
ᚠ An evidence node is **reachable** by the player if one of these
holdsᚹ
ᚠ its `location` is reachable from `locᚹcontrol` by BFS over doors
the player's starting access opens;
ᚠ its `requires_access` is in the player's access (logsᚺ
recordings);
ᚠ its `holder` is an NPC (witness). This path needs NPC
cooperation.
ᚠ A recording node also needs at least
`validator.min_review_window_min` (60) between 06ᚹ00 and the moment
its reel is overwritten (`rules.recording_retention_min` after the
reel endsᚺ docs/02 §2.2).
ᚠ A **path** is a set of reachable nodes implicating the culprit
whose `strength` values sum to at least `validator.path_strength`
(1.0).
ᚠ There must be **two disjoint paths**. At least one must use no
`holder` nodesᚺ so it needs no NPC cooperation. Find them by exact
searchᚹ try every subset of the culprit nodes (there are at most
about a dozen) and accept the first pair of disjoint subsets that
meets the rules. Do not use a greedy splitᚺ because it rejects
solvable runs.
ᚠ No single node has a strength of `validator.max_single_node`
(0.7) or moreᚺ so one log read cannot solve the run.
ᚠ At least one red herring implicates the `false_suspect`.
ᚠ **Convictable.** Finding the truth must be able to win a vote.
Take the noᚠcooperation path and the NPCs who are neither culprit
nor accomplice. For eachᚺ give it knowledge of that path's evidence
as `present_evidence` would (the presenter's `is_in` facts about a
presented item are shared tooᚺ and `public` item properties such as
`keycard_of` are known to everyone from the start)ᚺ run the real
inference rules (docs/02 §2.3) on itᚺ apply the belief formula
(docs/02 §2.4) to the player's accompanying accusation at starting
relationshipsᚺ with the S4 cap lifted (the player holds the
evidence)ᚺ and then the vote formula (docs/04 §7.2) for a `guilty`
nomination of the culprit. An evidence kind with no inference rule
fails this checkᚺ so a content gap shows up here and not in play.
The yes votes must reach the pass threshold of half the voting crew.
Otherwiseᚺ no matter how well the player investigatesᚺ the room
cannot be convinced.
**Interest**
ᚠ ≥ 3 objective conflicts (pairs whose core objectives can't both
succeed).
ᚠ ≥ 1 character with motive *and* means to target the player.
ᚠ ≥ 1 preᚠexisting hidden relationship that matters for the
incident. The prototype rejects a draft with no hidden attachment
(`lover` or `crush`) instead of forcing one onto a pair (Qᚠ22).
ᚠ Everyoneᚺ the player includedᚺ has a reason to want a seat or a
reason to stay.
ᚠ The aircraftᚠseat constraint creates competition (7 peopleᚺ 6
seats) unless someone's objective is to stay.
The validator output (pathsᚺ conflicts) is stored for the debrief
and evals (ᛒWas the culprit discoverable? Yes — via door log +
freezer residueᛒ).
An **objective conflict** is a pair of core objectives where the
generator's static table `content/objectives/conflicts.yaml` lists
the two templates as incompatibleᚺ for example `escape_with_sample`
against `ensure_sample_destroyed`. No solver is needed.
## 8. Content files
Every file is validated by the named model in `content_schemas/` at
boot and in CI.
| Path | Model | Contents |
|ᚠᚠᚠ|ᚠᚠᚠ|ᚠᚠᚠ|
| `content/tuning.yaml` | `Tuning` | All balance numbers (docs/09
§10) |
| `content/tuning.yaml` | `Tuning` | All balance numbers (docs/09
§10) |
| `content/predicates.yaml` | `PredicateDef` | Vocabulary with
subject and object kinds |
| `content/item_properties.yaml` | `ItemPropertyDef` | Allowed item
property keys; `public` properties are known to every actor from the
startᚺ `analysis_only` ones show only to `analyse_sample` |
| `content/inference_rules.yaml` | `InferenceRule` | docs/02 §2.3 |
| `content/relationship_rules.yaml` | `RelationshipRule` | Event
type → relationship deltas |
| `content/reactive_rules.yaml` | `ReactiveRule` | docs/03 §2 |
| `content/memory_templates.yaml` | `MemoryTemplate` | Event type →
oneᚠline memory text |
| `content/actions/*.yaml` | `ActionDef` | docs/04 §5.0 |
| `content/abilities.yaml` | `AbilityDef` | Ability idᚺ card textᚺ
the action def it unlocksᚺ uses |
| `content/characters/*.yaml` | `ActorTemplate` | docs/03 §10 |
| `content/roles/*.yaml` | `RoleDef` | Incident slotᚺ granted
abilitiesᚺ knowledge |
| `content/secrets/*.yaml` | `SecretDef` | §4.2ᚺ tags (`crime` marks
secrets never revealed on trust alone; `erased_footage` marks
Sᚠerased for the interlock)ᚺ `on_reveal` abilityᚺ proof item kindsᚺ
`keywords` (regexes for the talker's secret guardᚺ docs/03 §6.3)ᚺ
`cover_extra`ᚺ `module` (dealt from the pool only in that module)ᚺ
`requires` (a check group on the holder)ᚺ `partner` (`mutual` →
`lover` both waysᚺ `one_way` → `crush`). `player_eligible` means the
player may hold it too |
| `content/debrief/templates.yaml` | `DebriefTemplate` | docs/06 §Bᚺ
the template fallback for thread prose |
| `content/objectives/*.yaml` | `ObjectiveDef` | docs/04 §15ᚺ plus
`conflicts.yaml` and `situational.yaml` |
| `content/prompts/*.yaml` | `PromptTemplate` | docs/03 §9.1 |
| `content/storyteller/acts.yaml` | `ActTarget` | docs/06 §A5 |
| `content/storyteller/situational_for_player.yaml`ᚺ
`situational_for_npc.yaml` | `StorytellerTemplate` | docs/06 S10 |
| `content/storyteller/opportunities.yaml` | `DeckCard` (with
`audienceᚹ player`) | docs/06 §A3 |
| `content/scenarios/erebus/locations.yaml` | `LocationDef`ᚺ
`DoorDef`ᚺ `CameraDef`ᚺ `ContainerDef` | docs/01 §5 as data |
| `content/scenarios/erebus/items.yaml` | `ItemDef` | Starting
itemsᚺ holdersᚺ tagsᚺ `carried_look` (what a feed shows when
someone carries itᚺ docs/08 §8) |
| `content/scenarios/erebus/incidents/*.yaml` | `IncidentTemplate` |
§5 formatᚺ plus `requires_secretᚹ ᚦslotᚹ ᚲsecret idsᚷᚱ` |
| `content/scenarios/erebus/deck.yaml` | `DeckCard` | docs/06 §A3 |
| `content/scenarios/erebus/radio.yaml` | `RadioScript` | Condition
node + lines (Pᚠ16) |
| `content/scenarios/erebus/log_text.yaml` | `LogTextTemplate` |
`text_key` → display string with `ᚦactorᚱ` / `ᚦlocationᚱ` fields;
`alert_<def id>` and `alert_<warning kind>` keys give alert text
(docs/08 §7) |
| `content/anomalies/<id>/anomaly.yaml` | `AnomalyDef` | Grantsᚺ
item propertiesᚺ forced secretsᚺ `signal` scheduleᚺ `intrusion`
line (§6) |
| `content/anomalies/<id>/actions/*.yaml` | `ActionDef` |
Moduleᚠonly actionsᚺ including `whoᚹ system` tell events |
| `content/anomalies/<id>/actions/*.yaml` | `ActionDef` |
Moduleᚠonly actionsᚺ including `whoᚹ system` tell events |
