"""One-command resumable south-area SOFTWARE TEST: ten days and twenty paired seeds."""
import argparse,csv,gzip,json,math,os,shutil,sys,time,xml.etree.ElementTree as E
from pathlib import Path
from common import BIN,HERE,ROOT,WORK,digest,run,save
from move_ends import move,position,point_at,nearest,points
from move_ends import reference_lanes as roads
from measure import measure

os.environ.update(NUMBA_CACHE_DIR=str(WORK/'numba_cache'),NUMBA_NUM_THREADS='1',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/'city/micro/learn'))
import learning,simulate
BASE_COMMAND=simulate.sumo_command
SOUTH=WORK/'south'


def prepare():
    source=WORK/'chief/south';SOUTH.mkdir(parents=True,exist_ok=True)
    for name in ['before.net.xml.gz','wide.net.xml.gz','demand100.xml','demand100.json.gz']:
        target=SOUTH/name
        if target.exists():assert digest(target)==digest(source/name)
        else:
            temp=target.with_name(target.name+'.copying')
            shutil.copyfile(source/name,temp);temp.replace(target)
    target=SOUTH/'wide_trips.xml'
    metadata=SOUTH/'preparation.json'
    if target.exists() and metadata.exists():
        info=json.loads(metadata.read_text())
        expected=info.get('trips_sha256')
        if expected is None:
            legacy=SOUTH/'learning/wide/signature.json'
            if not legacy.exists():raise ValueError('unverifiable legacy preparation')
            expected=json.loads(legacy.read_text())['trips']
        if digest(target)!=expected:raise ValueError('prepared trip input changed')
        return
    if (SOUTH/'learning/wide/state.npz').exists():raise ValueError('incomplete preparation with existing learning state')
    # Stage both projection steps; the final trip file is published only on success.
    stage=SOUTH/'preparing_trips.xml'
    report=SOUTH/'preparing_removed.csv'
    stage.unlink(missing_ok=True);report.unlink(missing_ok=True)
    move(SOUTH/'demand100.xml',report,stage,SOUTH/'before.net.xml.gz')
    old=roads(SOUTH/'before.net.xml.gz');new=roads(SOUTH/'wide.net.xml.gz');tree=E.parse(stage);rows=[]
    for v in tree.getroot():
        for key,pk in [('from','departPos'),('to','arrivalPos')]:
            edge=v.get(key);a,b=old[edge],new[edge]
            if (a['shape'],a['length'])==(b['shape'],b['length']):continue
            p=position(v.get(pk),float(a['length']),pk)
            xy=point_at(points(a['shape']),p,float(a['length']))
            distance,q=nearest(points(b['shape']),xy,float(b['length']))
            v.set(pk,f'{q:.6f}');rows.append(dict(id=v.get('id'),end=key,edge=edge,old_pos=p,new_pos=q,metres=distance))
    tree.write(stage,encoding='utf-8')
    stage.replace(target);report.replace(SOUTH/'removed_ends.csv')
    with open(SOUTH/'projected_ends.csv','w') as f:
        w=csv.DictWriter(f,['id','end','edge','old_pos','new_pos','metres']);w.writeheader();w.writerows(rows)
    save(SOUTH/'preparation.json',dict(status='VERIFIED exact lane-0 projection; reference ASSUMED',cars=len(tree.getroot()),projected_retained_ends=len(rows),trips_sha256=digest(target)))


def command(*args):
    folder=Path(args[2])
    return BASE_COMMAND(*args)+['--threads','1','--collision.action','warn','--collision.check-junctions','true',
        '--collision-output',str(folder/'collisions.xml'),'--fcd-output',str(folder/'fcd.xml.gz'),
        '--fcd-output.attributes','id,speed,lane,x,y']


def record(folder,target,end,case,kind,seed):
    from south_diagnostics import diagnose
    result=measure(folder,target,end)
    diagnose(folder,target,SOUTH/f'{case}.net.xml.gz')
    with gzip.open(target/'cars.csv.gz','rt') as f:cars=list(csv.DictReader(f))
    due=[c for c in cars if float(c['scheduled_depart'])<3600]
    result.update(case=case,kind=kind,seed=seed,due_before_0900=len(due),due_finished=sum(c['arrived']=='True' for c in due))
    result['area_rule_pass']=result['due_finished']>=.95*len(due)
    result['collisions_by_lane']={}
    for c in E.parse(folder/'collisions.xml').getroot():
        lane=c.get('lane');result['collisions_by_lane'][lane]=result['collisions_by_lane'].get(lane,0)+1
    for name in ['command.json','memory.txt','sumo.log','console.txt','collisions.xml']:
        if Path(folder/name)!=Path(target/name):shutil.copyfile(folder/name,target/name)
    save(target/'result.json',result)
    (folder/'fcd.xml.gz').unlink()
    return result


