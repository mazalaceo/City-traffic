"""Small physical-evidence list. These are questions, not road corrections."""
import collections
import csv
import gzip
import json
import statistics
from common import HERE,DATA,attrs,blocks,way,save


def write(name,rows,fields):
    with (HERE/'evidence'/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fields,lineterminator='\n');w.writeheader();w.writerows(rows)


def shortlist(rows):
    groups=collections.defaultdict(list)
    for r in rows:
        if r['b_halves_do_not_fit']=='yes' and r['street']!='UNKNOWN':
            groups[r['street']].append(r)
    out=[]
    for street,rs in groups.items():
        # Report half the directed flagged metres, avoiding a claim of surveyed length.
        metres=sum(float(r['length_m']) for r in rs)/2
        gaps=[float(r['b_gap_m']) for r in rs]
        required=[float(r['b_minimum_m']) for r in rs]
        median=statistics.median(gaps);needed=statistics.median(required)
        ordered=sorted(rs,key=lambda r:(float(r['lat']),float(r['lon'])))
        lanes=sorted({f'{r["lanes"]}/{r.get("opposite_lanes","UNKNOWN")}' for r in rs})
        out.append(dict(street=street,from_place=f'{ordered[0]["lat"]},{ordered[0]["lon"]}',
                        to_place=f'{ordered[-1]["lat"]},{ordered[-1]["lon"]}',metres=round(metres,2),
                        lanes_each_way=';'.join(lanes),median_centre_m=round(median,2),minimum_needed_m=round(needed,2),
                        stays_plus_1m='yes' if any(float(r['b_gap_m'])+1+.5<float(r['b_minimum_m']) for r in rs) else 'no',
                        stays_plus_2m='yes' if any(float(r['b_gap_m'])+2+.5<float(r['b_minimum_m']) for r in rs) else 'no',
                        flagged_metres_plus_1m=round(sum(float(r['length_m']) for r in rs if float(r['b_gap_m'])+1+.5<float(r['b_minimum_m']))/2,2),
                        flagged_metres_plus_2m=round(sum(float(r['length_m']) for r in rs if float(r['b_gap_m'])+2+.5<float(r['b_minimum_m']))/2,2),
                        question='How many marked driving lanes are there in each direction away from the junction?',
                        map_link=f'https://www.openstreetmap.org/#map=17/{rs[0]["lat"]}/{rs[0]["lon"]}',
                        status='MAPPED screen; ASSUMED half directed metres and 0.5 m margin; line error UNKNOWN'))
    return sorted(out,key=lambda r:(-r['metres'],r['street']))[:12]


def main():
    with gzip.open(HERE/'evidence/wide.csv.gz','rt') as f:rows=list(csv.DictReader(f))
    lane_counts={}
    for tag,text in blocks(DATA/'v25p/working.net.xml.gz'):
        if tag=='edge' and not attrs(text).get('function'):
            lane_counts[attrs(text)['id']]=sum(l.strip().startswith('<lane ') for l in text.splitlines())
    for r in rows:r['opposite_lanes']=lane_counts.get(r['b_opposite'],'UNKNOWN')
    selected=shortlist(rows)
    write('questions_short.csv',selected,list(selected[0]) if selected else ['street','metres'])
    weak=[{k:r[k] for k in ('edge','street','length_m','c_edges','lat','lon')} for r in rows
          if r['c_jump_without_crossing']=='yes' and r['b_halves_do_not_fit']!='yes']
    write('lane_jumps_weak.csv',weak,['edge','street','length_m','c_edges','lat','lon'])
    approach=[{k:r[k] for k in ('edge','street','a_same_undivided_total','b_halves_do_not_fit','b_gap_m','b_minimum_m')} for r in rows if r['map_way']=='1428339667']
    save(HERE/'evidence/approach_A.json',dict(status='ASSUMED version A authorized in round 2; local painted lanes UNKNOWN',
        question='On the approach to the avenue, are lanes 0/right and 3/left turn-only, with lanes 1 and 2 going straight?',
        map_link='https://www.openstreetmap.org/way/1428339667',signs=approach,
        alternatives=['Four straight lanes into two need a protected merge: unsafe simultaneous entry.',
                      'Reduce this road too: no road-specific source authorizes that correction.',
                      'Change signal/yield phases: a different signal design, outside this candidate.']))
    write('approach_A_question.csv',[dict(street='Ногоон нуурын гудамж',question='At the avenue, are the outer lanes turn-only and the two central lanes straight?',map_link='https://www.openstreetmap.org/way/1428339667',status='ASSUMED version A; painted lanes UNKNOWN')],['street','question','map_link','status'])
    # Match names conservatively; excerpts do not give a geometric corridor polygon.
    candidates=collections.defaultdict(list)
    for tag,text in blocks(DATA/'v25p/working.net.xml.gz'):
        if tag!='edge':continue
        a=attrs(text)
        if a.get('function'):continue
        name=a.get('name','')
        for key,token in [('sapporo','Энх тайв'),('tolgoit','Толгойт'),('olympic','Олимп')]:
            if token in name:
                candidates[key].append(dict(edge=a['id'],name=name,lanes=sum(l.strip().startswith('<lane ') for l in text.splitlines())))
    statements=[]
    for key,place,n,span in [('sapporo','Саппорогийн уулзвар - Таван шарын уулзвар',6,'3.5 km'),
                              ('tolgoit','Толгойт - Ард Аюуш (Гэмтлийн эмнэлэг - Содон хороолол)',6,'new road'),
                              ('olympic','Олимпийн гүүр',4,'750 m')]:
        statements.append(dict(place=place,reported_total_lanes=n,reported_extent=span,
            verdict='cannot place',candidate_edges=len(candidates[key]),
            mapped_lane_counts=','.join(map(str,sorted({e['lanes'] for e in candidates[key]}))),
            reason='Matching street names do not establish exact reported endpoints or bridge extent.',
            source='REPORTED search excerpt supplied by requester; original not opened'))
    write('lane_statements_comparison.csv',statements,list(statements[0]))
    save(HERE/'evidence/statement_candidates.json',dict(status='MAPPED name matches only; no source-based correction',candidates=candidates,
         source_file='Requested evidence/lane_statements.txt not present in supplied project; requester excerpts used.'))
    print('VERIFIED short list',len(selected),'streets; weak jump rows',len(weak),'; statements compared',len(statements))


if __name__=='__main__':main()
