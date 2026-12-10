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
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "essai_blender"))
