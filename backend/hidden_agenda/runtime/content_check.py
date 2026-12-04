"""Checks at run start that the content files only name rule code that exists.

Content YAML refers to Python code by name: action checks, effects and executors, inference filters
and condition predicates. Each name must be registered in its code registry, otherwise the run would
fail later in the middle of play.
"""

from hidden_agenda.content_schemas.models import ContentBundle
from hidden_agenda.core.models import (
    AllNode,
    AnyNode,
    ConditionNode,
    CountNode,
    NotNode,
    PredicateNode,
)
from hidden_agenda.epistemics.conditions import PREDICATES
from hidden_agenda.epistemics.filters import FILTERS
from hidden_agenda.sim.rules.checks import CHECKS
from hidden_agenda.sim.rules.effects import EFFECTS
from hidden_agenda.sim.rules.executors import EXECUTORS


def registry_problems(bundle: ContentBundle) -> list[str]:
    """Returns one message per content reference to a name that no code registry defines; empty if all is well."""
    problems: list[str] = []
    for action in bundle.actions.values():
        problems += [
            f"{action.id}: unknown check {precondition.check}"
            for precondition in action.preconditions
            if precondition.check not in CHECKS
        ]
        problems += [
            f"{action.id}: unknown effect {effect.effect}"
            for effect in action.effects
            if effect.effect not in EFFECTS
        ]
        if action.executor is not None and action.executor not in EXECUTORS:
            problems.append(f"{action.id}: unknown executor {action.executor}")
    for card in bundle.deck.values():
        problems += [
            f"{card.id}: unknown effect {effect.effect}"
            for effect in card.effects
            if effect.effect not in EFFECTS
        ]
    for rule in bundle.inference_rules:
        problems += [
            f"{rule.id}: unknown filter {rule_filter.filter}"
            for rule_filter in rule.filters
            if rule_filter.filter not in FILTERS
        ]
        problems += [
            f"{rule.id}: unknown predicate {clause.pattern.predicate}"
            for clause in rule.when
            if clause.pattern.predicate not in bundle.predicates
        ]
    conditions = [
        *(objective.condition for objective in bundle.objectives.values()),
        *(
            objective.fail_if
            for objective in bundle.objectives.values()
            if objective.fail_if is not None
        ),
        *(target.condition for target in bundle.act_targets),
        *(template.condition for template in [*bundle.player_templates, *bundle.npc_templates]),
        *(card.requires for card in bundle.deck.values() if card.requires is not None),
    ]
    used = {pred for node in conditions for pred in predicate_names(node)}
    return problems + [
        f"condition predicate {name} has no implementation"
        for name in sorted(used - set(PREDICATES))
    ]


def predicate_names(node: ConditionNode) -> list[str]:
    """Returns every predicate name used in a condition tree, walking through all/any/count/not nodes."""
    match node:
        case PredicateNode():
            return [node.pred]
        case AllNode():
            children = node.all
        case AnyNode():
            children = node.any
        case CountNode():
            children = node.count
        case NotNode():
            children = [node.not_]
    return [name for child in children for name in predicate_names(child)]
