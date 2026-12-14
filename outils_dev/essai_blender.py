"""Essai réel du brouillon 3D (1.4.88), lancé par GitHub Actions (essai_blender.yml) :
- l'archive Windows de Blender que PhilCut téléchargera existe bien sur blender.org (une des VERSIONS) ;
- Blender pour Linux est téléchargé et décompressé par app.blender.installer, comme chez l'utilisateur ;
- la montre qui se démonte (brouillon3d.exemple_montre) est rendue par Blender en MP4, avec la position des pièces ;
- les pièces s'écartent bien (le verre monte de plus de 10 % de l'image entre 2 s et 4,5 s) et restent dans l'image au début.
Une planche (planche.png) montre quatre instants.
Usage : python outils_dev/essai_blender.py <dossier de travail>"""
import os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main(d):
    os.makedirs(d, exist_ok=True)
    os.environ["PHILCUT_IA_DOSSIER"] = os.path.abspath(os.path.join(d, "ia"))
    from app import blender as BL, brouillon3d as B3, moteur
    trouvee = None
    for v in BL.VERSIONS:
        try:
            with urllib.request.urlopen(urllib.request.Request(BL.adresse(v, "windows"), method="HEAD",
                                                               headers={"User-Agent": "PhilCut"}), timeout=30) as r:
                print(f"Windows {v} : {int(r.headers.get('Content-Length') or 0) / 1e6:.0f} Mo")
                trouvee = v
                break
        except Exception as e:      # noqa: BLE001
            print(f"Windows {v} : absente ({e})")
    assert trouvee, "aucune archive Windows trouvée"
    t = time.time()
    exe = BL.installer(lambda f, txt="": None)
    print(f"Blender Linux installé en {time.time() - t:.0f} s : {exe}")
    sc = B3.exemple_montre()
    t = time.time()
    r = B3.fabriquer(sc, os.path.join(d, "montre.mp4"), {}, lambda f, txt="": None)
    duree = float(moteur.sonder(r["video"])["duree"])
    print(f"brouillon rendu en {time.time() - t:.0f} s, {duree:.2f} s de vidéo")
    assert abs(duree - sc["duree"]) < 0.3, duree
    v2 = B3.position(r["positions"], 2.0, "verre")
    v4 = B3.position(r["positions"], 4.5, "verre")
    b0 = B3.position(r["positions"], 0.0, "boitier")
    print("verre à 2 s :", v2, "à 4,5 s :", v4, "boîtier au début :", b0)
    assert v2 and v4 and v2[1] - v4[1] > 0.10, "les pièces ne s'écartent pas"
    assert b0 and 0 < b0[0] < 1 and 0 < b0[1] < 1, "la montre n'est pas dans l'image"
    moteur.lancer(["-y", "-v", "error", "-i", r["video"], "-vf", "fps=0.5,scale=640:-2,tile=2x2", "-frames:v", "1",
                   os.path.join(d, "planche.png")])
    print("✓ brouillon 3D")
    essai_dessin(d)
    return 0


