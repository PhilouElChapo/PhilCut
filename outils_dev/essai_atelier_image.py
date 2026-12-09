"""Essai réel des modèles de l'Atelier image (1.4.66), lancé par GitHub Actions (essai_atelier_image.yml) :
- « objet_sam2 » (SAM 2 tiny, export ONNX samexporter) : un clic au centre d'un objet net donne son contour (IoU > 0,7) ;
- « debruiter_scunet » (SCUNet, export ONNX Heliosoph, 1.4.75) : une scène bruitée (σ = 20) gagne plus de 6 dB de PSNR ;
- « effacer_lama » (LaMa, export ONNX de Carve) : un disque rouge sur un ciel dégradé disparaît (la zone reprend la couleur du
  ciel) et le reste de l'image ne bouge pas.
Les sessions ONNX passent par app/atelier_image.py (les mêmes fonctions que PhilCut) ; seuls les chemins des modèles sont
donnés à la main. Usage : python outils_dev/essai_atelier_image.py <dossier de travail>"""
import os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cv2
import numpy as np
from app import atelier_image as AI

SAM = "https://huggingface.co/vietanhdev/segment-anything-2-onnx-models/resolve/main/"
FICHIERS = {("objet_sam2", "encodeur"): SAM + "sam2_hiera_tiny.encoder.onnx",
            ("objet_sam2", "decodeur"): SAM + "sam2_hiera_tiny.decoder.onnx",
            ("effacer_lama", "modele"): "https://huggingface.co/Carve/LaMa-ONNX/resolve/main/lama_fp32.onnx",
            ("debruiter_scunet", "modele"): "https://huggingface.co/Heliosoph/scunet-onnx/resolve/main/scunet_color_real_psnr.onnx",
            ("debruiter_scunet", "donnees"): "https://huggingface.co/Heliosoph/scunet-onnx/resolve/main/scunet_color_real_psnr.onnx.data"}


def telecharger(d):
    chemins = {}
    for k, url in FICHIERS.items():
        p = os.path.join(d, os.path.basename(url))
        if not os.path.exists(p):
            t = time.time()
            urllib.request.urlretrieve(url, p)
            print(f"{k} : {os.path.getsize(p) / 1e6:.0f} Mo en {time.time() - t:.0f} s")
        chemins[k] = p
    return chemins


def scene():
    H, L = 540, 960
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
    ciel = (np.array([235, 180, 120], np.float32) * (1 - y) + np.array([250, 225, 200], np.float32) * y)
    img = np.repeat(ciel, L, axis=1).astype(np.uint8)
    cv2.rectangle(img, (0, 420), (L, H), (60, 120, 70), -1)            # une prairie
    cv2.circle(img, (480, 230), 70, (30, 30, 210), -1)                   # l'objet : un disque rouge
    return np.dstack([img, np.full((H, L), 255, np.uint8)])


def main(d):
    os.makedirs(d, exist_ok=True)
    chemins = telecharger(d)
    import onnxruntime as ort
    sessions = {k: ort.InferenceSession(p, providers=["CPUExecutionProvider"]) for k, p in chemins.items() if k[1] != "donnees"}
    for k, s in sessions.items():
        print(k, "entrées :", [(i.name, i.type, i.shape) for i in s.get_inputs()], "sorties :", [(o.name, o.shape) for o in s.get_outputs()])
    AI._session = lambda cle, role, params=None: sessions[(cle, role)]
    img = scene()
    vrai = np.zeros(img.shape[:2], np.uint8)
    cv2.circle(vrai, (480, 230), 70, 255, -1)
    ok = True
    # SAM 2 : un clic au centre
    AI.modele_labo = lambda genre, params=None: {"masque": "objet_sam2", "effacer": "effacer_lama",
                                                 "debruiter": "debruiter_scunet"}.get(genre)
    t = time.time()
    m, meth = AI.masque_clic(img, 480, 230)
    a, b = m > 127, vrai > 127
    iou = float((a & b).sum()) / max(1, float((a | b).sum()))
    print(f"SAM 2 : méthode {meth}, IoU {iou:.3f} en {time.time() - t:.1f} s")
    cv2.imwrite(os.path.join(d, "sam2_masque.png"), m)
    ok &= meth == "sam2" and iou > 0.7
    # LaMa : effacer le disque
    t = time.time()
    r, meth = AI.effacer_local_methode(img, vrai)
    zone = r[:, :, :3][vrai > 127].astype(np.float32)
    rouge = float((zone[:, 2] - zone[:, :2].mean(1)).mean())
    ciel_attendu = img[:, :, :3][150:310, 300:380].reshape(-1, 3).astype(np.float32).mean(0)
    ecart = float(np.abs(zone.mean(0) - ciel_attendu).mean())
    dehors = float(np.abs(r[:, :, :3].astype(int) - img[:, :, :3].astype(int))[cv2.dilate(vrai, np.ones((25, 25), np.uint8)) == 0].max())
    print(f"LaMa : méthode {meth}, rouge restant {rouge:.1f}, écart au ciel {ecart:.1f}, hors zone {dehors:.0f} en {time.time() - t:.1f} s")
    cv2.imwrite(os.path.join(d, "lama_resultat.png"), r)
    ok &= meth == "lama" and rouge < 30 and ecart < 30 and dehors == 0
    # SCUNet (1.4.75) : la scène avec un bruit gaussien (σ = 20) ; le bruit doit nettement baisser
    rng = np.random.default_rng(5)
    propre = img[:, :, :3].astype(np.float32)
    bruite = np.clip(propre + rng.normal(0, 20, propre.shape), 0, 255).astype(np.uint8)
    t = time.time()
    r, meth = AI.debruiter(np.dstack([bruite, img[:, :, 3]]), 1.0)

    def psnr(a):
        return 10 * np.log10(255.0 ** 2 / max(1e-6, float(((a.astype(np.float32) - propre) ** 2).mean())))
    print(f"SCUNet : méthode {meth}, PSNR {psnr(bruite):.1f} dB avant, {psnr(r[:, :, :3]):.1f} dB après, en {time.time() - t:.1f} s")
    cv2.imwrite(os.path.join(d, "scunet_resultat.png"), np.hstack([bruite, r[:, :, :3]]))
    ok &= meth == "scunet" and psnr(r[:, :, :3]) > psnr(bruite) + 6
    print("RESULTAT", "OK" if ok else "ECHEC")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "essai_atelier"))
