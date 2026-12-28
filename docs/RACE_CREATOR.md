# Le Guys Race Creator

## Product direction

Le Guys is a race creation and event-running system for GTA VI. The Le Mans road endurance event is one authored race in the system, alongside point-to-point races, short circuits, multi-lap races, and long-haul rally stages. Players can create and test routes before hosting or running them.

## Authoring workflow

1. **Create race:** choose New Race, enter a name, choose discipline (road, circuit, rally), and choose point-to-point or laps.
2. **Mark start:** park at the desired start line and choose Mark Start. Record its coordinates and heading.
3. **Mark checkpoints:** drive the planned course and choose Add Checkpoint at each route gate. Reorder or delete a checkpoint from the editor.
4. **Mark finish:** choose Mark Finish at the desired line. For circuit races, use the marked start/finish line as the lap line and set lap count.
5. **Save and test:** save a named race, show the route summary and estimated distance, then launch a local test run. Test mode displays the next checkpoint and records finish time without charging an entry fee or changing championship standings.
6. **Edit later:** reopen a saved race to rename it, adjust checkpoint positions, change laps, class eligibility, race rules, or route dressing.

Marking should be an explicit menu action; pressing a global hotkey at random should not silently mutate a saved course. Provide undo-last-point and discard-unsaved-edits controls.

## Race definition data

Each race definition should be portable JSON with a versioned schema:

- `id`, `name`, `discipline`, `format`, `laps`, `class_rules`
- `start` and `finish` coordinates plus heading and capture radius
- ordered `checkpoints`, each with coordinates, capture radius, surface tag, and optional display name
- `traffic_policy`, `route_dressing`, `service_zones`, `entry_fee`, `purse`, and event rules
- metadata including created/updated versions and recorded route distance

The same race file should be readable by the in-game mod and desktop editor. Keep player standings and event history in separate save data so editing a route does not corrupt a championship.

## Race formats

- **Point-to-point:** one ordered checkpoint sequence, one finish, one timed run.
- **Circuit:** checkpoint sequence loops through a start/finish gate; complete the configured number of laps. Show current lap and total race position.
- **Rally:** one or more point-to-point stages with stage times, penalties, service zones, and cumulative results.
- **Endurance:** a long route or multi-lap circuit with fuel, tires, damage, intake wear, and optional pit stops. Le Mans is a special 20-driver championship finale using this format.

## Event runtime

When an authored race starts, the runtime should activate only that race's route and settings. It should clear ordinary traffic from the configured course, place event barricades, cones, police, emergency vehicles, marshals, and spectators, and clean up / restore normal traffic when the event completes, is cancelled, or fails. Traffic and props must be scoped to the event and removed safely.

A race should support practice/test mode first. Championship events later add entry fees, qualifying, AI competitors, payouts, and standings. The route editor and timing/checkpoint system must not depend on those tournament features.

## Suggested build order

1. **Race file model and editor state:** define the schema, unsaved changes, explicit start/checkpoint/finish capture, undo, save, and load.
2. **In-game race editor menu:** create/name routes, choose format, mark points, set lap count, inspect/reorder/delete points, and run a test.
3. **Race runner:** ordered checkpoint gates, start/finish behavior, lap counting, timer, wrong-way/missed-gate feedback, and results.
4. **Route visualization and external editor:** map/list view, route JSON import/export, editable checkpoint metadata, and backup/restore.
5. **Race-world presentation:** traffic control, barriers, police, emergency response, marshals, and spectators per saved race.
6. **Competition layer:** car classes, garage and BYOC, buy-ins, NPC entries, qualifying, circuit points, and persistence.
7. **Endurance and rally systems:** fuel, tires, damage, intake wear, service zones, and NPC strategy.
8. **Le Mans event:** qualify 40 drivers in four ten-car heats, advance five per heat, and seed the 20-car grid by qualifying time.

## Compatibility and installation

The installer remains a separate Windows GUI for install, update, repair, settings, and uninstall. It must detect LMB and LarpCity independently and validate the game build/runtime before installing. The in-game route authoring system must not modify base game files. All installed files are recorded in a manifest; uninstall removes only Le Guys-owned files and preserves changed files or unrelated mods.

Compatibility is verified by target runtime and exact game build, not by the word "repack". The first acceptance check is loading the route editor in the user's actual LMB and LarpCity setups. Do not claim either target is verified before an in-game test.