def learn(case,end):
    folder=SOUTH/'learning'/case;folder.mkdir(parents=True,exist_ok=True)
    trips=SOUTH/('demand100.xml' if case=='before' else 'wide_trips.xml');net=SOUTH/f'{case}.net.xml.gz'
    sig=dict(net=digest(net),trips=digest(trips),code={n:digest(HERE/n) for n in ['south_area.py','south_diagnostics.py','measure.py']})
    if (folder/'signature.json').exists():assert json.loads((folder/'signature.json').read_text())==sig
    else:save(folder/'signature.json',sig)
    cfg=learning.load_config(dict(net=str(net),trips=str(trips),seed=42,days=10,end_s=end,time_to_teleport_s=-1,keep_raw_days=1))
    save(folder/'config.json',cfg);simulate.sumo_command=command
    def guarded(cmd,day):
        start=time.monotonic();run(cmd,day)
        n=int(Path(day).name.split('_')[1]);target=folder/'records'/Path(day).name;target.mkdir(parents=True,exist_ok=True)
        record(Path(day),target,end,case,'learning',42000+n)
        return time.monotonic()-start
    simulate.run_sumo=guarded;learner=learning.Learner(cfg,folder)
    while learner.day<10:
        r=learner.run_day();print('SOUTH LEARN',case,r['day'],r['finished'],r['never_entered'],flush=True)
    frozen=folder/'frozen.rou.xml';shutil.copyfile(folder/'day_010/routes.rou.xml',frozen)
    return frozen


def evaluate(case,seed,routes,end):
    folder=SOUTH/'evaluation'/f'{case}_{seed}';folder.mkdir(parents=True,exist_ok=True)
    sig=dict(net=digest(SOUTH/f'{case}.net.xml.gz'),routes=digest(routes),seed=seed,
             code={n:digest(HERE/n) for n in ['south_area.py','south_diagnostics.py','measure.py']})
    if (folder/'done.json').exists():assert json.loads((folder/'done.json').read_text())['signature']==sig;return
    shutil.copyfile(routes,folder/'routes.rou.xml')
    run(command(SOUTH/f'{case}.net.xml.gz',folder/'routes.rou.xml',folder,0,end,300,seed,-1),folder)
    result=record(folder,folder,end,case,'evaluation',seed);result['signature']=sig;save(folder/'done.json',result)
    for name in ['edges.xml','tripinfo.xml','vehroute.xml','end.xml.gz']:(folder/name).unlink(missing_ok=True)
    print('SOUTH EVAL',case,seed,result['arrived'],result['waiting_to_enter'],result['stood300'],flush=True)


def main():
    global SOUTH
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,default=SOUTH);args=parser.parse_args()
    SOUTH=args.out.resolve()
    if not SOUTH.is_relative_to(WORK):raise ValueError('outputs must stay under work/one_way')
    import south_report
    south_report.S=SOUTH
    prepare()
    if len(list((SOUTH/'evaluation').glob('*/done.json')))==40 and all(len(list((SOUTH/'learning'/c/'records').glob('*/result.json')))==10 for c in ['before','wide']):
        south_report.report();return
    end=max(5399,math.ceil(max(float(t.get('depart')) for t in E.parse(SOUTH/'demand100.xml').getroot())+1800))
    original=E.parse(SOUTH/'demand100.xml').getroot();wide=E.parse(SOUTH/'wide_trips.xml').getroot()
    assert [(v.get('id'),v.get('depart')) for v in original]==[(v.get('id'),v.get('depart')) for v in wide]
    frozen={case:learn(case,end) for case in ['before','wide']}
    for seed in range(7201,7221):
        for case in ['before','wide']:evaluate(case,seed,frozen[case],end)
    from south_report import report
    report()


if __name__=='__main__':main()
