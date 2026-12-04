"""The registry of executors: functions that carry out actions too complex for an effect list.

Most actions are described entirely by their YAML effect list (see `sim.rules.effects`). An action
whose result depends on dice rolls or on other characters instead names an executor, which
returns finished events for the proposal.
"""

from collections.abc import Callable

from hidden_agenda.core.models import Proposal
from hidden_agenda.sim.models import Event, RuleContext
from hidden_agenda.sim.rules.common import Pending

ExecutorFn = Callable[[RuleContext, Proposal, Pending], list[Event]]
EXECUTORS: dict[str, ExecutorFn] = {}


def register_executor(name: str) -> Callable[[ExecutorFn], ExecutorFn]:
    """Returns a decorator that adds an executor to `EXECUTORS` under the name action definitions use."""

    def wrap(executor: ExecutorFn) -> ExecutorFn:
        EXECUTORS[name] = executor
        return executor

    return wrap
  