def essai_dessin(d):
    """1.4.106 : un avion en pièces grises, habillé par un dessin (jaune avec une bande rouge) projeté depuis la caméra ;
    au début l'avion doit être jaune et rouge, plus gris ; ensuite les pièces s'écartent avec leur morceau de dessin."""
    from PySide6.QtGui import QImage, QPainter, QColor
    from PySide6.QtCore import Qt, QRectF
    from app import brouillon3d as B3, moteur
    dessin = os.path.join(d, "piper.png")
    q = QImage(800, 400, QImage.Format_ARGB32)
    q.fill(Qt.transparent)
    p = QPainter(q)
    p.setBrush(QColor("#ffc21a"))
    p.drawRoundedRect(QRectF(60, 140, 680, 140), 60, 60)
    p.setBrush(QColor("#e8401c"))
    p.drawRect(QRectF(60, 200, 680, 30))
    p.end()
    q.save(dessin)
    gris = "#8a8a8a"
    # 1.4.110 : les formes profilées (fuseau, aile, hélice, roue, capot)
    pieces = [("fuselage", "fuseau", [6, 1.0, 1.0], [0, 0, 1.2], [0, 0, 0], [0, 0, 2.4]),
              ("aile", "aile", [1.4, 8, 0.2], [0.4, 0, 1.4], [0, 0, 0], [0.4, 0, 3.6]),
              ("derive", "aile", [0.9, 1.3, 0.15], [-2.7, 0, 2.0], [90, 0, 0], [-4.2, 0, 3.0]),
              ("helice", "helice", [0.2, 2.2, 2.2], [3.1, 0, 1.2], [0, 0, 0], [4.6, 0, 1.2]),
              ("roue_g", "roue", [0.6, 0.25, 0.6], [0.8, 0.9, 0.3], [0, 0, 0], [0.8, 2.4, -0.2]),
              ("roue_d", "roue", [0.6, 0.25, 0.6], [0.8, -0.9, 0.3], [0, 0, 0], [0.8, -2.4, -0.2]),
              ("verriere", "capot", [1.3, 0.8, 0.5], [0.9, 0, 1.75], [0, 0, 0], [0.9, 0, 3.4])]
    objets = [{"id": i, "forme": f, "dims": dims, "couleur": gris, "dessin": "piper",
               "cles": [{"t": 0, "pos": pos, "rot": rot}, {"t": 1, "pos": pos, "rot": rot}, {"t": 3, "pos": loin, "rot": rot}]}
              for i, f, dims, pos, rot, loin in pieces]
    sc = {"duree": 3, "cadence": 12, "taille": [960, 540], "fond": "#a9c4dd", "sol": True, "objets": objets, "principal": "fuselage",
          "camera": {"cles": [{"t": 0, "pos": [1, -12, 2.5], "vise": [0, 0, 1.6], "focale": 35}]}}
    from app import blender as BL
    import subprocess
    vrai = BL.rendre

    def espion(scene_json, *a, **k):
        import json
        sj = json.load(open(scene_json, encoding="utf-8"))
        print("textures :", sj.get("textures"), [(o["id"], o.get("dessin")) for o in sj["objets"]])
        dd = os.path.join(d, "bavard")
        os.makedirs(dd, exist_ok=True)
        r = subprocess.run([BL.trouver({}), "-b", "--factory-startup", "-noaudio", "-P", BL.script(), "--", scene_json, dd,
                            "workbench"], capture_output=True, text=True, errors="replace")
        for l in (r.stdout + r.stderr).splitlines():
            if not l.startswith(("Fra:", "PHILCUT_IMAGE")) and l.strip():
                print("[blender]", l[:300])
            assert "PHILCUT_FORME_RATEE" not in l, l
        return vrai(scene_json, *a, **k)
    BL.rendre = espion
    r = B3.fabriquer(sc, os.path.join(d, "avion.mp4"), {}, lambda f, txt="": None, dessins={"piper": dessin})
    BL.rendre = vrai
    im = QImage(r["premiere"])
    x, y = int(im.width() * 0.5), int(im.height() * 0.45)
    jaunes = 0
    for dx in range(-200, 201, 20):
        for dy in range(-40, 41, 10):
            c = im.pixelColor(x + dx, y + dy)
            if c.red() > 110 and c.red() - c.blue() > 60:          # jaune ou rouge, même ombré
                jaunes += 1
    print("pixels jaunes ou rouges au centre :", jaunes)
    for yy in (0.3, 0.4, 0.45, 0.5, 0.6):
        print(yy, [im.pixelColor(int(im.width() * xx), int(im.height() * yy)).name() for xx in (0.2, 0.35, 0.5, 0.65, 0.8)])
    moteur.lancer(["-y", "-v", "error", "-i", r["video"], "-vf", "fps=1,scale=640:-2,tile=2x2", "-frames:v", "1",
                   os.path.join(d, "avion_planche.png")])
    assert jaunes > 20, "le dessin n'est pas projeté sur l'avion"
    print("✓ dessin projeté")
    essai_recadrage(d, objets)


