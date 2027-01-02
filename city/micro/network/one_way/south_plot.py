"""Plot a saved before-model wait circle, not real traffic or a proposed street."""
import gzip,json,math,os,sys,xml.etree.ElementTree as E
from common import HERE,WORK,opened
from move_ends import points,nearest,point_at
os.environ['MPLCONFIGDIR']=str(WORK/'mpl_cache')
sys.path.insert(0,'/opt/pylib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon


def plot(root=None):
    s=WORK/'south' if root is None else root
    with opened(s/'before.net.xml.gz') as f:net=E.parse(f).getroot()
    lanes={l.get('id'):l for e in net.findall('edge') for l in e.findall('lane')}
    snap=s/'evaluation/before_7201/final.xml'
    if not snap.exists():snap=s/'snapshots/evaluation/before_7201/final.xml'
    frame=E.parse(snap).getroot()
    fig,ax=plt.subplots(figsize=(9,6))
    for lane in lanes.values():
        pp=points(lane.get('shape'))
        if any(32650<x<32710 and 25885<y<25940 for x,y in pp):ax.plot(*zip(*pp),color='#b7b7b7',linewidth=2)
    for v in frame:
        x,y=float(v.get('x')),float(v.get('y'))
        if not 32650<x<32710 or not 25885<y<25940:continue
        lane=lanes[v.get('lane')];shape=points(lane.get('shape'));length=float(lane.get('length'))
        _,pos=nearest(shape,(x,y),length);a=point_at(shape,max(0,pos-.5),length);b=point_at(shape,min(length,pos+.5),length)
        d=math.dist(a,b)
        if not d:continue
        ux,uy=(b[0]-a[0])/d,(b[1]-a[1])/d;vx,vy=-uy,ux
        body=[(x+sign*.9*vx,y+sign*.9*vy) for sign in [-1,1]]+[(x-5*ux+sign*.9*vx,y-5*uy+sign*.9*vy) for sign in [1,-1]]
        ax.add_patch(Polygon(body,color='#d54b38',alpha=.7));ax.annotate(v.get('id'),(x,y),xytext=(4,4),textcoords='offset points',fontsize=7)
    ax.set(xlim=(32650,32710),ylim=(25885,25940),xlabel='Map east (m)',ylabel='Map north (m)',title='Before seed 7201, t=6442 s — SOFTWARE TEST')
    ax.set_aspect('equal');fig.text(.1,.01,'Observed fronts and lane-derived headings; 5 × 1.8 m bodies ASSUMED. Blocking causes remain hypotheses.',fontsize=8)
    fig.savefig(HERE/'evidence/lockup_example.png',dpi=130,bbox_inches='tight');plt.close(fig)


if __name__=='__main__':
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=WORK/'south')
    plot(p.parse_args().out)
