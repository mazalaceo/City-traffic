"""Write experimental v25y only after complete, independently verified gates."""
import argparse
import json
from pathlib import Path
from common import EVIDENCE, NET, WORK, digest, save
from patch import apply


def fresh_audit():
    from verify import main as audit
    audit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=WORK / 'v25y.net.xml.gz')
    parser.add_argument('--base', choices=('v25x', 'v25p'))
    args = parser.parse_args()
    fresh_audit()
    admission = json.loads((EVIDENCE / 'admission.json').read_text())
    verification = json.loads((EVIDENCE / 'verification.json').read_text())
    if not verification['passed'] or verification['admission_sha256'] != digest(EVIDENCE / 'admission.json'):
        raise ValueError('Require a fresh successful verification audit')
    if not admission['local_matrix_complete']:
        raise ValueError('Local comparisons are incomplete; no handover')
    proofs = json.loads((EVIDENCE / 'city_proofs.json').read_text())
    record = json.loads((EVIDENCE / 'base.json').read_text())
    base_name = args.base or record['usable_base']
    source = NET if base_name == 'v25p' else WORK / 'v25x.net.xml.gz'
    equivalent = json.loads((EVIDENCE / 'base_equivalence.json').read_text())
    if base_name == 'v25x' and not equivalent['passed']:
        raise ValueError('Local tests do not transfer to v25x')
    if base_name == 'v25x' and (not record.get('matched') or digest(source, True) != record['expected']):
        raise ValueError('v25x content hash has not been reproduced')
    if not any(p['base'] == base_name and p['proof']['source_content_sha256'] == digest(source, True) for p in proofs):
        raise ValueError('City source proof is stale')
    if not all(p['passed'] for p in proofs if p['base'] == base_name) or not any(p['base'] == base_name for p in proofs):
        raise ValueError('Missing/failed city byte or load proof')
    patches, lights = [], []
    selected = list(admission['admitted'])
    city_withheld = []
    if selected:
        city = json.loads((EVIDENCE / 'city_checks.json').read_text())
        if not city.get('complete') or city.get('admitted') != selected:
            raise ValueError('Required city breakage pairs are incomplete or stale')
        if not city.get('passed'):
            city_withheld = selected
            selected = []
    for sid in selected:
        descriptor = json.loads((EVIDENCE / (sid + '_patch.json')).read_text())
        patch = descriptor['rule']['patch']
        patches.append(patch)
        site = descriptor['site']
        lights.append(dict(id=sid, controller=patch['geometry']['node'], nodes=site['nodes'],
                           status='PROVISIONAL', place_certainty=site['certainty'], timing='UNKNOWN',
                           timing_label='timing UNKNOWN', programme='ASSUMED lane-share rule'))
    if args.output.exists():
        raise ValueError('Choose a new output path; existing products are never overwritten')
    proof = apply(source, args.output, patches)
    manifest = dict(status='PROVISIONAL experimental SOFTWARE TEST map; no exam passed',
                    base=base_name, inherited_provisional_drawing_repairs=[8, 10] if base_name == 'v25x' else [],
                    content_sha256=digest(args.output, True), proof=proof, lights=lights,
                    local_gate_admitted=admission['admitted'], city_guard_withheld=city_withheld,
                    city_guard_note='New city collision locations require review; four pairs cannot establish causality' if city_withheld else None,
                    withheld={k: dict(v, admitted=False, handover_reason='City guard requires review' if k in city_withheld else 'Local location/safety gate')
                              for k, v in admission['sites'].items() if k not in selected},
                    no_lights_note='No new light passed every location, local safety and city guard gate' if not lights else None,
                    full_demand_test='NOT DONE; required before reference use')
    save(EVIDENCE / ('v25y_' + base_name + '.json'), manifest)
    print('v25y base', base_name, 'PROVISIONAL lights', len(lights), 'content SHA-256', manifest['content_sha256'])


if __name__ == '__main__':
    main()
