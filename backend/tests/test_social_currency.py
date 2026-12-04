"""Tests the social currencies characters trade in: leverage, favours, demands and blackmail (docs/04 §6).

Leverage is proof of someone's secret, which can be spent to blackmail or expose them. A favour is owed after
a kept promise and can be called in. A demand is what a blackmailer or favour-caller asks for, and it becomes
a commitment the other side must keep.
"""

from hidden_agenda.api.project import demand_specs
from hidden_agenda.core.models import Commitment, Demand, PredicateNode, Proposition, Relationship
from hidden_agenda.epistemics.models import Belief, Claim, Fact, KnowledgeEntry
from hidden_agenda.runtime.cognition import TickPlan
from hidden_agenda.runtime.context import RunContext
from hidden_agenda.runtime.setup import new_run
from hidden_agenda.runtime.turn import run_proposal, step_tick
from hidden_agenda.sim.demands import demand_key, demand_menu
from hidden_agenda.sim.models import Favour, Leverage, Meeting, Nomination, SecretState
from hidden_agenda.sim.rules.validate import validate
from tests.builders import WorldBuilder, content, proposal

PLAYER = "char:player"
HALE = "char:hale"
OKAFOR = "char:okafor"
QUINLAN = "char:quinlan"
REYES = "char:reyes"
DEBT = "secret:debt"
KEYS = "item:snowcat_keys"


def in_mess(*actors: str) -> RunContext:
    """Starts a run at 10:00 with the given actors in the mess."""
    builder = WorldBuilder.start()
    for actor in actors:
        builder = builder.at(actor, "loc:mess")
    ctx = new_run(content(), builder.build(), 1)
    ctx.state.world.t = 600
    return ctx


def tick(ctx: RunContext) -> None:
    """Runs one tick in which no NPC proposes an action."""
    step_tick(ctx, None, TickPlan(proposals=[]))


def learn(ctx: RunContext, actor: str, prop: Proposition) -> None:
    """Adds a new fact and records that the actor was told it."""
    minds = ctx.state.minds
    fact_id = f"fact:test_{len(minds.facts)}"
    minds.facts[fact_id] = Fact(id=fact_id, prop=prop, created_by="scenario")
    minds.knowledge.setdefault(actor, []).append(
        KnowledgeEntry(fact_id=fact_id, channel="told", t=ctx.state.world.t)
    )


def debt_held_by(ctx: RunContext, holder: str) -> None:
    """Gives the debt secret to the holder."""
    ctx.state.world.secrets[DEBT] = SecretState(id=DEBT, holder=holder)


def leverage_card(ctx: RunContext, holder: str, about: str) -> str:
    """Gives the holder leverage over `about` through the debt secret and returns the leverage id."""
    ctx.state.world.leverage["lev:1"] = Leverage(
        id="lev:1", holder=holder, about=about, secret_id=DEBT, proof_ids=[]
    )
    return "lev:1"


def test_knowing_a_fact_that_proves_a_secret_gives_leverage() -> None:
    """Reyes knowing a fact that Hale has the debt secret gives Reyes leverage over Hale, with proof attached."""
    ctx = in_mess(REYES, HALE)
    debt_held_by(ctx, HALE)
    learn(ctx, REYES, Proposition(subject=HALE, predicate="has_secret", object=DEBT))

    tick(ctx)
    cards = list(ctx.state.world.leverage.values())

    assert [(leverage.holder, leverage.about, leverage.secret_id) for leverage in cards] == [
        (REYES, HALE, DEBT)
    ]
    assert cards[0].proof_ids


def test_a_rumour_gives_no_leverage() -> None:
    """Merely believing a claim about the secret, however strongly, gives no leverage."""
    ctx = in_mess(REYES, HALE)
    debt_held_by(ctx, HALE)
    prop = Proposition(subject=HALE, predicate="has_secret", object=DEBT)
    ctx.state.minds.claims["claim:rumour"] = Claim(id="claim:rumour", prop=prop, origin="inference")
    ctx.state.minds.beliefs[REYES] = {
        "claim:rumour": Belief(claim_id="claim:rumour", confidence=0.9, sources=[], t_updated=600)
    }

    tick(ctx)

    assert not ctx.state.world.leverage


