"""1.4.99 : essai réel du modèle « voix_zonos3 » (ZONOS3-Mini) avec le code de PhilCut (app/voix_zonos.py).

Lancé par le workflow « Construire ZONOS3 » après la compilation : zonos3-cli et les fichiers GGUF sont placés comme PhilCut
les installe, puis voix_zonos.dire fait dire un texte de plusieurs phrases avec une voix clonée. Réussi si le WAV dure
plusieurs secondes, porte la mention IA et que la seconde fois l'empreinte gardée sert (pas de nouvel encodage)."""
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:      # noqa: BLE001
    pass
paquet, gguf, voix = sys.argv[1], sys.argv[2], sys.argv[3]
os.environ["PHILCUT_IA_DOSSIER"] = os.path.abspath("ia_essai")
from app import packs_ia as P, voix_zonos as VZ, voix_clone as V  # noqa: E402

os.makedirs(P.dossier_moteur(VZ.GENRE_MOTEUR), exist_ok=True)
for f in os.listdir(paquet):
    shutil.copy(os.path.join(paquet, f), P.dossier_moteur(VZ.GENRE_MOTEUR))
d = P.dossier_modele(VZ.CLE)
os.makedirs(d, exist_ok=True)
roles = {"backbone": "backbone-ptq.gguf", "decodeur": "zac-keep2.gguf", "encodeur": "spk-encoder.gguf"}
for n in roles.values():
    shutil.copy(os.path.join(gguf, n), d)
P._noter(VZ.CLE, {"genre": "voix_zonos", "fichiers": list(roles.values()), "roles": roles, "date": time.strftime("%Y-%m-%d")})
if sys.platform != "win32":
    os.chmod(VZ.programme(), 0o755)
print("manque :", VZ.manquant())
texte = ("Bonjour, je suis la voix de PhilCut. Aujourd'hui, nous décollons de Cannes vers la Corse. "
         "Le ciel est dégagé et la mer est calme. Bon vol à tous !")
t0 = time.time()
sortie, duree = VZ.dire(texte, voix, os.path.abspath("essai_philcut.wav"), progression=lambda f, t="": print(f"{f:.2f} {t}"))
t1 = time.time() - t0
t0 = time.time()
sortie2, duree2 = VZ.dire("Et une seconde phrase, avec l'empreinte gardée.", voix, os.path.abspath("essai_philcut2.wav"))
t2 = time.time() - t0
print(f"voix_zonos3 : {duree:.1f} s de voix en {t1:.0f} s ; seconde fois {duree2:.1f} s en {t2:.0f} s ; "
      f"mention IA {V.lire_mention(sortie)}")
ok = 5.0 < duree < 40.0 and 1.0 < duree2 < 15.0 and V.lire_mention(sortie)
print("RESULTAT:", "OK" if ok else "ECHEC")
sys.exit(0 if ok else 1)
