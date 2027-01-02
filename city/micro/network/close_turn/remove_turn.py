"""Remove whole turns from a SUMO map at a junction WITHOUT a light: the connection, its path inside the junction, and its row and column
in the right-of-way table. All other lines stay byte for byte the same.
Why not SUMO's own one-line ban (disallow="all" on the connection)? Tested 2 January 2027, SUMO 1.29.0: it is ignored without a message, the car still drives there.
Use: python3 remove_turn.py OLD.net.xml.gz NEW.net.xml.gz FROM_ROAD TO_ROAD"""
import gzip, hashlib, os, re, sys
def read(p): return gzip.open(p, 'rt', encoding='utf-8', newline='').read()
def one(pattern, text, flags=0):
    m = list(re.finditer(pattern, text, flags))
    if len(m) != 1: raise ValueError(f'{len(m)} matches for {pattern}')
    return m[0]
def without_waiting_place(text, start, end):
    """A turn that waits in the middle of the crossing is stored as two paths with a waiting place between them. Before the removal the first path and the
    waiting place are taken out, so that the turn is one path like all others. Only ever used for a turn that is removed right after."""
    for m in list(re.finditer(r'[ \t]*<connection from="%s" to="%s" [^\n]* via="([^"]+)"[^\n]*\n' % (re.escape(start), re.escape(end)), text)):
        a = m[1]; edge = a.rsplit('_', 1)[0]
        second = re.findall(r'[ \t]*<connection from="%s" to="%s" [^\n]* via="([^"]+)"[^\n]*\n' % (re.escape(edge), re.escape(end)), text)
        if not second: continue
        if len(second) != 1: raise ValueError('more than one lane waits: not handled here')
        b = second[0]; place = one(r'[ \t]*<junction id="%s" type="internal"[^\n]*\n' % re.escape(b), text)[0]
        text = text.replace(place, '', 1).replace(m[0], m[0].replace('via="%s"' % a, 'via="%s"' % b), 1)
        text = text.replace(one(r'[ \t]*<connection from="%s" [^\n]*\n' % re.escape(edge), text)[0], '', 1)
        text = text.replace(one(r'    <edge id="%s" function="internal".*?</edge>\n' % re.escape(edge), text, re.S)[0], '', 1)
        if re.search('(?<![0-9A-Za-z_])%s(?![0-9])' % re.escape(a), text): raise ValueError('first path still mentioned: ' + a)
    return text
def remove(text, start, end):
    """One turn = all its connection lines from road `start` to road `end`."""
    text = without_waiting_place(text, start, end)
    first = [m for m in re.finditer(r'[ \t]*<connection from="%s" to="%s" [^\n]*\n' % (re.escape(start), re.escape(end)), text)]
    if not first: raise ValueError('no such turn')
    if any(' tl="' in m[0] for m in first): raise ValueError('turn has a light: not handled here')
    vias = [re.search(r' via="([^"]+)"', m[0])[1] for m in first]; inner = {v.rsplit('_', 1)[0] for v in vias}
    node = re.fullmatch(r':(.+)_\d+', next(iter(inner)))[1]
    junction = one(r'    <junction id="%s" .*?</junction>\n' % re.escape(node), text, re.S); j = junction[0]
    lanes = re.search(r'intLanes="([^"]*)"', j)[1].split(); gone = sorted(lanes.index(v) for v in vias)
    if any(re.search(r'<connection from="%s" to="%s" [^\n]*via="' % (re.escape(e), re.escape(end)), text) for e in inner): raise ValueError('path with a waiting place: not handled')
    rows = re.findall(r'[ \t]*<request index="(\d+)" response="([01]+)" foes="([01]+)" cont="(\d)"[^\n]*\n', j)
    if len(rows) != len(lanes): raise ValueError('table and paths differ')
    cut = lambda bits: ''.join(b for k, b in enumerate(bits[::-1]) if k not in gone)[::-1]     # the last character is index 0
    keep = [r for r in rows if int(r[0]) not in gone]
    table = ''.join(f'        <request index="{n}" response="{cut(r[1])}" foes="{cut(r[2])}" cont="{r[3]}"/>\n' for n, r in enumerate(keep))
    sample = re.search(r'<request [^\n]*', j)[0]; table = table.replace('"/>', '" />') if sample.endswith('" />') else table
    new = re.sub(r'(?:[ \t]*<request [^\n]*\n)+', lambda m: table, j, count=1)
    new = new.replace('intLanes="%s"' % ' '.join(lanes), 'intLanes="%s"' % ' '.join(l for k, l in enumerate(lanes) if k not in gone))
    text = text[:junction.start()] + new + text[junction.end():]
    for m in first: text = text.replace(m[0], '', 1)
    for e in inner:
        text, n = re.subn(r'[ \t]*<connection from="%s" [^\n]*\n' % re.escape(e), '', text)
        if n != sum(v.rsplit('_', 1)[0] == e for v in vias): raise ValueError('inner connections')
        m = one(r'    <edge id="%s" function="internal".*?</edge>\n' % re.escape(e), text, re.S); text = text[:m.start()] + text[m.end():]
    for v in vias:                                      # waiting places inside the junction list the paths that cross them
        def clean(m): return m[0] if f' {v} ' not in m[0].replace('"', ' ') else re.sub(r'(incLanes|intLanes)="([^"]*)"', lambda x: f'{x[1]}="{" ".join(l for l in x[2].split() if l != v)}"', m[0])
        text = re.sub(r'[ \t]*<junction id=":%s_[^\n]*\n' % re.escape(node), clean, text)
        if re.search('(?<![0-9A-Za-z_])%s(?![0-9])' % re.escape(v), text): raise ValueError('path still mentioned: ' + v)
    return text
def write(text, target):
    with open(target, 'wb') as f, gzip.GzipFile(filename='', mode='wb', fileobj=f, mtime=0) as z: z.write(text.encode())
    return hashlib.sha256(text.encode()).hexdigest()
if __name__ == '__main__':
    old, target, start, end = sys.argv[1:]
    if os.path.exists(target): sys.exit('refusing to overwrite ' + target)
    print('content SHA-256', write(remove(read(old), start, end), target))
