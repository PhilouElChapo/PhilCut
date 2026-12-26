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
if vrai and reussi and os.environ.get("ESSAI_SAM2", "0") == "1":   # 1.4.97 : un vrai suivi SAM 2.1 chez Modal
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
if vrai and reussi and os.environ.get("ESSAI_SEEDVR2", "0") == "1":   # 1.4.99 : agrandir en 4K chez Modal (SeedVR2)
    import tempfile, time
    import numpy as np
    import cv2
    d = tempfile.mkdtemp()
    video = os.path.join(d, "petit.mp4")
    ecr = cv2.VideoWriter(video, cv2.VideoWriter_fourcc(*"mp4v"), 24, (480, 270))
    rng = np.random.default_rng(1)
    fond = cv2.resize(rng.integers(60, 200, (27, 48, 3), dtype=np.uint8), (480, 270), interpolation=cv2.INTER_NEAREST)
    for i in range(48):                                   # 2 s : un fond en mosaïque, un disque et un texte qui bougent
        img = fond.copy()
        cv2.circle(img, (60 + i * 7, 135), 40, (30, 160, 240), -1)
        cv2.putText(img, "PhilCut", (150, 60 + i), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 2)
        ecr.write(img)
    ecr.release()
    for hauteur in [int(h) for h in os.environ.get("ESSAI_SEEDVR2_HAUTEURS", "2160").split(",")]:
        t0 = time.time()
        octets, calcul = CM.seedvr2_video({"clef_modal": vrai}, video, hauteur)
        sortie = os.path.join(d, f"grand_{hauteur}.mp4")
        with open(sortie, "wb") as f:
            f.write(octets)
        lu = cv2.VideoCapture(sortie)
        w, h = int(lu.get(cv2.CAP_PROP_FRAME_WIDTH)), int(lu.get(cv2.CAP_PROP_FRAME_HEIGHT))
        n = int(lu.get(cv2.CAP_PROP_FRAME_COUNT))
        lu.release()
        print(f"SeedVR2 chez Modal ({hauteur}) : {w}x{h}, {n} images, {calcul:.0f} s de calcul, {time.time() - t0:.0f} s en tout, "
              f"{len(octets) / 1e6:.1f} Mo")
        reussi = reussi and min(w, h) == hauteur and n >= 46
if vrai and reussi and os.environ.get("ESSAI_RETOUR", "0") == "1":   # 1.4.213 : un fichier de 400 Mo du volume, lu en direct
    import io, tempfile, time
    import modal
    vol = modal.Volume.from_name(CM.VOLUME, create_if_missing=True, client=CM._client({"clef_modal": vrai}))
    try:
        print("Dans le volume, voix :", [(x.path, round(x.size / 1e6)) for x in vol.listdir("voix")])
    except Exception as e:      # noqa: BLE001
        print("Dans le volume, voix : rien", str(e)[:80])
    distant, octets = "essais/retour.bin", os.urandom(400_000_000)
    t0 = time.time()
    with vol.batch_upload(force=True) as lot:
        lot.put_file(io.BytesIO(octets), distant)
    t1 = time.time()
    f = os.path.join(tempfile.mkdtemp(), "retour.bin")
    CM._recevoir(vol, distant, f, CM._deja_la(vol, distant), lambda x, t="": None)
    with open(f, "rb") as h:
        bon = h.read() == octets
    vol.remove_file(distant)
    print(f"::notice title=Retour de Modal::400 Mo envoyés en {t1 - t0:.0f} s, revenus en {time.time() - t1:.0f} s, identiques : {bon}")
    reussi = reussi and bon
if vrai and reussi and os.environ.get("ESSAI_VOIX", "0") == "1":   # 1.4.146 : entraîner une voix (Seed-VC) chez Modal
    import glob, tempfile, time, zipfile
    ex = os.environ.get("ESSAI_VOIX_EXTRAITS", "")
    extraits = sorted(glob.glob(os.path.join(ex, "*.wav")))[:6]
    d = tempfile.mkdtemp()
    sortie = os.path.join(d, "voix.pth")
    t0 = time.time()
    import modal                                    # journal de Modal (construction de la machine, calcul) dans l'essai
    with modal.enable_output():
        _f, secondes = CM.entrainer_voix({"clef_modal": vrai}, extraits, sortie, int(os.environ.get("ESSAI_VOIX_PAS", "100")),
                                         lambda f, t="": print(f"  {int(f * 100)} % {t}", flush=True))
    taille = os.path.getsize(sortie) if os.path.exists(sortie) else 0
    print(f"Voix entraînée chez Modal : {len(extraits)} extraits, {secondes:.0f} s de carte, {time.time() - t0:.0f} s en tout, "
          f"modèle {taille / 1e6:.0f} Mo, zip torch : {zipfile.is_zipfile(sortie) if taille else False}")
    reussi = reussi and taille > 50e6 and zipfile.is_zipfile(sortie)
if vrai and reussi and os.environ.get("ESSAI_WEARACT", "0") == "1":   # 1.4.207 : changer la tenue (WearAct) chez Modal
    import subprocess, time
    import cv2
    d = "essai_wearact"
    os.makedirs(d, exist_ok=True)
    import base64, modal
    from app import catalogue_prompts as CP, tenue_video as TV
    for tenue, duree in (("t_smoking", "3"), ("t_pilote_ligne", "10")):
        court = os.path.join(d, f"source_{duree}.mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", os.environ["ESSAI_WEARACT_VIDEO"], "-t", duree, "-an", court], check=True)
        consigne = TV.consigne({"en": next(e["en"] for e in CP.entrees("tenue") if e["id"] == tenue)}, "wearact")
        t0 = time.time()
        with modal.enable_output():
            octets, calcul = CM.wearact_video({"clef_modal": vrai}, court, f"catalogue/exemples/{tenue}.jpg", consigne)
        sortie = os.path.join(d, tenue + ".mp4")
        with open(sortie, "wb") as f:
            f.write(octets)
        lu = cv2.VideoCapture(sortie)
        w, h, n = (int(lu.get(k)) for k in (cv2.CAP_PROP_FRAME_WIDTH, cv2.CAP_PROP_FRAME_HEIGHT, cv2.CAP_PROP_FRAME_COUNT))
        lu.release()
        print(f"::notice title=WearAct chez Modal::{tenue} : {w}x{h}, {n} images, {calcul:.0f} s de carte, {time.time() - t0:.0f} s en tout")
        reussi = reussi and min(w, h) == 480 and n >= 60
        planche = os.path.join(d, tenue + ".jpg")          # avant / après en vignettes, aussi dans le journal
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", court, "-i", sortie, "-filter_complex",
                        f"[0:v]scale=240:416[a];[1:v]scale=240:416[b];[a][b]vstack,select='not(mod(n\\,{max(1, n // 5)}))',tile=5x1",
                        "-frames:v", "1", "-q:v", "5", planche], check=True)
        with open(planche, "rb") as f:
            t64 = base64.b64encode(f.read()).decode()
        for k in range(0, len(t64), 1000):
            print(f"PLANCHE {tenue} {t64[k:k + 1000]}")
print("RESULTAT:", "OK" if reussi else "ECHEC")
sys.exit(0 if reussi else 1)
