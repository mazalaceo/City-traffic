"""List time and vehicle rules from both supplied OSM files; never fetch data."""
import collections
import csv
import gzip
import json
import re
import xml.etree.ElementTree as ET
from common import HERE, opened, save
from move_ends import way

CLASSES = {'motorcar':'passenger','motor_vehicle':'passenger','vehicle':'passenger',
           'hgv':'truck','bus':'bus','psv':'bus','taxi':'taxi','bicycle':'bicycle',
           'foot':'pedestrian','motorcycle':'motorcycle','emergency':'emergency',
           'horse':None,'trolleybus':None,'goods':'delivery','agricultural':'tractor','moped':'moped'}
OTHER = {'access','opening_hours','maxweight','maxheight','maxlength','maxwidth','maxaxleload','except'}


def relevant(key):
    return ('conditional' in key or key in OTHER or key.split(':')[0] in {'maxheight','maxweight','maxwidth','maxlength','maxaxleload'} or any(p in CLASSES for p in key.split(':'))
            or key.startswith('restriction:'))


def at_eight(key, value):
    if key=='opening_hours':
        return 'UNKNOWN'
    if 'conditional' not in key:
        return 'yes (vehicle-specific where stated)'
    if 'Sa-Su' in value:
        return 'no'
    if '06:00-23:00' in value or 'Mo-Su 08:00-20:00' in value:
        return 'yes (day clause)'
    return 'UNKNOWN'


def main():
    sources = {n:json.load(open('/home/lane/data/osm/'+n+'.json')) for n in ('roads','relations')}
    byway=collections.defaultdict(list);turns=collections.defaultdict(set)
    with opened('/home/lane/data/v25p/working.net.xml.gz') as f:
        for _,e in ET.iterparse(f):
            if e.tag=='edge':
                if e.get('from'):
                    byway[way(e.get('id'))].append((dict(e.attrib),[dict(l.attrib) for l in e.findall('lane')]))
                e.clear()
            elif e.tag=='connection':
                if not e.get('from').startswith(':'):
                    turns[e.get('from')].add(e.get('to'))
                e.clear()
    # The converter merged several OSM ways into one named SUMO street.
    merged=json.load(open('/home/lane/data/v25p/old_to_new.json'))
    original_groups={k:list(v) for k,v in byway.items()}
    for merged_id,original_ids in merged.items():
        for original in original_ids:
            base=way(original)
            known={a['id'] for a,_ in byway[base]}
            byway[base].extend((a,l) for a,l in original_groups.get(way(merged_id),[]) if a['id'] not in known)
    all_roads={a['id']:a for rows in original_groups.values() for a,_ in rows}
    endpoints=collections.defaultdict(set)
    for a in all_roads.values():endpoints[a['from'],a['to']].add(a['id'])
    rows=[]
    for source,d in sources.items():
        for e in d['elements']:
            tags=e.get('tags',{})
            for key,value in sorted(tags.items()):
                if not relevant(key):continue
                force=at_eight(key,value);obeys='UNKNOWN';proof='not inferred from missing geometry'
                mapped=byway[str(e['id'])] if e['type']=='way' else []
                if key=='oneway:conditional' and force.startswith('yes'):
                    backwards=[a['id'] for a,_ in mapped if a['id'].startswith('-')]
                    forwards=[a['id'] for a,_ in mapped if not a['id'].startswith('-')]
                    reverse_pairs={r for a,_ in mapped for r in endpoints[a['to'],a['from']]}
                    obeys='no' if backwards or reverse_pairs else 'yes' if forwards else 'UNKNOWN'
                    proof='VERIFIED old_to_new aliases and endpoint graph: forward '+str(len(forwards))+'; negative '+str(len(backwards))+'; reversed-endpoint edges '+str(len(reverse_pairs))
                elif key in ('horse','trolleybus'):
                    proof='No exact OSM-to-SUMO class binding was verified; obedience UNKNOWN'
                elif key in CLASSES and value in ('yes','no') and mapped:
                    cls=CLASSES[key]
                    permissions=[]
                    for a,lanes in mapped:
                        permissions.append(any((cls in l['allow'].split() or 'all' in l['allow'].split()) if 'allow' in l else cls not in l.get('disallow','').split() and 'all' not in l.get('disallow','').split() for l in lanes))
                    obeys='yes' if all(p==(value=='yes') for p in permissions) else 'no'
                    proof='VERIFIED lane permissions for '+cls+'; route-wide access context UNKNOWN'
                    if key in ('motor_vehicle','vehicle','psv','horse') and obeys=='yes':
                        obeys='UNKNOWN';proof+='; representative SUMO class does not prove the entire OSM vehicle category'
                elif e['type']=='relation' and key=='restriction:conditional':
                    members={m['role']:str(m['ref']) for m in e['members']}
                    joined=[a['to'] for a,_ in byway[members.get('from')] if members.get('via') in a['to'].split('_')]
                    if joined:proof='VERIFIED via node belongs to joined junction '+','.join(sorted(set(joined)))+'; target way inside collapsed junction is not independently represented; obedience UNKNOWN'
                    incoming=[a for a,_ in byway[members.get('from')] if a['to']==members.get('via')]
                    target={a['id'] for a,_ in byway[members.get('to')] if a['from']==members.get('via')}
                    if incoming and target and value.startswith('only_straight_on'):
                        illegal={t for a in incoming for t in turns[a['id']] if t not in target}
                        obeys='no' if illegal else 'yes'
                        proof='VERIFIED connection alternatives at via node: '+' '.join(sorted(illegal))
                elif key=='interval:conditional':
                    proof='weekend bus timetable; car network does not represent bus service intervals'
                    obeys='no (not represented)'
                rows.append(dict(status='MAPPED OpenStreetMap; obedience VERIFIED only by named check',
                                 source=source,kind=e['type'],osm_id=e['id'],
                                 place=tags.get('name',tags.get('ref','unnamed')),
                                 rule=key+' = '+value,in_force_at_0800_workday=force,
                                 v25p_obeys=obeys,proof=proof))
    target=HERE/'evidence/rules.csv.gz'
    with gzip.open(target,'wt') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    cond=[r for r in rows if 'conditional' in r['rule']]
    with open(HERE/'evidence/conditional_rules.csv','w') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(cond)
    report=dict(status='VERIFIED supplied extract inventory; MAPPED rules',rules=len(rows),
                conditional_rules=len(cond),ignored_active_conditional=sum(r['in_force_at_0800_workday'].startswith('yes') and r['v25p_obeys']=='no' for r in cond),
                extract_times={n:d['osm3s']['timestamp_osm_base'] for n,d in sources.items()},
                unresolved=sum(r['v25p_obeys']=='UNKNOWN' for r in rows))
    save(HERE/'evidence/inventory.json',report);print(report)


if __name__=='__main__':main()
