# Heat mode (issue #3)

**Intent:** units that can heat (reported: a Comfort 600) should offer Heat in Home Assistant.

**Goals:** Heat is listed, shown and settable on units that report it.
**Non-goals:** other new modes, temperature range changes, a release, replying on the issue.
**Anti-goal:** a Heat button on a cool-only unit.

**Approaches**
- Read the mode list from `capabilities["mode"]["values"]` (picked): per-unit correct.
- Add Heat to the fixed list (rejected): shows on units that cannot heat.

**Design**
- Match capability names case-insensitively: cool, dry, fanonly, heat. Ignore others. Off is always listed.
- No mode list reported: keep Off, Cool, Dry, Fan only.
- `HEAT` maps to `HVACMode.HEAT` for both state and command.
- Tests cover units with and without heat.

**Constraint:** `HEAT` is an assumed name, not yet seen from real hardware. The reporter needs to confirm.
