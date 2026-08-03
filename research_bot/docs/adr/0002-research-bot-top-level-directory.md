# research_bot/ as a new top-level directory

The bot's orchestration code (model-planning agent, corpus, ModelPlan schemas, deterministic
test gateway, state machine, campaign store) has no existing home. Considered nesting it under
`code/` alongside `code/linux/`, `code/android/`, `code/mac/`, but `code/` already has an
established, narrower meaning in the root README: "Capture and decoding tools." The bot is an
orchestration/application layer, not a capture tool.

Decided: new top-level `research_bot/`, as a sibling of `model/`, `code/`, `specs/`. Keeps
`code/`'s existing meaning intact and gives the bot a home that matches what it actually is.
