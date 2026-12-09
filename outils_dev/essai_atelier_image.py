"""Essai réel des modèles de l'Atelier image (1.4.66), lancé par GitHub Actions (essai_atelier_image.yml) :
- « objet_sam2 » (SAM 2 tiny, export ONNX samexporter) : un clic au centre d'un objet net donne son contour (IoU > 0,7) ;
- « debruiter_scunet » (SCUNet, export ONNX Heliosoph, 1.4.75) : une scène bruitée (σ = 20) gagne plus de 6 dB de PSNR ;
- « deflouter_nafnet » (NAFNet, export ONNX du zoo d'OpenCV, 1.4.82) : une scène nette (texte, damier) floutée par un bougé
  horizontal de 9 px (la photo de l'astronaute, domaine public) redevient plus nette : au moins 0,8 dB de PSNR gagnés, et mieux qu'OpenCV (essai du 09/12 : +1,0 dB
  sur la photo ; sur du texte noir sur blanc, pas de gain : l'export d'OpenCV est un NAFNet léger) ;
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
            ("debruiter_scunet", "donnees"): "https://huggingface.co/Heliosoph/scunet-onnx/resolve/main/scunet_color_real_psnr.onnx.data",
            ("deflouter_nafnet", "modele"): "https://huggingface.co/opencv/deblurring_nafnet/resolve/main/deblurring_nafnet_2025may.onnx"}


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
                                                 "debruiter": "debruiter_scunet", "deflouter": "deflouter_nafnet"}.get(genre)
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
    # NAFNet (1.4.82) : une photo nette (astronaute, domaine public) et une scène de texte, floutées par un bougé horizontal
    from skimage import data
    noyau = np.zeros((9, 9), np.float32)
    noyau[4, :] = 1 / 9
    texte = np.full((360, 640, 3), 235, np.uint8)
    for k, mot in enumerate(("PhilCut 1.4.82", "Deflouter une photo", "NAFNet MIT 0123456789")):
        cv2.putText(texte, mot, (20, 110 + 80 * k), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (20, 20, 20), 2, cv2.LINE_AA)
    photo = cv2.cvtColor(data.astronaut(), cv2.COLOR_RGB2BGR)
    from app import journal
    journal.ecrire = lambda *a, **k: print("journal :", *a)          # l'erreur éventuelle de NAFNet, lisible dans l'essai
    planche = []
    for nom, nette in (("photo", photo), ("texte", texte)):
        floue = cv2.filter2D(nette, -1, noyau, borderType=cv2.BORDER_REFLECT)
        alpha = np.full(nette.shape[:2], 255, np.uint8)

        def psnr2(a):
            return 10 * np.log10(255.0 ** 2 / max(1e-6, float(((a.astype(np.float32) - nette.astype(np.float32)) ** 2).mean())))
        t = time.time()
        r, meth = AI.deflouter(np.dstack([floue, alpha]), 1.0)
        duree = time.time() - t
        garde = AI.modele_labo
        AI.modele_labo = lambda genre, params=None: None
        r_cv, _m = AI.deflouter(np.dstack([floue, alpha]), 1.0)
        AI.modele_labo = garde
        # pour comprendre un échec : ordre des couleurs inversé, image entière d'un coup
        s_n = sessions[("deflouter_nafnet", "modele")]
        rgb = cv2.cvtColor(floue, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        bgr_ = AI._nafnet(floue.astype(np.float32) / 255.0, s_n)
        h, w = rgb.shape[:2]
        H2, W2 = max(768, -(-h // 32) * 32), max(768, -(-w // 32) * 32)
        ent = np.pad(rgb, ((0, H2 - h), (0, W2 - w), (0, 0)), mode="reflect")
        o = s_n.run(None, {s_n.get_inputs()[0].name: ent.transpose(2, 0, 1)[None]})[0][0]
        print(f"NAFNet {nom} : sortie {o.shape}, min {o.min():.2f}, max {o.max():.2f}")
        entier = cv2.cvtColor((np.clip(o.transpose(1, 2, 0)[:h, :w], 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
        print(f"NAFNet {nom} : méthode {meth}, PSNR {psnr2(floue):.1f} dB flou, {psnr2(r[:, :, :3]):.1f} dB après "
              f"(OpenCV {psnr2(r_cv[:, :, :3]):.1f} ; couleurs inversées {psnr2((np.clip(bgr_, 0, 1) * 255).astype(np.uint8)):.1f} ; "
              f"image entière {psnr2(entier):.1f}), en {duree:.1f} s ; tuiles d'au moins {AI._MINI_NAFNET} px")
        planche.append(np.vstack([floue, r_cv[:, :, :3], r[:, :, :3]]))
        if nom == "photo":
            ok &= meth == "nafnet" and psnr2(r[:, :, :3]) > psnr2(floue) + 0.8 and psnr2(r[:, :, :3]) > psnr2(r_cv[:, :, :3])
    cv2.imwrite(os.path.join(d, "nafnet_resultat.png"), planche[0])
    print("RESULTAT", "OK" if ok else "ECHEC")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "essai_atelier"))
