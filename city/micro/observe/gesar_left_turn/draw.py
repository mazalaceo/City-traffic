"""Draw the question map of the Gesar Temple crossing. Use: python3 draw.py NET.net.xml.gz places.json OUT.html
Roads come from our simulation map, landmarks from OpenStreetMap. Nothing here says what is allowed: that is the question."""
import json, math, sys
sys.path.insert(0, '/usr/local/lib/python3.13/site-packages/sumo/tools')
import sumolib
net = sumolib.net.readNet(sys.argv[1]); places = json.load(open(sys.argv[2]))['elements']
LAT, LON = 47.92150, 106.90045                      # middle of the crossing
def metres(lat, lon): return (lon - LON) * 111320 * math.cos(math.radians(LAT)), (lat - LAT) * 111200
def xy(p): lon, lat = net.convertXY2LonLat(*p); return metres(lat, lon)
big = ('primary', 'secondary', 'tertiary', 'trunk')
roads = []
for e in net.getEdges(withInternal=False):
    pts = [xy(p) for p in e.getShape(includeJunctions=True)]
    if min(math.hypot(*p) for p in pts) < 420:
        roads.append((any(k in e.getType() for k in big), e.getLaneNumber(), pts))
spot = {}
for p in places:
    n = p.get('tags', {}).get('name')
    if n:
        c = p.get('center') or p
        if 'lat' in c: spot.setdefault(n, metres(c['lat'], c['lon']))
# the movement in question follows the roads of our map: Ikh Toiruu north-east, then left into Khuvisgalyn zam
def chain(edge, forward, far):
    """Walk along the straightest next main road until FAR metres are covered."""
    e = net.getEdge(edge); parts = [e]; done = e.getLength()
    turn = lambda a, b: abs((math.atan2(b[1][1] - b[0][1], b[1][0] - b[0][0]) - math.atan2(a[1][1] - a[0][1], a[1][0] - a[0][0]) + math.pi) % (2 * math.pi) - math.pi)
    while done < far:
        now = parts[-1] if forward else parts[0]
        near = [n for n in (now.getOutgoing() if forward else now.getIncoming()) if any(k in n.getType() for k in big)]
        if not near: break
        n = min(near, key=lambda n: turn(now.getShape()[-2:], n.getShape()[:2]) if forward else turn(n.getShape()[-2:], now.getShape()[:2]))
        parts = parts + [n] if forward else [n] + parts; done += n.getLength()
    return [xy(p) for e in parts for p in e.getShape()]
def cut(pts, far):
    """Keep only the first FAR metres of a line."""
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        d = math.dist(a, b)
        if d >= far: return out + [(a[0] + (b[0] - a[0]) * far / d, a[1] + (b[1] - a[1]) * far / d)]
        out.append(b); far -= d
    return out
come, leave = chain('356298472', False, 200), chain('134370583', True, 200)

def picture(w, h, scale, labels, arrow_px, far):
    X = lambda p: (round(w / 2 + p[0] * scale, 1), round(h / 2 - p[1] * scale, 1))
    line = lambda pts: ' '.join('%s,%s' % X(p) for p in pts)
    o = ['<svg width="%d" height="%d" viewBox="0 0 %d %d"><rect width="100%%" height="100%%" fill="#eef0ec"/>' % (w, h, w, h)]
    for main, n, pts in sorted(roads, key=lambda r: r[0]):
        o.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="%.1f" stroke-linecap="round" stroke-linejoin="round"/>' % (line(pts), '#fff' if main else '#dfe2dc', max((n * 3.4 if main else 4) * scale, 3)))
    before, after = cut(come[::-1], far)[::-1], cut(leave, far)
    u = (before[-1][0] - before[-2][0], before[-1][1] - before[-2][1]); L = math.hypot(*u)
    mid = (before[-1][0] + u[0] / L * 15, before[-1][1] + u[1] / L * 15)
    o.append('<path d="M%s Q%s,%s %s,%s L%s" fill="none" stroke="#d4351c" stroke-width="%s" stroke-linejoin="round" marker-end="url(#h)"/>' % (line(before).replace(' ', ' L'), *X(mid), *X(after[0]), line(after).replace(' ', ' L'), arrow_px))
    o.append('<defs><marker id="h" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="3" markerHeight="3" orient="auto"><path d="M0,0 L10,5 L0,10z" fill="#d4351c"/></marker></defs>')
    for kind, pos, text, dx, dy, anchor in labels:
        p = X(spot[pos] if isinstance(pos, str) else pos)
        if kind == 'place': o.append('<circle cx="%s" cy="%s" r="8" fill="#1d4f91" stroke="#fff" stroke-width="2"/>' % p)
        o.append('<text x="%s" y="%s" text-anchor="%s" class="%s">%s</text>' % (p[0] + dx, p[1] + dy, anchor, kind, text))
    bar = 20 if scale > 3 else 100
    o.append('<path d="M24,%d h%s" stroke="#222" stroke-width="4"/><text x="24" y="%d" class="small">%d м</text><text x="%d" y="40" class="road" text-anchor="middle">↑ Хойд / N</text></svg>' % (h - 24, bar * scale, h - 34, bar, w - 70))
    return ''.join(o)

