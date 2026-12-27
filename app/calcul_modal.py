"""Calcul GPU « haut de gamme » chez Modal (1.4.96).

Décision de Philippe (11/12, 10 h 42) : « on fait Modal (30 $ de calcul offerts chaque mois, payé à la seconde au-delà),
Windows et Linux ; abandon de Colab, mais l'idée est reprise : une option en plus pour générer un super truc. On fait avec nos
outils, et si on veut un super truc bien léché, on peut utiliser ça. » Puis (11 h 01) : « le jeton Modal, dans Préférences › IA,
comme d'habitude » : rangé dans le coffre du système, jamais en clair.

Le jeton s'écrit « identifiant:secret » (ak-…:as-…), comme celui de Higgsfield. Rien ne part chez Modal sans un clic, prix
(temps de carte graphique) annoncé avant.
"""
import os

from .langue import _

SERVEUR = "https://api.modal.com"


def jeton(texte):
    """« ak-…:as-… » → (identifiant, secret), ou None si la forme ne va pas."""
    t = (texte or "").strip().replace(" ", "")
    if ":" not in t:
        return None
    i, s = t.split(":", 1)
    return (i, s) if i and s else None


def disponible():
    """Le module Modal est-il dans cette version de PhilCut ?"""
    try:
        import modal  # noqa: F401
        return True
    except Exception:       # noqa: BLE001
        return False


def verifier(texte):
    """(bon, message) : le jeton est demandé à Modal (gratuit, quelques secondes)."""
    j = jeton(texte)
    if j is None:
        return False, _("Ecrivez le jeton sous la forme identifiant:secret (ak-…:as-…), comme Modal l'affiche à sa création.")
    if not disponible():
        return False, _("Le module Modal n'est pas encore dans cette version de PhilCut : le jeton est gardé, il servira dès "
                        "la prochaine version.")
    try:
        from modal.client import Client
        Client.verify(SERVEUR, j)
        return True, _("✓ Jeton Modal accepté.")
    except Exception as e:       # noqa: BLE001
        t = str(e)
        if "token" in t.lower() or "auth" in t.lower() or "unauthenticated" in t.lower():
            return False, _("Modal refuse ce jeton : vérifiez l'identifiant et le secret (modal.com › Settings › API Tokens).")
        return False, _("Modal ne répond pas ({e}). Vérifiez la connexion, puis réessayez.", e=t[:160])


# ------------------------------------------------------------------ 1.4.97 : suivi et détourage précis (SAM 2.1) chez Modal
VOLUME = "philcut-modeles"             # les poids téléchargés une fois chez Modal, gardés pour les fois suivantes
MODELE_SAM2 = "facebook/sam2.1-hiera-large"
CARTE_SAM2 = "L4"


def _client(params):
    j = jeton((params or {}).get("clef_modal", ""))
    if j is None:
        raise ValueError(_("Mettez votre jeton Modal dans Préférences › IA (identifiant:secret)."))
    from modal.client import Client
    return Client.from_credentials(*j)


