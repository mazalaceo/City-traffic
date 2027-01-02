"""VERIFIED conservative horizon bound from saved schedules and lift IDs."""


def road_upper(result,cars):
    raw=result['metrics']['within_horizon_road_upper_s']
    lifts=set(result['probe']['lifts'])
    if not lifts:
        return raw
    end=float(result['fingerprint']['options']['end'])
    windows={name:max(0,end-car['depart']) for name,car in cars.items()}
    if not lifts <= windows.keys():
        raise ValueError('Lifted car absent from schedule')
    # Full windows cover missing lift time; cap by all possible scheduled time.
    return round(min(sum(windows.values()),raw+sum(windows[name] for name in lifts)),3)