P, R = 'place', 'road'
wide = picture(1040, 640, 1.55, [
    (P, 'Гэсэр сүм', 'Гэсэр сүм', 0, -16, 'middle'), (P, 'Бөмбөгөр худалдааны төв', 'Бөмбөгөр худалдааны төв', 14, 6, 'start'),
    (P, 'Бэтүб хийд', 'Бэтүб хийд', 14, 6, 'start'), (P, 'Аз молл хүүхдийн их дэлгүүр', 'Аз молл', 14, 6, 'start'),
    (P, 'Зуун билэг дунд сургууль', 'Зуун билэг сургууль', 14, 6, 'start'), (P, 'Бишрэлт Трейд ХХК', 'Бишрэлт', 14, -6, 'start'),
    (R, (-128, 152), 'ХУВЬСГАЛЫН ЗАМ', 0, 0, 'end'), (R, (-128, 152), '↖ Тасганы овоо', 0, 24, 'end'),
    (R, (322, 52), 'Ж.САМБУУГИЙН ГУДАМЖ', 0, 0, 'end'), (R, (322, 52), 'МУИС →', 0, 24, 'end'),
    (R, (-108, -128), 'ИХ ТОЙРУУ', 0, 0, 'end'), (R, (-108, -128), '↙ Баруун 4 зам', 0, 24, 'end'), (R, (78, 178), 'ИХ ТОЙРУУ ↑', 0, 0, 'start')], 9, 125)
near = picture(1040, 560, 5.6, [(P, 'Гэсэр сүм', 'Гэсэр сүм', -16, 6, 'end'), (R, (-88, 30), 'ХУВЬСГАЛЫН ЗАМ', 0, 0, 'start'), (R, (90, 8), 'САМБУУГИЙН ГУДАМЖ →', 0, 0, 'end'),
    (R, (-44, -25), 'ИХ ТОЙРУУ', 0, 0, 'end'), (R, (-44, -25), '(Бөмбөгөр талаас)', 0, 26, 'end'), (R, (54, 43), 'ИХ ТОЙРУУ ↗', 0, 0, 'start'), (P, 'Бэтүб хийд', 'Бэтүб хийд', 16, 6, 'start')], 15, 45)

open(sys.argv[3], 'w').write('''<!doctype html><meta charset="utf-8"><style>body{margin:0;width:1040px;font-family:Inter,sans-serif;background:#fff;color:#111}
div{padding:22px 28px}h1{font-size:33px;margin:0 0 8px}p{font-size:22px;line-height:1.4;margin:6px 0}b{color:#d4351c}text{paint-order:stroke;stroke:#fff;stroke-width:5px;stroke-linejoin:round}
.place{font-size:20px;font-weight:600;fill:#1d4f91}.road{font-size:20px;font-weight:700;fill:#333}.small{font-size:16px}.en{color:#555;font-size:19px}svg{display:block}</style>
<div><h1>Гэсэр сүмийн уулзвар: <b>улаан сумаар</b> эргэж болдог уу?</h1><p>Бөмбөгөр талаас Их тойруугаар хойшоо яваад, <b>зүүн гар тийш</b> Хувьсгалын зам руу (Тасганы овоо чиглэл) эргэх.</p>
<p class="en">Gesar Temple crossing. Driving north from Bumbugur on Ikh Toiruu, then LEFT into Khuvisgalyn zam, towards Tasgany ovoo.</p></div>'''
+ wide + '<div><p><b>Ойроос / close up</b></p></div>' + near + '''<div><p><b>1.</b> Энэ зүүн эргэлт зөвшөөрөгддөг үү? <span class="en">Is this left turn allowed? (always / never / only at some hours)</span></p>
<p><b>2.</b> Зүүн эргэхэд тусдаа сумтай ногоон гэрэл байдаг уу? <span class="en">Does it have its own green arrow?</span></p>
<p><b>3.</b> Зүүн эргэх тусдаа эгнээ байдаг уу? <span class="en">Does it have its own lane?</span></p>
<p class="en">The arrow shows the movement we ask about. It does not mean that it is allowed. Roads and places: © OpenStreetMap contributors (ODbL).</p></div>''')
