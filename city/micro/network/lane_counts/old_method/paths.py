"""Old junction paths with smooth endpoint displacement; no new converter curves."""
import math
from common import points


def length(line):
    return sum(math.dist(a,b) for a,b in zip(line,line[1:]))


def smooth_path(line, start, end):
    # Cubic Hermite interpolation: shared tangents make every interior join C1.
    knots=[0.0]
    for a,b in zip(line,line[1:]):
        knots.append(knots[-1]+math.dist(a,b))
    if knots[-1]<=0:
        raise ValueError('Zero old path')
    tangents=[]
    for i in range(len(line)):
        a,b=max(i-1,0),min(i+1,len(line)-1)
        tangents.append(tuple((line[b][k]-line[a][k])/(knots[b]-knots[a]) for k in (0,1)))
    out=[]
    for i,(a,b) in enumerate(zip(line,line[1:])):
        size=knots[i+1]-knots[i]
        for j in range(max(2,math.ceil(size/.5))):
            t=j/max(2,math.ceil(size/.5));u=(knots[i]+t*size)/knots[-1]
            w=u*u*(3-2*u)
            p=tuple((2*t**3-3*t*t+1)*a[k]+(t**3-2*t*t+t)*size*tangents[i][k]
                    +(-2*t**3+3*t*t)*b[k]+(t**3-t*t)*size*tangents[i+1][k]
                    +(1-w)*(start[k]-line[0][k])+w*(end[k]-line[-1][k]) for k in (0,1))
            out.append(p)
    out.append(tuple(end));out[0]=tuple(start)
    return out


def has_loop(line):
    def cross(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    for i,(a,b) in enumerate(zip(line,line[1:])):
        for c,d in zip(line[i+2:],line[i+3:]):
            values=(cross(a,b,c),cross(a,b,d),cross(c,d,a),cross(c,d,b))
            if values[0]*values[1]<-1e-10 and values[2]*values[3]<-1e-10:
                return True
            def on(p,u,v):
                return min(u[0],v[0])-1e-9<=p[0]<=max(u[0],v[0])+1e-9 and min(u[1],v[1])-1e-9<=p[1]<=max(u[1],v[1])+1e-9
            if any(abs(z)<1e-9 and on(p,u,v) for z,p,u,v in
                   [(values[0],c,a,b),(values[1],d,a,b),(values[2],a,c,d),(values[3],b,c,d)]):
                return True
    return False


def sections(line, count):
    # Waiting splits at equal arc fractions; coordinates and lengths share one path.
    from audit import at
    out=[]
    sizes=[0.0]
    for a,b in zip(line,line[1:]):sizes.append(sizes[-1]+math.dist(a,b))
    for i in range(count):
        a,b=i/count,(i+1)/count
        part=[at(line,a)]+[p for p,s in zip(line,sizes) if a*sizes[-1]<s<b*sizes[-1]]+[at(line,b)]
        out.append(part)
    return out


def assign(lane,line,old_speed,old_length):
    size=length(line)
    # Preserve the old ideal driving time; never increase the old speed.
    speed=min(old_speed,old_speed*size/old_length)
    lane.set('shape',' '.join(f'{x:.5f},{y:.5f}' for x,y in line))
    lane.set('length',f'{size:.5f}');lane.set('speed',f'{max(speed,.01):.5f}')
