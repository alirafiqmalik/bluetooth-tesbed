# Toolchain pinning: tamarin-prover installed permanently, not left in session scratch

`tamarin-prover` had only ever been installed into an ephemeral per-session scratch directory
this research relied on (prebuilt binary, downloaded from the official GitHub release, since no
package-manager build was available). The design's `toolchain.lock` concept (§12) requires a
real, reproducible pinned tool, not something that vanishes at the end of a session.

Decided: install `tamarin-prover` 1.12.0 and `tamarin-troop.py` permanently to `~/.local/bin/`
(matching where `maude` 3.3.1 already lives, installed by an earlier build step). Verified the
existing model still parses/translates/closes cleanly from this permanent location. This
machine's toolchain pin, recorded for `research_bot/toolchain.lock`:

- `tamarin-prover` 1.12.0 (prebuilt Linux binary, official GitHub release)
- `maude` 3.3.1
- `tamarin-troop.py` (from the tamarin-prover GitHub repo, `etc/tamarin-troop.py`)
- `proverif` 2.05 (system package) — known incompatible with this model's generated ProVerif
  translation (see model header); retained for future models that don't hit the same issue
- `dbus-next` >=0.2.3 (Python venv at repo root `.venv/`) — the harness's D-Bus dependency
