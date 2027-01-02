# Map facts of the fourth place

SOFTWARE TEST. Lanes are numbered from the right (lane 0).
Lane numbers, turns, lengths and the light come from our generated SUMO map (tool output,
our choice). OpenStreetMap tags are quoted at the bottom.

## Roads

| Road | From -> to | Lanes | Length, m | Name |
|---|---|---:|---:|---|
| -111314589#1 | BIG -> 11694480598 | 2 | 79.91 | Д.Сүхбаатарын гудамж |
| -1326469952 | SMALL -> BIG | 3 | 1.30 | Чингисийн өргөн чөлөө |
| -430348648#1 | 1241687100 -> SMALL | 4 | 67.46 | Чингисийн өргөн чөлөө |
| 1057499911 | BIG -> 1245746484 | 3 | 0.42 | Энх тайваны өргөн чөлөө |
| 108195270 | SMALL -> 1245746484 | 1 | 5.24 |  |
| 1537180295~2 | 11694480598 -> BIG | 4 | 78.47 | Д.Сүхбаатарын гудамж |
| 111527413#0 | 8420678184 -> SMALL | 1 | 11.30 |  |
| 1326469952 | BIG -> SMALL | 3 | 1.30 | Чингисийн өргөн чөлөө |
| 1527901566 | 8420678184 -> BIG | 3 | 9.02 | Энх тайваны өргөн чөлөө |
| 1537180312 | BIG -> 8420678186 | 3 | 29.97 | Энх тайваны өргөн чөлөө |
| 1537180318 | 8420520244 -> BIG | 4 | 12.65 | Энх тайваны өргөн чөлөө |
| 430348648#0 | SMALL -> 1241687100 | 2 | 67.72 | Чингисийн өргөн чөлөө |

BIG = cluster_1270396026_2513512815, SMALL = 1241686844.

## Turns

`control`: light link number and the phases that give it green, or the priority rule

| Junction | From lane | To lane | Turn | Control |
|---|---|---|---|---|
| BIG | -1326469952_0 | -111314589#1_0 | s | light 19, green in phase [8] |
| BIG | -1326469952_1 | -111314589#1_1 | s | light 20, green in phase [8] |
| BIG | -1326469952_2 | 1537180312_2 | l | light 21, green in phase [8] |
| SMALL | -430348648#1_0 | 108195270_0 | R | no light, has priority |
| SMALL | -430348648#1_1 | -1326469952_0 | s | no light, has priority |
| SMALL | -430348648#1_2 | -1326469952_1 | s | no light, has priority |
| SMALL | -430348648#1_3 | -1326469952_2 | s | no light, has priority |
| 1245746484 | 1057499911_0 | 1326469951_0 | s | light 3, green in phase [2, 3, 4] |
| 1245746484 | 1057499911_1 | 1326469951_1 | s | light 4, green in phase [2, 3, 4] |
| 1245746484 | 1057499911_2 | 1326469951_2 | s | light 5, green in phase [2, 3, 4] |
| 1245746484 | 108195270_0 | 1326469951_0 | s | light 0, green in phase [0] |
| 1245746484 | 108195270_0 | 1326469951_1 | s | light 1, green in phase [0] |
| 1245746484 | 108195270_0 | 1326469951_2 | s | light 2, green in phase [0] |
| BIG | 1537180295~2_0 | 1537180312_0 | r | light 10, green in phase [4] |
| BIG | 1537180295~2_1 | 1326469952_0 | s | light 11, green in phase [4] |
| BIG | 1537180295~2_2 | 1326469952_1 | s | light 12, green in phase [4] |
| BIG | 1537180295~2_3 | 1057499911_1 | l | light 13, green in phase [4] |
| SMALL | 111527413#0_0 | 430348648#0_0 | s | no light, must give way |
| SMALL | 111527413#0_0 | 108195270_0 | l | no light, must give way |
| SMALL | 111527413#0_0 | -1326469952_1 | l | no light, must give way |
| SMALL | 111527413#0_0 | -1326469952_2 | l | no light, must give way |
| SMALL | 1326469952_0 | 430348648#0_0 | s | no light, has priority |
| SMALL | 1326469952_1 | 430348648#0_1 | s | no light, has priority |
| SMALL | 1326469952_2 | 108195270_0 | l | no light, must give way |
| BIG | 1527901566_0 | 1326469952_0 | r | light 22, green in phase [2] |
| BIG | 1527901566_0 | 1057499911_0 | s | light 23, green in phase [2] |
| BIG | 1527901566_1 | 1057499911_1 | s | light 24, green in phase [2] |
| BIG | 1527901566_2 | 1057499911_2 | s | light 25, green in phase [2] |
| BIG | 1527901566_2 | -111314589#1_1 | l | light 26, green in phase [2] |
| BIG | 1537180318_0 | -111314589#1_0 | r | light 14, green in phase [6] |
| BIG | 1537180318_0 | 1537180312_0 | s | light 15, green in phase [6] |
| BIG | 1537180318_1 | 1537180312_1 | s | light 16, green in phase [6] |
| BIG | 1537180318_2 | 1537180312_2 | s | light 17, green in phase [6] |
| BIG | 1537180318_3 | 1326469952_2 | l | light 18, green in phase [6] |
| 8420678184 | 1537180319_0 | 111527413#0_0 | R | light 6, green in phase [2] |
| 8420678184 | 1537180319_1 | 1527901566_0 | s | light 7, green in phase [2] |
| 8420678184 | 1537180319_2 | 1527901566_1 | s | light 8, green in phase [2] |
| 8420678184 | 1537180319_3 | 1527901566_2 | s | light 9, green in phase [2] |

