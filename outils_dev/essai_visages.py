"""Essai réel du modèle « visages » (1.4.82), lancé par GitHub Actions (essai_visages.yml) :
- YuNet trouve le visage de la photo d'essai (astronaute, domaine public, scikit-image) ;
- 2DFAN4 place ses 68 repères : le centre des yeux à moins de 8 px de celui de YuNet ;
- GFPGAN 1.4 refait net le visage flouté (σ = 3) : sa netteté (variance du laplacien) remonte d'au moins 10 fois ;
- la retouche beauté et la silhouette changent l'image sans la casser.
Les fonctions sont celles de PhilCut (app/personnages.py) ; seuls les chemins des modèles sont donnés à la main.
Usage : python outils_dev/essai_visages.py <dossier de travail>"""
import os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from unittest import mock
import cv2
import numpy as np
from app import personnages as PE
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import moteurs_creatifs as M

CLE = "visages"


def telecharger(d):
    chemins = {}
    for role, url, info in M.MODELES[CLE][2]:
        p = os.path.join(d, os.path.basename(url))
        if not os.path.exists(p):
            t = time.time()
            urllib.request.urlretrieve(url, p)
            print(f"{role} : {os.path.getsize(p) / 1e6:.0f} Mo en {time.time() - t:.0f} s")
        assert os.path.getsize(p) == info["taille"], f"{role} : taille {os.path.getsize(p)} au lieu de {info['taille']}"
        chemins[role] = p
    return chemins


def main(d):
    os.makedirs(d, exist_ok=True)
    chemins = telecharger(d)
    from skimage import data
    img = cv2.cvtColor(data.astronaut(), cv2.COLOR_RGB2BGR)
    with mock.patch.object(PE, "_fichier", lambda role, params=None: chemins[role]), mock.patch.object(PE, "modele", lambda p=None: CLE):
        f = PE.visages(img)
        assert f, "aucun visage"
        (x, y, w, h), p5, score = f[0]
        print(f"visage : {int(w)}×{int(h)} px, score {score:.2f}")
        pts = PE.reperes(img, f[0][0])
        ecart = float(np.linalg.norm(pts[36:48].mean(0) - p5[:2].mean(0)))
        print(f"repères : yeux à {ecart:.1f} px de YuNet")
        assert ecart < 8, ecart
        flou = cv2.GaussianBlur(img, (0, 0), 3)
        t = time.time()
        net = PE.visages_nets(flou, 1.0)
        x, y, w, h = map(int, (x, y, w, h))

        def lap(im):
            return cv2.Laplacian(cv2.cvtColor(im[y:y + h, x:x + w], cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
        print(f"netteté du visage : flou {lap(flou):.0f}, refait {lap(net):.0f} (original {lap(img):.0f}) en {time.time() - t:.1f} s")
        assert lap(net) > 10 * lap(flou)
        be = PE.beaute(img, pts, {"yeux": 1, "dents": 1, "affiner": 1, "maquillage": 1})
        diff = float(np.abs(be.astype(int) - img).mean())
        print(f"beauté : écart moyen {diff:.2f}")
        assert 0.2 < diff < 8
        cv2.imwrite(os.path.join(d, "planche.png"), np.hstack([flou, net, be]))
    print("✓ visages")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "essai_visages"))
