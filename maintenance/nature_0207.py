"""Polish the existing Dion material generator without changing level geometry."""
from pathlib import Path
import sys
original=Path(sys.argv[1])
s=original.read_text(encoding="utf-8")
old='    if node["name"]=="Garden":cat[(r>green*1.12)&(green>b*1.18)]="bark"'
# Replace the material classification just before texture coordinates are emitted.
if s.count('    uv=g.accessor(project_uv(p,n,2.7 if node["name"] in ("ground","Body") else 1.7),"VEC2")')!=1:
    raise RuntimeError("Dion UV anchor changed")
anchor='    uv=g.accessor(project_uv(p,n,2.7 if node["name"] in ("ground","Body") else 1.7),"VEC2")'
s=s.replace(anchor,'''    # Ground and foliage are part of a merged landscape mesh. Use the actual
    # triangle elevation as well as painted colour, rather than treating trees as grass.
    heights=p[:,1].reshape(-1,3).mean(axis=1)
    vegetation=(green>r*1.08)&(green>b*1.14)
    if node["name"]=="Body":
        cat[vegetation&(heights>2.0)]="foliage"
        cat[(r>green*1.30)&(green>b*1.10)&(heights>1.0)]="bark"
    if node["name"]=="Garden":
        cat[vegetation]="foliage"
        cat[(r>green*1.25)&(green>b*1.10)]="bark"
    # Smooth only foliage normals. Preserve the authored road, river, bridge,
    # building geometry and all obstacle bounds exactly.
    foliage=np.repeat(cat=="foliage",3)
    if foliage.any():
        keys=np.round(p[foliage]*10000).astype(np.int64)
        _,inv=np.unique(keys,axis=0,return_inverse=True)
        sums=np.zeros((int(inv.max())+1,3),dtype=np.float64)
        np.add.at(sums,inv,n[foliage])
        norms=np.linalg.norm(sums,axis=1,keepdims=True)
        smooth=sums/np.maximum(norms,1e-8)
        candidate=smooth[inv]
        good=np.linalg.norm(candidate,axis=1)>.9
        merged=n[foliage].copy()
        merged[good]=candidate[good]
        n[foliage]=merged
        a["NORMAL"]=g.accessor(n,"VEC3")
    '''+anchor.lstrip(),1)
sys.argv=[str(original),sys.argv[2]]
exec(compile(s,str(original),"exec"),{"__name__":"__main__","__file__":str(original)})