def _app_sam2():
    """L'application Modal du suivi (définie à la demande : PhilCut ne charge Modal que s'il s'en sert)."""
    import modal
    image = (modal.Image.debian_slim(python_version="3.12").apt_install("git", "ffmpeg", "libgl1", "libglib2.0-0")
             .pip_install("torch==2.5.1", "torchvision==0.20.1", "numpy<2.3", "opencv-python-headless", "huggingface_hub",
                          "pillow", "tqdm", "hydra-core", "iopath")
             .pip_install("git+https://github.com/facebookresearch/sam2.git", extra_options="--no-deps")
             .env({"HF_HOME": "/cache/hf"}))
    app = modal.App("philcut-sam2")
    vol = modal.Volume.from_name(VOLUME, create_if_missing=True)

    @app.function(image=image, gpu=CARTE_SAM2, timeout=1800, volumes={"/cache": vol}, serialized=True)
    def suivre(video_octets, boite):
        """Sur la carte graphique : la vidéo, l'objet dans `boite` (x0, y0, x1, y1) sur la première image ; renvoie
        (n, h, w, masques compressés en bits)."""
        import os
        import subprocess
        import tempfile
        import numpy as np
        import torch
        from sam2.sam2_video_predictor import SAM2VideoPredictor
        d = tempfile.mkdtemp()
        v = os.path.join(d, "v.mp4")
        with open(v, "wb") as f:
            f.write(video_octets)
        images = os.path.join(d, "images")
        os.makedirs(images)
        subprocess.run(["ffmpeg", "-v", "error", "-i", v, "-q:v", "2", "-start_number", "0",
                        os.path.join(images, "%05d.jpg")], check=True)
        n = len(os.listdir(images))
        pred = SAM2VideoPredictor.from_pretrained("facebook/sam2.1-hiera-large")    # en clair : rien du module PhilCut
        with torch.inference_mode(), torch.autocast("cuda", dtype=torch.bfloat16):
            etat = pred.init_state(video_path=images)
            pred.add_new_points_or_box(etat, frame_idx=0, obj_id=1, box=np.array(boite, dtype=np.float32))
            masques = {}
            for i, _ids, logits in pred.propagate_in_video(etat):
                masques[i] = (logits[0, 0] > 0).cpu().numpy()
        h, w = next(iter(masques.values())).shape
        pile = np.stack([masques.get(i, np.zeros((h, w), bool)) for i in range(n)])
        return n, h, w, np.packbits(pile).tobytes()
    return app, suivre


def sam2_video(params, video, boite, progression=None):
    """Masques (gris 0/255, un par image) de l'objet suivi sur toute la vidéo, calculés chez Modal (SAM 2.1). La première
    fois, Modal prépare la machine et télécharge le modèle (quelques minutes) ; ensuite, quelques secondes de démarrage."""
    import numpy as np
    prog = progression or (lambda f, t="": None)
    client = _client(params)
    app, suivre = _app_sam2()
    with open(video, "rb") as f:
        octets = f.read()
    prog(0.05, _("Modal démarre la carte graphique (la première fois, quelques minutes)…"))
    try:
        with app.run(client=client):
            n, h, w, bits = suivre.remote(octets, [int(v) for v in boite])
    except Exception as e:       # noqa: BLE001
        if "payment method" in str(e).lower():   # Modal : carte graphique refusée tant qu'aucune carte bancaire n'est enregistrée
            raise ValueError(_("Modal demande d'enregistrer une carte bancaire avant d'utiliser ses cartes graphiques "
                               "(modal.com › Settings › Usage and Billing). Les 30 $ offerts chaque mois restent gratuits. "
                               "En attendant, choisissez « Sur ce PC ».")) from e
        raise
    prog(1.0, _("Objet suivi par Modal sur {n} images.", n=n))
    pile = np.unpackbits(np.frombuffer(bits, np.uint8))[: n * h * w].reshape(n, h, w)
    return [(m * 255).astype(np.uint8) for m in pile]


# ------------------------------------------------------------------ 1.4.99 : agrandir un plan en haute définition (SeedVR2)
# SeedVR2 (ByteDance, Apache 2.0, ICLR 2026) : restauration et agrandissement vidéo en une passe, la meilleure qualité libre
# à ce jour ; trop lourd pour un PC (18 Go de mémoire de carte au moins). Code d'appel : numz/ComfyUI-SeedVR2_VideoUpscaler
# (Apache 2.0), version figée.
SEEDVR2_DEPOT = "https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler.git"
SEEDVR2_VERSION = "f7362118d67db1045f4374428a0f5c814c7d0b7a"
SEEDVR2_MODELE = "seedvr2_ema_3b_fp16.safetensors"
CARTE_SEEDVR2 = "H100"
PRIX_SEEDVR2_SECONDE = 0.0011          # $ par seconde de carte H100 chez Modal (indicatif, 12/2026)
HAUTEURS = {"1080": 1080, "1440": 1440, "4k": 2160}


