"""Calcul GPU « haut de gamme » chez Modal (1.4.96).

Décision de Philippe (11/12, 10 h 42) : « on fait Modal (30 $ de calcul offerts chaque mois, payé à la seconde au-delà),
Windows et Linux ; abandon de Colab, mais l'idée est reprise : une option en plus pour générer un super truc. On fait avec nos
outils, et si on veut un super truc bien léché, on peut utiliser ça. » Puis (11 h 01) : « le jeton Modal, dans Préférences › IA,
comme d'habitude » : rangé dans le coffre du système, jamais en clair.

Le jeton s'écrit « identifiant:secret » (ak-…:as-…), comme celui de Higgsfield. Rien ne part chez Modal sans un clic, prix
(temps de carte graphique) annoncé avant.
"""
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
