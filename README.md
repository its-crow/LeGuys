# Le Guys

Le Guys is a GTA VI endurance racing mod for LMB and LarpCity.

## Goals

- Provide one Windows GUI for install, update, uninstall, and configuration.
- Detect supported LMB and LarpCity installations and let players choose a target.
- Preview file changes and request confirmation before writing to a game folder.
- Keep backups and support clean rollback/uninstall.
- Ship the race mod without redistributing game files or runtime files.
- Start with a small playable race prototype, then add checkpoints, classes, vehicle wear, pit stops, and NPC racers.

## Installer experience

1. Detect supported game/runtime folders and show the runtime/version found.
2. Let the player select LMB or LarpCity and browse to a folder when detection misses.
3. Check compatibility and required mod loader/runtime.
4. Show the planned files and backup location before installation.
5. Install or update Le Guys, then report success or a clear recovery path.
6. Offer settings for the mod and a repair/uninstall option.

## Compatibility

LMB and LarpCity are separate supported targets. Their runtime versions and mod-loading paths must be checked independently. Do not assume a plugin built for one target works in the other.

## First milestone

Confirm a minimal Le Guys plugin can load in each target, then implement a start point, countdown, checkpoints, and a finish time. The installer should support both targets from the first release.