def essai_recadrage(d, objets):
    """1.4.116 : la caméra collée sous l'avion (seule une roue se voyait) est reculée : l'avion entier tient dans l'image."""
    from app import brouillon3d as B3
    sc = {"duree": 2, "cadence": 8, "taille": [960, 540], "fond": "#a9c4dd", "sol": True, "principal": "fuselage",
          "objets": [dict(o, dessin=None, cles=[o["cles"][0]]) for o in objets],
          "camera": {"cles": [{"t": 0, "pos": [0.8, -1.2, -0.2], "vise": [0.8, 0, 0.3], "focale": 35}]}}
    r = B3.fabriquer(sc, os.path.join(d, "recadre.mp4"), {}, lambda f, txt="": None)
    f = B3.position(r["positions"], 0.5, "fuselage")
    print("fuselage recadré :", f)
    assert f and 0.0 <= f[2] and f[4] <= 1.0 and 0.0 <= f[3] and f[5] <= 1.0, "l'avion déborde encore de l'image"
    print("✓ caméra recadrée")
    essai_glb_en_pieces(d)


FAIRE_GLB = r'''
import bpy, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
for i, (x, z) in enumerate([(0, 0), (0.6, 0), (-0.6, 0), (0, 0.5)]):
    bpy.ops.mesh.primitive_cube_add(size=0.4, location=(x, 0, z))
    bpy.context.active_object.name = f"piece{i}"
bpy.ops.export_scene.gltf(filepath=sys.argv[sys.argv.index("--") + 1], export_format="GLB")
'''


def essai_glb_en_pieces(d):
    """1.4.121 : un objet en vraies pièces (comme OmniPart) : importé à la taille voulue, gris, éclaté puis remonté."""
    import subprocess
    from app import blender as BL, brouillon3d as B3, pieces3d as P3
    glb = os.path.join(d, "pieces", "objet.glb")
    os.makedirs(os.path.dirname(glb), exist_ok=True)
    script = os.path.join(d, "faire_glb.py")
    open(script, "w").write(FAIRE_GLB)
    subprocess.run([BL.trouver({}), "-b", "--factory-startup", "-noaudio", "-P", script, "--", glb], check=True,
                   capture_output=True)
    print("pièces dans le GLB :", P3.compter(glb))
    assert P3.compter(glb) == 4
    sc = {"duree": 3, "cadence": 8, "taille": [960, 540], "fond": "#a9c4dd", "sol": True, "principal": "avion",
          "objets": [{"id": "avion", "forme": "glb", "fichier": glb, "dims": [3, 3, 3], "cles": [{"t": 0, "pos": [0, 0, 1.5]}],
                      "eclatement": [{"t": 0, "ecart": 0}, {"t": 0.5, "ecart": 0}, {"t": 1.5, "ecart": 1.5},
                                     {"t": 2, "ecart": 1.5}, {"t": 3, "ecart": 0}]}],
          "camera": {"cles": [{"t": 0, "pos": [0, -12, 3], "vise": [0, 0, 1.5], "focale": 35}]}}
    sc = B3.valider(sc, [os.path.dirname(glb)])
    assert sc["objets"][0]["forme"] == "glb" and sc["objets"][0]["eclatement"], sc["objets"][0]
    r = B3.fabriquer(sc, os.path.join(d, "eclate.mp4"), {}, lambda f, txt="": None)
    a0, a1, a3 = (B3.position(r["positions"], t, "avion") for t in (0.2, 1.8, 2.95))
    l0, l1, l3 = (x[4] - x[2] for x in (a0, a1, a3))
    print(f"largeur de l'objet à l'image : monté {l0:.3f}, éclaté {l1:.3f}, remonté {l3:.3f}")
    assert l1 > l0 * 1.4, "les pièces ne s'écartent pas"
    assert abs(l3 - l0) < 0.02, "l'objet ne se remonte pas"
    moteur_planche(r["video"], os.path.join(d, "eclate_planche.png"))
    print("✓ objet en pièces éclaté et remonté")
    essai_eclate_3d(d, glb)


