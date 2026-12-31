# Does a street crossing cut in two by the map cause locks? (written before the runs)

**SOFTWARE TEST, diagnosis only. Nothing is installed on any map.**

Seen: at places 1, 2 and 6 the unrepaired copies lock even with a quarter of the cars. The first stuck car often stands on a road piece of 0.2-0.6 m.
Such a piece lies between the two carriageways of a main road with separate directions: a small street crosses, and the map has one junction per
direction, 8-19 m apart, with nothing between them to stand on. (v25p has 3,217 pieces under 1 m, most of them between small streets.)
Counted per passing car, junctions touching a piece under 5 m have 2-3 times the lifts of others with building trips, but NOT with the old trips.
That is a hint only: short pieces also lie at complicated junctions.

Test. Places 2 and 6 (neither end of the piece has a traffic light; at place 1 one end has, so a join would also change a light: left out).
25 % of the visits (share.py), seeds 42-46, one hour, same cars.
- `same`: the copy sent through netconvert once more, nothing changed (control: a rebuild alone changes details).
- `joined`: the same command plus one instruction, make the two junctions one. The piece is taken out of the routes.

Rule (ASSUMED limits). The piece is called a CAUSE at a place if `same` has a lock beginning (earliest stuck car or circle) at the two
junctions in at least 2 of 5 seeds and `joined` has none beginning at the new junction in any seed. It is called THE cause of the
place's locks only if `joined` has no lock anywhere in all 5 seeds. New repeated overlaps at the new junction are reported. If `same` locks
there in fewer than 2 seeds the test says nothing.
Expectation: a cause at both; place 6 still locks elsewhere, because its large junction has other stuck cars.
A pass does not make joining a repair: how such a crossing is really used (does the opening exist, may cars cross or turn) is UNKNOWN per place.
