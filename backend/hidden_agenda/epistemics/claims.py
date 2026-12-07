"""Compares propositions: whether two agree, contradict, or fit a pattern (docs/02 §2.1).

A proposition is one structured statement such as `was_at(char:reyes, loc:cold_store, 90..150)`:
a subject, a predicate from a closed vocabulary, an optional object and an optional time range in
game minutes. Facts (true history) and claims (things people say or conclude, possibly false) both
carry one, which is what lets the game compare what was said with what happened.
"""

from hidden_agenda.core.models import Proposition, PropositionPattern

VARIABLE_PREFIX = "?"


def times_overlap(a_from: int | None, a_to: int | None, b_from: int | None, b_to: int | None) -> bool:
    """Returns whether two time ranges (in game minutes) overlap. A missing bound matches anything."""
    if a_from is not None and b_to is not None and a_from >= b_to:
        return False
    return not (b_from is not None and a_to is not None and b_from >= a_to)


def props_match(first: Proposition, second: Proposition) -> bool:
    """Returns whether two propositions say the same thing about overlapping times."""
    return (
        first.subject == second.subject
        and first.predicate == second.predicate
        and first.object == second.object
        and first.negated == second.negated
        and times_overlap(first.t_from, first.t_to, second.t_from, second.t_to)
    )


def props_contradict(first: Proposition, second: Proposition) -> bool:
    """Returns whether two propositions cannot both be true.

    They contradict when they are the same statement except that one is negated, or when both place
    the same subject at different locations (`was_at`) at overlapping times.
    """
    if first.subject != second.subject or first.predicate != second.predicate:
        return False
    if first.predicate == "was_at" and (
        (first.t_from is None and first.t_to is None) or (second.t_from is None and second.t_to is None)
    ):
        return False
    if not times_overlap(first.t_from, first.t_to, second.t_from, second.t_to):
        return False
    if first.object == second.object:
        return first.negated != second.negated
    return first.predicate == "was_at" and not first.negated and not second.negated


def pattern_matches(pattern: PropositionPattern, prop: Proposition) -> bool:
    """Returns whether a proposition fits a pattern. Omitted subject, object or times match anything."""
    return (
        pattern.predicate == prop.predicate
        and pattern.negated == prop.negated
        and (pattern.subject is None or pattern.subject == prop.subject)
        and (pattern.object is None or pattern.object == prop.object)
        and times_overlap(pattern.t_from, pattern.t_to, prop.t_from, prop.t_to)
    )


def unify(pattern: PropositionPattern, prop: Proposition, bindings: dict[str, str]) -> dict[str, str] | None:
    """Matches a pattern that may contain variables (such as `?a`) against a proposition.

    A variable that is not yet bound takes the proposition's value; one already bound must equal it.
    Unlike `pattern_matches`, times are ignored.

    Args:
        pattern: One premise of an inference rule; its `subject` and `object` may be variables.
        prop: The proposition to match.
        bindings: Variable values fixed by earlier premises of the same rule, keyed by `?name`.

    Returns:
        A copy of the bindings extended with any new variables, or None if the proposition does not fit.
    """
    if pattern.predicate != prop.predicate or pattern.negated != prop.negated:
        return None
    result = dict(bindings)
    for wanted, actual in ((pattern.subject, prop.subject), (pattern.object, prop.object)):
        if wanted is None:
            continue
        if not wanted.startswith(VARIABLE_PREFIX):
            if wanted != actual:
                return None
            continue
        if actual is None or result.get(wanted, actual) != actual:
            return None
        result[wanted] = actual
    return result
