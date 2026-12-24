# Le Guys Circuit — Gameplay Design

## Core fantasy

Le Guys is a fictional, state-sanctioned Leonida road-racing circuit. Events feel organized and public: racers meet at an official paddock, qualify, receive a grid position, and race on a route prepared with barricades, cones, police vehicles, emergency crews, marshals, and fans behind safe barriers.

## Event flow

1. **Meet at the Port Gellhorn Raceway paddock.** Players arrive, park, inspect cars, review the event, pay the buy-in, and enter the session. The paddock is the social hub and the race staging area.
2. **Choose a class and car.** Support a supplied garage of roughly 30 curated vehicles and Bring Your Own Car. Class eligibility is based on the car and installed performance parts; each event advertises its permitted classes.
3. **Qualifying heats at Leonida Raceway.** Forty entrants are split into four heats of ten. Each heat is a race. The first five finishers in each heat qualify, producing a 20-driver Le Mans field. Record each qualifier’s heat time; the 20 best times across the four heats set the final starting order. Every entrant races once.
4. **Set the Le Mans grid.** Sort the 20 heat qualifiers by their qualifying heat times, fastest first. Save all four heat results and the final time-sorted grid so players can see who advanced and how each starting position was earned.
5. **Parade / transit to the course start.** After qualifying, racers follow an escorted route or event convoy to the highway start. The long course is not accidentally started while driving to the line.
6. **Grid and green flag.** Twenty vehicles line up in qualified order. The event starts only after the grid is ready and the countdown finishes.
7. **Race and pit stops.** Checkpoints confirm the course, display standings, and manage route segments. Players may pit for repair, fuel, and tire changes. NPC teams use the same pit rules.
8. **Finish, results, and championship points.** Show race order, times, penalties, pit time, and points. Persist circuit standings between events.

## The Le Guys Endurance Grand Prix

The season-ending event is the Le Mans-style endurance race across Leonida. The target field is 20 drivers, and the first course is approximately 30 miles. The route can switch between pavement, dirt, and sand, making tire choice and pit timing strategic. A long race should include a small number of planned service zones and optional tactical stops.

## Course safety and presentation

Every route is a prepared event corridor:

- Cones and barricades define the racing lane and block unsafe turns or cross traffic where supported.
- Police vehicles, patrol units, and marked event vehicles identify the course edges and intersections.
- Ambulances and recovery crews are staged near higher-risk sections and pit areas.
- Marshals and spectators are placed behind barriers at selected corners, straights, and viewing zones.
- Route assets are authored per course segment, with a fallback route that avoids intersections the mod cannot safely control.

The event should clearly communicate where racers drive and where fans stand. Crowd placement and traffic clearing must be tested in game; if a segment cannot be made safe, the route should be changed rather than filling an unsafe roadside with fans.

## Competition rules

- **Entry buy-in:** paid before qualifying. The event listing shows the amount and prize payout. A finished event distributes the purse; DNFs lose the buy-in unless an event rule says otherwise.
- **Qualification:** four heats of ten entrants each; the first five finishers in each heat advance. A DNF or disqualification does not advance. The best recorded heat times among the 20 qualifiers set the Le Mans starting positions.
- **Grid position:** sort the 20 advancing drivers by their qualifying heat times. Persist heat assignments, finishing order, times, penalties, event results, and season points.
- **Standings:** award points for finishing position, with optional small bonuses for pole position and clean racing. Avoid rewarding reckless contact.
- **Penalties:** missed checkpoints, wrong-way driving, and deliberate shortcutting invalidate a run or add time. Keep the first prototype's penalties simple and visible.

## Buy-in, prize money, and standings

- **Buy-in is paid once when signing up**, before the four qualifying heats. It covers the full event; qualifying does not charge again.
- Put the buy-in, guaranteed purse, and payout split on the event board before the player enters. Use a guaranteed prize pool rather than making the payout depend only on NPC participation.
- The Le Mans purse pays the top finishers, with a substantial winner's share and meaningful payouts through the top five. The exact cash values stay configurable until we tune against the game's economy.
- Keep a small, clearly disclosed share of each entry for event operations and championship awards. Show the actual payout before accepting the entry fee.
- Championship points use a simple top-ten scale: **25, 18, 15, 12, 10, 8, 6, 4, 2, 1**. Other classified finishers receive no points; DNFs and disqualifications receive zero.
- Qualifying only sets eligibility and Le Mans grid order; it does not award season points. This avoids making the four heats an accidental points farm.
- A clean-race bonus can be added later, but contact should not be rewarded. Store event results and points so standings can be reviewed at the paddock.

## Vehicle classes and endurance simulation

Classes are event-defined Forza-style bands. The car roster should be curated to keep each class competitive, then BYOC entries can be accepted only when they fit the class rule. Vehicle identity is based on a stable model plus class/upgrade rating where available.

For endurance events, model fuel, tire condition, collision damage, and intake wear for the player and NPC competitors. Wear rates should depend on distance and driving, not wall-clock time alone. Surface changes influence grip and tire wear. Pit stops consume race time and let a racer choose service; NPC teams make decisions from the same state and rules.

## First playable milestones

1. **Race-loop prototype:** start only at the designated start, vehicle requirement, countdown, ordered checkpoints, wrong-way / missed-checkpoint feedback, timer, and finish result.
2. **Paddock and qualifying:** Port Gellhorn meet-up, sign-up/buy-in flow, car/class choice, four ten-driver heats, five qualifiers per heat, and time-sorted 20-driver final grid.
3. **Circuit persistence:** event history, standings, points, heat brackets, and saved race results.
4. **Sanctioned route dressing:** course-specific cones/barriers, police and emergency assets, marshal/fan zones, and safe-route checks.
5. **Endurance event:** long Leonida route, wear, service zones, tire changes, and NPC pit strategy.
6. **Season finale:** championship eligibility, qualifying elimination, and the 20-driver Le Guys Le Mans event.

## Open tuning decisions

- Exact buy-in and cash purse amounts by event/class.
- Whether a DNF or disqualification receives a recorded time or is simply marked out of qualifying.
- Whether eliminated drivers can enter a consolation race or must wait for the next circuit event.
- Championship scoring and whether DNFs earn points.
- Whether Le Mans is one long solo session or a multi-stage event with driver swaps (the first version can stay single-player).
- Specific Port Gellhorn Raceway parking/staging spot and the first highway route, selected after route testing in the game.