## Light programme (actuated: it can stretch each green between min and max)

| Phase | Nominal s | Min s | Max s | State (one letter per link) |
|---:|---:|---:|---:|---|
| 0 | 14 | 7 | 50 | GGGrrrrrrrrrrrrrrrrrrrrrrrr |
| 1 | 4 | 4 | 4 | yyyrrrrrrrrrrrrrrrrrrrrrrrr |
| 2 | 14 | 7 | 50 | rrrGGGGGGGrrrrrrrrrrrrGGGGG |
| 3 | 4 | 4 | 4 | rrrGGGyyyyrrrrrrrrrrrryyyyy |
| 4 | 14 | 7 | 50 | rrrGGGrrrrGGGGrrrrrrrrrrrrr |
| 5 | 4 | 4 | 4 | rrryyyrrrryyyyrrrrrrrrrrrrr |
| 6 | 14 | 7 | 50 | rrrrrrrrrrrrrrGGGGGrrrrrrrr |
| 7 | 4 | 4 | 4 | rrrrrrrrrrrrrryyyyyrrrrrrrr |
| 8 | 14 | 7 | 50 | rrrrrrrrrrrrrrrrrrrGGGrrrrr |
| 9 | 4 | 4 | 4 | rrrrrrrrrrrrrrrrrrryyyrrrrr |

Any small 'g' (green while giving way) in the programme: no.

## Two-step paths over a road under 12 m

Can a car that got green at the first junction also go on at the second?

| Middle road | Length, m | First turn from | Then to | First green phases | Second green phases |
|---|---:|---|---|---|---|
| -1326469952 | 1.30 | -430348648#1 | -111314589#1 | no light | [8] |
| -1326469952 | 1.30 | -430348648#1 | 1537180312 | no light | [8] |
| -1326469952 | 1.30 | 111527413#0 | -111314589#1 | no light | [8] |
| -1326469952 | 1.30 | 111527413#0 | 1537180312 | no light | [8] |
| 1057499911 | 0.42 | 1537180295~2 | 1326469951 | [4] | [2, 3, 4] |
| 1057499911 | 0.42 | 1527901566 | 1326469951 | [2] | [2, 3, 4] |
| 108195270 | 5.24 | -430348648#1 | 1326469951 | no light | [0] |
| 108195270 | 5.24 | 111527413#0 | 1326469951 | no light | [0] |
| 108195270 | 5.24 | 1326469952 | 1326469951 | no light | [0] |
| 111527413#0 | 11.30 | 1537180319 | 430348648#0 | [2] | no light |
| 111527413#0 | 11.30 | 1537180319 | 108195270 | [2] | no light |
| 111527413#0 | 11.30 | 1537180319 | -1326469952 | [2] | no light |
| 1326469952 | 1.30 | 1537180295~2 | 430348648#0 | [4] | no light |
| 1326469952 | 1.30 | 1527901566 | 430348648#0 | [2] | no light |
| 1326469952 | 1.30 | 1537180318 | 108195270 | [6] | no light |
| 1527901566 | 9.02 | 1537180319 | 1326469952 | [2] | [2] |
| 1527901566 | 9.02 | 1537180319 | 1057499911 | [2] | [2] |
| 1527901566 | 9.02 | 1537180319 | -111314589#1 | [2] | [2] |

