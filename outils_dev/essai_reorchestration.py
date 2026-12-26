"""1.4.213 : pourquoi une musique réorchestrée sort-elle sans chant ? (Philippe, 26/12 22h15 : « musique ok mais pas de voix »).
Une chanson du domaine public (The Yellow Rose of Texas, 1858) est créée avec le moteur de PhilCut, son chanteur est retiré, puis elle est
réorchestrée à plusieurs proximités, avec et sans le chant d'origine. Pour chaque essai : force du chant, hauteur, mots reconnus.
Usage (essai_reorchestration.yml) : python outils_dev/essai_reorchestration.py <dossier>"""
import os
import re
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import creatif as C, labo_local as LL, packs_ia as P, separation as S   # noqa: E402

PAROLES = ("[Verse 1]\nThere's a yellow rose in Texas that I am going to see\nNo other fellow knows her, nobody only me\n"
           "She cried so when I left her, it like to broke my heart\nAnd if I ever find her, we never more will part")
PARAMS = {"ia_poste_leger": False, "ia_gpu": False}
DUREE = 30.0


def _16k(f):
    import numpy as np
    from app import moteur
    return np.frombuffer(moteur.sortie(["-i", f, "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"]), dtype=np.float32)


def mesurer(f, ecouteur):
    import numpy as np
    p = S.separer(f, tempfile.mkdtemp(), 0.0, DUREE, PARAMS)
    v, m = S.lire(p["voix"]), S.lire(p["musique"])
    db = lambda x: 20 * np.log10(float(np.sqrt(np.mean(np.square(x)))) + 1e-9)
    texte = " ".join(s.text for s in ecouteur.transcribe(_16k(p["voix"]), language="en")[0])
    voulus = set(re.findall(r"[a-z']{4,}", PAROLES.lower())) - {"verse"}
    mots = voulus & set(re.findall(r"[a-z']{4,}", texte.lower()))
    return f"chant {db(v):6.1f} dB, musique {db(m):6.1f} dB, hauteur {LL.hauteur_mediane(p['voix'], 30):5.0f} Hz, mots {len(mots):2d}/{len(voulus)} : {texte[:90]}", p


def main(d):
    from faster_whisper import WhisperModel
    os.makedirs(d, exist_ok=True)
    for k in ("musique_rapide", "separation_sons"):
        P.installer(k, lambda f, t="": None)
    ecouteur = WhisperModel("small.en", device="cpu", compute_type="int8")

    def essai(nom, style, **options):
        t0 = time.time()
        f = os.path.join(d, re.sub(r"\W+", "_", nom) + ".mp3")
        try:
            C.musique(style, f, DUREE, PARAMS, False, PAROLES, langue="en", bpm=110, options=options)
            m, p = mesurer(f, ecouteur)
            print(f"::notice title={nom}::{m} ({time.time() - t0:.0f} s)", flush=True)
            return f, p
        except Exception as e:      # noqa: BLE001
            print(f"::warning title={nom}::{str(e)[:300]}", flush=True)
            return None, None

    origine, pistes = essai("0 origine homme", "folk march, brass band, snare drum, solo male baritone lead vocals")
    femme = "country rock, electric guitar, drums, bass, fiddle, solo female lead vocals, clear female voice"
    for f in (1.0, 0.8, 0.55, 0.3, 0.1):
        essai(f"A sans chanteur {f}", femme, source=pistes["musique"], force_source=f)
    essai("A sans chanteur fidele 0.55", femme, source=pistes["musique"], force_source=0.55, fidele=True, timbre_source=False)
    for f in (1.0, 0.55, 0.3):
        essai(f"B avec chanteur {f}", femme, source=origine, force_source=f, timbre_source=False)
    essai("C sans source", femme)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "essai_reorchestration")
