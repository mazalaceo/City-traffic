"""Counts how many modelled cars drive through each suspect place. Use: python3 count_cars.py ROUTES.rou.xml  (modelled cars, not a count on the street)"""
import re,sys,collections
R=sys.argv[1]; n=0; C=collections.Counter()
W=lambda e:e.lstrip('-').split('#')[0].split('~')[0].split('-')[0]
S={'Khusug loop south 908510348':{'908510348'},'Khusug loop north 523936809':{'523936809'},'Zaisan west+south':{'1526814848','1321626623'},'Tomorchin':{'50461216'},'Baruun Selbe N':{'34410393'},'Khonkh':{'28937453'},'81528712':{'81528712'}}
for l in open(R,encoding='utf8'):
    m=re.search(r'edges="([^"]+)"',l)
    if not m: continue
    n+=1; e=m.group(1).split(); w={W(x) for x in e}
    for k,v in S.items():
        if w&v: C[k]+=1
    p=set(zip(e,e[1:]))
    if ('158818796#0','-1136910766#1') in p: C['illegal Zaisan left']+=1
    if ('-1136910766#1','-653884074#1') in p: C['bridge left into north side']+=1
print(R,n,dict(C))
