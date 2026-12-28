"""GLB de mentira no formato do KiCad (metros, Y para cima): a chapa da placa e uma peça em cima do U5."""
import json, struct, sys


def caixa(x0, x1, y0, y1, z0, z1):
    v = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    f = [0,1,3,0,3,2, 4,6,7,4,7,5, 0,4,5,0,5,1, 2,3,7,2,7,6, 0,2,6,0,6,4, 1,5,7,1,7,3]
    return v, f


def fazer(saida, w=63.395, h=46.449):
    partes = [caixa(.1, .1 + w/1e3, -.0016, 0, .05, .05 + h/1e3)]
    # U5 fica a (2,47; -0,65) mm do centro da placa; no glTF o Z cresce para baixo
    cx, cz = .1 + w/2e3 + 2.47e-3, .05 + h/2e3 + .65e-3
    partes.append(caixa(cx-.0035, cx+.0035, 0, .0014, cz-.0035, cz+.0035))
    b, views, acc, meshes, nodes = b"", [], [], [], []
    for i, (v, f) in enumerate(partes):
        for d, t in ((b"".join(struct.pack("<3f", *p) for p in v), 34962), (struct.pack(f"<{len(f)}H", *f), 34963)):
            views.append(dict(buffer=0, byteOffset=len(b), byteLength=len(d), target=t)); b += d + b"\0" * (-len(d) % 4)
        acc += [dict(bufferView=2*i, componentType=5126, count=8, type="VEC3", min=[min(p[k] for p in v) for k in range(3)], max=[max(p[k] for p in v) for k in range(3)]), dict(bufferView=2*i+1, componentType=5123, count=36, type="SCALAR")]
        meshes.append(dict(primitives=[dict(attributes=dict(POSITION=2*i), indices=2*i+1)])); nodes.append(dict(mesh=i))
    j = json.dumps(dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0, 1])], nodes=nodes, meshes=meshes, accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(b))])).encode()
    j += b" " * (-len(j) % 4)
    open(saida, "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(j) + len(b)) + struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(b), 0x004E4942) + b)


if __name__ == "__main__":
    fazer(sys.argv[1])
    fazer(sys.argv[1].replace(".glb", "-outra.glb"), 90, 40)
