"""The action rules: which actions an actor may take, whether a proposed action is legal, and what it does.

Every actor, NPC or player, proposes an action; `validate` checks it against the true world state and
`execute` turns it into events. `legal` lists the options an actor can see from what it knows, `checks`
holds the named preconditions action definitions refer to, and `effects` and `executors` produce the events.
"""
            
