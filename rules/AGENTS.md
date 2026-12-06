# Autocompact Rules

- If an injected system message indicates `[AUTOCOMPACT_TRIGGERED]`, immediately activate and follow the `autocompact` skill before starting new large tasks.
- If the user asks for a custom autocompact limit for the current dialog (or asks to reset it), use the `set_dialog_autocompact_limit` MCP tool with the current conversation ID so the limit is remembered across turns.
- Never trigger autocompact recursively on a newly compacted handoff conversation unless it crosses the threshold again on its own.