def test_a_kept_promise_earns_a_favour() -> None:
    """Reyes keeping a promise to hand Hale the keys marks it kept, and Hale owes Reyes a favour."""
    ctx = in_mess(REYES, HALE)
    ctx.state.world.items[KEYS].holder = REYES
    term = PredicateNode(pred="holds", actor=HALE, item=KEYS)
    ctx.state.world.commitments["commit:1"] = Commitment(
        id="commit:1", debtor=REYES, creditor=HALE, kind="promise", mode="achieve",
        terms=[term], after_t=600, deadline_t=720, status="open",
    )  # fmt: skip

    run_proposal(ctx, proposal(REYES, "give", item=KEYS, target=HALE))
    tick(ctx)
    favours = list(ctx.state.world.favours.values())

    assert ctx.state.world.commitments["commit:1"].status == "kept"
    assert [(favour.creditor, favour.debtor) for favour in favours] == [(REYES, HALE)]


def test_the_demand_menu_fits_only_targets_who_can_meet_it() -> None:
    """Both demands are on the menu, but blackmailing Hale is valid only for one Hale can meet (giving the keys)."""
    ctx = in_mess(REYES, HALE, QUINLAN)
    ctx.state.world.items[KEYS].holder = HALE
    give = Demand(kind="give_item", item=KEYS)
    back = Demand(kind="back_successor", target=REYES)
    debt_held_by(ctx, HALE)
    leverage_id = leverage_card(ctx, REYES, HALE)

    menu = {demand_key(demand) for demand in demand_menu(ctx.state.world, REYES, None)}
    give_hale = validate(
        ctx.rules(), proposal(REYES, "blackmail", target=HALE, leverage=leverage_id, demand=give)
    )
    back_hale = validate(
        ctx.rules(), proposal(REYES, "blackmail", target=HALE, leverage=leverage_id, demand=back)
    )

    assert {demand_key(give), demand_key(back)} <= menu
    assert give_hale.ok
    assert not back_hale.ok


def test_a_frightened_npc_gives_in_to_blackmail_and_owes_the_demand() -> None:
    """Hale, afraid of Reyes, gives in and owes the demand as a threat commitment, which handing over the keys keeps."""
    ctx = in_mess(REYES, HALE)
    ctx.state.world.items[KEYS].holder = HALE
    debt_held_by(ctx, HALE)
    leverage_id = leverage_card(ctx, REYES, HALE)
    ctx.state.minds.relationships.setdefault(HALE, {})[REYES] = Relationship(fear=0.8)

    blackmail = proposal(
        REYES,
        "blackmail",
        target=HALE,
        leverage=leverage_id,
        demand=Demand(kind="give_item", item=KEYS),
    )
    events = run_proposal(ctx, blackmail)
    owed = list(ctx.state.world.commitments.values())
    run_proposal(ctx, proposal(HALE, "give", item=KEYS, target=REYES))
    tick(ctx)

    assert events[0].outcome == "success"
    assert [(owing.debtor, owing.creditor, owing.kind) for owing in owed] == [
        (HALE, REYES, "threat")
    ]
    assert ctx.state.world.commitments[owed[0].id].status == "kept"


def test_a_vindictive_npc_with_no_fear_refuses_blackmail() -> None:
    """Okafor, vindictive and unafraid of Reyes, refuses the blackmail and owes nothing."""
    ctx = in_mess(REYES, OKAFOR)
    ctx.state.world.items[KEYS].holder = OKAFOR
    ctx.state.world.secrets[DEBT] = SecretState(id=DEBT, holder=OKAFOR)
    leverage_id = leverage_card(ctx, REYES, OKAFOR)

    blackmail = proposal(
        REYES,
        "blackmail",
        target=OKAFOR,
        leverage=leverage_id,
        demand=Demand(kind="give_item", item=KEYS),
    )
    events = run_proposal(ctx, blackmail)

    assert events[0].outcome == "failure"
    assert not ctx.state.world.commitments


