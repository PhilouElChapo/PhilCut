"""1.4.121 : ce que contient un GLB de pièces (OmniPart sur fal : exploded_parts.glb et mesh_textured.glb), lu par le vrai
Blender dans GitHub Actions (le poste de dev ne peut pas télécharger chez fal). Imprime chaque objet : nom, type, parent,
sommets, centre et taille, matériaux et textures. Usage : python outils_dev/sonde_glb.py <dossier> (après essai_blender)."""
import os, subprocess, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

EXEMPLES = {"exploded_parts.glb": "https://v3b.fal.media/files/b/zebra/RWYVShZ2JINskyiH9rjcJ_exploded_parts.glb"}

DANS_BLENDER = r'''
import bpy, sys
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[sys.argv.index("--") + 1])
obs = list(bpy.context.scene.objects)
print("SONDE objets", len(obs))
for o in obs:
    if o.type == "MESH":
        mw = o.matrix_world
        cs = [mw @ Vector(c) for c in o.bound_box]
        mn = Vector((min(c.x for c in cs), min(c.y for c in cs), min(c.z for c in cs)))
        mx = Vector((max(c.x for c in cs), max(c.y for c in cs), max(c.z for c in cs)))
        mats = []
        for m in o.data.materials:
            imgs = [n.image.name + f" {n.image.size[0]}x{n.image.size[1]}" for n in (m.node_tree.nodes if m and m.use_nodes else [])
                    if n.type == "TEX_IMAGE" and n.image]
            mats.append(f"{m.name if m else None}:{imgs}")
        print(f"SONDE {o.name!r} parent={o.parent.name if o.parent else None} sommets={len(o.data.vertices)} "
              f"centre={tuple(round(v, 3) for v in (mn + mx) / 2)} taille={tuple(round(v, 3) for v in mx - mn)} "
              f"couleurs_sommets={len(o.data.color_attributes)} materiaux={mats}")
    else:
        print(f"SONDE {o.name!r} type={o.type} parent={o.parent.name if o.parent else None} enfants={len(o.children)}")
'''


def main(d):
    from app import blender as BL
    os.environ.setdefault("PHILCUT_IA_DOSSIER", os.path.abspath(os.path.join(d, "ia")))
    exe = BL.trouver({}) or BL.installer(lambda f, t="": None)
    script = os.path.join(d, "sonde_dans_blender.py")
    open(script, "w").write(DANS_BLENDER)
    for nom, url in EXEMPLES.items():
        ch = os.path.join(d, nom)
        try:
            urllib.request.urlretrieve(url, ch)
        except Exception as e:      # noqa: BLE001
            print(f"{nom} : téléchargement raté ({e})")
            continue
        print(f"===== {nom} : {os.path.getsize(ch) / 1e6:.1f} Mo")
        r = subprocess.run([exe, "-b", "--factory-startup", "-noaudio", "-P", script, "--", ch], capture_output=True, text=True,
                           errors="replace")
        for l in (r.stdout + r.stderr).splitlines():
            if l.startswith("SONDE") or "Error" in l:
                print(l[:400])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "essai_blender"))