## Priority at the junction without a light (SMALL)

- 1326469952_2 -> 108195270_0 gives way to: -430348648#1_0 -> 108195270_0; -430348648#1_1 -> -1326469952_0; -430348648#1_2 -> -1326469952_1; -430348648#1_3 -> -1326469952_2
- 111527413#0_0 -> 430348648#0_0 gives way to: 1326469952_0 -> 430348648#0_0; 1326469952_1 -> 430348648#0_1
- 111527413#0_0 -> 108195270_0 gives way to: 1326469952_0 -> 430348648#0_0; 1326469952_1 -> 430348648#0_1; 1326469952_2 -> 108195270_0; -430348648#1_0 -> 108195270_0; -430348648#1_1 -> -1326469952_0; -430348648#1_2 -> -1326469952_1; -430348648#1_3 -> -1326469952_2
- 111527413#0_0 -> -1326469952_1 gives way to: 1326469952_0 -> 430348648#0_0; 1326469952_1 -> 430348648#0_1; 1326469952_2 -> 108195270_0; -430348648#1_1 -> -1326469952_0; -430348648#1_2 -> -1326469952_1; -430348648#1_3 -> -1326469952_2
- 111527413#0_0 -> -1326469952_2 gives way to: 1326469952_0 -> 430348648#0_0; 1326469952_1 -> 430348648#0_1; 1326469952_2 -> 108195270_0; -430348648#1_1 -> -1326469952_0; -430348648#1_2 -> -1326469952_1; -430348648#1_3 -> -1326469952_2

## OpenStreetMap (MAPPED, not checked on the street)

- node 1270396026: {"highway": "traffic_signals"}
- node 2513512815: {"highway": "traffic_signals"}
- node 1241686844: {}
- node 1245746484: {"crossing": "traffic_signals", "highway": "crossing"}
- node 8420678184: {"crossing": "traffic_signals", "crossing:markings": "yes", "highway": "crossing", "tactile_paving": "no"}
- way 1527901566: {"highway": "trunk", "lanes": "3", "oneway": "yes"}
- way 1537180318: {"highway": "trunk", "lanes": "4", "oneway": "yes"}
- way 1537180295: {"highway": "primary", "lanes": "6", "lanes:backward": "2", "lanes:forward": "4", "turn:lanes:backward": "left|through"}
- way 111314589: {"highway": "primary", "lanes": "6", "lanes:backward": "2", "lanes:forward": "4", "turn:lanes:forward": "left|through|through|right"}
- way 1326469952: {"highway": "trunk", "lanes": "6"}
- way 430348648: {"highway": "trunk", "lanes": "6", "lanes:backward": "4", "lanes:forward": "2", "turn:lanes:backward": "left|through|through|right"}
- way 111527413: {"highway": "trunk_link", "lanes": "1", "oneway": "yes"}
- way 108195270: {"highway": "trunk_link", "lanes": "1", "oneway": "yes"}
- way 1057499911: {"highway": "trunk", "lanes": "3", "oneway": "yes"}
- way 1537180312: {"highway": "trunk", "lanes": "3", "oneway": "yes"}

OSM node 1270396026 to node 1241686844: 29.0 m. Map junction centres: 37.9 m. Road left between the two junctions in our map: 1.30 m.