def _boite(img, fond):
    """Largeur et hauteur (0 à 1) de ce qui n'est pas le fond dans l'image rendue."""
    import numpy as np
    coins = np.concatenate([img[:4, :4, :3].reshape(-1, 3), img[:4, -4:, :3].reshape(-1, 3), img[-4:, :4, :3].reshape(-1, 3),
                            img[-4:, -4:, :3].reshape(-1, 3)])
    ref = np.median(coins, axis=0)                     # le fond tel que Blender l'a rendu
    print("fond attendu", fond, "rendu (BGR)", ref.tolist())
    ecart = np.abs(img[:, :, :3].astype(int) - ref).sum(axis=2) > 30
    ys, xs = np.nonzero(ecart)
    if not len(xs):
        return 0.0, 0.0
    return (xs.max() - xs.min()) / img.shape[1], (ys.max() - ys.min()) / img.shape[0]


def essai_eclate_3d(d, glb):
    """1.4.132 : l'éclaté d'une photo par la 3D : les quatre faces, l'image en pile et en explosion, la vidéo ; puis l'objet
    OmniPart réel de l'exemple fal, s'il se télécharge."""
    import cv2
    from app import eclate_3d as E3, moteur
    fond = "#202020"
    faces = E3.vues({}, glb, (600, 400), fond)
    larg = [round(_boite(f, fond)[0], 3) for f in faces]
    print("faces (largeur de l'objet) :", larg)
    assert len(faces) == 4 and max(larg) > 1.6 * min(larg), "les quatre faces ne tournent pas autour de l'objet"
    peu = E3.image({}, glb, (600, 400), fond, 0.2, "pile")
    pile = E3.image({}, glb, (600, 400), fond, 1.5, "pile")
    expl = E3.image({}, glb, (600, 400), fond, 1.5, "explosion")
    hp, hpile, (lx, _hx) = _boite(peu, fond)[1], _boite(pile, fond)[1], _boite(expl, fond)
    print(f"pile : hauteur {hp:.3f} (écart 0,2) → {hpile:.3f} (écart 1,5) ; explosion : largeur {lx:.3f} ; image {pile.shape}")
    assert pile.shape[:2] == (400, 600)
    assert tuple(int(v) for v in pile[2, 2, :3]) == (32, 32, 32), ("fond", pile[2, 2])      # 1.4.134 : le fond de la photo
    assert hpile > hp * 1.15, "la pile ne monte pas"
    v = E3.video({}, glb, (600, 400), fond, os.path.join(d, "explosion3d.mp4"), 1.2, "explosion")
    print("vidéo :", moteur.sonder(v).get("duree"))
    cv2.imwrite(os.path.join(d, "eclate3d_pile.png"), pile)
    try:
        import urllib.request
        from outils_dev.sonde_glb import EXEMPLES
        vrai = os.path.join(d, "omnipart.glb")
        urllib.request.urlretrieve(EXEMPLES["exploded_parts.glb"], vrai)
        for mvt in ("pile", "explosion"):
            im = E3.image({}, vrai, (800, 800), fond, 1.0, mvt, 0, 0.38)
            lb, hb = _boite(im, fond)
            couleurs = len(np.unique((im[:, :, :3] // 32).reshape(-1, 3), axis=0)) if (np := __import__("numpy")) else 0
            print(f"OmniPart réel, {mvt} : objet {lb:.3f} × {hb:.3f} de l'image, {couleurs} teintes (textures)")
            cv2.imwrite(os.path.join(d, f"omnipart_{mvt}.png"), im)
    except Exception as e:      # noqa: BLE001 : l'exemple fal est un plus, pas une condition
        print("OmniPart réel non essayé :", e)
    print("✓ éclaté 3D d'une photo")


def moteur_planche(video, sortie):
    from app import moteur
    moteur.lancer(["-y", "-v", "error", "-i", video, "-vf", "fps=2,scale=480:-2,tile=3x2", "-frames:v", "1", sortie])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "essai_blender"))
