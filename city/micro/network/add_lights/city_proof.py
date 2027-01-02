"""VERIFIED text patch on both full bases, with a zero-trip load comparison."""
from collections import Counter
import json
from pathlib import Path
from common import EVIDENCE, NET, WORK, digest, save
from patch import apply
from runtime import SUMO, run, warnings


def main():
    base_record = json.loads((EVIDENCE / 'base.json').read_text())
    bases = [('v25p', NET)]
    if base_record.get('matched'):
        bases.append(('v25x', WORK / 'v25x.net.xml.gz'))
    summaries = []
    for base_name, source in bases:
        folder = WORK / 'proof_load'
        execution = run([SUMO, '-n', source, '--end', '0', '--threads', '1', '--no-step-log', 'true'],
                        folder, base_name + '_original_load')
        if execution['returncode']:
            raise ValueError('Original city does not load')
        original_warnings = warnings(folder / 'console.txt')
        for kind in ('rule', 'alternative'):
            # These are distinct location alternatives, composed only to prove independent text edits.
            # They are not an admitted experiment or a demand simulation.
            patches, sites = [], []
            for path in sorted(EVIDENCE.glob('*_patch.json')):
                descriptor = json.loads(path.read_text())
                if descriptor.get(kind, {}).get('passed'):
                    patches.append(descriptor[kind]['patch'])
                    sites.append(descriptor['site']['id'])
            output = WORK / 'proof.net.xml.gz'
            proof = apply(source, output, patches)
            execution = run([SUMO, '-n', output, '--end', '0', '--threads', '1', '--no-step-log', 'true'],
                            folder, base_name + '_' + kind + '_patched_load')
            extra = dict(warnings(folder / 'console.txt') - original_warnings)
            record = dict(base=base_name, kind=kind, sites=sites, proof=proof, execution=execution,
                          extra_load_warnings=extra,
                          passed=execution['returncode'] == 0 and not extra,
                          meaning='VERIFIED disjoint component text patches; not a released map or demand run')
            summaries.append(record)
            save(EVIDENCE / 'city_proofs.json', summaries)
            print(base_name, kind, len(sites), 'component patches;', 'PASS' if record['passed'] else 'FAIL',
                  'byte proof', proof['passed'], 'new warnings', len(extra), flush=True)
            output.unlink()


if __name__ == '__main__':
    main()
