"""Delay accounting for every scheduled cut-out visit. SOFTWARE TEST."""
import collections
import xml.etree.ElementTree as ET
END=5399


def measure(path,schedule):
    counts=collections.Counter();delay=0.0;seen=set()
    for _,t in ET.iterparse(path):
        if t.tag!='tripinfo':
            continue
        i=t.get('id')
        if i not in schedule or i in seen:
            raise AssertionError('Unknown or duplicate visit '+str(i))
        seen.add(i)
        depart=float(t.get('depart'));arrival=float(t.get('arrival'))
        if depart<0:
            counts['never_entered']+=1
            delay+=max(0,END-schedule[i])
        else:
            counts['entered']+=1
            counts['finished' if arrival>=0 else 'unfinished']+=1
            delay+=max(0,float(t.get('departDelay')))+max(0,float(t.get('timeLoss')))
        t.clear()
    if seen!=set(schedule):
        raise AssertionError(f'{len(set(schedule)-seen)} missing scheduled visits')
    total=len(schedule)
    return dict(scheduled=total,entered=counts['entered'],finished=counts['finished'],
                unfinished=counts['unfinished'],never_entered=counts['never_entered'],
                unfinished_share=(counts['unfinished']+counts['never_entered'])/total,
                delay_s=round(delay,3),delay_per_scheduled_s=round(delay/total,5))