def test_blackmailing_the_player_warns_them_and_only_they_hear_it() -> None:
    """Blackmailing the player records a threat warning, is heard only by the player, and creates a commitment."""
    ctx = in_mess(REYES, PLAYER, HALE)
    ctx.state.world.items[KEYS].holder = PLAYER
    debt_held_by(ctx, PLAYER)
    leverage_id = leverage_card(ctx, REYES, PLAYER)

    blackmail = proposal(
        REYES,
        "blackmail",
        target=PLAYER,
        leverage=leverage_id,
        demand=Demand(kind="give_item", item=KEYS),
    )
    events = run_proposal(ctx, blackmail)
    heard = {perception.actor for perception in events[0].perceived_by}

    assert any(
        warning.attacker == REYES and warning.kind == "threat"
        for warning in ctx.state.world.warnings
    )
    assert PLAYER in heard and HALE not in heard
    assert ctx.state.world.commitments


def test_calling_in_a_favour_spends_it_and_needs_one() -> None:
    """Calling in a favour fails without one; with one, it is spent and the demand becomes a commitment that is kept."""
    ctx = in_mess(REYES, QUINLAN)
    call_in = proposal(
        REYES, "call_in_favour", target=QUINLAN, demand=Demand(kind="back_successor", target=REYES)
    )
    without = validate(ctx.rules(), call_in)
    ctx.state.world.favours["favour:1"] = Favour(id="favour:1", creditor=REYES, debtor=QUINLAN)

    events = run_proposal(ctx, call_in)
    commitment = next(iter(ctx.state.world.commitments.values()))
    run_proposal(ctx, proposal(QUINLAN, "back_successor", target=REYES))
    tick(ctx)

    assert not without.ok
    assert events[0].outcome == "success"
    assert ctx.state.world.favours["favour:1"].spent
    assert ctx.state.world.commitments[commitment.id].status == "kept"


def test_a_vote_demand_is_kept_by_the_vote_in_the_meeting() -> None:
    """A demand that Hale vote against suspecting Reyes is kept by Hale's no vote in a past meeting."""
    ctx = in_mess(REYES, HALE)
    world = ctx.state.world
    world.past_meetings = []
    term = PredicateNode(pred="voted", actor=HALE, target=REYES, charge="suspect", vote_yes=False)
    world.commitments["commit:1"] = Commitment(
        id="commit:1", debtor=HALE, creditor=REYES, kind="demand", mode="achieve",
        terms=[term], after_t=590, deadline_t=720, void_if_no_meeting=True, status="open",
    )  # fmt: skip
    nomination = Nomination(
        nominator=QUINLAN, nominee=REYES, charge="suspect", votes_no=[HALE], voted_t=600
    )
    world.past_meetings.append(
        Meeting(
            id="meeting:1",
            kind="called",
            caller=QUINLAN,
            location="loc:mess",
            opens_t=580,
            phase="ended",
            passed=[nomination],
        )
    )

    tick(ctx)

    assert world.commitments["commit:1"].status == "kept"


def test_the_player_picks_a_demand_from_grouped_specs() -> None:
    """Demand choices for the player are grouped by kind, with item options shown by display name where known."""
    values = [
        demand_key(Demand(kind="give_item", item=KEYS)),
        demand_key(Demand(kind="give_item", item="item:wrench")),
        demand_key(Demand(kind="back_successor", target=PLAYER)),
    ]

    specs = demand_specs(values, {KEYS: "Snowcat keys"})

    assert [spec.kind for spec in specs] == ["give_item", "back_successor"]
    assert [option.label for option in specs[0].fields[0].options] == [
        "Snowcat keys",
        "item:wrench",
    ]


def test_a_vote_demand_with_no_meeting_before_its_deadline_is_void() -> None:
    """A vote demand whose deadline passes with no meeting held becomes void."""
    ctx = in_mess(REYES, HALE)
    world = ctx.state.world
    term = PredicateNode(pred="voted", actor=HALE, target=REYES, charge="suspect", vote_yes=False)
    world.commitments["commit:1"] = Commitment(
        id="commit:1", debtor=HALE, creditor=REYES, kind="demand", mode="achieve",
        terms=[term], after_t=500, deadline_t=600, void_if_no_meeting=True, status="open",
    )  # fmt: skip

    tick(ctx)

    assert world.commitments["commit:1"].status == "void"
