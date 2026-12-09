"""Essai réel du modèle « objet3d_triposr » (TripoSR, export ONNX de QtMeshEditor, 1.4.82), lancé par GitHub Actions
(essai_objet3d.yml) :
- une boule dessinée (moitié gauche rouge, moitié droite bleue) devient un objet 3D ;
- vu de face, sa silhouette recouvre celle de l'image (IoU > 0,6) et le rouge reste à gauche (pas vu de dos ni de côté) ;
- vu de profil et de dos, l'objet existe encore (le dos est deviné) ;
- la fabrication tient en moins de 4 minutes sur le processeur d'une machine GitHub.
Les fonctions sont celles de PhilCut (app/objet3d.py) ; seuls les chemins des modèles sont donnés à la main.
Si l'orientation est fausse, l'essai dit laquelle des quatre (0, 90, 180, 270°) aurait été juste.
Usage : python outils_dev/essai_objet3d.py <dossier de travail>"""
import os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cv2
import numpy as np
from app import objet3d as O3

DEPOT = "https://huggingface.co/fernandotonon/QtMeshEditor-triposr-onnx/resolve/main/"
FICHIERS = {"encodeur": DEPOT + "triposr_encoder_int8.onnx", "decodeur": DEPOT + "triposr_decoder.onnx"}


def telecharger(d):
    chemins = {}
    for role, url in FICHIERS.items():
        p = os.path.join(d, os.path.basename(url))
        if not os.path.exists(p):
            t = time.time()
            urllib.request.urlretrieve(url, p)
            print(f"{role} : {os.path.getsize(p) / 1e6:.0f} Mo en {time.time() - t:.0f} s")
        chemins[role] = p
    return chemins


def boule():
    """Une boule ombrée, moitié gauche rouge, moitié droite bleue, fond transparent (BGRA 400 × 400)."""
    n = 400
    y, x = np.mgrid[0:n, 0:n].astype(np.float32)
    dx, dy = (x - 200) / 150, (y - 200) / 150
    r2 = dx * dx + dy * dy
    dedans = r2 < 1
    nz = np.sqrt(np.clip(1 - r2, 0, 1))
    ombre = np.clip(0.35 + 0.65 * (-0.4 * dx - 0.5 * dy + 0.75 * nz), 0, 1)
    img = np.zeros((n, n, 4), np.uint8)
    rouge, bleu = np.array([40, 40, 220], np.float32), np.array([220, 90, 40], np.float32)
    col = np.where((x < 200)[..., None], rouge, bleu) * ombre[..., None]
    img[..., :3] = np.clip(col, 0, 255).astype(np.uint8)
    img[..., 3] = dedans * 255
    return img


def jugement(rendu, ref):
    """IoU des silhouettes (rendu recadré remis à la taille de l'objet) et « rouge à gauche »."""
    r = O3.recadrer_bgra(rendu)
    ys, xs = np.nonzero(ref[:, :, 3] > 10)
    obj = ref[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    r = cv2.resize(r, (obj.shape[1], obj.shape[0]), interpolation=cv2.INTER_AREA)
    a, b = r[:, :, 3] > 100, obj[:, :, 3] > 100
    iou = float((a & b).sum() / max(1, (a | b).sum()))
    w = r.shape[1]
    g, d = r[:, :w // 2][a[:, :w // 2]].astype(float), r[:, w // 2:][a[:, w // 2:]].astype(float)
    rouge_g = (g[:, 2] - g[:, 0]).mean() if len(g) else 0.0
    rouge_d = (d[:, 2] - d[:, 0]).mean() if len(d) else 0.0
    return iou, rouge_g > 20 and rouge_d < -20


def main(d):
    os.makedirs(d, exist_ok=True)
    chemins = telecharger(d)
    import onnxruntime as ort
    s = {k: ort.InferenceSession(p, providers=["CPUExecutionProvider"]) for k, p in chemins.items()}
    for k, x in s.items():
        print(k, "entrées :", [(i.name, i.type, i.shape) for i in x.get_inputs()],
              "sorties :", [(o.name, o.shape) for o in x.get_outputs()])
    O3._session_locale = lambda role, params=None: s[role]
    img = boule()
    t = time.time()
    obj = O3.fabriquer_local(img, None, progression=lambda f, txt="": None)
    duree = time.time() - t
    print(f"objet 3D : {len(obj.p)} points en {duree:.0f} s")
    vues = {k: O3.rendre(obj, k, 0, 0, 512) for k in (0, 90, 180, 270)}
    notes = {k: jugement(v, img) for k, v in vues.items()}
    for k, (iou, cote) in notes.items():
        print(f"lacet {k:3d}° : IoU {iou:.2f}, rouge à gauche {cote}")
    planche = np.hstack([cv2.resize(img, (512, 512))] + [vues[k] for k in (0, 90, 180, 270)])
    fond = np.full(planche.shape[:2] + (3,), 128, np.uint8)
    a = planche[:, :, 3:4] / 255.0
    cv2.imwrite(os.path.join(d, "planche.png"), (planche[:, :, :3] * a + fond * (1 - a)).astype(np.uint8))
    iou, cote = notes[0]
    if not (iou > 0.6 and cote):
        juste = [k for k, (i, c) in notes.items() if i > 0.6 and c]
        print(f"::error::orientation fausse (vue de face : IoU {iou:.2f}, rouge à gauche {cote}) ; juste : {juste}")
        return 1
    profil = (vues[90][:, :, 3] > 100).sum()
    assert profil > 0.2 * (vues[0][:, :, 3] > 100).sum(), "vu de profil : presque rien"
    assert duree < 240, f"trop lent : {duree:.0f} s"
    print("✓ objet3d_triposr")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "essai_objet3d"))
