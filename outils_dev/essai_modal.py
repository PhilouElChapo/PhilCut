"""1.4.96 : essai réel du module Modal, en Python et dans un exécutable PyInstaller (Windows et Linux).
# Relance du vrai essai SAM 2.1 apres ajout du moyen de paiement chez Modal (11/12).

Sans compte : un faux jeton est envoyé à Modal ; la réponse attendue est un refus du jeton, ce qui prouve que le module se
charge, que le réseau passe et que Modal répond. Avec le secret MODAL_JETON (identifiant:secret), le vrai jeton est accepté."""
import os
import sys

try:                                     # console Windows : les accents et ✓ s'affichent sans planter
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:      # noqa: BLE001
    pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(getattr(sys, "_MEIPASS", None) and sys.executable or __file__))))
sys.path.insert(0, getattr(sys, "_MEIPASS", os.getcwd()))
from app import calcul_modal as CM  # noqa: E402

print("module Modal :", "présent" if CM.disponible() else "ABSENT")
ok_faux, t = CM.verifier("ak-fauxfauxfaux:as-fauxfauxfaux")
print("faux jeton :", ok_faux, t)
reussi = CM.disponible() and not ok_faux and "refuse" in t
vrai = os.environ.get("MODAL_JETON", "")
if vrai:
    ok, t2 = CM.verifier(vrai)
    print("vrai jeton :", ok, t2)
    reussi = reussi and ok
if vrai and reussi and os.environ.get("ESSAI_SAM2", "1") == "1":   # 1.4.97 : un vrai suivi SAM 2.1 chez Modal
    import tempfile, time
    import numpy as np
    import cv2
    d = tempfile.mkdtemp()
    video = os.path.join(d, "carre.mp4")
    ecr = cv2.VideoWriter(video, cv2.VideoWriter_fourcc(*"mp4v"), 24, (320, 256))
    for i in range(33):                                   # un carré rouge qui traverse un fond gris texturé
        img = np.full((256, 320, 3), 120, np.uint8)
        cv2.randu(img[200:], 90, 150)
        x = 30 + i * 6
        cv2.rectangle(img, (x, 90), (x + 50, 140), (0, 0, 230), -1)
        ecr.write(img)
    ecr.release()
    t0 = time.time()
    masques = CM.sam2_video({"clef_modal": vrai}, video, (30, 90, 80, 140))
    m = masques[-1] > 127
    x = 30 + 32 * 6
    attendu = np.zeros_like(m)
    attendu[90:141, x:x + 51] = True
    iou = (m & attendu).sum() / max(1, (m | attendu).sum())
    print(f"SAM 2.1 chez Modal : {len(masques)} masques en {time.time() - t0:.0f} s, IoU dernière image {iou:.2f}")
    reussi = reussi and len(masques) == 33 and iou > 0.6
print("RESULTAT:", "OK" if reussi else "ECHEC")
sys.exit(0 if reussi else 1)
