"""Tabulate the assumed car turning circles without running cars."""
import csv

from inventory import HERE, write_csv


def build():
    rows = list(csv.DictReader(open(HERE/'inventory.csv')))
    output = []
    for kind in ('b','c'):
        for scope in ('all','used','main','used_main'):
            group = [r for r in rows if r['kind']==kind
                     and ('used' not in scope or int(r['edge_pair_uses'])>0)
                     and ('main' not in scope or r['main_road']=='True')]
            for diameter in (9,10,11,12):
                n = sum(r[f'below_{diameter}m']=='True' for r in group)
                output.append(dict(kind=kind,scope=scope,diameter_m=diameter,
                                   centre_radius_m=diameter/2-0.9,lane_turns=len(group),
                                   below_radius_screen=n,not_below_screen=len(group)-n,
                                   status='ASSUMED car/circle; MAPPED path; VERIFIED calculation; street feasibility UNKNOWN'))
    write_csv(HERE/'diameter_sensitivity.csv',output)
    print('kind,scope,diameter_m,lane_turns,below_radius_screen')
    for r in output:
        if r['scope']=='used':
            print(','.join(str(r[k]) for k in ('kind','scope','diameter_m','lane_turns','below_radius_screen')))


if __name__ == '__main__':
    build()
