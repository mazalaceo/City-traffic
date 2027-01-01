"""Conservative display rules over read-only SUMO queries. Ambiguity stays unknown."""
UNKNOWN, RED, LEADER, YIELD, ROOM, LANE, ENTER = range(7)


def next_lanes(raw):
    lanes=raw.get('next_road',[])
    target=raw['links'][0][0] if raw['links'] else None
    selected=[l for l in lanes if l[0]==target]
    return selected or lanes


def cause(raw):
    """Return (code, targets). Rules are ASSUMED; query values are VERIFIED."""
    leader, gap, speed = raw['leader']
    if leader and speed < 0.1 and gap <= raw['gap'] + 1:
        return LEADER, [leader]
    # Only a nearby red on this car's route supports this explanation.
    red = [l for l in raw['tls'] if l[3] in ('r', 'R') and 0 <= l[2] <= 10]
    if red:
        return RED, [red[0][0], red[0][4], red[0][5]]
    if raw.get('stop_state',0)&2:
        return 7, []
    next_road=next_lanes(raw)
    if raw['end_distance']<=10 and next_road and all(l[1]<raw['length']+raw['gap'] and l[2] for l in next_road):
        return ROOM, list(dict.fromkeys(l[2] for l in next_road))
    links = raw['links']
    closed = links and not links[0][2]
    near = raw['end_distance'] <= 10
    foes = [f[0] for f in raw['foes'] if f[7] and -5 <= f[1] <= 10 and -5 <= f[2] <= 20]
    if near and closed and links[0][3] and foes:
        return YIELD, foes
    # A closed connection without a foe, plus insufficient downstream space.
    blocked = [c[0] for c in raw['downstream']
               if c[2] < 0.1 and c[1] < raw['length'] + raw['gap']]
    if near and closed and not links[0][3] and blocked:
        return ROOM, blocked
    # SUMO lane-change bits: strategic (8), direction (2/4), blocked (256..2048).
    strategic_block = any((s & 8) and (s & 6) and (s & 3840) for s in raw['change'])
    if near and strategic_block and any(b[1] != 0 and not b[2] for b in raw['best']):
        return LANE, list(dict.fromkeys(c[0] for c in raw.get('beside',[]) if -5<=c[1]<=15))
    priority_foes=[f[0] for f in raw['foes'] if f[7] and not f[8] and -5<=f[1]<=10 and f[2]<=40 and f[4]>=0]
    if near and closed and not links[0][1] and links[0][3] and priority_foes and leader in priority_foes and speed>0.1:
        return 8, priority_foes
    return UNKNOWN, []


def chain(car, cars):
    """Resolve at one instant; cycles and missing evidence have no invented root."""
    seen, path = set(), []
    while car in cars and car not in seen:
        seen.add(car)
        code, target = cause(cars[car])
        path.append(car)
        if code != LEADER and not (code==ROOM and len(target)==1 and target[0] in cars):
            return dict(chain=path, code=code, target=target)
        car = target[0]
    return dict(chain=path, code=UNKNOWN, target=[], unresolved=car)


def observation(raw,detail=True):
    parts=[]
    if next_lanes(raw):
        free=max(0,max(l[1] for l in next_lanes(raw)))
        parts.append('its chosen next lane has '+(f'{free:.1f}' if detail else f'about {free:.0f}')+' m free behind its last car')
    if raw.get('walkers'):parts.append(str(raw['walkers'])+' walkers are nearby; whether they block this car is not recorded')
    if raw.get('age',1000)<15:parts.append('the car entered '+str(round(raw['age']))+' seconds ago')
    leader,gap,speed=raw['leader']
    if leader and detail:parts.append('car '+leader+' ahead is '+('standing' if speed<0.1 else 'moving')+f' {gap:.1f} m away')
    if raw.get('beside'):parts.append('cars are alongside')
    if any(f[7] and not f[8] for f in raw['foes']):parts.append('crossing traffic has priority')
    return '; '.join(parts)
