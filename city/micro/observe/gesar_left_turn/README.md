# One question for somebody who knows the place
Гэсэр сүмийн уулзвар (Gesar Temple crossing, 47.9215 N, 106.9004 E). A driver comes from Бөмбөгөр on Их тойруу, going north, and wants to turn LEFT into Хувьсгалын зам (towards Тасганы овоо).
Is that allowed? Does it have its own green arrow? Its own lane? `gesar_left_turn.png` shows the movement.

**Answer so far: UNKNOWN** (both the rule and the arrow). The simulation is therefore run with three rules; see `../../DECISIONS.md`, point 5.

| what public sources say (searched 1 January 2027) | status |
|---|---|
| There is a traffic light: the traffic control centre's report for 2022 (page 40) names "Ж.Самбуугийн уулзвар, Гэсэр сүмийн уулзвар" among the crossings whose light timing it changed for road works and events. It gives no times and no arrows. | REPORTED |
| The same report says (pages 54-55) that in 2022 the centre surveyed 50 crossings inside Их тойруу, this one among them: lanes, markings, light phases and car counts. So an exact answer exists on paper there. | REPORTED |
| The city planned in January 2025 to widen 13 crossings, this one among them (mminfo.mn, 13 January 2025). Whether it was built: not found. The real place may differ from our map. | REPORTED / UNKNOWN |
| OpenStreetMap (30 December 2026) holds six turn rules here. Three forbid RIGHT turns; none forbids this left turn. People who drew six rules would probably have drawn a ban, but that is a hint, not proof. | MAPPED |
| Articles about left-turn bans (August 2017) are about Энхтайваны өргөн чөлөө, not about this crossing. | REPORTED |

Make the picture again: `python3 draw.py NET.net.xml.gz places.json map.html`, then `node shot.cjs map.html gesar_left_turn.png`. Roads come from our simulation map, landmarks from OpenStreetMap (ODbL).
