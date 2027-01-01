"""1.4.242 : essai réel du modèle « chanson_ace_music » (ACE Music V1 Flash) avec le code de PhilCut (app/creatif.py).

Lancé par le workflow « Moteur ACE Music » après la compilation : am-synth et les trois fichiers GGUF sont placés comme PhilCut les
installe, puis creatif.musique fait 10 s de musique instrumentale avec ce modèle. Réussi si le MP3 dure de 7 à 14 s."""
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:      # noqa: BLE001
    pass
paquet, gguf = sys.argv[1], sys.argv[2]
os.environ["PHILCUT_IA_DOSSIER"] = os.path.abspath("ia_essai")
from app import creatif as C, moteur, packs_ia as P  # noqa: E402

CLE = "chanson_ace_music"
os.makedirs(P.dossier_moteur("acemusic"), exist_ok=True)
for f in os.listdir(paquet):
    shutil.copy(os.path.join(paquet, f), P.dossier_moteur("acemusic"))
if sys.platform != "win32":
    os.chmod(P.executable("acemusic"), 0o755)
P._noter("moteur_acemusic", {"genre": "acemusic", "version": "essai", "date": time.strftime("%Y-%m-%d")})
d = P.dossier_modele(CLE)
os.makedirs(d, exist_ok=True)
roles = {"lm": "ACE-Music-V1-Flash-lm-Q8_0.gguf", "dit": "ACE-Music-V1-Flash-dit-Q8_0.gguf", "decoder": "ACE-Music-V1-Flash-decoder-F32.gguf"}
for n in roles.values():
    if not os.path.exists(os.path.join(d, n)):
        shutil.move(os.path.join(gguf, n), os.path.join(d, n))
P._noter(CLE, {"genre": "chanson", "nom": "ACE Music V1 Flash", "fichiers": list(roles.values()), "roles": roles, "date": time.strftime("%Y-%m-%d")})
m = {"genre": "chanson", "moteur": "acemusic", "moteur_gpu": "acemusic_gpu"}
print("modèle actif pour la musique :", P.modele_actif("musique", {}))
t0 = time.time()
sortie = C.musique_acemusic("calm acoustic guitar and soft piano, warm", os.path.abspath("essai_philcut.mp3"), 10.0, {"ia_gpu": False},
                            True, "", "fr", 90, lambda f, t="": print(f"{f:.2f} {t}", flush=True), lambda: False, CLE, m)
duree = float((moteur.sonder(sortie) or {}).get("duree") or 0)
print(f"chanson_ace_music : {duree:.1f} s de musique en {time.time() - t0:.0f} s")
ok = 7.0 <= duree <= 14.0
print("RESULTAT:", "OK" if ok else "ECHEC")
sys.exit(0 if ok else 1)
