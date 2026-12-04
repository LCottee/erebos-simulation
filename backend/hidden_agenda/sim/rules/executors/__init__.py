"""Executors for actions whose results depend on dice rolls or on other characters.

Importing this package imports every executor module, which adds each executor to `EXECUTORS`.
"""

from hidden_agenda.sim.rules.executors import (
    abilities,
    combat,
    command,
    detention,
    interface,
    logs,
    meeting,
    objects,
    search,
    social,
    talk,
    terminal,
)
from hidden_agenda.sim.rules.executors.base import EXECUTORS, register_executor

__all__ = [
    "EXECUTORS",
    "abilities",
    "combat",
    "command",
    "detention",
    "interface",
    "logs",
    "meeting",
    "objects",
    "register_executor",
    "search",
    "social",
    "talk",
    "terminal",
]