def _app_seedvr2():
    import modal
    image = (modal.Image.debian_slim(python_version="3.12").apt_install("git", "ffmpeg", "libgl1", "libglib2.0-0")
             .pip_install("torch==2.7.1", "torchvision==0.22.1")
             .run_commands(f"git clone {SEEDVR2_DEPOT} /seedvr2 && cd /seedvr2 && git checkout {SEEDVR2_VERSION}",
                           "pip install -r /seedvr2/requirements.txt")
             .env({"HF_HOME": "/cache/hf"}))
    app = modal.App("philcut-seedvr2")
    vol = modal.Volume.from_name(VOLUME, create_if_missing=True)

    @app.function(image=image, gpu=CARTE_SEEDVR2, timeout=3600, volumes={"/cache": vol}, serialized=True)
    def agrandir(video_octets, hauteur, lot):
        """Sur la carte graphique : la vidéo agrandie (petit côté = hauteur), sans le son ; renvoie (octets MP4, secondes)."""
        import os
        import subprocess
        import tempfile
        import time
        d = tempfile.mkdtemp()
        v = os.path.join(d, "entree.mp4")
        with open(v, "wb") as f:
            f.write(video_octets)
        sortie = os.path.join(d, "sortie.mp4")
        t0 = time.time()
        cmd = ["python", "/seedvr2/inference_cli.py", v, "--output", sortie, "--output_format", "mp4",
               "--video_backend", "ffmpeg", "--model_dir", "/cache/seedvr2", "--dit_model", SEEDVR2_MODELE,
               "--resolution", str(int(hauteur)), "--batch_size", str(int(lot)), "--uniform_batch_size",
               "--temporal_overlap", "2", "--color_correction", "lab"]
        if hauteur > 1080:
            cmd += ["--vae_encode_tiled", "--vae_decode_tiled"]
        r = subprocess.run(cmd, cwd="/seedvr2", capture_output=True, text=True)
        vol.commit()                                   # les poids restent pour la fois suivante
        if r.returncode != 0 or not os.path.exists(sortie):
            raise RuntimeError("SeedVR2 : " + (r.stderr or r.stdout)[-1500:])
        with open(sortie, "rb") as f:
            return f.read(), time.time() - t0
    return app, agrandir


def prix_agrandir(duree, hauteur):
    """Coût indicatif chez Modal ($) : démarrage, puis temps de carte selon la taille visée et la durée du plan."""
    # essai réel du 11/12 (2 s de vidéo 480×270, H100) : 4K en 208 s de calcul, 1080p en 143 s (premier passage, modèle
    # compris) ; soit environ 100 s de carte par seconde de film en 4K, la moitié en 1080p
    par_seconde_de_film = {720: 40.0, 1080: 55.0, 1440: 75.0, 2160: 105.0}.get(int(hauteur), 105.0)
    return round((60 + par_seconde_de_film * max(0.5, duree)) * PRIX_SEEDVR2_SECONDE, 2)


def seedvr2_video(params, video, hauteur, progression=None):
    """La vidéo agrandie par SeedVR2 chez Modal : (octets MP4 sans son, secondes de calcul)."""
    prog = progression or (lambda f, t="": None)
    client = _client(params)
    app, agrandir = _app_seedvr2()
    with open(video, "rb") as f:
        octets = f.read()
    prog(0.05, _("Modal démarre la carte graphique (la première fois, environ 10 minutes : le modèle s'installe)…"))
    try:
        with app.run(client=client):
            return agrandir.remote(octets, int(hauteur), 21)
    except Exception as e:       # noqa: BLE001
        if "payment method" in str(e).lower():
            raise ValueError(_("Modal demande d'enregistrer une carte bancaire avant d'utiliser ses cartes graphiques "
                               "(modal.com › Settings › Usage and Billing). Les 30 $ offerts chaque mois restent gratuits.")) from e
        raise


