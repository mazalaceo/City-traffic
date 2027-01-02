# Closing a turn that does not exist on the street

`remove_turn.py` takes one turn out of a SUMO map at a junction **without** a light: the connection (the legal way from one road to the next), its path
inside the junction, and its row and column in the right-of-way table (who gives way to whom). It refuses turns with a light and turns with a waiting place inside.
It makes a new map file and never changes the old one. A turn may only be closed with evidence from the street or a document, never because traffic then looks better.

**Lesson.** SUMO also accepts `disallow="all"` on a connection line. VERIFIED 2 January 2027 (SUMO 1.29.0): it reads the line without any message and the test car still drives the forbidden way. Always test a ban with one car.

## First use: the loop at Төв шуудан (see [jam4](../jam4/RESULTS.md))
| | |
|---|---|
| Turn | slip road `111527413#0` -> slip road `108195270`, across Чингисийн өргөн чөлөө at junction `1241686844` |
| Evidence | **LOCAL KNOWLEDGE**, 2 January 2027: a person who knows the place, shown a drawing of this path, says it is impossible and illegal. What blocks it was not asked; not checked with a photo |
| Map used for the test | v25p, content changes: one path, two connection lines, one column and row of the table, one mention in a waiting place |
| One-car tests (SOFTWARE TEST) | the loop is refused ("No connection between edge"); straight on, right turn to the south and the right turn from the south still drive |
| Content SHA-256 of the result | `8725461156b46971e11eb188adc1044f74f660f121842c5f9ef8757cbab5eda7` |

Not part of the answer, so NOT closed: the left turn from the same slip road to the north (`111527413#0` -> `-1326469952`) and the turn from the north into slip road `108195270`.

**Effect on traffic: UNKNOWN.** Nothing was tried with city traffic yet. Cars that used the loop need new routes, so a fair test needs route learning on both maps. It waits until comparison 1 is judged.
