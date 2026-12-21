# Touchline player stats

Touchline uses its own clip-linked tags with counting rules informed by Opta's public football definitions. The Players screen shows totals over the saved clips. Match-wide comparisons require consistent coverage and identified players for the full game. [Opta event definitions](https://www.statsperform.com/opta-event-definitions/)

| Stat | Touchline counting rule |
|---|---|
| Shots and goals | Count each deliberate scoring attempt once. Goals, saved goal-bound shots and last-line blocks count on target. Ordinary blocks are tracked separately. Woodwork counts off target unless the same attempt scores. Tag own goals separately for the defending player. |
| Shooting accuracy and conversion | Divide shots on target or goals by the same denominator of eligible attempts. Exclude ordinary blocks and own goals. The top-line shots-on-target fraction shows on target out of all tagged attempts. |
| Touches | Count each distinctly reviewed ball contact tagged to the player. A saved pass, shot or tackle does not also add a touch unless the contact is explicitly tagged. Successive detector frames near a player do not establish separate touches. |
| Passes and crosses | A pass is an attempted delivery toward a teammate. A completed pass reaches a teammate directly. Tag crosses, throw-ins and goalkeeper throws as their own events. Show completed over attempted and leave completion undefined when attempts are absent. |
| Assists, key passes and chances created | Credit an assist only when the eligible final teammate touch leads directly to a goal. Credit a key pass only when the final delivery sets up a teammate's non-scoring attempt. Chances created adds the two. Attribution lives on the shot tag and does not add an extra pass attempt. |
| Tackles, take-ons and aerial duels | A tackle requires a legal ground challenge that takes the ball from an opponent who controlled it. Both tackle outcomes count toward total tackles. A take-on requires trying to beat a defender while carrying the ball. Aerial outcomes come from the reviewed duel. |
| Interceptions, blocks, clearances and recoveries | Tag each observed defensive action. Credit a recovery to the first identified opponent to establish control after a live-ball change. Recovery attribution does not automatically add an interception, and a blocked pass does not automatically count as either. |
| Fouls, offsides and cards | Use the referee's decision to code the action. Count fouls won and conceded separately. Keep yellow, second-yellow and straight-red cards distinct. |

## Collection still needed

- **Full-match player stats and per 90.** Verify lineups, substitutions and the clock, then complete an end-to-end event review. A sample with no recorded actions does not establish zero over the whole match.
- **Pass maps, distances and zones.** Capture calibrated pitch start and end coordinates, direction of attack and delivery context. Player tags and a video timestamp alone do not locate the ball's destination.
- **Touches, big chances and possession.** Code ball contacts, chance context and continuous live-ball team control through restarts and camera cuts. Keep events with uncertain ownership available for review.
- **xG and xA.** Train and validate separate models on labelled attempts and deliveries. Shot distance and angle, body part and preceding play inform xG. Pass type and destination help inform xA. [Opta event definitions](https://www.statsperform.com/opta-event-definitions/)
- **Distance, speed, pressure and off-ball runs.** Use time-synchronized positional tracking with a calibrated pitch and explicitly measured out-of-view coverage. [Opta Vision](https://www.statsperform.com/products/opta-vision/)