# ------------------------------------------------------------------ 1.4.146 : entraîner une voix (Seed-VC) chez Modal
# Philippe, 15/12 11h47 : « entraîner Seed-VC sur mes minutes de voix chez Modal, puis s'en servir gratuitement sur le PC » ;
# 12h41 : « plusieurs voix (ma compagne en narration, le chanteur d'Archangel), à partir des extraits rangés dans la
# bibliothèque : on n'aura jamais 10 minutes ». Le modèle de départ est celui du moteur « Labo » de ce poste (chant, 44 kHz,
# hauteur des notes suivie) : le modèle entraîné le remplace pour cette voix, pour le chant comme pour la parole.
# Le script d'entraînement est celui de Seed-VC (GPL-3.0), version figée comme dans le moteur : il tourne chez Modal, il
# n'est pas livré dans PhilCut.
SEEDVC_DEPOT = "https://github.com/Plachtaa/seed-vc.git"
SEEDVC_VERSION = "51383ef"
SEEDVC_CONFIG = "configs/presets/config_dit_mel_seed_uvit_whisper_base_f0_44k.yml"
SEEDVC_DEPART = "DiT_seed_v2_uvit_whisper_base_f0_44k_bigvgan_pruned_ft_ema_v2.pth"
CARTE_VOIX = "L4"
PRIX_L4_SECONDE = 0.000206             # $ par seconde de carte L4 chez Modal (prix relevé le 15/12/2026)
SECONDES_PAR_PAS = 1.2                 # essai réel du 15/12 (L4, lots de 2) : 1,2 s par pas
DEMARRAGE_VOIX = 90.0                  # secondes de carte : modèles de départ (essai réel : 191 s pour 100 pas, 393 Mo)


def pas_conseilles(secondes_de_voix):
    """Nombre de pas d'entraînement : 300 au moins (peu d'extraits), 1000 au plus."""
    return int(max(300, min(1000, 300 + secondes_de_voix * 2.5)))


def prix_entrainer(pas):
    return round((DEMARRAGE_VOIX + pas * SECONDES_PAR_PAS) * PRIX_L4_SECONDE, 2)


