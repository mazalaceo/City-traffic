"""Screen prepared cut-outs together, without rereading city demand."""
import json
from model import HERE, save
from join_groups import join_many


def screen(folder_name='joins_review'):
    evidence=HERE/'evidence';work=HERE/'.work'
    groups=json.loads((evidence/'selection.json').read_text())['groups']
    groups.append(json.loads((evidence/'inventory.json').read_text())['positive_control'])
    for g in groups:g['source']=str((work/g['id']/'before.net.xml.gz').resolve())
    reports=join_many(work/'union.net.xml.gz',groups,work/folder_name)
    save(evidence/'gates.json',reports)
    for gid,row in reports.items():print(gid,row['status'],row['reason'],flush=True)
    return reports


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--folder',default='joins_review')
    screen(parser.parse_args().folder)
