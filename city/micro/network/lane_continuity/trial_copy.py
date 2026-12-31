"""Optional full-size copy for reviewing one isolated trial. Never overwrite a net."""
import argparse
from collections import Counter, defaultdict
import gzip
import os
from tempfile import NamedTemporaryFile
from pathlib import Path
import xml.etree.ElementTree as ET

from simulate import CHANGES
from patches import build, inside, signature
from prepare import elements


def selected(el, nodes, ends):
    if el.tag == 'connection' and not el.get('from').startswith(':'):
        return ends.get(el.get('from')) in nodes
    return inside(el, nodes, ends)


def section(el):
    if el.tag == 'junction' and el.get('id').startswith(':'):
        return 'internal junction'
    return el.tag


def copy_net(source, directory, site, dest):
    build(site, directory)
    # Only publish a complete file, and never replace an existing name.
    with NamedTemporaryFile(dir=dest.parent) as temp:
        write_copy(source, directory, site, temp.name)
        os.link(temp.name, dest)
    print('SOFTWARE TEST only, site', site, 'verified junctions, roads and programs')


def write_copy(source, directory, site, dest):
    before = ET.parse(directory / 'before.net.xml').getroot()
    after = ET.parse(directory / 'after.net.xml').getroot()
    ends = {e.get('id'): e.get('to') for e in before.findall('edge')}
    nodes = {ends[a] for a, b, old, new in CHANGES[site]}
    expected = Counter(signature(el) for el in before if selected(el, nodes, ends))
    roads = {el.get('id'): signature(el) for el in before.findall('edge') if not el.get('function')}
    lights = {el.get('id') for el in before.findall('tlLogic')}
    programs = Counter(signature(el) for el in before.findall('tlLogic'))
    additions = defaultdict(list)
    for el in after:
        if selected(el, nodes, ends):
            additions[section(el)].append(el)

    # Write the replacement group at the end of each section. This keeps
    # normal junctions before internal junctions in the original net.
    with gzip.open(dest, 'wb', compresslevel=1) as stream:
        last = None
        for el in elements(source):
            if el.tag == 'net':
                header = ET.tostring(ET.Element('net', el.attrib), encoding='utf-8')
                stream.write(header.removesuffix(b' />') + b'>\n')
                continue
            if last != section(el):
                for new in additions.pop(last, []):
                    stream.write(ET.tostring(new, encoding='utf-8'))
                last = section(el)
            if el.tag == 'edge' and el.get('id') in roads:
                if roads.pop(el.get('id')) != signature(el):
                    raise ValueError('Source road differs from the cut')
            if el.tag == 'tlLogic' and el.get('id') in lights:
                programs[signature(el)] -= 1
            if selected(el, nodes, ends):
                expected[signature(el)] -= 1
            else:
                stream.write(ET.tostring(el, encoding='utf-8'))
        for new in additions.pop(last, []):
            stream.write(ET.tostring(new, encoding='utf-8'))
        if additions or any(expected.values()) or roads or any(programs.values()):
            raise ValueError('Source and trial do not match')
        stream.write(b'</net>\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('site', type=int, choices=CHANGES)
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    copy_net(args.source, args.work / str(args.site), args.site, args.dest)