def _app_voix():
    import modal
    image = (modal.Image.debian_slim(python_version="3.12").apt_install("git", "ffmpeg", "libsndfile1")
             .pip_install("torch==2.4.0", "torchaudio==2.4.0", "numpy==1.26.4", "scipy==1.13.1", "librosa==0.10.2",
                          "huggingface-hub>=0.28.1", "munch==4.0.0", "einops==0.8.0", "descript-audio-codec==1.0.0",
                          "transformers==4.46.3", "soundfile==0.12.1", "hydra-core==1.3.2", "pyyaml", "accelerate", "tqdm")
             # descript-audio-codec ramène un vieux protobuf (< 3.20) qui empêche Modal de démarrer la fonction
             # (essai réel du 15/12 : « cannot import name 'builder' from google.protobuf.internal ») : on le remonte
             .pip_install("protobuf>=4.25,<6")
             .run_commands(f"git clone {SEEDVC_DEPOT} /seedvc && cd /seedvc && git checkout {SEEDVC_VERSION}")
             .env({"HF_HOME": "/cache/hf"}))
    app = modal.App("philcut-voix")
    vol = modal.Volume.from_name(VOLUME, create_if_missing=True)

    @app.function(image=image, gpu=CARTE_VOIX, timeout=5400, volumes={"/cache": vol}, serialized=True)
    def entrainer(extraits, pas, nom):
        """Sur la carte graphique : `extraits` [(nom, octets WAV)] ; donne ("pas", n) au fil de l'eau, puis ("fini", secondes). Le modèle
        reste dans le volume (voix/<nom>.pth) : PhilCut le rapatrie ensuite sans carte graphique."""
        import os
        import re
        import shutil
        import subprocess
        import time
        import torch
        from huggingface_hub import hf_hub_download
        t0 = time.time()
        donnees = f"/tmp/donnees_{nom}"
        shutil.rmtree(donnees, ignore_errors=True)
        os.makedirs(donnees)
        for n, o in extraits:
            with open(os.path.join(donnees, os.path.basename(n)), "wb") as f:
                f.write(o)
        depart = hf_hub_download("Plachta/Seed-VC", SEEDVC_DEPART, cache_dir="/cache/hf")
        os.makedirs("/seedvc/checkpoints", exist_ok=True)
        if not os.path.islink("/seedvc/checkpoints/hf_cache"):            # train.py range ses modèles ici : on les garde
            shutil.rmtree("/seedvc/checkpoints/hf_cache", ignore_errors=True)
            os.makedirs("/cache/hf/seedvc", exist_ok=True)
            os.symlink("/cache/hf/seedvc", "/seedvc/checkpoints/hf_cache")
        if not torch.cuda.is_available():
            raise RuntimeError("Seed-VC : pas de carte graphique visible (CUDA)")
        print("carte :", torch.cuda.get_device_name(0), "| extraits :", len(extraits), "| pas :", pas, flush=True)
        yield "pas", 0
        run = f"philcut_{nom}"
        p = subprocess.Popen(["python", "-u", "train.py", "--config", SEEDVC_CONFIG, "--pretrained-ckpt", depart,
                              "--dataset-dir", donnees, "--run-name", run, "--batch-size", "2", "--max-steps", str(int(pas)),
                              "--max-epochs", "100000", "--save-every", str(int(pas) + 1), "--num-workers", "0"],
                             cwd="/seedvc", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        fin_lignes = []
        for ligne in p.stdout:                          # le journal de l'entraînement, visible chez Modal
            print(ligne.rstrip()[:300], flush=True)
            fin_lignes = (fin_lignes + [ligne])[-40:]
            m = re.search(r"\bstep\s+(\d+)", ligne)
            if m:
                yield "pas", int(m.group(1))
        p.wait()
        fin = f"/seedvc/runs/{run}/ft_model.pth"
        if p.returncode != 0 or not os.path.exists(fin):
            raise RuntimeError("Seed-VC : " + "".join(fin_lignes)[-1500:])
        etat = torch.load(fin, map_location="cpu")
        net = {k: {n: (v.half() if v.is_floating_point() else v) for n, v in m.items()} for k, m in etat["net"].items()}
        os.makedirs("/cache/voix", exist_ok=True)
        dest = f"/cache/voix/{nom}.pth"
        torch.save({"net": net}, dest)
        vol.commit()
        yield "fini", time.time() - t0
    return app, entrainer


SILENCE_RETOUR = 300.0                 # secondes sans recevoir UN SEUL octet : le rapatriement est relancé
SILENCE_BLOCS = 1800.0                 # ancien module de Modal, qui ne montre que des blocs entiers : une ligne lente en met plusieurs minutes
ESSAIS_RETOUR = 4


class _Suivi:
    """Le fichier où Modal écrit ses morceaux ; chaque écriture prouve que la ligne vit, et l'arrêt demandé la coupe."""

    def __init__(self, f, stop, vu):
        self.f, self.stop, self.vu = f, stop, vu

    def write(self, b):
        if self.stop.is_set():
            raise InterruptedError()
        n = self.f.write(b)
        self.vu(len(b))
        return n

    def __getattr__(self, nom):
        return getattr(self.f, nom)


def _sain(chemin):
    """Le modèle reçu est-il lisible en entier ? Un .pth est une archive : chaque partie porte sa somme de contrôle. Le module de Modal peut
    remplacer un bloc coupé par des zéros sans rien dire (modal-client, ticket 4157) : la taille seule ne le montre pas."""
    import zipfile
    try:
        with zipfile.ZipFile(chemin) as z:
            return z.testzip() is None
    except (zipfile.BadZipFile, EOFError, OSError, NotImplementedError):
        return False


def _recevoir(vol, distant, sortie, taille, prog, silence=None, essais=None, arret=lambda: False):
    """Le fichier du volume, lu en direct (sans carte graphique, rien à payer).
    1.4.215 (Philippe, 27/12 : « plus rien ne vient de Modal ») : le module de Modal demande autant de blocs de 8 Mo à la fois qu'il y a de
    coeurs et n'en rend un que complet. Sur une ligne lente, le premier arrivait après les 90 s de patience de la 1.4.213, et tout repartait
    de zéro. On suit maintenant les octets eux-mêmes, et le contenu est vérifié avant que Modal n'efface le sien."""
    import threading
    import time
    tmp, derniere = sortie + ".part", None
    direct = hasattr(vol, "read_file_into_fileobj")
    patience = silence or (SILENCE_RETOUR if direct else SILENCE_BLOCS)
    n_essais = essais or ESSAIS_RETOUR
    for k in range(n_essais):
        stop, fini = threading.Event(), threading.Event()
        etat = {"recu": 0, "vu": time.monotonic(), "erreur": None}
        part = f"{tmp}{k}"                                # un essai abandonné ne peut pas écrire dans le suivant

        def vu(n, etat=etat):
            etat["recu"] += n
            etat["vu"] = time.monotonic()

        def lire(stop=stop, fini=fini, etat=etat, vu=vu, part=part):
            try:
                with open(part, "wb") as f:
                    g = _Suivi(f, stop, vu)
                    if direct:
                        vol.read_file_into_fileobj(distant, g)
                    else:
                        for m in vol.read_file(distant):
                            g.write(m)
            except BaseException as e:       # noqa: BLE001 : rendu à celui qui attend
                etat["erreur"] = e
            finally:
                fini.set()
        t0 = time.monotonic()
        threading.Thread(target=lire, daemon=True).start()
        try:
            while not fini.wait(0.5 if patience > 5 else 0.05):
                if arret():
                    raise InterruptedError()
                if time.monotonic() - etat["vu"] > patience:
                    raise TimeoutError(_("plus rien ne vient de Modal"))
                recu, d = etat["recu"], max(0.1, time.monotonic() - t0)
                v = recu / d
                reste = " — " + _("reste environ {m} min", m=max(1, round((taille - recu) / v / 60))) if taille > recu > 0 and d > 5 else ""
                prog(min(1.0, recu / max(taille, recu, 1)), _("Le modèle de la voix revient : {a} Mo sur {b} ({v} Mo/s)", a=int(recu / 1e6),
                     b=int(max(taille, recu) / 1e6), v=f"{v / 1e6:.1f}".replace(".", ",")) + reste)
            if etat["erreur"] is not None:
                raise etat["erreur"]
            if taille and os.path.getsize(part) != taille:
                raise OSError(_("fichier incomplet"))
            if distant.endswith(".pth"):
                prog(1.0, _("Le fichier reçu est vérifié…"))
                if not _sain(part):
                    raise OSError(_("fichier abîmé pendant le trajet"))
            os.replace(part, sortie)
            return sortie
        except InterruptedError:
            raise
        except Exception as e:       # noqa: BLE001
            derniere = e
        finally:
            stop.set()
            fini.wait(2)
            try:
                if os.path.exists(part):
                    os.remove(part)
            except OSError:                               # Windows : encore ouvert par l'essai abandonné, il ne gêne pas
                pass
        if k + 1 < n_essais:
            prog(0.0, _("Le retour s'est interrompu : nouvel essai ({k} sur {n})…", k=k + 2, n=n_essais))
    from .taches import texte_erreur
    raise ValueError(_("La voix est apprise, mais son fichier n'est pas arrivé ({e}). Il reste chez Modal : « Récupérer la voix » le reprend "
                       "sans refaire ni repayer l'entraînement.", e=texte_erreur(derniere)[:120]))


def _deja_la(vol, distant):
    """Taille du fichier s'il est déjà dans le volume, sinon 0. Une panne de réseau n'est pas une absence : elle est dite, sinon
    l'entraînement serait refait et repayé."""
    try:
        return next((int(x.size) for x in vol.listdir(os.path.dirname(distant)) if x.path.strip("/") == distant), 0)
    except Exception as e:       # noqa: BLE001
        if isinstance(e, FileNotFoundError) or type(e).__name__ == "NotFoundError" or "no such file" in str(e).lower():
            return 0                                      # dossier pas encore créé
        raise


def deja_apprise(params, extraits, pas):
    """(nom du modèle, taille) de ces mêmes sons déjà appris et restés chez Modal ; ("", 0) sinon, ou si l'on ne peut pas regarder."""
    try:
        import modal
        paquets = []
        for f in extraits:
            with open(f, "rb") as h:
                paquets.append((os.path.basename(f), h.read(4096)))
        nom = nom_entrainement(paquets, int(pas))
        taille = _deja_la(modal.Volume.from_name(VOLUME, create_if_missing=True, client=_client(params)), f"voix/{nom}.pth")
        return (nom, taille) if taille else ("", 0)
    except Exception:       # noqa: BLE001 : la question du prix sera posée, comme avant
        return "", 0


def recuperer_voix(params, nom, sortie, progression=None, arret=lambda: False):
    """Le modèle `nom` déjà appris, resté chez Modal : rapatrié sans carte graphique, donc sans rien payer."""
    import modal
    prog = progression or (lambda f, t="": None)
    vol = modal.Volume.from_name(VOLUME, create_if_missing=True, client=_client(params))
    distant = f"voix/{nom}.pth"
    prog(0.02, _("PhilCut regarde si cette voix est déjà apprise chez Modal…"))
    taille = _deja_la(vol, distant)
    if not taille:
        raise ValueError(_("Cette voix n'est plus chez Modal : il faut l'apprendre de nouveau."))
    _recevoir(vol, distant, sortie, taille, lambda f, t="": prog(0.05 + 0.93 * f, t), arret=arret)
    _effacer_distant(vol, distant)
    return sortie


def _effacer_distant(vol, distant):
    try:                                          # il est arrivé entier et vérifié : la place est rendue chez Modal
        vol.remove_file(distant)
    except Exception:       # noqa: BLE001
        pass


def nom_entrainement(paquets, pas):
    import hashlib
    return hashlib.sha1(b"".join(o[:4096] for _n, o in paquets) + str(pas).encode()).hexdigest()[:12]


def entrainer_voix(params, extraits, sortie, pas, progression=None, noter=None):
    """La voix entraînée chez Modal d'après `extraits` (chemins WAV, 1 à 30 s chacun) ; le modèle (≈ 400 Mo) est rapatrié
    dans `sortie`. `noter(nom)` : appelé dès que le modèle existe chez Modal. Un entraînement déjà fait avec les mêmes sons, dont le fichier n'était pas revenu, est seulement rapatrié.
    Renvoie (sortie, secondes de carte)."""
    import time
    import modal
    prog = progression or (lambda f, t="": None)
    client = _client(params)
    paquets = []
    for f in extraits:
        with open(f, "rb") as h:
            paquets.append((os.path.basename(f), h.read()))
    pas = int(pas)
    nom = nom_entrainement(paquets, pas)
    distant = f"voix/{nom}.pth"
    vol = modal.Volume.from_name(VOLUME, create_if_missing=True, client=client)
    prog(0.02, _("PhilCut regarde si cette voix est déjà apprise chez Modal…"))
    taille, secondes = _deja_la(vol, distant), 0.0
    if not taille:
        app, entrainer = _app_voix()
        prog(0.05, _("Modal démarre la carte graphique (la première fois, environ 10 minutes : la machine se prépare)…"))
        try:
            with app.run(client=client):
                t0 = None
                for quoi, n in entrainer.remote_gen(paquets, pas, nom):
                    if quoi == "fini":
                        secondes = float(n)
                        break
                    if n and t0 is None:
                        t0 = (time.monotonic(), n)
                    reste = ""
                    if t0 and n > t0[1]:
                        reste = " — " + _("reste environ {m} min", m=max(1, round((time.monotonic() - t0[0]) / (n - t0[1]) * (pas - n) / 60)))
                    prog(0.1 + 0.7 * min(1.0, n / pas), _("Entraînement : {n} pas sur {t}", n=min(n, pas), t=pas) + reste)
        except Exception as e:       # noqa: BLE001
            if "payment method" in str(e).lower():
                raise ValueError(_("Modal demande d'enregistrer une carte bancaire avant d'utiliser ses cartes graphiques "
                                   "(modal.com › Settings › Usage and Billing). Les 30 $ offerts chaque mois restent gratuits.")) from e
            raise
        if noter:
            noter(nom)                            # avant toute chose : même PhilCut fermé ici, la voix se récupère sans repayer
        taille = _deja_la(vol, distant)
    elif noter:
        noter(nom)
    _recevoir(vol, distant, sortie, taille, lambda f, t="": prog(0.8 + 0.19 * f, t))
    _effacer_distant(vol, distant)
    prog(1.0, _("Voix entraînée."))
    return sortie, secondes


# ------------------------------------------------------------------ 1.4.207 : changer la tenue dans un plan (WearAct) chez Modal
# Philippe, 26/12 : « WearAct dans les modèles tout faits : on sait qu'on sera en 480, puis après on passe en 720 voire plus par
# notre outil ». WearAct (Taobao, décembre 2026) : CC BY-NC-ND 4.0, usage non commercial, ni modifié ni livré avec PhilCut ; son
# programme tourne tel quel chez Modal, version figée. Il ne reçoit que les tenues livrées avec PhilCut (voir tenue_video.py).
WEARACT_DEPOT = "https://github.com/TaobaoTmall-AlgorithmProducts/wearact.git"
WEARACT_VERSION = "a66095ecdbc322cd8526295cbc9ad4a220c0ad63"
CARTE_WEARACT = "L40S"                 # 48 Go : le modèle (5 milliards), le lecteur de consigne et le décodeur ensemble
PRIX_L40S_SECONDE = 0.00065            # $ par seconde de carte L40S et de mémoire chez Modal (indicatif, 12/2026)


def _app_wearact():
    import modal
    image = (modal.Image.debian_slim(python_version="3.12").apt_install("git", "ffmpeg", "libgl1", "libglib2.0-0")
             .pip_install("torch==2.6.0", "torchvision==0.21.0")
             .run_commands(f"git clone {WEARACT_DEPOT} /wearact && cd /wearact && git checkout {WEARACT_VERSION}",
                           "pip install -r /wearact/requirements.txt 'transformers<5' 'diffusers<0.36' 'huggingface_hub<1'")
             .env({"HF_HOME": "/cache/hf"}))
    app = modal.App("philcut-wearact")
    vol = modal.Volume.from_name(VOLUME, create_if_missing=True)

    @app.function(image=image, gpu=CARTE_WEARACT, timeout=3600, memory=49152, volumes={"/cache": vol}, serialized=True)
    def habiller(video_octets, tenue_octets, consigne):
        """Sur la carte graphique : la vidéo avec la tenue de l'image, 480p, sans le son ; renvoie (octets MP4, secondes)."""
        import os
        import subprocess
        import tempfile
        import time
        d = tempfile.mkdtemp()
        v, t, sortie = os.path.join(d, "entree.mp4"), os.path.join(d, "tenue.png"), os.path.join(d, "sortie.mp4")
        for f, o in ((v, video_octets), (t, tenue_octets)):
            with open(f, "wb") as h:
                h.write(o)
        t0 = time.time()

        def lancer(cmd):
            r = subprocess.run(cmd, cwd="/wearact", capture_output=True, text=True)
            print((r.stdout or "")[-3000:], flush=True)
            if r.returncode != 0:
                raise RuntimeError("WearAct : " + (r.stderr or r.stdout)[-1500:])
        poids = "/cache/wearact"
        verif = ["python", "scripts/download_weights.py", "--output", poids]
        if subprocess.run(verif + ["--verify-only"], cwd="/wearact", capture_output=True).returncode != 0:
            lancer(verif)
            vol.commit()                               # les poids restent pour la fois suivante
        lancer(["python", "inference/main.py", "--model-path", poids + "/Wan2.2-TI2V-5B", "--checkpoint",
                poids + "/WearAct-480p/model.safetensors", "--input-video", v, "--reference-image", t, "--prompt", consigne,
                "--output-video", sortie])
        with open(sortie, "rb") as f:
            return f.read(), time.time() - t0
    return app, habiller


def prix_wearact(duree):
    """Coût indicatif chez Modal ($) : chargement du modèle, puis calcul selon la durée du plan."""
    # essais réels du 26/12 : 78 s de carte pour 3 s de film, 108 s pour 10 s, plus le démarrage de la machine
    return round((100 + 5.0 * max(0.5, duree)) * PRIX_L40S_SECONDE, 2)


def wearact_video(params, video, image, consigne, progression=None):
    """La vidéo avec la tenue de `image`, par WearAct chez Modal : (octets MP4 480p sans son, secondes de calcul)."""
    prog = progression or (lambda f, t="": None)
    client = _client(params)
    app, habiller = _app_wearact()
    with open(video, "rb") as f:
        octets = f.read()
    with open(image, "rb") as f:
        tenue = f.read()
    prog(0.05, _("Modal démarre la carte graphique (la première fois, environ 5 minutes : le modèle s'installe)…"))
    try:
        with app.run(client=client):
            return habiller.remote(octets, tenue, consigne)
    except Exception as e:       # noqa: BLE001
        if "payment method" in str(e).lower():
            raise ValueError(_("Modal demande d'enregistrer une carte bancaire avant d'utiliser ses cartes graphiques "
                               "(modal.com › Settings › Usage and Billing). Les 30 $ offerts chaque mois restent gratuits.")) from e
        raise
