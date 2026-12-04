"""Filters that inference rules apply after their premises match (docs/02 §2.3).

An inference rule matches premises such as "I saw ?a holding ?item", then runs filters that either
reject the match or bind more variables, for example looking up whose keycard `?item` is. Filters
read only the reasoning actor's `KnownWorld` (what that actor has perceived), never the true world
state, so a character can only reason from what it could know.

Every filter takes the filter spec from the rule, the variable bindings so far (`?name` to entity id)
and a `FilterContext`, and returns a list of extended bindings: empty to reject the match, one entry
to accept it, or several when a lookup has several answers.
"""

from collections.abc import Callable

from pydantic import BaseModel

from hidden_agenda.content_schemas.models import FilterSpec
from hidden_agenda.core.models import KnownWorld, Proposition
from hidden_agenda.epistemics.claims import times_overlap


class FilterContext(BaseModel):
    """What a filter may read besides the bindings.

    `implicating_keys` are the item property keys (such as glove fibres) that point at the actor
    they name. `premises` are the propositions the rule matched.
    """

    known: KnownWorld
    implicating_keys: list[str]
    premises: list[Proposition]


FilterFn = Callable[[FilterSpec, dict[str, str], FilterContext], list[dict[str, str]]]
FILTERS: dict[str, FilterFn] = {}


def register_filter(name: str) -> Callable[[FilterFn], FilterFn]:
    """Returns a decorator that registers an inference filter under the name content files use."""

    def decorate(filter_fn: FilterFn) -> FilterFn:
        FILTERS[name] = filter_fn
        return filter_fn

    return decorate


def bind(bindings: dict[str, str], variable: str | None, value: str) -> list[dict[str, str]]:
    """Binds a variable to a value, or checks the value against the variable's existing binding.

    Args:
        bindings: The variable values so far.
        variable: The `?name` to bind; None means the filter binds nothing and the match passes.
        value: The entity id to bind.

    Returns:
        A one-element list with the extended bindings, or an empty list if the variable is already
        bound to a different value.
    """
    if variable is None:
        return [bindings]
    if bindings.get(variable, value) != value:
        return []
    return [{**bindings, variable: value}]


def premises_overlap_window(ctx: FilterContext) -> bool:
    """Returns whether any matched premise's time overlaps the incident window announced at the briefing."""
    incident = ctx.known.incident
    if incident is None:
        return False
    return any(
        times_overlap(premise.t_from, premise.t_to, incident.window_from, incident.window_to)
        for premise in ctx.premises
    )


@register_filter("item_kind")
def filter_item_kind(
    spec: FilterSpec, bindings: dict[str, str], ctx: FilterContext
) -> list[dict[str, str]]:
    """Passes when the actor knows the item's kind and it is one of those listed in `in`."""
    item = bindings.get(spec.item or "")
    kind = ctx.known.item_kinds.get(item or "")
    return [bindings] if kind is not None and kind in (spec.in_ or []) else []


@register_filter("keycard_owner")
def filter_keycard_owner(
    spec: FilterSpec, bindings: dict[str, str], ctx: FilterContext
) -> list[dict[str, str]]:
    """Binds the keycard's owner, read from a `keycard_of` property the actor has seen on the item."""
    item = bindings.get(spec.item or "", "")
    owners = [
        prop.value for prop in ctx.known.item_properties.get(item, []) if prop.key == "keycard_of"
    ]
    return [extended for owner in owners for extended in bind(bindings, spec.bind, owner)]


@register_filter("incident_item")
def filter_incident_item(
    spec: FilterSpec, bindings: dict[str, str], ctx: FilterContext
) -> list[dict[str, str]]:
    """Binds the incident id when the item is the publicly announced missing item."""
    incident = ctx.known.incident
    if incident is None or bindings.get(spec.item or "") != incident.item:
        return []
    return bind(bindings, spec.bind, incident.id)


@register_filter("implicating_property")
def filter_implicating_property(
    spec: FilterSpec, bindings: dict[str, str], ctx: FilterContext
) -> list[dict[str, str]]:
    """Binds each actor named by an implicating property (such as a bloodstain) seen on the item."""
    item = bindings.get(spec.item or "", "")
    values = sorted(
        {
            prop.value
            for prop in ctx.known.item_properties.get(item, [])
            if prop.key in ctx.implicating_keys
        }
    )
    return [extended for value in values for extended in bind(bindings, spec.bind, value)]


@register_filter("incident_scene_item")
def filter_incident_scene_item(
    spec: FilterSpec, bindings: dict[str, str], ctx: FilterContext
) -> list[dict[str, str]]:
    """Binds the incident id when the item was last seen at the incident scene, loose or in a container there."""
    incident = ctx.known.incident
    holder = ctx.known.item_holders.get(bindings.get(spec.item or "", ""), "")
    location = ctx.known.container_locations.get(holder, holder)
    if incident is None or location != incident.scene:
        return []
    return bind(bindings, spec.bind, incident.id)


@register_filter("incident_scene")
def filter_incident_scene(
    spec: FilterSpec, bindings: dict[str, str], ctx: FilterContext
) -> list[dict[str, str]]:
    """Binds the incident id when the location is the incident scene.

    With `overlaps_window`, a matched premise must also fall inside the incident window.
    """
    incident = ctx.known.incident
    if incident is None or bindings.get(spec.location or "") != incident.scene:
        return []
    if spec.overlaps_window and not premises_overlap_window(ctx):
        return []
    return bind(bindings, spec.bind, incident.id)


@register_filter("incident_window")
def filter_incident_window(
    spec: FilterSpec, bindings: dict[str, str], ctx: FilterContext
) -> list[dict[str, str]]:
    """Binds the incident id when a matched premise's time overlaps the incident window."""
    incident = ctx.known.incident
    if incident is None or not premises_overlap_window(ctx):
        return []
    return bind(bindings, spec.bind, incident.id)
