"""Small vector drawings from network geometry, with explicit rejection labels."""

from common import HERE, SITES, Network, xy


def figures(out,work):
    for site,nodes in SITES.items():
        versions=[('TODAY',Network(work/site/'site.net.xml')),
                  ('ROOM: rejected',Network(work/site/'room.local.net.xml')),
                  ('JOINED: rejected',Network(work/site/'joined.local.net.xml'))]
        points=[versions[0][1].coord(n) for n in nodes]
        cx=sum(p[0] for p in points)/len(points)
        cy=sum(p[1] for p in points)/len(points)
        scale=5.0
        width,height=1260,460
        text=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
              '<rect width="1260" height="460" fill="white"/>',
              f'<text x="20" y="24" font-family="sans-serif" font-size="17">{site}: VERIFIED source geometry; ASSUMED alternative drawings</text>']
        for i,(title,net) in enumerate(versions):
            ox=210+420*i
            def project(points):
                return ' '.join(f'{ox+(x-cx)*scale:.1f},{220-(y-cy)*scale:.1f}' for x,y in points)
            text.append(f'<svg x="{420*i}" y="40" width="420" height="350" viewBox="{420*i} 40 420 350">')
            for e in net.normal.values():
                for lane in e.findall('lane'):
                    text.append(f'<polyline points="{project(xy(lane.get("shape")))}" fill="none" stroke="#bcc4ca" stroke-width="{net.width(e,lane)*scale:.1f}"/>')
            relevant=nodes if i<2 else {'short_links_'+site}
            for node in relevant:
                shape=net.nodes[node].get('shape')
                if shape:
                    text.append(f'<polygon points="{project(xy(shape))}" fill="#e6edf4" stroke="#273f59" stroke-width="1.5"/>')
            for key,e in net.edges.items():
                if e.get('function')=='internal':
                    for lane in e.findall('lane'):
                        text.append(f'<polyline points="{project(xy(lane.get("shape")))}" fill="none" stroke="#3c789b" stroke-width="1" opacity="0.7"/>')
            for node in relevant:
                x,y=net.coord(node)
                text.append(f'<circle cx="{ox+(x-cx)*scale:.1f}" cy="{220-(y-cy)*scale:.1f}" r="3" fill="#ac2832"/>')
            text.append('</svg>')
            text.append(f'<text x="{420*i+20}" y="60" font-family="sans-serif" font-size="18" fill="{"#ac2832" if i else "#273f59"}">{title}</text>')
            text.append(f'<line x1="{420*i+20}" y1="380" x2="{420*i+70}" y2="380" stroke="black" stroke-width="2"/><text x="{420*i+80}" y="385" font-family="sans-serif" font-size="13">10 m</text>')
        text.extend(['<text x="20" y="420" font-family="sans-serif" font-size="14">SOFTWARE TEST drawings. No street measurements. Blue: internal paths; grey: normal lanes; red: node centres.</text>',
                     '<text x="20" y="445" font-family="sans-serif" font-size="14">Rejected drawings are inspection artefacts. No compliant repair and no claim of better traffic.</text>','</svg>'])
        (out/f'{site}.svg').write_text('\n'.join(text)+'\n')


if __name__=='__main__':
    figures(HERE/'evidence',HERE/'.work')
