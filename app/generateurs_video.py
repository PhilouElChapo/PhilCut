"""Générateurs de plans vidéo par IA, en paiement à l'usage, avec la clef de chaque utilisateur.

Plusieurs fournisseurs, une seule façon de faire : consigne (et image de départ facultative) -> clip ramené dans la
timeline, prix estimé affiché et confirmation avant chaque envoi.
- google : Gemini Omni Flash, avec la clef Gemini (Google AI Studio)
- fal    : agrégateur fal.ai, une clef pour des dizaines de modèles (Kling, Seedance…), paiement à l'usage ;
           l'API officielle de Kling, elle, se vend par paquets (plusieurs centaines de dollars) : fal évite cet achat.
La liste des modèles s'enrichit sans réinstaller (catalogue en ligne catalogue/generateurs.json), et chacun peut ajouter
l'identifiant d'un modèle fal qu'il connaît (Préférences › IA). Prix relevés le 4 novembre 2026, indicatifs.
"""
import base64, json, os, re, time, urllib.error, urllib.request

from .langue import _
from . import registre_ia as REG

FOURNISSEURS = {
    "google": {"nom": "Google (Gemini Omni Flash)", "clef": "clef_gemini", "page": "https://aistudio.google.com/apikey",
               "etapes": [_("Ouvrez Google AI Studio avec votre compte Google, menu « Get API key » (Clefs API)."),
                          _("« Créer une clef API », dans un projet à votre nom ; activez la facturation du projet pour la vidéo."),
                          _("Copiez la clef et collez-la ici. Conseil : fixez un budget dans la console Google Cloud.")]},
    "fal": {"nom": "fal.ai (Kling, Seedance et autres)", "clef": "clef_fal", "page": "https://fal.ai/dashboard/keys",
            "etapes": [_("Créez un compte sur fal.ai (Google ou e-mail) et ajoutez du crédit (paiement à l'usage, sans abonnement)."),
                       _("Menu « Keys » › « Add key » : donnez-lui le nom PhilCut."),
                       _("Copiez la clef (forme « identifiant:secret ») et collez-la ici.")]},
    # 0.9.99 : Higgsfield, paiement à l'usage en dollars (recharge de 5 $ au moins), sans abonnement : l'API est un produit
    # séparé de l'abonnement du site (les crédits de l'un ne paient pas l'autre)
    "higgsfield": {"nom": "Higgsfield (Kling, Hailuo et autres)", "clef": "clef_higgsfield", "page": "https://open.higgsfield.ai/api-keys",
                   "etapes": [_("Ouvrez la console développeur de l'API, open.higgsfield.ai (pas le site higgsfield.ai : ses crédits et son abonnement ne "
                                "servent pas à l'API), créez le compte et rechargez le solde en dollars (5 $ au moins, sans abonnement)."),
                              _("Menu « API keys » › créez une clef nommée PhilCut : elle a un identifiant et un secret."),
                              _("Collez « identifiant:secret » ici (les deux, séparés par deux-points).")]},
    # 0.9.99 : HeyGen, pour le rendu cloud des animations HyperFrames (pas de plans vidéo ici)
    "heygen": {"nom": "HeyGen (rendu des animations HyperFrames)", "clef": "clef_heygen", "page": "https://platform.heygen.com/api-keys",
               "etapes": [_("Créez un compte HeyGen, puis ouvrez Paramètres › API."),
                          _("Achetez du crédit API (paiement à l'usage, sans abonnement) et créez une clef API."),
                          _("Copiez la clef et collez-la ici : le crédit restant s'affichera dans PhilCut.")]},
    # 1.4.38 (Philippe, 02/12 : « et si on passe en direct API Grok ») : xAI en direct plutôt que par fal : même prix, mais
    # 14 images de référence (7 chez fal) et l'image de départ, de fin ou du milieu imposées
    "xai": {"nom": "xAI (Grok Imagine)", "clef": "clef_xai", "page": "https://console.x.ai",
            "etapes": [_("Ouvrez la console de xAI, console.x.ai, avec votre compte, et ajoutez du crédit (paiement à l'usage, "
                         "sans abonnement ; l'abonnement à Grok ne paie pas l'API)."),
                       _("Menu « API Keys » › « Create API Key » : nommez-la PhilCut."),
                       _("Copiez la clef (elle commence par « xai- ») et collez-la ici.")]},
}
POUR_VIDEO = ("google", "fal", "higgsfield", "xai")        # fournisseurs qui fabriquent des plans vidéo

MODELES = [
    # 1.4.52 : Omni 1.2 Flash (5/11/2026) remplace la 1.1 (redirigée par Google le 3/12, retirée de Flow le 5/12) : 30 % moins
    # chère, plans de 3 à 15 s ; prix publiés : 0,023 $/s en 360p, 0,07 $/s en 720p, 0,104 $/s en 1080p (agrandi)
    {"id": "omni-360p", "fournisseur": "google", "nom": "Gemini Omni 1.2 Flash 360p (brouillon)", "modele": REG.modele("video_omni"),
     "repli": REG.repli("video_omni"), "resolution": "360p", "prix_s": 0.023, "duree_auto": True,
     "note": _("le moins cher, pour essayer une idée")},
    {"id": "omni-720p", "fournisseur": "google", "nom": "Gemini Omni 1.2 Flash 720p", "modele": REG.modele("video_omni"),
     "repli": REG.repli("video_omni"), "resolution": "720p", "prix_s": 0.07, "duree_auto": True, "note": _("bon compromis")},
    {"id": "omni-1080p", "fournisseur": "google", "nom": "Gemini Omni 1.2 Flash 1080p", "modele": REG.modele("video_omni"),
     "repli": REG.repli("video_omni"), "resolution": "1080p", "prix_s": 0.104, "duree_auto": True,
     "note": _("720p agrandi par Google")},
    {"id": "kling-3-pro", "fournisseur": "fal", "nom": "Kling 3.0 Pro (fal)", "modele": "fal-ai/kling-video/v3/pro/text-to-video",
     "modele_image": "fal-ai/kling-video/v3/pro/image-to-video", "param_image": "start_image_url", "max_prompt": 2500, "prix_s": 0.112, "prix_s_son": 0.168, "durees": [5, 10], "son_param": "generate_audio",
     "note": _("mouvements réalistes, personnes")},
    {"id": "kling-o3-ref", "fournisseur": "fal", "nom": "Kling O3 Référence : personnage fidèle (fal)",
     "modele": "fal-ai/kling-video/o3/standard/reference-to-video", "references": True, "image_fin": True, "multi": True, "max_prompt": 2500,
     "max_elements": 4, "max_elements_images": 3,
     "prix_s": 0.084, "prix_s_son": 0.112, "durees": list(range(3, 16)), "son_param": "generate_audio",
     "note": _("garde le visage et la tenue d'après la fiche du personnage, image de départ et d'arrivée, jusqu'à 15 s")},
    # 1.4.33 : Kling 4.0 Flash (retenu par Philippe le 01/12/2026). Pages de fal relevées le 02/12/2026 : durée ENTIERE de 3
    # à 20 s, 720p seulement, 0,094 $ la seconde ; image de départ « start_image_url », sans « aspect_ratio » (l'image
    # donne la forme) ; « Référence » : fiches dans « image_urls » (10 au plus, départ compris), citées @Image1… ; ni image
    # d'arrivée, ni plusieurs consignes, ni réglage du son dans ces pages. Pas encore essayé avec une vraie clef.
    {"id": "kling-4-flash", "fournisseur": "fal", "nom": "Kling 4.0 Flash (fal)", "modele": "kling/v4/flash/text-to-video",
     "modele_image": "kling/v4/flash/image-to-video", "param_image": "start_image_url", "duree_entiere": True,
     "sans_format_image": True, "max_prompt": 2500, "prix_s": 0.094, "durees": list(range(3, 21)),
     "note": _("nouveau : plans jusqu'à 20 s, 720p, économique ; pas encore essayé avec une vraie clef")},
    {"id": "kling-4-flash-ref", "fournisseur": "fal", "nom": "Kling 4.0 Flash Référence : personnage d'après sa fiche (fal)",
     "modele": "kling/v4/flash/reference-to-video", "references": True, "ref_images": True, "duree_entiere": True,
     "max_images": 10, "max_prompt": 2500, "prix_s": 0.094, "durees": list(range(3, 21)),
     "note": _("nouveau : garde le personnage d'après sa fiche, plans jusqu'à 20 s, 720p ; pas encore essayé avec une vraie clef")},
    # 1.4.38 : Grok Imagine 1.5 en direct chez xAI. Pages de xAI relevées le 02/12/2026 : 1 à 15 s, 0,08 $/s en 480p, 0,14 $/s
    # en 720p (0,01 $ par image envoyée) ; avec des références : 720p au plus, 14 images citées <IMAGE_1>… (<IMAGE_0> : l'image
    # de départ), dernière image imposée (« last_frame ») ; Lite : 0,03 $/s en 720p, sans références. Pas encore essayé avec une
    # vraie clef.
    {"id": "grok-15-ref", "fournisseur": "xai", "nom": "Grok Imagine 1.5 Référence : jusqu'à 14 images (xAI)",
     "modele": REG.modele("video_grok"), "role": "video_grok", "references": True, "ref_images": True, "image_fin": True, "max_images": 14,
     "duree_entiere": True, "resolution": "720p", "prix_s": 0.14, "prix_petit": {"480p": 0.08}, "prix_image": 0.01, "durees": list(range(1, 16)),
     "son_param": "generate_audio", "niveau": "simple",
     "note": _("nouveau : gros plans, fiches, objets et lieu ensemble (14 images), départ et fin imposés, jusqu'à 15 s, 720p ; pas "
               "encore essayé avec une vraie clef")},
    {"id": "grok-15", "fournisseur": "xai", "nom": "Grok Imagine 1.5 (xAI)", "modele": REG.modele("video_grok"),
     "role": "video_grok",
     "duree_entiere": True, "resolution": "720p", "prix_s": 0.14, "prix_image": 0.01, "durees": list(range(1, 16)),
     "son_param": "generate_audio", "niveau": "simple", "note": _("texte ou image de départ, jusqu'à 15 s, 720p")},
    {"id": "grok-15-lite", "fournisseur": "xai", "nom": "Grok Imagine 1.5 Lite (xAI, brouillon)", "modele": REG.modele("video_grok_lite"),
     "role": "video_grok_lite",
     "duree_entiere": True, "resolution": "720p", "prix_s": 0.03, "prix_image": 0.01, "durees": list(range(1, 16)),
     "son_param": "generate_audio", "note": _("le moins cher, pour essayer une idée : texte ou image de départ, sans références")},
    # 1.4.157 (Philippe, 19/12 : « pour vidéo complexe comme le tarmac il faut ce modèle ») : Muse Video 2 (Meta, 16/12/2026) par
    # fal.ai. Pages de fal relevées le 19/12/2026 : 4 à 30 s entières, 720p, 24 i/s, son toujours fabriqué, 0,08 $ la seconde ;
    # formats 16:9, 9:16, 1:1, 4:3, 3:4, 21:9 ; « reference-to-video » : 20 images (« reference_image_urls », citées @Image1…,
    # personnes, objets, lieux, première image) et 5 voix ou musiques (« reference_audio_urls », @Audio1…) ; « continue-video »
    # (suite d'une vidéo, facturée aussi sur les secondes envoyées) ; « video-to-video » (retouche). Pas encore essayé avec une
    # vraie clef.
    {"id": "muse-2-ref", "fournisseur": "fal", "nom": "Muse Video 2 Référence : scènes complexes, 20 images, 30 s (fal)",
     "modele": "meta/muse-video-2/reference-to-video", "references": True, "ref_images": True, "muse": True,
     "max_images": 20, "max_voix": 5, "duree_entiere": True, "resolution": "720p", "prix_s": 0.08, "durees": list(range(4, 31)),
     "formats": ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"], "max_prompt": 6000, "niveau": "complexe",
     "note": _("nouveau : plusieurs personnes fidèles à leur fiche (20 images), le lieu, l'objet et la voix de la fiche dans un "
               "seul plan jusqu'à 30 s, son compris ; 720p ; pas encore essayé avec une vraie clef")},
    # 1.4.165 (Philippe, 20/12 : « la fabrique devait créer la suite du plan, et on n'a pas l'image de départ ») : la
    # prolongation de Muse (continue-video) part EXACTEMENT de la dernière image d'une vidéo et accepte les fiches (doc fal
    # lue le 20/12 : vidéo de 4 s au moins, facturée 0,08 $/s en plus des secondes fabriquées)
    {"id": "muse-2-suite", "fournisseur": "fal", "nom": "Muse Video 2 Suite : part exactement de la dernière image, avec les fiches (fal)",
     "modele": "meta/muse-video-2/continue-video", "references": True, "ref_images": True, "muse": True, "suite": True,
     "max_images": 20, "max_voix": 5, "duree_entiere": True, "resolution": "720p", "prix_s": 0.08, "prix_plus": 0.32,
     "durees": list(range(4, 31)), "formats": ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"], "max_prompt": 6000,
     "niveau": "complexe",
     "note": _("la suite exacte du plan : démarre sur la dernière image (ou l'image de départ), garde les personnes de leurs "
               "fiches ; 4 s d'amorce facturées en plus (environ 0,32 $ par plan) ; pas encore essayé avec une vraie clef")},
    {"id": "muse-2", "fournisseur": "fal", "nom": "Muse Video 2 (fal)", "modele": "meta/muse-video-2/text-to-video",
     "modele_image": "meta/muse-video-2/image-to-video", "param_image": "image_url", "muse": True, "duree_entiere": True,
     "resolution": "720p", "prix_s": 0.08, "durees": list(range(4, 31)), "max_prompt": 6000, "niveau": "complexe",
     "formats": ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"],
     "note": _("texte ou image de départ, jusqu'à 30 s, son compris, 720p")},
    # 1.4.205 (Philippe, 25/12 22h53 : « oui, il faut la mettre dans le code ») : Seedance 2.6 (ByteDance, 18/12/2026) par fal.ai.
    # Pages de fal relevées le 25/12/2026 : 4 à 30 s, durée en texte ; Flash : 10 images, 5 vidéos, 5 sons ; 2.6 : 30, 10, 10 ; sons de
    # 1,8 à 30,2 s en tout ; pas d'image de départ à part (la première image est une image citée). Prix au jeton :
    # 1280 × 720 × 24 / 1024 = 21 600 jetons la seconde, à 0,0094 $ les mille (Flash) ou 0,0234 $. Pas encore essayé avec une vraie clef.
    {"id": "seedance-26-flash-ref", "fournisseur": "fal", "nom": "Seedance 2.6 Flash Référence : suit votre son, 10 images (fal)",
     "modele": "bytedance/seedance-2.6/flash/reference-to-video", "references": True, "ref_images": True, "seedance26": True,
     "max_images": 10, "max_voix": 5, "resolution": "720p", "prix_s": 0.204, "durees": list(range(4, 31)),
     "formats": ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"], "max_prompt": 4000,
     "note": _("nouveau : la chanson ou la voix guide les lèvres et les gestes, plans jusqu'à 30 s, 720p ; pas encore essayé avec une "
               "vraie clef")},
    {"id": "seedance-26-ref", "fournisseur": "fal", "nom": "Seedance 2.6 Référence : le plus soigné, 30 images (fal)",
     "modele": "bytedance/seedance-2.6/reference-to-video", "references": True, "ref_images": True, "seedance26": True,
     "max_images": 30, "max_voix": 10, "resolution": "720p", "prix_s": 0.506, "durees": list(range(4, 31)),
     "formats": ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"], "max_prompt": 4000,
     "note": _("comme Flash, plus fin et deux fois et demie plus cher ; pas encore essayé avec une vraie clef")},
    # 1.4.240 (Philippe, 01/01/2027 : « HappyWan à intégrer ») : HappyWan (Alibaba, 07/12/2026) par fal.ai. Page API de fal relevée le
    # 01/01/2027 (« alibaba/happy-wan/reference-to-video ») : consigne de 25 000 caractères au plus, 50 images (« reference_image_urls »,
    # citées « Image 1 »…), 10 sons de 2 à 45 s (« reference_audio_urls », « Audio 1 »…), durée ENTIERE de 2 à 45 s, 480p 0,05 $/s,
    # 720p 0,10 $/s, 1080p 0,20 $/s, son fabriqué (« audio »), formats 21:9 à 9:16. Plusieurs plans se décrivent dans la consigne
    # (« Shot 1 (0-5 s): … »), pas dans un champ à part. Les pages texte seul et image de départ n'ont pas été lues : la même demande
    # sert aux deux (la première image est « Image 1 »). Pas encore essayé avec une vraie clef.
    {"id": "happywan-ref", "fournisseur": "fal", "nom": "HappyWan Référence : plusieurs plans jusqu'à 45 s, 50 images (fal)",
     "modele": "alibaba/happy-wan/reference-to-video", "references": True, "ref_images": True, "happywan": True, "multi": True,
     "max_continu": 45, "max_images": 50, "max_voix": 10, "duree_entiere": True, "resolution": "720p", "prix_s": 0.10,
     "prix_petit": {"480p": 0.05}, "durees": list(range(2, 46)), "formats": ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"],
     "max_prompt": 6000, "niveau": "complexe",
     "note": _("nouveau : plusieurs plans d'un même moment en un seul calcul (45 s), personnes fidèles à leur fiche (50 images), "
               "voix jointes, son compris ; 720p ; pas encore essayé avec une vraie clef")},
    {"id": "happywan", "fournisseur": "fal", "nom": "HappyWan (fal)", "modele": "alibaba/happy-wan/reference-to-video",
     "happywan": True, "duree_entiere": True, "resolution": "720p", "prix_s": 0.10, "prix_petit": {"480p": 0.05},
     "durees": list(range(2, 46)), "formats": ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"], "max_prompt": 6000,
     "note": _("nouveau : texte ou image de départ, jusqu'à 45 s, son compris, 720p ; pas encore essayé avec une vraie clef")},
    {"id": "seedance-2", "fournisseur": "fal", "nom": "Seedance 2.0 (fal)", "modele": "bytedance/seedance-2.0/text-to-video",
     "modele_image": "bytedance/seedance-2.0/image-to-video", "prix_s": 0.30, "durees": list(range(4, 16)),
     "son_param": "generate_audio", "note": _("plans jusqu'à 15 s")},
    # 0.9.99 : Higgsfield (API à l'usage) ; chemins de leur spécification OpenAPI ; prix indicatifs relevés le 20/11/2026,
    # corrigés par le catalogue en ligne s'ils changent
    {"id": "hf-kling-25-pro", "fournisseur": "higgsfield", "nom": "Kling 2.5 Turbo Pro (Higgsfield)",
     "modele": "kling-video/v2.5-turbo/pro/text-to-video", "modele_image": "kling-video/v2.5-turbo/pro/image-to-video",
     "prix_s": 0.07, "durees": [5, 10], "note": _("prix indicatif ; vérifiez-le dans la console Higgsfield")},
    # 1.0.2 : Seedance 2.5 (texte → vidéo seulement ; page de la console relevée le 20/11/2026 : 4 à 30 s, 480p ou 720p,
    # formats 16:9, 4:3, 1:1, 3:4, 9:16, 21:9, son par generate_audio, « from 0.144 / s »)
    {"id": "hf-seedance-25", "fournisseur": "higgsfield", "nom": "Seedance 2.5 (Higgsfield)",
     "modele": "bytedance/seedance-2.5/text-to-video", "prix_s": 0.144, "durees": list(range(4, 31)), "resolution": "720p",
     "formats": ["16:9", "4:3", "1:1", "3:4", "9:16", "21:9"], "son_param": "generate_audio",
     "note": _("texte seulement (pas d'image de départ), jusqu'à 30 s ; prix indicatif")},
    {"id": "hf-hailuo-23", "fournisseur": "higgsfield", "nom": "Hailuo 2.3 (Higgsfield)",
     "modele": "minimax/hailuo-2.3/standard/text-to-video", "modele_image": "minimax/hailuo-2.3/standard/image-to-video",
     "prix_s": 0.05, "durees": [6, 10], "note": _("mouvements vifs ; prix indicatif")},
]


def niveau(m):
    """1.4.157 (Philippe, 19/12 : « vidéo complexe comme le tarmac : Muse Video ; moyenne, simple : Grok ; autres types : les
    autres ») : la famille d'un moteur dans les listes."""
    return (m or {}).get("niveau") or "autre"


class ErreurGenerateur(Exception):
    pass


# ------------------------------------------------------------------ catalogue
def _catalogue_en_ligne():
    from .config import dossier_donnees
    copie = os.path.join(dossier_donnees(), "generateurs.json")
    url = "https://raw.githubusercontent.com/PhilouElChapo/PhilCut/main/catalogue/generateurs.json"
    if not os.path.exists(copie) or time.time() - os.path.getmtime(copie) > 86400:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "PhilCut"}), timeout=6) as r:
                donnees = r.read()
            json.loads(donnees.decode("utf-8"))
            with open(copie, "wb") as f:
                f.write(donnees)
        except Exception:       # noqa: BLE001 : hors ligne, on garde ce qu'on a
            pass
    try:
        with open(copie, encoding="utf-8") as f:
            return json.load(f).get("modeles", [])
    except Exception:           # noqa: BLE001
        return []


def modeles(params=None, en_ligne=True):
    """Modèles connus : intégrés, puis catalogue en ligne (qui peut en corriger le prix), puis ceux ajoutés par l'utilisateur."""
    par_id = {m["id"]: dict(m) for m in MODELES}
    for m in (_catalogue_en_ligne() if en_ligne else []):
        if m.get("id") and m.get("fournisseur") in FOURNISSEURS and m.get("modele"):
            par_id[m["id"]] = dict(par_id.get(m["id"], {}), **m)
    for m in (params or {}).get("modeles_video_perso") or []:
        if m.get("modele"):
            mid = "perso:" + m["modele"]
            par_id[mid] = {"id": mid, "fournisseur": "fal", "nom": m.get("nom") or m["modele"], "modele": m["modele"],
                           "modele_image": m.get("modele_image") or "", "prix_s": float(m.get("prix_s") or 0.2),
                           "note": _("ajouté par vous")}
    return list(par_id.values())


ANCIENS = {"omni12-720p": "omni-720p"}         # 1.4.52 : identifiants d'avant, gardés dans les créations et les réglages


def modele(ident, params=None):
    ident = ANCIENS.get(ident, ident)
    return next((m for m in modeles(params) if m["id"] == ident), None)


def clef(params, fournisseur):
    from .ia import nettoyer_clef
    return nettoyer_clef((params or {}).get(FOURNISSEURS[fournisseur]["clef"], ""))


def disponibles(params):
    """Modèles utilisables avec les clefs saisies sur ce poste. 1.4.144 : un modèle Grok plus récent déjà trouvé chez xAI
    (pendant cette session) est montré sous son vrai nom, sans appel réseau à l'ouverture d'une fenêtre."""
    out = []
    for m in modeles(params):
        k = clef(params, m["fournisseur"])
        if not k:
            continue
        if m.get("role") and not ((params or {}).get("modeles_ia") or {}).get(m["role"]):
            vu = REG.deja_trouve(m["role"], k)
            if vu and vu != m["modele"]:
                m = dict(m, modele=vu, nom=f"{m['nom']} → {vu}",
                         note=_("modèle plus récent trouvé chez xAI : {v} (prix de la version précédente, à vérifier)", v=vu))
        out.append(m)
    return out


def prix(m, duree, son=False, images=0):
    """Prix estimé maximal en $ : Omni choisit lui-même la durée (jusqu'à 10 s) ; son=True : le moteur fabrique aussi le son
    (voix comprises), plus cher chez certains."""
    if m.get("duree_auto"):
        duree = max(duree, 10)
    elif m.get("durees"):
        duree = min((d for d in m["durees"] if d >= duree), default=max(m["durees"]))
    return round(float((m.get("prix_s_son") if son else None) or m.get("prix_s", 0.2)) * duree
                 + float(m.get("prix_image") or 0) * int(images or 0) + float(m.get("prix_plus") or 0), 2)


def duree_reelle(m, duree):
    if m.get("durees"):
        return min((d for d in m["durees"] if d >= duree), default=max(m["durees"]))
    return duree


# ------------------------------------------------------------------ génération
def progression_souple(progression):
    """1.4.47 (Philippe, 04/12 21h38 : même TypeError qu'au 03/12, cette fois chez fal.ai pendant une coupure réseau) : la
    progression de l'assistant ne prend qu'un nombre, certains moteurs lui passent aussi un texte. Une seule enveloppe pour
    tous les moteurs : un message en trop n'arrête plus jamais une vidéo payée."""
    if not progression or getattr(progression, "_souple", False):
        return progression

    def av(f, t=None, *_reste):
        try:
            return progression(f, t) if t else progression(f)
        except TypeError:
            return progression(f)
    av._souple = True
    return av


def generer(params, ident, consigne, sortie, duree=5, format_="16:9", image=None, progression=None, arret=lambda: False, son=False,
            references=None, image_fin=None, multi=None, instants=None, voix=None, resolution=None):
    """son : le moteur fabrique aussi le son et fait parler (un seul réglage, « Répliques » de la Séquence IA) ; sinon, chez
    les moteurs qui le permettent, aucun son n'est fabriqué (PhilCut pose le sien ; Omni en fabrique toujours un, coupé au
    montage).
    references (0.9.72, moteurs « Référence ») : [(nom, [images])] — un « élément » par personnage, que le moteur garde
    identique ; image_fin : la dernière image imposée (le plan doit y arriver).
    multi (0.9.90, moteurs « multi ») : [(consigne, durée)] — plusieurs plans d'un même moment faits d'un seul calcul ; la
    durée totale est leur somme (15 s au plus)."""
    m = modele(ident, params)
    if not m:
        raise ErreurGenerateur(_("Modèle inconnu : {m}", m=ident))
    if resolution:                                    # 1.4.234 : l'essai rapide du semi pro, dans une plus petite définition
        m = dict(m, resolution=resolution)
    consigne = positiver(consigne)                    # 1.4.161 : tous les moteurs vidéo, sans négation
    if multi:
        multi = [(positiver(c), d) for c, d in multi]
    progression = progression_souple(progression)
    k = clef(params, m["fournisseur"])
    if not k:
        raise ErreurGenerateur(_("Clef {f} absente : Préférences › IA › Connecter une IA.", f=FOURNISSEURS[m["fournisseur"]]["nom"]))
    if m["fournisseur"] == "google":
        from .fabrique import generer_omni
        try:
            return generer_omni(k, consigne, sortie, m["modele"], duree, format_, image, m.get("resolution", "720p"), progression, arret)
        except InterruptedError:
            raise
        except Exception as e:                    # noqa: BLE001 : modèle pas encore ouvert à cette clef : la version précédente, éprouvée
            if m.get("repli") and (getattr(e, "code", None) == 404 or any(x in str(e) for x in ("404", "NOT_FOUND", "not found", "not supported"))):
                return generer_omni(k, consigne, sortie, m["repli"], duree, format_, image, m.get("resolution", "720p"), progression, arret)
            raise
    if m["fournisseur"] == "xai":
        return generer_xai(k, m, consigne, sortie, duree, format_, image, image_fin, references, progression, arret, son,
                           instants=instants, params=params)
    if m["fournisseur"] == "higgsfield":
        return generer_higgsfield(k, m, consigne, sortie, duree, image, progression, arret, format_=format_, son=son)
    if m.get("references") or m.get("happywan"):
        return generer_reference(k, m, consigne, sortie, duree, format_, image, image_fin, references, progression, arret, son,
                                 multi if m.get("multi") else None, voix=voix, instants=instants)
    return generer_fal(k, m, consigne, sortie, duree, format_, image, progression, arret, son)


MAX_PROMPT_PLAN = 500      # Kling O3, chaque plan d'un multi_prompt : 512 caractères au plus (marge gardée)


def raccourcir(texte, n):
    """Le texte en n caractères au plus, coupé à la fin d'une phrase entière si possible, sinon à un mot."""
    t = " ".join(str(texte or "").split())
    if len(t) <= n:
        return t
    coupe = t[:n]
    fin = max(coupe.rfind(". "), coupe.rfind("! "), coupe.rfind("? "))
    if fin > n * 0.5:
        return coupe[:fin + 1]
    return coupe[:coupe.rfind(" ")].rstrip(",;:") if " " in coupe else coupe


def corps_reference_images(consigne, duree, format_, depart_url=None, images=None, m=None):
    """1.4.33 : demande « reference to video » des moteurs qui reçoivent des images citées @Image1, @Image2… (Kling 4.0
    Flash) au lieu d'éléments. `images` : [(nom du personnage, adresse, "fiche" ou "appui")]. Le texte dit d'abord quelle
    image montre qui."""
    m = m or {}
    images = list(images or [])
    qui = []
    for k, (nom, _url, role) in enumerate(images):
        qui.append(f"@Image{k + 1} is {'the model sheet of' if role == 'fiche' else 'another view of'} {nom}")
    avant = ("; ".join(qui) + ". ") if qui else ""
    noms = list(dict.fromkeys(n for n, _u, _r in images))
    apres = (" Keep " + ", ".join(noms) + " exactly identical to the reference images: same face, eyes, hair, body, outfit and "
             "accessories. From each model sheet take only the person; the place comes from the shot itself.") if noms else ""
    corps = {"prompt": avant + raccourcir(consigne, m.get("max_prompt", 2500) - len(avant) - len(apres)) + apres,
             "duration": int(duree_reelle(m, duree)), "aspect_ratio": "9:16" if format_ == "9:16" else "16:9"}
    if images:
        corps["image_urls"] = [u for _n, u, _r in images]
    if depart_url:
        corps["start_image_url"] = depart_url
    return corps


def corps_reference(consigne, duree, format_, depart_url=None, fin_url=None, elements=None, m=None, son=False, multi=None):
    """Demande « reference to video » (Kling O1/O3) : chaque personnage est un élément (@Element1…) avec une image de face et
    des images d'appui ; le texte commence par dire qui est qui, pour que le moteur relie les noms aux images."""
    # 1.1.21 (Philippe, 23/11 22h43 : 422 « The number of elements exceeds the limit for first/tail image input, max number
    # is 3 ») : avec une image de départ ou d'arrivée, Kling O3 n'accepte que 3 éléments (non écrit dans sa page) ; sans, 4
    mx = (m or {}).get("max_elements", 4)
    if depart_url or fin_url:
        mx = min(mx, (m or {}).get("max_elements_images", 3))
    elements = [e for e in (elements or []) if e.get("frontal_image_url")][:mx]
    noms = [f"@Element{i + 1} is {e['nom']}" for i, e in enumerate(elements) if e.get("nom")]
    avant = "; ".join(noms) + ". " if noms else ""
    apres = (" Keep @" + ", @".join(f"Element{i + 1}" for i in range(len(elements))) +
             " exactly identical to the reference images: same face, hair, body and outfit.") if elements else ""
    corps = {"prompt": avant + raccourcir(consigne, (m or {}).get("max_prompt", 2500) - len(avant) - len(apres)) + apres, "duration": str(int(duree_reelle(m or {"durees": list(range(3, 16))}, duree))),
             "aspect_ratio": "9:16" if format_ == "9:16" else "16:9"}
    if multi:
        # 0.9.90 : un plan par élément, durées entières de 1 à 15 s, somme ≤ 15 ; le moteur les enchaîne en gardant gestes,
        # lumière et visages d'un plan à l'autre (« prompt » et « multi_prompt » s'excluent)
        plans = [(t, max(1, int(round(float(d))))) for t, d in multi][:6]
        corps.pop("prompt")
        # 0.9.96 : Kling refuse un plan de plus de 512 caractères (erreur 422) : noms des éléments en abrégé, rappel court,
        # consigne raccourcie à la dernière phrase entière qui tient
        avant_c = "; ".join(f"@Element{i + 1}={n}" for i, n in enumerate(x.get("nom", "") for x in (elements or []))) \
            if elements else ""
        avant_c = (avant_c + ". ") if avant_c else ""
        apres_c = " Keep elements identical to references." if elements else ""
        corps["multi_prompt"] = [{"prompt": avant_c + raccourcir(t, MAX_PROMPT_PLAN - len(avant_c) - len(apres_c)) + apres_c,
                                  "duration": str(d)} for t, d in plans]
        corps["duration"] = str(min(15, max(3, sum(d for _t, d in plans))))
        corps["shot_type"] = "customize"
    if elements:
        # 1.1.22 (Philippe, 23/11 23h33 : 422 « Either frontal_image_url and reference_image_urls … must be provided ») : un
        # élément fait d'une seule image (la découpe d'une vraie photo) doit quand même avoir une image d'appui : la même
        corps["elements"] = [{"frontal_image_url": e["frontal_image_url"],
                              "reference_image_urls": list(e.get("reference_image_urls") or [])[:3] or [e["frontal_image_url"]]}
                             for e in elements]
    if depart_url:
        corps["start_image_url"] = depart_url
    if fin_url:
        corps["end_image_url"] = fin_url
    if (m or {}).get("son_param"):
        corps[m["son_param"]] = bool(son)
    return corps


MINI_FAL = 512        # fal refuse une image de référence de moins de 300 px de côté : marge prise


RAPPORT_MIN, RAPPORT_MAX = 0.4, 2.5        # rapport largeur / hauteur accepté par fal pour les images de référence


def _hors_bibliotheque(chemin):
    """1.4.225 : la copie d'envoi d'une image de la bibliothèque va dans un dossier temporaire (« gros_plan2_512.png » s'y était rangé)."""
    d = os.path.dirname(os.path.abspath(chemin))
    if not os.path.isfile(os.path.join(d, "fiche.json")):
        return chemin
    import tempfile
    return os.path.join(tempfile.mkdtemp(prefix="philcut-envoi-"), os.path.basename(chemin))


def assez_grande(chemin, mini=MINI_FAL):
    """L'image si ses deux côtés font au moins `mini` px, sinon une copie agrandie (côté court = mini, bords nets,
    PNG à côté). 0.9.86 : les découpes de personnes partaient trop petites (« image_too_small »)."""
    from PySide6.QtGui import QImage, QPainter, QColor
    from PySide6.QtCore import Qt
    img = QImage(chemin)
    if img.isNull():
        return chemin
    # 1.1.11 (Philippe, 22/11 00h26 : 422 « aspect ratio should be between 0.4 and 2.5 ») : une image trop allongée (planche en
    # bandeau, découpe très étroite) est complétée par des bords gris clair jusqu'à un rapport accepté, sans rien couper
    r = img.width() / max(1, img.height())
    if r > RAPPORT_MAX or r < RAPPORT_MIN:
        if r > RAPPORT_MAX:
            L, H = img.width(), round(img.width() / (RAPPORT_MAX - 0.1))
        else:
            L, H = round(img.height() * (RAPPORT_MIN + 0.02)), img.height()
        fond = QImage(L, H, QImage.Format_RGB32)
        fond.fill(QColor(205, 205, 205))
        pe = QPainter(fond)
        pe.drawImage((L - img.width()) // 2, (H - img.height()) // 2, img)
        pe.end()
        img = fond
        chemin = os.path.splitext(_hors_bibliotheque(chemin))[0] + "_cadre.png"
        img.save(chemin)
    if min(img.width(), img.height()) >= mini:
        return chemin
    k = mini / max(1, min(img.width(), img.height()))
    grande = img.scaled(round(img.width() * k), round(img.height() * k), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    sortie = os.path.splitext(_hors_bibliotheque(chemin))[0] + f"_{mini}.png"
    grande.save(sortie)
    return sortie


def generer_reference(cle, m, consigne, sortie, duree=5, format_="16:9", image=None, image_fin=None, references=None,
                      progression=None, arret=lambda: False, son=False, multi=None, voix=None, instants=None):
    """Moteur « Référence » : images envoyées sur le stockage fal, puis la demande ; la planche du personnage sert d'image de
    face, ses autres images d'appui."""
    av = progression or (lambda f: None)
    av(0.01)
    if m.get("muse"):                     # 1.4.157 : Muse Video 2 : 20 images citées @Image1…, la première image en est une
        # 1.4.159 (Philippe, 19/12, d'après Okihiro : « la disposition casse sans images intermédiaires ») : les moments
        # épinglés et l'image d'arrivée du plan partent aussi, comme étapes
        etapes = etapes_muse(duree, image_fin, instants)
        return attendre_fal(cle, m["modele"], corps_muse(cle, m, consigne, duree, format_, image, references, voix,
                                                         etapes=etapes), sortie, progression, arret, attente=600.0)
    if m.get("happywan"):                 # 1.4.240 : HappyWan : images et sons cités « Image 1 », plusieurs plans dans la consigne
        return attendre_fal(cle, m["modele"], corps_happywan(cle, m, consigne, duree, format_, image, references, voix,
                                                             etapes=etapes_muse(duree, image_fin, instants), son=son, multi=multi),
                            sortie, progression, arret, attente=900.0)
    if m.get("seedance26"):               # 1.4.205 : Seedance 2.6 : images et sons cités, la chanson guide le plan
        return attendre_fal(cle, m["modele"], corps_seedance26(cle, m, consigne, duree, format_, image, references, voix,
                                                               etapes=etapes_muse(duree, image_fin, instants), son=son), sortie,
                            progression, arret, attente=600.0)
    if m.get("ref_images"):               # 1.4.33 : Kling 4.0 Flash : des images citées @Image1…, pas des éléments
        avec_depart = bool(image and os.path.exists(image))
        place = int(m.get("max_images", 10)) - (1 if avec_depart else 0)
        refs = [(nom, [i for i in images if i and os.path.exists(i)]) for nom, images in (references or [])]
        refs = [(nom, images) for nom, images in refs if images]
        choisies = [(nom, images[0], "fiche") for nom, images in refs][:place]          # la fiche de chacun d'abord
        for nom, images in refs:                                                       # puis une image d'appui, s'il reste
            if len(choisies) >= place:
                break
            if len(images) > 1 and nom in {c[0] for c in choisies}:
                choisies.append((nom, images[1], "appui"))
        choisies.sort(key=lambda c: [n for n, _i in refs].index(c[0]))                  # les images d'une personne ensemble
        envoyees = [(nom, televerser(cle, assez_grande(i)), role) for nom, i, role in choisies]
        depart = televerser(cle, assez_grande(image)) if avec_depart else None
        return attendre_fal(cle, m["modele"], corps_reference_images(consigne, duree, format_, depart, envoyees, m), sortie,
                            progression, arret)
    elements = []
    mx = m.get("max_elements", 4)
    if (image and os.path.exists(image)) or (image_fin and os.path.exists(image_fin)):
        mx = min(mx, m.get("max_elements_images", 3))
    for nom, images in (references or [])[:mx]:
        images = [i for i in images if i and os.path.exists(i)]
        if not images:
            continue
        urls = [televerser(cle, assez_grande(i)) for i in images[:4]]
        elements.append({"nom": nom, "frontal_image_url": urls[0], "reference_image_urls": urls[1:]})
    depart = televerser(cle, assez_grande(image)) if image and os.path.exists(image) else None
    if multi and len(multi) > 1:
        image_fin = None                  # fal refuse « End Image Url » avec plusieurs consignes (le plan clef se fait seul)
    fin = televerser(cle, assez_grande(image_fin)) if image_fin and os.path.exists(image_fin) else None
    corps = corps_reference(consigne, duree, format_, depart, fin, elements, m, son, multi)
    return attendre_fal(cle, m["modele"], corps, sortie, progression, arret)


# ------------------------------------------------------------------ 1.4.157 : Muse Video 2 (Meta, par fal.ai)
FORMATS_MUSE = ("16:9", "9:16", "1:1", "4:3", "3:4", "21:9")
TAILLES_MUSE = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (720, 720), "4:3": (960, 720), "3:4": (720, 960),
                "21:9": (1680, 720)}
MUSE_PROLONGER = "meta/muse-video-2/continue-video"
MUSE_RETOUCHE = "meta/muse-video-2/video-to-video"
PRIX_MUSE_S = 0.08


def format_muse(m, format_):
    if m.get("muse") and format_ in FORMATS_MUSE:
        return format_
    return "9:16" if format_ == "9:16" else "16:9"


def choisir_images_muse(references, place):
    """Les images à envoyer à Muse, dans l'ordre d'utilité : la fiche de chacun d'abord, puis ses gros plans et autres
    vues tant qu'il reste de la place ; [(nom, chemin, "fiche" | "appui")], les images d'une personne ensemble."""
    refs = [(nom, [i for i in images if i and os.path.exists(i)]) for nom, images in (references or [])]
    refs = [(nom, list(dict.fromkeys(images))) for nom, images in refs if images]
    choisies = [(nom, images[0], "fiche") for nom, images in refs][:place]
    rang = 1
    while len(choisies) < place:
        ajout = False
        for nom, images in refs:
            if len(choisies) >= place:
                break
            if rang < len(images) and nom in {c[0] for c in choisies}:
                choisies.append((nom, images[rang], "appui"))
                ajout = True
        if not ajout:
            break
        rang += 1
    ordre = [n for n, _i in refs]
    return sorted(choisies, key=lambda c: (ordre.index(c[0]), c[2] != "fiche"))


MUSE_MAX_PX = 2560          # 1.4.159 (KAAMOS : des images de 5504 px refusées, 2560 px passent toujours)


def reduire_muse(chemin, maxi=MUSE_MAX_PX):
    """L'image envoyée à Muse : la même, réduite à 2560 px de côté au plus (copie à côté, refaite si l'original change)."""
    try:
        from PIL import Image
        with Image.open(chemin) as im:
            if max(im.size) <= maxi:
                return chemin
            sortie = os.path.splitext(chemin)[0] + f"_muse{maxi}.jpg"
            if not os.path.exists(sortie) or os.path.getmtime(sortie) < os.path.getmtime(chemin):
                r = maxi / max(im.size)
                im.convert("RGB").resize((max(1, round(im.width * r)), max(1, round(im.height * r))), Image.LANCZOS) \
                    .save(sortie, quality=93)
            return sortie
    except Exception:                                # noqa: BLE001 : image illisible : on l'envoie telle quelle
        return chemin


def etapes_muse(duree, image_fin=None, instants=None):
    """Les images intermédiaires d'un plan pour Muse : [(chemin, texte)] — moments épinglés (à t s), puis l'arrivée."""
    out = []
    for ch, t in (instants or [])[:3]:
        if ch and os.path.exists(ch) and 0 < float(t or 0) < float(duree):
            out.append((ch, f"the exact moment at {float(t):.1f} s of this shot: pass through this frame at {float(t):.1f} s"))
    if image_fin and os.path.exists(image_fin):
        out.append((image_fin, "how this shot ends: the last second reaches this frame, same places and same poses"))
    return out


def montre_film(nom):
    from .images_film import role_en
    return role_en(nom)


def voix_en_mots(voix):
    """(à qui est chaque @Audio, les dernières lignes « Copy the audio… »), pareil pour un plan ordinaire et pour un plan qui suit le gris."""
    qui, copier = [], []
    for n, v in enumerate(voix or []):
        nom, mime = v[0], (len(v) > 2 and v[2] in ("mimer", "chanter"))
        if mime:
            # 1.4.158 (Philippe, 19/12 : « on envoie notre son, on garde la vidéo et on remet notre bande son ») : les lèvres
            # suivent l'enregistrement donné, mot pour mot ; consigne « Copy the audio … as is » en dernière ligne
            verbe = "sings" if v[2] == "chanter" else "says"
            qui.append(f"@Audio{n + 1} is the exact recording of what {nom} {verbe} in this shot: {nom} mouths along to "
                       f"@Audio{n + 1}, lips in perfect sync with every syllable, from the first second")
            copier.append(f"Copy the audio from @Audio{n + 1} as is.")
        else:
            qui.append(f"{nom} speaks with the voice of @Audio{n + 1}")         # 1.4.161 : formule du guide Meta
    return qui, copier


def texte_muse(consigne, images, depart=False, voix=(), m=None):
    """La consigne de Muse : d'abord qui est sur quelle image (@Image1…) et quelle voix est à qui (@Audio1…), puis le plan,
    puis la règle de fidélité. images : [(nom, rôle)] dans l'ordre d'envoi (la première image, si elle est là, est @Image1)."""
    m = m or {}
    qui, k = [], 1
    if depart:
        qui.append("@Image1 is the first frame of the shot: start exactly from it")
        k = 2
    for n, (nom, role) in enumerate(images):
        if role == "etape":
            qui.append(f"@Image{k + n} is {nom}")
        elif nom == "The place":
            # 1.4.161 (guide Meta) : sinon le lieu peut être lu comme une affiche ou un écran
            qui.append(f"the whole scene takes place in @Image{k + n}")
        elif montre_film(nom):                           # 1.4.245 : « Place: the restaurant entrance »
            qui.append(f"@Image{k + n} {montre_film(nom)}")
        else:
            qui.append(f"@Image{k + n} is {'the reference sheet of' if role == 'fiche' else 'another view of'} {nom}")
    sons, copier = voix_en_mots(voix)
    qui += sons
    avant = ("; ".join(qui) + ". ") if qui else ""
    noms = list(dict.fromkeys(nom for nom, r in images if r != "etape" and nom != "The place" and not montre_film(nom)))
    # 1.4.159 (Philippe, 19/12 : « éviter la négation, une IA ne comprend pas la négation ») : tout est dit en positif
    # 1.4.161 (Philippe, 19/12 : « garder les traits » ; l'expression suit le jeu)
    apres = (" Keep " + ", ".join(noms) + " exactly as on the reference images in every second: the same facial features "
             "(face shape, eyes, nose, mouth), the same hair, the same body, the same outfit and the same accessories; the "
             "expressions follow the acting. From each reference sheet take only the person or the object; the place comes "
             "from the place image or the shot itself.") if noms else ""
    fin = ("\n" + "\n".join(copier)) if copier else ""
    return avant + raccourcir(consigne, m.get("max_prompt", 6000) - len(avant) - len(apres) - len(fin)) + apres + fin


def texte_seedance26(consigne, images, depart=False, voix=(), m=None):
    """La consigne de Seedance 2.6. Le son est nommé et reçoit un rôle (un son joint sans rôle est ignoré, disent les guides) : « chanter »
    ou « mimer » : la bouche suit la voix seule ; « jouer » : les musiciens suivent la chanson."""
    m = m or {}
    voix = [tuple(v) for v in voix or []]
    voix_de = [v for v in voix if not (len(v) > 2 and v[2] == "jouer")]       # toujours citées avant la musique (corps_seedance26)
    fin = "".join(f"\n@Audio{len(voix_de) + n + 1} is the finished soundtrack of this video, from its first second to its last: the "
                  "musicians play in time with it, hands, sticks and bow land on its beats and notes; the output audio is "
                  f"@Audio{len(voix_de) + n + 1} alone." for n in range(len(voix) - len(voix_de)))
    if any(len(v) > 2 for v in voix_de):
        fin += ("\nThe mouth follows the recording syllable by syllable, from its first to its last, and rests closed while the recording "
                "is silent; the face stays sharp and fully visible.")
    return texte_muse(consigne, images, depart, voix_de, dict(m, max_prompt=m.get("max_prompt", 4000) - len(fin))) + fin


def corps_seedance26(cle, m, consigne, duree, format_, image=None, references=None, voix=None, envoyer=None, etapes=None, son=False):
    """La demande de Seedance 2.6 « reference to video » : première image et fiches citées @Image1…, sons cités @Audio1…"""
    envoi = envoyer or (lambda ch: televerser(cle, ch))
    depart = bool(image and os.path.exists(image))
    etapes = [(ch, t) for ch, t in (etapes or []) if ch and os.path.exists(ch)]
    place = int(m.get("max_images", 10)) - (1 if depart else 0) - len(etapes)
    choisies = [(t, ch, "etape") for ch, t in etapes] + choisir_images_muse(references, place)
    urls = ([envoi(reduire_muse(assez_grande(image)))] if depart else []) + [envoi(reduire_muse(assez_grande(i))) for _n, i, _r in choisies]
    voix = [tuple(v) for v in (voix or []) if v[1] and os.path.exists(v[1])]
    voix = sorted(voix, key=lambda v: len(v) > 2 and v[2] == "jouer")[:int(m.get("max_voix", 5))]      # la musique après les voix
    texte = texte_seedance26(consigne, [(n, r) for n, _i, r in choisies], depart, voix, m)
    noter_consigne("Seedance 2.6", texte)
    corps = {"prompt": texte, "duration": str(int(duree_reelle(m, duree))), "resolution": m.get("resolution", "720p"),
             "aspect_ratio": format_ if format_ in m.get("formats", ()) else "16:9",
             # avec un son joint, le moteur doit fabriquer la bande son pour s'y caler ; le prix est le même, PhilCut remet la sienne
             "generate_audio": bool(son or voix)}
    if urls:
        corps["image_urls"] = urls
    if voix:
        reste, sons = 30.0, []                       # 30,2 s de son en tout
        for v in voix:
            d = min(reste, 30.0 if len(v) > 2 else 12.0)
            if d < 2.0:
                break
            sons.append(envoi(extrait_voix(v[1], maxi=d, exact=len(v) > 2)))
            reste -= min(d, duree if len(v) > 2 else 12.0)
        corps["audio_urls"] = sons
    return corps


# ------------------------------------------------------------------ 1.4.240 : HappyWan (Alibaba, par fal.ai)
HAPPYWAN_SON_MAX = 45.0          # secondes de son joint en tout (page API de fal, 01/01/2027), 2 s au moins chacun


def plans_happywan(multi):
    """Plusieurs plans d'un même moment, décrits dans la consigne comme le montre la page de fal : « Shot 1 (0-5 s): … »."""
    lignes, t = [], 0
    for n, (texte, d) in enumerate(multi):
        d = max(1, int(round(float(d))))
        lignes.append(f"Shot {n + 1} ({t}-{t + d} s): {texte.strip()}")
        t += d
    return "One continuous moment in several shots, cut in this order:\n" + "\n".join(lignes), t


def texte_happywan(consigne, images, depart=False, voix=(), m=None):
    """La consigne de Muse, avec les citations de HappyWan : « Image 1 », « Audio 1 » (pas de @)."""
    t = texte_muse(consigne, images, depart, voix, m)
    return re.sub(r"@(Image|Audio)(\d+)", r"\1 \2", t)


def corps_happywan(cle, m, consigne, duree, format_, image=None, references=None, voix=None, envoyer=None, etapes=None, son=False,
                   multi=None):
    """La demande « reference-to-video » de HappyWan : première image et fiches (« Image 1 »…), voix (« Audio 1 »…), plusieurs plans
    dans la consigne ; durée entière de 2 à 45 s."""
    envoi = envoyer or (lambda ch: televerser(cle, ch))
    if multi and len(multi) > 1:
        consigne, duree = plans_happywan(multi)
    depart = bool(image and os.path.exists(image))
    etapes = [(ch, t) for ch, t in (etapes or []) if ch and os.path.exists(ch)]
    place = int(m.get("max_images", 50)) - (1 if depart else 0) - len(etapes)
    choisies = [(t, ch, "etape") for ch, t in etapes] + choisir_images_muse(references, place)
    urls = ([envoi(reduire_muse(assez_grande(image)))] if depart else []) + [envoi(reduire_muse(assez_grande(i))) for _n, i, _r in choisies]
    voix = [tuple(v) for v in (voix or []) if v[1] and os.path.exists(v[1])][:int(m.get("max_voix", 10))]
    texte = texte_happywan(consigne, [(n, r) for n, _i, r in choisies], depart, voix, m)
    noter_consigne("HappyWan", texte)
    corps = {"prompt": texte, "duration": int(duree_reelle(m, duree)), "resolution": m.get("resolution", "720p"),
             "aspect_ratio": format_ if format_ in m.get("formats", ()) else "16:9", "audio": bool(son or voix)}
    if urls:
        corps["reference_image_urls"] = urls
    if voix:
        reste, sons = HAPPYWAN_SON_MAX, []
        for v in voix:
            d = min(reste, 45.0 if len(v) > 2 else 25.0)
            if d < 2.0:
                break
            sons.append(envoi(extrait_voix(v[1], maxi=d, exact=len(v) > 2)))
            reste -= d
        corps["reference_audio_urls"] = sons
    return corps


def noter_consigne(moteur_, texte):
    try:
        from .journal import ecrire
        ecrire("video", f"{moteur_}, consigne envoyée : " + " ".join(texte.split())[:4000])
    except Exception:      # noqa: BLE001 : le journal est un plus
        pass


def corps_muse(cle, m, consigne, duree, format_, image=None, references=None, voix=None, envoyer=None, etapes=None):
    """La demande « reference-to-video » de Muse Video 2 : images de départ, étapes (images intermédiaires), références,
    voix (5 au plus, avec accord), durée, format. envoyer : téléversement (fal.ai par défaut). Images à 2560 px au plus."""
    envoi = envoyer or (lambda ch: televerser(cle, ch))
    envoyer = lambda ch: envoi(reduire_muse(ch))
    depart = bool(image and os.path.exists(image))
    etapes = [(ch, t) for ch, t in (etapes or []) if ch and os.path.exists(ch)]
    place = int(m.get("max_images", 20)) - (1 if depart else 0) - len(etapes)
    choisies = [(t, ch, "etape") for ch, t in etapes] + choisir_images_muse(references, place)
    urls = ([envoyer(assez_grande(image))] if depart else []) + [envoyer(assez_grande(i)) for _n, i, _r in choisies]
    voix = [tuple(v) for v in (voix or []) if v[1] and os.path.exists(v[1])][:int(m.get("max_voix", 5))]
    texte = texte_muse(consigne, [(n, r) for n, _i, r in choisies], depart, voix, m)
    try:                                              # 1.4.163 : qui est sur quelle image, au journal
        from .journal import ecrire
        k0 = 2 if depart else 1
        ecrire("video", "Muse : " + ("@Image1 = départ " + os.path.basename(image) + "; " if depart else "") + "; ".join(
            f"@Image{k0 + k} = {n} ({os.path.basename(ch)})" for k, (n, ch, _r) in enumerate(choisies)))
        ecrire("video", "Muse, consigne envoyée : " + " ".join(texte.split())[:4000])
    except Exception:      # noqa: BLE001
        pass
    corps = {"prompt": texte,
             "duration": int(duree_reelle(m, duree)), "aspect_ratio": format_muse(m, format_), "resolution": "720p"}
    if urls:
        corps["reference_image_urls"] = urls
    if voix:
        corps["reference_audio_urls"] = [envoyer(extrait_voix(v[1], maxi=30.0 if len(v) > 2 else 25.0, exact=len(v) > 2))
                                         for v in voix]
    return corps


def extrait_voix(chemin, maxi=25.0, exact=False):
    """La voix envoyée en référence : 25 s au plus (Muse n'en lit que 30), en WAV mono 24 kHz, à côté de l'original.
    exact (1.4.158, son à mimer) : 48 kHz, rien n'est retiré au début, pour que les lèvres tombent au bon endroit."""
    from . import moteur
    sortie = os.path.splitext(chemin)[0] + ("_mime_muse.wav" if exact else "_ref_muse.wav")
    if not os.path.exists(sortie) or os.path.getmtime(sortie) < os.path.getmtime(chemin):
        moteur.lancer(["-y", "-v", "error", "-i", chemin, "-t", f"{maxi:.1f}", "-ac", "1", "-ar", "48000" if exact else "24000",
                       sortie])
    return sortie


def remettre_son(video, son, sortie, debut_son=0.0):
    """1.4.158 : la vidéo de Muse garde ses images, son son est remplacé par le nôtre (calé au début du plan, complété de
    silence ou coupé à la longueur de la vidéo)."""
    from . import moteur
    d = float((moteur.sonder(video) or {}).get("duree") or 0)
    args = ["-y", "-v", "error", "-i", video] + (["-ss", f"{debut_son:.3f}"] if debut_son > 0 else []) + ["-i", son,
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-af", f"apad=whole_dur={d:.3f}", "-t", f"{d:.3f}",
            "-c:a", "aac", "-b:a", "192k", sortie]
    moteur.lancer(args)
    return sortie


def video_pour_muse(video, sortie, format_=None, garder_fin=30.0):
    """La vidéo envoyée à Muse : 24 i/s exactement, taille exacte d'un format Muse, sans rotation, 4 s au moins (la dernière
    image est tenue sinon), les 30 dernières secondes au plus. Renvoie (chemin, durée envoyée)."""
    from . import moteur
    info = moteur.sonder(video) or {}
    d = float(info.get("duree") or 0)
    v = info.get("video") or {}
    L, H = int(v.get("largeur") or 1280), int(v.get("hauteur") or 720)
    if format_ not in TAILLES_MUSE:
        r = L / max(1, H)
        format_ = min(TAILLES_MUSE, key=lambda f: abs(TAILLES_MUSE[f][0] / TAILLES_MUSE[f][1] - r))
    lw, lh = TAILLES_MUSE[format_]
    debut = max(0.0, d - garder_fin)
    envoi = min(d, garder_fin)
    tenir = max(0.0, 4.05 - envoi)
    filtre = (f"fps=24,scale={lw}:{lh}:force_original_aspect_ratio=increase,crop={lw}:{lh},setsar=1"
              + (f",tpad=stop_mode=clone:stop_duration={tenir:.2f}" if tenir > 0 else ""))
    args = ["-y", "-v", "error"] + (["-ss", f"{debut:.3f}"] if debut > 0 else []) + ["-i", video, "-vf", filtre,
            "-metadata:s:v:0", "rotate=0", "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p"]
    if info.get("audio"):
        args += ["-af", f"apad=pad_dur={tenir:.2f}" if tenir > 0 else "anull", "-c:a", "aac", "-ar", "48000"]
    moteur.lancer(args + [sortie])
    return sortie, round(envoi + tenir, 2)


AMORCE_MUSE = 4.0          # continue-video : 4 s de vidéo au moins ; on n'en envoie pas plus (elles sont facturées)


def suite_muse(params, consigne, sortie, duree, format_="16:9", image=None, video=None, references=None, voix=None,
               progression=None, arret=lambda: False):
    """1.4.165 : la suite exacte par Muse, avec les fiches. `video` : la vidéo d'avant (ses 4 dernières secondes partent) ;
    sinon `image` : l'image de départ, tenue immobile 4 s (fabriqué sur ce poste, gratuit), que Muse prolonge. La vidéo
    rendue commence sur la dernière image envoyée. Renvoie le chemin."""
    from . import moteur
    source, tmp = (video if video and os.path.exists(video) else None), None
    if source is None:
        if not (image and os.path.exists(image)):
            raise ErreurGenerateur(_("Il faut une image de départ ou la vidéo d'avant pour faire la suite."))
        tmp = os.path.join(os.path.dirname(os.path.abspath(sortie)), ".amorce_" + os.path.basename(sortie))
        moteur.lancer(["-y", "-v", "error", "-loop", "1", "-i", image, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                       "-t", "1", "-r", "24", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-pix_fmt",
                       "yuv420p", "-c:a", "aac", "-shortest", tmp])
        source = tmp
    try:
        return prolonger_muse(params, source, consigne, duree, sortie, progression, arret, references, voix, format_,
                              garder_fin=AMORCE_MUSE)[0]
    finally:
        if tmp:
            try:
                os.remove(tmp)
            except OSError:
                pass


def prix_muse_prolonger(duree_source, duree):
    """Prolonger chez Muse : les secondes envoyées (30 au plus) et les secondes fabriquées."""
    return round(PRIX_MUSE_S * (max(4.0, min(30.0, float(duree_source or 0))) + max(4, min(30, int(duree)))), 2)


def duree_rendue(secondes):
    """La durée demandée à Muse pour une vidéo refaite : celle de la vidéo envoyée (4 à 30 s entières)."""
    return int(max(4, min(30, round(float(secondes or 5)))))


def restyler_muse(params, video, consigne, sortie, images=None, depart=None, progression=None, arret=lambda: False,
                  son="No speech, no music.", dessine=None, voix=None):
    """1.4.162 (guide Meta : « previs : the camera, positions and timing of @Video1 » ; « restyle @Video1, do not continue
    it ») : une vidéo de mise en place (brouillon Blender, éclaté) refaite en prise de vue réelle par Muse Video 2. images :
    [(ce qu'elle montre, chemin)] → @Image1… ; depart : une première image déjà rendue réelle (conseil de Meta : la mise en
    place d'abord en image photoréaliste), citée en dernier."""
    cle = clef(params, "fal")
    if not cle:
        raise ErreurGenerateur(_("Il faut une clef fal.ai : Edition › Préférences › IA."))
    av = progression_souple(progression)
    av and av(0.02, _("Envoi de la vidéo à Muse…"))
    src, _d = video_pour_muse(video, os.path.join(os.path.dirname(os.path.abspath(sortie)), ".muse_" + os.path.basename(sortie)))
    refs = [(t, ch) for t, ch in (images or []) if ch and os.path.exists(ch)][:19]
    if depart and os.path.exists(depart):
        refs = refs[:18] + [("the first frame of the shot, already photorealistic: start exactly from it", depart)]
    roles = "; ".join(f"@Image{k + 1} is {t}" for k, (t, _c) in enumerate(refs) if t)
    # 1.4.187 : dessine = None (éclaté réaliste, comme avant), sinon plan 3D guidé : un dessin animé reste un dessin animé
    genre = ("a finished shot in exactly the drawing style of the reference images" if dessine else "a live-action shot")
    forme = "" if dessine is None else ("The shape, the parts and the proportions of every subject are those of its reference image. ")
    # 1.4.249 (Philippe, 01/01 : « la voix, Blender ou pas, cela doit se faire, cela servira pour les groupes de musique ») : Muse reçoit le gris ET
    # notre son. Doc Meta lue le 01/01/2027 : « Copy the audio from @Audio1 as is » vaut aussi pour une vidéo refaite
    voix = [tuple(v) for v in (voix or []) if v[1] and os.path.exists(v[1])][:5]
    dits, copier = voix_en_mots(voix)
    if voix:
        roles, son = "; ".join([roles] * bool(roles) + dits), ""
    fin = "".join("\n" + x for x in copier)
    texte = (f"Restyle @Video1 into {genre}, do not continue it: keep exactly the camera, the positions, the sizes "
             "and the timing of @Video1, second by second. " + forme + (roles + ". " if roles else "") + positiver(consigne).strip()
             + (" " + son if son else ""))
    # 1.4.196 (Philippe, 25/12 : « avec Muse que du 5 secondes ») : la durée n'était jamais envoyée, et fal rend 5 s sans elle
    corps = {"prompt": texte[:12000 - len(fin)] + fin, "video_urls": [televerser(cle, src)], "resolution": "720p", "duration": duree_rendue(_d)}
    if refs:
        av and av(0.05, _("Envoi des images de référence…"))
        corps["reference_image_urls"] = [televerser(cle, reduire_muse(assez_grande(ch))) for _t, ch in refs]
    if voix:
        corps["reference_audio_urls"] = [televerser(cle, extrait_voix(v[1], maxi=30.0 if len(v) > 2 else 25.0, exact=len(v) > 2)) for v in voix]
    attendre_fal(cle, MUSE_RETOUCHE, corps, sortie, progression, arret, attente=900.0)
    notre = next((v[1] for v in voix if len(v) > 2), None)
    if notre:                                        # ses images, notre son : le même à chaque prise
        brut = sortie[:-4] + "_muse.mp4"
        os.replace(sortie, brut)
        remettre_son(brut, notre, sortie)
    return sortie


def prix_muse_retouche(duree):
    d = max(4.0, min(30.0, float(duree or 0)))
    return round(PRIX_MUSE_S * 2 * d, 2)


def prolonger_muse(params, video, consigne, duree, sortie, progression=None, arret=lambda: False, references=None, voix=None,
                   format_=None, garder_fin=30.0):
    """La suite de la vidéo (4 à 30 s) par Muse Video 2, à partir de sa dernière image, avec les fiches et les voix au
    besoin ; fal ne rend que la suite. Rend (suite, durée de l'originale)."""
    from . import moteur
    cle = clef(params, "fal")
    if not cle:
        raise ErreurGenerateur(_("Il faut une clef fal.ai : Edition › Préférences › IA."))
    d0 = float((moteur.sonder(video) or {}).get("duree") or 0)
    src, _envoi = video_pour_muse(video, os.path.join(os.path.dirname(os.path.abspath(sortie)), ".muse_" + os.path.basename(sortie)),
                                  format_, garder_fin)
    m = dict(modele("muse-2-ref", params) or {"max_images": 20, "max_voix": 5, "durees": list(range(4, 31))})
    corps = corps_muse(cle, m, consigne, duree, format_ or "16:9", None, references, voix)
    corps.pop("aspect_ratio", None)                  # la forme de la vidéo envoyée est gardée
    corps["prompt"] = "Only what happens next, continuing @Video1 seamlessly from its last frame. " + corps["prompt"]
    corps["video_url"] = televerser(cle, src)
    attendre_fal(cle, MUSE_PROLONGER, corps, sortie, progression, arret, attente=600.0)
    try:
        os.remove(src)
    except OSError:
        pass
    return sortie, d0


def retoucher_muse(params, video, consigne, sortie, progression=None, arret=lambda: False, references=None):
    """La vidéo retouchée par Muse Video 2 (« video-to-video ») : on dit ce qui change, le reste et le son sont gardés."""
    cle = clef(params, "fal")
    if not cle:
        raise ErreurGenerateur(_("Il faut une clef fal.ai : Edition › Préférences › IA."))
    src, _d = video_pour_muse(video, os.path.join(os.path.dirname(os.path.abspath(sortie)), ".muse_" + os.path.basename(sortie)))
    urls = [televerser(cle, assez_grande(i)) for _n, i, _r in choisir_images_muse(references, 19)]
    # 1.4.161 (guide Meta : « une consigne de retouche simple ; empiler les demandes de conservation peut rendre une copie
    # inchangée ») : la retouche, puis une seule phrase pour le reste ; « do not continue it » est la formule officielle
    corps = {"prompt": ("Edit @Video1, do not continue it: " + positiver(consigne).rstrip(". ") + ". The rest of @Video1 stays "
                        "as it is, with its original audio."),
             "video_urls": [televerser(cle, src)], "resolution": "720p", "duration": duree_rendue(_d)}      # 1.4.196 : sinon 5 s
    if urls:
        corps["reference_image_urls"] = urls
    attendre_fal(cle, MUSE_RETOUCHE, corps, sortie, progression, arret, attente=600.0)
    try:
        os.remove(src)
    except OSError:
        pass
    return sortie


# ------------------------------------------------------------------ 1.4.38 : xAI (Grok Imagine) en direct
XAI = "https://api.x.ai"
XAI_COTE = 1280           # les images partent réduites (côté long) : la demande reste légère


def _http_xai(url, cle, corps=None, delai=120):
    entetes = {"Authorization": f"Bearer {cle}", "Content-Type": "application/json", "User-Agent": "PhilCut"}
    req = urllib.request.Request(url, data=json.dumps(corps).encode("utf-8") if corps is not None else None, headers=entetes,
                                 method="POST" if corps is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=delai) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:400]
        if e.code in (401, 403):
            raise ErreurGenerateur(_("Clef xAI refusée (vérifiez-la, et le crédit sur console.x.ai) : {d}", d=detail)) from e
        if e.code == 402 or "credit" in detail.lower() or "balance" in detail.lower():
            raise ErreurGenerateur(_("Crédit xAI épuisé (rien n'a été fabriqué) : rechargez-le sur console.x.ai. {d}", d=detail)) from e
        if e.code == 429 or e.code >= 500:           # 1.4.44 : passager : l'attente redemande
            raise XaiPassager(f"xAI HTTP {e.code} : {detail}") from e
        raise ErreurGenerateur(f"xAI HTTP {e.code} : {detail}") from e


class XaiPassager(ErreurGenerateur):
    """Erreur passagère de xAI (surcharge, 5xx) : on réessaie sans perdre la vidéo payée."""


def image_xai(chemin):
    """L'image en data:…;base64, réduite à XAI_COTE px de côté long (JPEG)."""
    from PySide6.QtGui import QImage
    from PySide6.QtCore import Qt, QBuffer, QByteArray, QIODevice
    img = QImage(chemin)
    if img.isNull():
        return _data_uri(chemin)
    if max(img.width(), img.height()) > XAI_COTE:
        img = img.scaled(XAI_COTE, XAI_COTE, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    img.convertToFormat(QImage.Format_RGB888).save(buf, "JPEG", 92)
    return "data:image/jpeg;base64," + base64.b64encode(bytes(ba)).decode()


def images_xai(references, place):
    """Les images des personnages (gros plans, fiche, appuis) dans l'ordre, chacun ensemble, `place` au plus :
    [(nom, chemin, rôle)]. Tour par tour, pour que chacun ait au moins sa première image."""
    refs = [(nom, [i for i in images if i and os.path.exists(i)]) for nom, images in (references or [])]
    refs = [(nom, images) for nom, images in refs if images]
    choisies, k = [], 0
    while len(choisies) < place and any(k < len(im) for _n, im in refs):
        for nom, images in refs:
            if k < len(images) and len(choisies) < place:
                choisies.append((nom, images[k], "fiche" if k == 0 else "appui"))
        k += 1
    ordre = [n for n, _i in refs]
    choisies.sort(key=lambda c: ordre.index(c[0]))
    return choisies


# 1.4.42 (Philippe, 02/12 23h56 : « avec Grok la négation ne marche pas ; je disais ne change pas le paysage, il le changeait ;
# conserve ceci, il changeait quand même ») : pour Grok, les phrases toutes faites de PhilCut sont dites par l'affirmative ;
# un mot comme « watermark » ou « famous person » écrit dans la consigne a plus de chances d'apparaître que de disparaître.
POSITIF = [
    (r"One continuous take, no cut\.", "One continuous take."),
    (r"Nobody speaks, no dialogue, closed mouths\.", "No speech; faces stay natural and expressive."),
    (r"Everyone stays silent, mouths closed\.", "No speech; faces stay natural and expressive."),
    (r"Nobody speaks\.", "No speech."),
    (r"(?:,|;) ?no subtitles\.", "."),
    (r" Natural lip sync, no subtitles\.", " Natural lip sync."),
    (r"Not visible in this shot: [^.]*\. Nobody else appears\.", "Only the characters named in Action are in the shot."),
    (r" ?Nobody else appears\.", " Only the characters named in Action are in the shot."),
    (r"people walk around furniture and never pass through objects or tables", "people walk around the furniture and tables"),
    (r", natural motion, no text, no watermark, no logo, no famous person\.", ", natural motion, clean picture."),
    (r" stay with their back to the camera or far in the background, face never visible\.",
     " stay with their back to the camera or far in the background."),
    (r"NO FACE is visible at all, nobody looks at the camera\.", "Only hands and details fill the frame."),
    (r" The plain background of a reference sheet is not the place\.", " The place is the one of the starting image."),
    (r"None of this changes, appears or disappears unless Action says so; what gets hidden during the shot comes back "
     r"exactly the same\.", "Everything listed is seen exactly like this through the whole shot, apart from what Action "
     "changes; whatever is hidden for a moment comes back exactly the same."),
]


# 1.4.161 (Philippe, 19/12 17h56 : « toutes les IA ont des problèmes avec la négation, mais la tourner ne doit rien enlever :
# ne change pas le visage devient garder le même visage, yeux, cheveux… ») : filet de sécurité appliqué à TOUT ce qui part vers
# un générateur d'images, de vidéos ou de sons ; les consignes de PhilCut sont déjà écrites en positif, ceci rattrape le reste
# (consigne écrite à la main, ancienne création). Une liste « no X, no Y » devient ce qu'on veut voir ; « ne change pas X »
# devient « garder exactement le même X ». Seules exceptions, éprouvées : « no speech », « no music », « no singing ».
AUTORISE = re.compile(r"(?i)\b(?:no|without) (speech|music|singing)\b|do not continue it")
_A_LA_PLACE = {
    "text": "clean picture", "texts": "clean picture", "subtitles": "clean picture", "subtitle": "clean picture",
    "captions": "clean picture", "watermark": "clean picture", "watermarks": "clean picture", "labels": "plain surfaces",
    "label": "plain surfaces", "lettering": "plain surfaces", "logo": "plain unbranded surfaces",
    "logos": "plain unbranded surfaces", "brand": "plain unbranded surfaces", "brands": "plain unbranded surfaces",
    "brand names": "plain unbranded surfaces", "added logo": "plain unbranded surfaces", "numbers": "plain surfaces",
    "frame": "full-bleed picture", "frames": "full-bleed picture", "borders": "full-bleed picture", "border": "full-bleed picture",
    "people": "the place empty of people", "person": "the place empty of people", "famous person": "invented people",
    "real public figures": "invented people", "shadow": "evenly lit", "shadows": "evenly lit", "cast shadow": "evenly lit",
    "floor": "a pure flat colour field", "gradient": "one flat even colour", "gradients": "flat even colours",
    "cut": "one continuous take", "cuts": "one continuous take", "camera shake": "a steady camera",
    "outlines": "clean borderless shapes", "outline": "clean borderless shapes", "hatching": "smooth flat fills", "other object": "the subject alone",
    "other objects": "the subject alone",
}
_LISTE_NO = re.compile(r"(?i)(?<![\w-])(?:no|without) ([a-z][a-z -]{1,24}?)(?=[,.;:)]|$| and | or )")
_NE_CHANGE = re.compile(r"(?i)\b(?:do not|don't|never) (?:change|alter|modify|touch|redraw|beautify)\s+(?:the\s+)?([^.;]+)")


def positiver(texte):
    """Les répliques entre guillemets restent telles quelles (« No way! » est une réplique, pas une consigne)."""
    morceaux = re.split(r'("[^"\n]*")', texte or "")
    return "".join(x if k % 2 else _positiver(x) for k, x in enumerate(morceaux))


def _positiver(texte):
    for motif, mis in POSITIF:
        texte = re.sub(motif, mis, texte)
    def garder(m):
        quoi = re.sub(r"(?i),? or ", " and ", m.group(1).strip())
        debut = m.start() == 0 or texte[:m.start()].rstrip().endswith((".", ":", ";", "!", "?"))
        return ("Keep" if debut else "keep") + " exactly the same " + quoi
    texte = _NE_CHANGE.sub(garder, texte)

    def rempl(m):
        mot = m.group(1).strip().lower()
        if AUTORISE.match(m.group(0)):
            return m.group(0)
        if mot not in _A_LA_PLACE:
            # rien n'est effacé (Philippe : « la tourner ne doit rien enlever ») : la tournure reste, notée au journal pour
            # lui trouver une forme positive
            try:
                from .journal import ecrire
                ecrire("consignes", f"négation gardée faute d'équivalent positif : « {m.group(0)} »")
            except Exception:                        # noqa: BLE001
                pass
            return m.group(0)
        return _A_LA_PLACE[mot]
    texte = _LISTE_NO.sub(rempl, texte)
    # une même formule répétée (« clean picture, clean picture ») n'est dite qu'une fois
    texte = re.sub(r"(?i)\b(clean picture|plain surfaces|plain unbranded surfaces|evenly lit)(?:,\s*\1\b)+", r"\1", texte)
    return texte


def separer_negatif(texte):
    """(consigne sans les « no X », [X…]) : pour les modèles qui ont un champ négatif (IA d'images de ce poste)."""
    termes = []

    def prendre(m):
        if AUTORISE.match(m.group(0)):
            return m.group(0)
        termes.append(m.group(1).strip())
        return ""
    morceaux = re.split(r'("[^"\n]*")', texte or "")
    out = "".join(x if k % 2 else _LISTE_NO.sub(prendre, x) for k, x in enumerate(morceaux))
    out = re.sub(r"\s*,(\s*,)+", ",", out)
    out = re.sub(r",\s*([.;])", r"\1", out)
    return re.sub(r"\s{2,}", " ", out).strip(" ,"), termes


NEGATIONS = re.compile(r"(?i)\b(no(?! (?:speech|music|singing)\b)|not|never|nobody|nothing|without|don't|doesn't|none)\b")


def negations(texte):
    """Les négations qui restent dans une consigne (hors « no speech / music / singing », « do not continue it »)."""
    hors_repliques = re.sub(r'"[^"\n]*"', "", texte or "")
    return [m.group(0) for m in NEGATIONS.finditer(AUTORISE.sub("", hors_repliques))]


# 1.4.45 (Philippe, 03/12 : les modèles de la console xAI séparent Camera, Movement, Style, Script) : la consigne envoyée à
# Grok est rangée en rubriques, une par ligne ; le contenu ne change pas
RUBRIQUES = [(r"Setting: ", "Scene: "), (r"Action: ", "Action: "), (r"Camera: ", "Camera: "), (r"Script: ", "Script: "),
             (r"Continuity sheet of the whole sequence, checked on the validated images: ", "Continuity: "),
             (r"Visual style of the whole sequence: ", "Style: "), (r"Same characters, same clothes", "Style: Same characters, same clothes")]


def ranger(texte):
    for motif, titre in RUBRIQUES:
        texte = re.sub(r"\s*" + re.escape(motif), "\n" + titre, texte, count=1)
    texte = re.sub(r"\.\s+(Character [A-Z]: )", r".\n\1", texte)       # « Character A: wearing … » : une ligne par personne
    return re.sub(r"\n{2,}", "\n", texte).strip()


def corps_xai(m, consigne, duree, format_, depart=None, fin=None, images=None, son=False, instants=None):
    """La demande à xAI : <IMAGE_0> est l'image de départ, les références suivent à partir de <IMAGE_1>."""
    images = list(images or [])
    d = 1 if depart else 0
    # 1.4.54 (essais de la marina, 06/12) : les images d'une même personne sont dites ensemble (« <IMAGE_1> and <IMAGE_2>
    # show Character C: this exact person »), comme le conseille Grok ; avec une image de départ, elle est <IMAGE_0> et
    # les références commencent à <IMAGE_1> (documentation de xAI)
    groupes, lieux = {}, set()
    for k, (nom, _u, role) in enumerate(images):
        groupes.setdefault(nom, []).append(k + d)
        if role == "lieu" or (not nom.startswith("Character ") and not (montre_film(nom) and not nom.startswith(("Place: ", "Path: ")))):       # une carte de lieu porte son nom, pas une lettre
            lieux.add(nom)

    def tags(nums):
        t = [f"<IMAGE_{n}>" for n in nums]
        return t[0] if len(t) == 1 else ", ".join(t[:-1]) + " and " + t[-1]
    qui = [tags(nums) + (" shows " if len(nums) == 1 else " show ") + nom +
           (": this exact place" if nom in lieux else ": this exact person or object, same face, hair, body and outfit")
           for nom, nums in groupes.items()]
    avant = (". ".join(qui) + ". ") if qui else ""
    if depart and images:
        avant = "<IMAGE_0> is the exact first frame. " + avant
    noms = [n for n in groupes if n not in lieux]
    apres = (" Keep exactly the face of " + ", ".join(noms) + " from the reference images.") if noms else ""
    if fin:
        apres += " The clip ends exactly on the given last frame."
    corps = {"model": m["modele"], "prompt": avant + "\n" + raccourcir(ranger(positiver(consigne)), 3800 - len(avant) - len(apres)) + "\n" + apres.strip(),
             "duration": int(duree_reelle(m, duree)), "resolution": m.get("resolution", "720p"),
             "aspect_ratio": "9:16" if format_ == "9:16" else "16:9"}
    if depart:
        corps["image"] = {"url": depart}
    if images:
        corps["reference_images"] = [{"url": u} for _n, u, _r in images]
    if instants:                                     # 1.4.54 : un moment précis, épinglé (4 au plus, dans la durée)
        corps["keyframes"] = [{"image": {"url": u}, "timestamp_s": round(float(t), 2)} for u, t in instants[:4]]
    if fin:
        corps["last_frame"] = {"url": fin}
    if m.get("son_param"):
        corps[m["son_param"]] = bool(son)
    return corps


def _note_xai(sortie, empreinte):
    """La note d'une demande xAI, dans le dossier de la sortie, à l'empreinte de la demande (même plan, mêmes images,
    même consigne) : le nom du fichier de sortie change à chaque essai, la demande non."""
    return os.path.join(os.path.dirname(os.path.abspath(sortie)), f".xai_{empreinte}.json")


def demande_en_cours(sortie, empreinte):
    """La demande xAI déjà envoyée et payée pour cette même demande ({id, quand}) ; {} sinon."""
    try:
        with open(_note_xai(sortie, empreinte), encoding="utf-8") as f:
            return json.load(f) or {}
    except (OSError, ValueError):
        return {}


def noter_demande(sortie, empreinte, info):
    try:
        if info is None:
            os.remove(_note_xai(sortie, empreinte))
        else:
            with open(_note_xai(sortie, empreinte), "w", encoding="utf-8") as f:
                json.dump(info, f)
    except OSError:
        pass


def generer_xai(cle, m, consigne, sortie, duree=5, format_="16:9", image=None, image_fin=None, references=None,
                progression=None, arret=lambda: False, son=False, attente=300.0, instants=None, params=None):
    """xAI : envoi, suivi de l'état (GET /v1/videos/{id}) jusqu'à « done », vidéo téléchargée (l'adresse est temporaire).
    xAI ne permet pas d'annuler : un arrêt demandé laisse le calcul finir chez eux (et le facturer)."""
    # 1.4.44 (Philippe, 03/12 22h58 : TypeError « <lambda>() takes 1 positional argument but 2 were given » pendant une
    # coupure réseau, la vidéo payée perdue) : la progression de PhilCut ne prend qu'un nombre ; l'identifiant de la demande
    # est noté à côté de la sortie : relancer le même plan reprend l'attente au lieu de payer une seconde fois
    def av(f, t=""):
        if progression:
            try:
                progression(f, t) if t else progression(f)
            except TypeError:
                progression(f)
    av(0.01)
    depart = image_xai(image) if image and os.path.exists(image) else None
    images = []
    if m.get("references"):
        place = int(m.get("max_images", 14)) - (1 if depart else 0)
        images = [(nom, image_xai(i), role) for nom, i, role in images_xai(references, place)]
    fin = image_xai(image_fin) if (m.get("image_fin") and image_fin and os.path.exists(image_fin)) else None
    d_reelle = float(duree_reelle(m, duree))
    cles = [(image_xai(x), t) for x, t in (instants or []) if x and os.path.exists(x) and 0 < float(t) < d_reelle]
    if m.get("role"):              # 1.4.144 : le plus récent de la famille ouvert à cette clef (sauf choix de l'utilisateur)
        m = dict(m, modele=REG.modele(m["role"], params, cle) or m["modele"])
        av(0.02, _("Envoi à xAI, modèle {m}…", m=m["modele"]))
    corps = corps_xai(m, consigne, duree, format_, depart, fin, images, son, cles if m.get("references") else None)
    import hashlib
    empreinte = hashlib.sha1(json.dumps(corps, sort_keys=True).encode("utf-8")).hexdigest()[:16]
    note = demande_en_cours(sortie, empreinte)
    ident = None
    if time.time() - float(note.get("quand") or 0) < 6 * 3600:
        ident = note.get("id")                       # la même demande, déjà payée : on reprend l'attente
    if not ident:
        r = _http_xai(f"{XAI}/v1/videos/generations", cle, corps)
        ident = r.get("request_id")
        if not ident:
            raise ErreurGenerateur(_("Réponse inattendue de xAI : {r}", r=str(r)[:200]))
        noter_demande(sortie, empreinte, {"id": ident, "quand": time.time()})
    return _attendre_xai(cle, ident, sortie, empreinte, av, arret, attente)


def _attendre_xai(cle, ident, sortie, empreinte, av, arret=lambda: False, attente=300.0):
    """1.4.45 : l'attente d'une demande xAI (génération, retouche, prolongation) jusqu'à la vidéo téléchargée."""
    debut, pannes = time.time(), 0
    while True:
        if arret():
            raise InterruptedError()
        time.sleep(5)
        try:
            st = _http_xai(f"{XAI}/v1/videos/{ident}", cle, delai=60)
            pannes = 0
        except XaiPassager as e:
            pannes += 1
            if pannes > 12:
                raise ErreurGenerateur(_("Connexion à xAI perdue pendant l'attente : {e}", e=str(e)[:120])) from e
            av(min(0.9, (time.time() - debut) / attente), _("Réseau lent : nouvelle tentative…"))
            continue
        except ErreurGenerateur:
            noter_demande(sortie, empreinte, None)    # demande refusée pour de bon : ne pas la reprendre
            raise
        except (TimeoutError, OSError) as e:          # une coupure réseau ne perd pas la vidéo payée : on redemande
            pannes += 1
            if pannes > 12:
                raise ErreurGenerateur(_("Connexion à xAI perdue pendant l'attente : {e}", e=str(e)[:120])) from e
            av(min(0.9, (time.time() - debut) / attente), _("Réseau lent : nouvelle tentative…"))
            continue
        etat = (st.get("status") or "").lower()
        p = st.get("progress")
        av(min(0.95, (float(p) / 100) if isinstance(p, (int, float)) and p else (time.time() - debut) / attente))
        if etat == "done":
            url = (st.get("video") or {}).get("url")
            if not url:
                raise ErreurGenerateur(_("xAI n'a renvoyé aucune vidéo : {r}", r=str(st)[:200]))
            if (st.get("video") or {}).get("respect_moderation") is False:
                raise ErreurGenerateur(_("xAI a refusé la vidéo (règles de modération)."))
            telecharger(url, sortie)
            noter_demande(sortie, empreinte, None)
            av(1.0)
            return sortie
        if etat in ("failed", "expired", "error"):
            noter_demande(sortie, empreinte, None)
            raise ErreurGenerateur(_("xAI : génération refusée ou en échec ({e}).", e=st.get("error") or etat))
        if time.time() - debut > 1500:
            raise ErreurGenerateur(_("La génération met trop de temps ; réessayez plus tard."))


# ------------------------------------------------------------------ 1.4.45 : retouche et prolongation (xAI)
# Pages de xAI relevées le 04/12/2026 : POST /v1/videos/edits et /v1/videos/extensions, modèle « grok-imagine-video » (les
# modèles 1.5 ne retouchent ni ne prolongent), vidéo source en {"url": data:…;base64} ; retouche : 8,7 s au plus, même durée
# en sortie, 720p ; prolongation : la vidéo d'origine plus la suite, en une seule vidéo, suite de 2 à 10 s. Prix relevé :
# 0,05 $ la seconde (sans tarif publié à part pour la retouche et la prolongation : à confirmer au premier essai).
MODELE_RETOUCHE = REG.modele("video_grok_retouche")
PRIX_RETOUCHE_S = 0.05
MAX_RETOUCHE = 8.5        # un peu sous la limite de 8,7 s
CONSERVER = (" Everything else is exactly as in the original video: the same faces, hair, hands, clothes, pose, movements, "
             "timing, camera and background.")


def _video_xai(chemin):
    with open(chemin, "rb") as f:
        return "data:video/mp4;base64," + base64.b64encode(f.read()).decode()


def prix_retouche(duree):
    return round(PRIX_RETOUCHE_S * float(duree or 0), 2)


def retoucher_xai(params, video, consigne, sortie, progression=None, arret=lambda: False, conserver=True):
    """La vidéo retouchée par Grok selon la consigne (en anglais, par l'affirmative) ; le reste est gardé. Au-delà de 8,5 s,
    la vidéo est retouchée en morceaux, recollés ensuite."""
    from . import moteur
    cle = clef(params, "xai")
    if not cle:
        raise ErreurGenerateur(_("Il faut une clef xAI : Edition › Préférences › IA."))
    d = float((moteur.sonder(video) or {}).get("duree") or 0)
    n = max(1, int(-(-d // MAX_RETOUCHE)))
    pas_ = d / n if d else MAX_RETOUCHE
    dossier = os.path.dirname(os.path.abspath(sortie))
    morceaux = []
    for k in range(n):
        if arret():
            raise InterruptedError()
        src = video
        if n > 1:
            src = os.path.join(dossier, f".morceau_{k}_{os.path.basename(sortie)}")
            moteur.lancer(["-y", "-v", "error", "-ss", f"{k * pas_:.3f}", "-i", video, "-t", f"{pas_:.3f}", "-c:v", "libx264",
                           "-preset", "veryfast", "-crf", "16", "-c:a", "aac", src])
        corps = {"model": MODELE_RETOUCHE, "prompt": positiver(consigne).rstrip(". ") + "." + (CONSERVER if conserver else ""),
                 "video": {"url": _video_xai(src)}}
        import hashlib
        empreinte = hashlib.sha1(json.dumps(corps, sort_keys=True).encode("utf-8")).hexdigest()[:16]
        ident = (demande_en_cours(sortie, empreinte) or {}).get("id")
        if not ident:
            ident = _http_xai(f"{XAI}/v1/videos/edits", cle, corps).get("request_id")
            if not ident:
                raise ErreurGenerateur(_("Réponse inattendue de xAI."))
            noter_demande(sortie, empreinte, {"id": ident, "quand": time.time()})
        part = sortie if n == 1 else os.path.join(dossier, f".retouche_{k}_{os.path.basename(sortie)}")
        _attendre_xai(cle, ident, part, empreinte,
                      lambda f, t="", k=k: progression and progression((k + f) / n), arret, 180.0)
        morceaux.append(part)
    if n > 1:
        _recoller(morceaux, sortie, video)
    return sortie


def _recoller(morceaux, sortie, modele_video):
    """Les morceaux bout à bout, à la taille et à la cadence de la vidéo d'origine."""
    from . import moteur
    v = (moteur.sonder(modele_video) or {}).get("video") or {}
    L, H = int(v.get("largeur") or 1280) // 2 * 2, int(v.get("hauteur") or 720) // 2 * 2
    args = ["-y", "-v", "error"]
    for m in morceaux:
        args += ["-i", m]
    filtres = "".join(f"[{k}:v]scale={L}:{H},setsar=1,fps=24[v{k}];" for k in range(len(morceaux)))
    filtres += "".join(f"[v{k}]" for k in range(len(morceaux))) + f"concat=n={len(morceaux)}:v=1:a=0[v]"
    moteur.lancer(args + ["-filter_complex", filtres, "-map", "[v]", "-c:v", "libx264", "-crf", "17", "-preset", "veryfast",
                          sortie])


def prolonger_xai(params, video, consigne, duree, sortie, progression=None, arret=lambda: False):
    """La suite de la vidéo (2 à 10 s) imaginée par Grok à partir de sa fin ; rend (vidéo entière, durée de l'originale)."""
    from . import moteur
    cle = clef(params, "xai")
    if not cle:
        raise ErreurGenerateur(_("Il faut une clef xAI : Edition › Préférences › IA."))
    d0 = float((moteur.sonder(video) or {}).get("duree") or 0)
    src = video
    if d0 > 15:                                       # la source fait 15 s au plus : on garde la fin
        src = os.path.join(os.path.dirname(os.path.abspath(sortie)), ".source_" + os.path.basename(sortie))
        moteur.lancer(["-y", "-v", "error", "-sseof", "-14", "-i", video, "-c:v", "libx264", "-crf", "16", "-an", src])
        d0 = float((moteur.sonder(src) or {}).get("duree") or 14)
    corps = {"model": MODELE_RETOUCHE, "prompt": ranger(positiver(consigne)), "duration": max(2, min(10, int(duree))),
             "video": {"url": _video_xai(src)}}
    import hashlib
    empreinte = hashlib.sha1(json.dumps(corps, sort_keys=True).encode("utf-8")).hexdigest()[:16]
    ident = (demande_en_cours(sortie, empreinte) or {}).get("id")
    if not ident:
        ident = _http_xai(f"{XAI}/v1/videos/extensions", cle, corps).get("request_id")
        if not ident:
            raise ErreurGenerateur(_("Réponse inattendue de xAI."))
        noter_demande(sortie, empreinte, {"id": ident, "quand": time.time()})
    _attendre_xai(cle, ident, sortie, empreinte, lambda f, t="": progression and progression(f), arret, 300.0)
    return sortie, d0


# ------------------------------------------------------------------ crédit restant (0.9.72)
PAGES_CREDIT = {"anthropic": "https://console.anthropic.com/settings/billing", "fal": "https://fal.ai/dashboard/usage-billing/credits",
                "google": "https://aistudio.google.com/usage", "heygen": "https://platform.heygen.com/billing",
                "higgsfield": "https://open.higgsfield.ai/api-keys", "xai": "https://console.x.ai"}


def credit(params, fournisseur):
    """Crédit restant quand le fournisseur le dit : (montant, devise) ou None. fal.ai le donne (API Platform) ; Google ne
    publie pas le solde d'une clef Gemini (facturation Cloud) : None, et le bouton mène à la page de suivi."""
    k = clef(params, fournisseur)
    if k and fournisseur == "heygen":
        from .motion_html import credit_heygen
        return credit_heygen(k)
    if not k or fournisseur != "fal":
        return None
    try:
        r = _http("https://api.fal.ai/v1/account/billing?expand=credits", k, delai=15)
    except Exception:          # noqa: BLE001 : clef sans droit de lecture du solde, hors ligne
        return None
    c = r.get("credits") or {}
    if c.get("current_balance") is None:
        return None
    return float(c["current_balance"]), c.get("currency") or "USD"


FAL_FILE = "https://queue.fal.run"


class ContenuRefuse(ErreurGenerateur):
    """1.4.196 : refus du contrôle de contenu (Muse, Seedance…), dit en clair. PhilCut ne relance jamais tout seul après."""


def _http(url, cle, corps=None, methode=None, delai=120):
    entetes = {"Authorization": f"Key {cle}", "Content-Type": "application/json", "User-Agent": "PhilCut"}
    req = urllib.request.Request(url, data=json.dumps(corps).encode("utf-8") if corps is not None else None, headers=entetes,
                                 method=methode or ("POST" if corps is not None else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=delai) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        if e.code in (401, 403):
            raise ErreurGenerateur(_("Clef fal.ai refusée (vérifiez-la, et le crédit du compte) : {d}", d=detail)) from e
        if "content_policy_violation" in detail or "content checker" in detail:
            raise ContenuRefuse(_("Le contrôle de contenu du service a refusé cette demande : une image ou une phrase lui a paru interdite (il "
                                  "ne dit pas laquelle ; peut-être le visage d'une personne réelle). Regardez les images envoyées, "
                                  "changez celle qui est en cause, ou essayez un autre modèle.")) from e
        raise ErreurGenerateur(f"HTTP {e.code} : {detail}") from e


# ------------------------------------------------------------------ Higgsfield (0.9.99)
HIGGSFIELD = "https://api.higgsfield.ai"


def _http_hf(url, cle, corps=None, delai=120):
    import uuid
    entetes = {"Authorization": f"Key {cle}", "Content-Type": "application/json", "User-Agent": "PhilCut", "Accept": "application/json"}
    if corps is not None:
        entetes["Idempotency-Key"] = str(uuid.uuid4())
    req = urllib.request.Request(url, data=json.dumps(corps).encode("utf-8") if corps is not None else None, headers=entetes,
                                 method="POST" if corps is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=delai) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        if e.code in (401, 403):
            raise ErreurGenerateur(_("Clef Higgsfield refusée (forme « identifiant:secret ») : {d}", d=detail)) from e
        if e.code == 402 or "balance" in detail.lower() or "insufficient" in detail.lower():
            raise ErreurGenerateur(_("Solde Higgsfield épuisé (rien n'a été fabriqué ni payé) : rechargez-le dans la console. {d}",
                                     d=detail)) from e
        raise ErreurGenerateur(f"Higgsfield HTTP {e.code} : {detail}") from e


def generer_higgsfield(cle, m, consigne, sortie, duree=5, image=None, progression=None, arret=lambda: False, attente=600.0,
                       format_="16:9", son=False):
    """File d'attente Higgsfield : envoi, suivi (status_url), vidéo téléchargée (video.url)."""
    point = (m.get("modele_image") if image and m.get("modele_image") else m["modele"]).strip("/")
    corps = {"prompt": consigne, "duration": int(duree_reelle(m, duree))}
    if image and m.get("modele_image"):
        corps["image_url"] = _data_uri(assez_grande(image))
    if m.get("formats"):                          # 1.0.2 : Seedance 2.5 (page de la console) : format, définition, son
        corps["aspect_ratio"] = format_ if format_ in m["formats"] else "16:9"
    if m.get("resolution"):
        corps["resolution"] = m["resolution"]
    if m.get("son_param"):
        corps[m["son_param"]] = bool(son)
    r = _http_hf(f"{HIGGSFIELD}/{point}", cle, corps)
    url_etat = r.get("status_url") or f"{HIGGSFIELD}/requests/{r.get('request_id')}/status"
    debut = time.time()
    while True:
        if arret():
            try:
                _http_hf(r.get("cancel_url") or url_etat.replace("/status", "/cancel"), cle, {})
            except Exception:      # noqa: BLE001
                pass
            raise InterruptedError()
        time.sleep(3)
        e = _http_hf(url_etat, cle)
        st = e.get("status")
        if progression:
            progression(min(0.95, (time.time() - debut) / 150), _("Higgsfield : {s}", s={"queued": _("en file d'attente"),
                                                                                        "in_progress": _("fabrication")}.get(st, st or "…")))
        if st == "completed":
            break
        if st in ("failed", "nsfw", "canceled"):
            raise ErreurGenerateur(_("Higgsfield : plan refusé ou en échec ({s}) ; rien n'est facturé pour un échec.", s=st))
        if time.time() - debut > attente:
            raise ErreurGenerateur(_("Higgsfield n'a pas fini à temps."))
    url = (e.get("video") or {}).get("url") or next((v.get("url") for v in (e.get("videos") or []) if isinstance(v, dict)), None)
    if not url:
        raise ErreurGenerateur(_("Higgsfield n'a pas rendu de vidéo : {r}", r=str(e)[:200]))
    return telecharger(url, sortie)


def _data_uri(chemin):
    from .ia import type_image
    with open(chemin, "rb") as f:
        o = f.read()
    return f"data:{type_image(o)};base64," + base64.b64encode(o).decode()


def generer_fal(cle, m, consigne, sortie, duree=5, format_="16:9", image=None, progression=None, arret=lambda: False, son=False):
    """File d'attente fal.ai : envoi, suivi de l'état, récupération de la vidéo (video.url)."""
    point = (m.get("modele_image") if image and m.get("modele_image") else m["modele"]).strip("/")
    corps = {"prompt": raccourcir(consigne, m.get("max_prompt", 2500)), "duration": str(int(duree_reelle(m, duree))),
             "aspect_ratio": format_muse(m, format_)}
    if m.get("duree_entiere"):            # 1.4.33 : Kling 4.0 Flash attend un nombre, pas un texte
        corps["duration"] = int(duree_reelle(m, duree))
    if image and m.get("sans_format_image"):
        corps.pop("aspect_ratio")         # l'image de départ donne la forme : ce paramètre n'existe pas chez ce moteur
    if image:
        # 1.1.21 : Kling 3.0 attend « start_image_url » (Seedance « image_url ») ; image ramenée aux règles de fal (300 px au
        # moins, rapport 0,4 à 2,5) comme pour les références
        corps[m.get("param_image", "image_url")] = _data_uri(assez_grande(image))
    if m.get("son_param"):
        # 0.9.68 : pas de son fabriqué par le moteur (voix inventées, musique) sauf demande : PhilCut pose le sien, moins cher
        corps[m["son_param"]] = bool(son)
    return attendre_fal(cle, point, corps, sortie, progression, arret)


def attendre_fal(cle, point, corps, sortie, progression=None, arret=lambda: False, attente=300.0):
    """Une demande à la file d'attente de fal.ai, suivie jusqu'au bout ; la vidéo rendue est téléchargée dans `sortie`."""
    res = demande_fal(cle, point, corps, progression, arret, attente)
    url = ((res.get("video") or {}).get("url")) or next((v.get("url") for v in (res.get("videos") or []) if isinstance(v, dict)), None)
    if not url:
        raise ErreurGenerateur(_("fal.ai n'a renvoyé aucune vidéo : {r}", r=str(res)[:200]))
    telecharger(url, sortie)
    progression and progression(1.0)
    return sortie


def telecharger(url, sortie):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "PhilCut"}), timeout=600) as r2, open(sortie, "wb") as f:
        f.write(r2.read())
    return sortie


def demande_fal(cle, point, corps, progression=None, arret=lambda: False, attente=300.0):
    """Demande à la file d'attente de fal.ai suivie jusqu'au bout ; renvoie la réponse (JSON) du modèle."""
    progression = progression_souple(progression)
    point = point.strip("/")
    corps = dict(corps)
    for _essai in range(4):
        try:
            r = _http(f"{FAL_FILE}/{point}", cle, corps)
            break
        except ErreurGenerateur as e:
            neuf = ajuster_corps(corps, str(e))
            if neuf is None or _essai == 3:
                raise
            corps = neuf
            progression and progression(0.02, _("fal.ai a refusé un réglage : demande ajustée et renvoyée"))
    statut_url = r.get("status_url") or f"{FAL_FILE}/{point}/requests/{r.get('request_id')}/status"
    reponse_url = r.get("response_url") or f"{FAL_FILE}/{point}/requests/{r.get('request_id')}"
    if not r.get("request_id") and not r.get("status_url"):
        raise ErreurGenerateur(_("Réponse inattendue de fal.ai : {r}", r=str(r)[:200]))
    debut = time.time()
    while True:
        if arret():
            try:
                _http(f"{FAL_FILE}/{point}/requests/{r.get('request_id')}/cancel", cle, methode="PUT", corps={})
            except Exception:       # noqa: BLE001
                pass
            raise InterruptedError()
        time.sleep(5)
        try:
            st = _http(statut_url, cle)
            pannes = 0
        except (TimeoutError, OSError) as e:      # 1.3.4 (Philippe, 25/11) : une coupure réseau pendant l'attente ne perd plus
            pannes = locals().get("pannes", 0) + 1          # la vidéo déjà payée : fal continue, on redemande l'état
            if pannes > 12:
                raise ErreurGenerateur(_("Connexion à fal.ai perdue pendant l'attente : {e}", e=str(e)[:120])) from e
            progression and progression(min(0.9, (time.time() - debut) / attente), _("Réseau lent : nouvelle tentative…"))
            continue
        etat = (st.get("status") or "").upper()
        # 1.4.104 (Philippe, 11/12 : « suis à 10 minutes et rien ») : où en est la demande, en clair, et depuis combien de temps
        ecoule = int(time.time() - debut)
        if etat == "IN_QUEUE":
            pos = st.get("queue_position")
            texte = (_("fal.ai : en file d'attente, position {p} ({m} min {s:02d} s)…", p=pos, m=ecoule // 60, s=ecoule % 60)
                     if pos is not None else
                     _("fal.ai : en file d'attente ({m} min {s:02d} s)…", m=ecoule // 60, s=ecoule % 60))
        else:
            texte = _("fal.ai : calcul en cours ({m} min {s:02d} s ; abandon à 25 min)…", m=ecoule // 60, s=ecoule % 60)
        progression and progression(min(0.9, (time.time() - debut) / attente), texte)
        if etat == "COMPLETED":
            break
        if etat in ("FAILED", "ERROR", "CANCELLED"):
            raise ErreurGenerateur(_("fal.ai : génération refusée ou en échec ({e}).", e=st.get("error") or etat))
        if time.time() - debut > 1500:
            raise ErreurGenerateur(_("La génération met trop de temps ; réessayez plus tard."))
    for essai in range(4):                        # le résultat aussi : quatre essais avant d'abandonner une vidéo payée
        try:
            return _http(reponse_url, cle)
        except (TimeoutError, OSError):
            if essai == 3:
                raise
            time.sleep(5)


def ajuster_corps(corps, message):
    """1.1.21 : une demande refusée par fal (422, limite non documentée) corrigée d'après le message, sinon None. Règles
    apprises au fil des essais : nombre d'éléments, image d'arrivée avec plusieurs consignes, longueur des consignes, nom du
    paramètre de l'image de départ. Une demande refusée à l'entrée n'est pas facturée."""
    import re
    if "422" not in message and "Unprocessable" not in message:
        return None
    c = json.loads(json.dumps(corps))
    bas = message.lower()
    m = re.search(r"exceeds the limit[^.]*max number is (\d+)", message) or (
        re.search(r"max(?:imum)? (?:number is |)(\d+)", message) if "element" in bas else None)
    if m and c.get("elements") and len(c["elements"]) > int(m.group(1)):
        c["elements"] = c["elements"][:int(m.group(1))]
        return c
    if "reference_image_urls" in message and "frontal_image_url" in message and c.get("elements"):
        c["elements"] = [dict(e, reference_image_urls=e.get("reference_image_urls") or [e.get("frontal_image_url")])
                         for e in c["elements"]]
        return c
    if "end image" in bas and "multi prompt" in bas and c.get("end_image_url"):
        c.pop("end_image_url")
        return c
    m = re.search(r"(?:must not exceed|at most) (\d+) characters", message)
    if m:
        n = int(m.group(1)) - 12
        if c.get("multi_prompt"):
            c["multi_prompt"] = [dict(x, prompt=raccourcir(x.get("prompt", ""), n)) for x in c["multi_prompt"]]
        elif c.get("prompt"):
            c["prompt"] = raccourcir(c["prompt"], n)
        return c
    for absent, present in (("start_image_url", "image_url"), ("image_url", "start_image_url")):
        if absent in message and "field required" in bas and present in c and absent not in c:
            c[absent] = c.pop(present)
            return c
    return None


FAL_REST = "https://rest.fal.ai"
TYPES_FICHIERS = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".wav": "audio/wav",
                  ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm"}


def televerser(cle, chemin):
    """Envoie un fichier sur le stockage de fal.ai (même méthode que la bibliothèque officielle fal-client) ; renvoie son
    adresse, que le modèle lit. Repli : le stockage « initiate » puis PUT."""
    ext = os.path.splitext(chemin)[1].lower()
    typ = TYPES_FICHIERS.get(ext, "application/octet-stream")
    with open(chemin, "rb") as f:
        donnees = f.read()
    if typ.startswith("image/"):
        from .ia import type_image
        typ = type_image(donnees)
    nom = os.path.basename(chemin)
    try:
        jeton = _http(f"{FAL_REST}/storage/auth/token?storage_type=fal-cdn-v3", cle, {})
        req = urllib.request.Request(jeton["base_url"].rstrip("/") + "/files/upload", data=donnees, method="POST",
                                     headers={"Authorization": f"{jeton['token_type']} {jeton['token']}", "Content-Type": typ,
                                              "X-Fal-File-Name": nom, "User-Agent": "PhilCut"})
        with urllib.request.urlopen(req, timeout=600) as r:
            url = json.loads(r.read().decode("utf-8")).get("access_url")
        if url:
            return url
    except ErreurGenerateur as e:
        if "refusée" in str(e):
            raise
    except Exception:      # noqa: BLE001 : on essaie l'autre méthode
        pass
    init = _http(f"{FAL_REST}/storage/upload/initiate?storage_type=gcs", cle, {"file_name": nom, "content_type": typ})
    req = urllib.request.Request(init["upload_url"], data=donnees, method="PUT", headers={"Content-Type": typ})
    with urllib.request.urlopen(req, timeout=600):
        pass
    return init["file_url"]


# ------------------------------------------------------------------ test des clefs (gratuit)
def tester_clef(fournisseur, cle):
    """(ok, message) sans rien générer ni payer."""
    if not cle:
        return False, _("Aucune clef saisie.")
    try:
        if fournisseur == "google":
            req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", headers={"x-goog-api-key": cle})
            with urllib.request.urlopen(req, timeout=20) as r:
                n = len(json.loads(r.read().decode("utf-8")).get("models", []))
            return True, _("Clef Google valide : {n} modèles ouverts.", n=n)
        if fournisseur == "heygen":
            from .motion_html import tester_heygen
            return tester_heygen(cle)
        if fournisseur == "higgsfield":
            req = urllib.request.Request(f"{HIGGSFIELD}/requests/00000000-0000-0000-0000-000000000000/status",
                                         headers={"Authorization": f"Key {cle}", "User-Agent": "PhilCut"})
            try:
                urllib.request.urlopen(req, timeout=20)
            except urllib.error.HTTPError as e:
                if e.code in (401, 403):
                    return False, _("Clef Higgsfield refusée (forme « identifiant:secret »).")
            return True, _("Clef Higgsfield acceptée (le solde se voit dans la console Higgsfield).")
        if fournisseur == "xai":
            req = urllib.request.Request(f"{XAI}/v1/api-key", headers={"Authorization": f"Bearer {cle}", "User-Agent": "PhilCut"})
            try:
                with urllib.request.urlopen(req, timeout=20) as r:
                    info = json.loads(r.read().decode("utf-8") or "{}")
            except urllib.error.HTTPError as e:
                if e.code in (400, 401, 403):
                    return False, _("Clef xAI refusée.")
                info = {}
            if info.get("api_key_blocked") or info.get("api_key_disabled") or info.get("team_blocked"):
                return False, _("Clef xAI bloquée ou désactivée dans la console.")
            return True, _("Clef xAI acceptée (le crédit se vérifie sur console.x.ai).")
        if fournisseur == "fal":
            # état d'une demande inexistante : 401/403 = clef refusée ; 404/400/422 = clef acceptée
            req = urllib.request.Request(f"{FAL_FILE}/fal-ai/fast-sdxl/requests/00000000-0000-0000-0000-000000000000/status",
                                         headers={"Authorization": f"Key {cle}", "User-Agent": "PhilCut"})
            try:
                urllib.request.urlopen(req, timeout=20)
            except urllib.error.HTTPError as e:
                if e.code in (401, 403):
                    return False, _("Clef fal.ai refusée.")
            return True, _("Clef fal.ai acceptée (le crédit du compte se vérifie sur fal.ai).")
    except urllib.error.HTTPError as e:
        return False, _("Clef refusée (HTTP {c}).", c=e.code)
    except Exception as e:      # noqa: BLE001
        return False, _("Test impossible : {e}", e=e)
    return False, "?"


# 0.9.96 : chaque vidéo payante réussie est notée (« dépensé ce mois par PhilCut »), les soldes n'étant pas toujours donnés
_generer_sans_compte = generer


def generer(params, ident, consigne, sortie, duree=5, format_="16:9", image=None, progression=None, arret=lambda: False,
            son=False, references=None, image_fin=None, multi=None, instants=None, voix=None, resolution=None):
    """voix (1.4.157, Muse Video 2) : [(nom de la personne, fichier de sa voix gardée)] : le moteur la fait parler avec."""
    noter_envoi(ident, consigne, duree, image, references, image_fin, voix)
    r = _generer_sans_compte(params, ident, consigne, sortie, duree, format_, image, progression, arret, son=son,
                             references=references, image_fin=image_fin, multi=multi, instants=instants, voix=voix,
                             **({"resolution": resolution} if resolution else {}))
    try:
        m = modele(ident, params)
        if m and resolution in (m.get("prix_petit") or {}):
            m = dict(m, prix_s=m["prix_petit"][resolution])
        if m and m.get("fournisseur") in POUR_VIDEO:
            from .credit_ia import noter_depense
            noter_depense(m["fournisseur"], prix(m, duree, son) + (0.0 if not image_fin else 0.0))
    except Exception:      # noqa: BLE001 : le compte est un plus
        pass
    return r


def noter_envoi(ident, consigne, duree, image=None, references=None, image_fin=None, voix=None, texte_final=None):
    """1.4.163 (Philippe, 19/12 : hôtesse et pilote inventés, impossible de savoir après coup ce qui était parti) : chaque
    plan payé est noté au journal : le moteur, la durée, l'image de départ, les images de référence de chacun, la consigne."""
    try:
        from .journal import ecrire
        b = lambda x: os.path.basename(str(x)) if x else "-"          # noqa: E731
        refs = "; ".join(f"{n} = " + ", ".join(b(i) for i in (ims or [])) for n, ims in (references or []))
        ecrire("video", f"envoi {ident}, {duree} s, départ {b(image)}, fin {b(image_fin)}, références [{refs or '-'}], "
                        f"voix [{', '.join(str(v[0]) for v in voix or [])}]")
        ecrire("video", "consigne : " + " ".join(str(texte_final or consigne or "").split())[:4000])
    except Exception:      # noqa: BLE001 : le journal est un plus
        pass


# ------------------------------------------------------------------ 1.4.88 : plan guidé par un brouillon 3D
# Modèles qui suivent une vidéo de référence (le brouillon Blender) et prennent des images de référence (l'aspect). A part
# des autres listes : ils ne savent pas partir d'un texte seul. Philippe (10/12) : Kling ou Grok d'abord, Seedance ensuite.
# Prix indicatifs relevés le 10/12/2026 (corrigés par le catalogue en ligne) ; chacun passe un essai réel avant d'être conseillé.
GUIDES = [
    # 1.4.187 (Philippe, 23/12 : « regarde ce que nous avons mal fait ») : le modèle de la méthode vue en vidéo, jamais branché sur
    # le brouillon ; prix relevé le 23/12/2026 : 0,19 $ la seconde en 720p avec une vidéo jointe, secondes envoyées ET fabriquées
    {"id": "seedance-guide", "fournisseur": "fal", "seedance": True, "nom": "Seedance 2.5 Flash : brouillon et images (fal)",
     "modele": REG.modele("video_guide_seedance"), "prix_s": 0.38, "prix_petit": {"480p": 0.17}, "durees": list(range(4, 31)), "max_images": 9, "max_consigne": 2500,
     "formats": ["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"],
     "note": _("la méthode des vidéos Blender : le brouillon donne la caméra et les places, vos images donnent l'aspect ; 720p")},
    # 1.4.162 (Philippe, 19/12 : « Muse pour les scènes complexes ») : le brouillon devient @Video1, 19 images de référence, et
    # une première image rendue réelle (Gemini) ; facturé sur les secondes envoyées et fabriquées
    {"id": "muse-guide", "fournisseur": "fal", "muse": True, "nom": "Muse Video 2 : suit le brouillon, 19 images (fal)",
     "prix_s": PRIX_MUSE_S * 2, "durees": list(range(4, 31)), "max_images": 18, "formats": list(FORMATS_MUSE),
     "note": _("le brouillon garde la caméra, les places et le minutage ; les fiches donnent les visages et l'aspect ; 720p")},
    {"id": "kling-o3-guide", "fournisseur": "fal", "nom": "Kling O3 : suit le brouillon et les images (fal)",
     "modele": REG.modele("video_guide_kling"), "prix_s": 0.224, "durees": list(range(3, 16)),
     "max_images": 4, "max_consigne": 2500, "formats": ["16:9", "9:16", "1:1"],
     "note": _("le plus fidèle : la caméra du brouillon, l'aspect des images ; prix indicatif")},
    # 1.4.104 (Philippe, 11/12 23h03 : « regarde Gemini ») : Omni 1.2 Flash. La retouche d'une vidéo envoyée n'est pas ouverte
    # dans l'UE, en Suisse ni au Royaume-Uni (doc Google) : Omni reçoit les dessins et le déroulé tiré du brouillon, pas le brouillon
    {"id": "omni-guide", "fournisseur": "google", "nom": "Gemini Omni 1.2 Flash : d'après les images et le déroulé (Google)",
     "modele": REG.modele("video_omni"), "repli": REG.repli("video_omni"), "prix_s": 0.07, "duree_auto": True,
     "durees": list(range(3, 16)), "max_images": 4, "formats": ["16:9", "9:16"], "sans_video": True,
     "note": _("ouvert en Europe ; suit les dessins et le déroulé, moins fidèle aux mouvements de caméra")},
    # 1.4.191 (Philippe, 24/12 : « A : retirer Grok ») : ce service de xAI ne reçoit aucune image, il recopiait les volumes gris ; plus proposé
    {"id": "grok-guide", "retire": True, "fournisseur": "xai", "nom": "Grok : rend le brouillon réel (xAI)", "prix_s": PRIX_RETOUCHE_S,
     "durees": list(range(1, 16)), "max_images": 0,
     "note": _("moins cher ; sans image de référence, l'aspect tient par la consigne seulement")},
]


def guides(params=None):
    """Les modèles « plan guidé » utilisables avec les clefs de ce poste, le plus fidèle d'abord."""
    en_ligne = {m["id"]: m for m in _catalogue_en_ligne() if m.get("guide")} if params is not None else {}
    out = [dict(m, **en_ligne.get(m["id"], {})) for m in GUIDES]
    return [m for m in out if clef(params, m["fournisseur"]) and not m.get("retire")] if params is not None else out


def guide(ident, params=None):
    return next((m for m in guides(None) if m["id"] == ident), None)


def prix_guide(m, duree):
    """Omni choisit lui-même la durée : compté sur 10 s au moins, pour ne jamais annoncer moins que le vrai prix."""
    d = max(1.0, float(duree))
    if m.get("duree_auto"):
        d = max(d, 10.0)
    if m.get("seedance"):
        return round(float(m.get("prix_s") or 0) * max(4.0, d), 2)
    if m.get("muse"):                                # 4 s au moins, plus la première image rendue réelle (Gemini)
        return round(float(m.get("prix_s") or 0) * max(4.0, d) + 0.04, 2)
    return round(float(m.get("prix_s") or 0) * d, 2)


def sur_fond_uni(chemin):
    """1.4.187 : une image détourée posée sur un gris clair uni (un fond transparent arrive noir, ou avec d'anciennes couleurs)."""
    from PySide6.QtGui import QColor, QImage, QPainter
    q = QImage(chemin)
    if q.isNull() or not q.hasAlphaChannel():
        return chemin
    out = QImage(q.size(), QImage.Format_RGB32)
    out.fill(QColor("#d9dbdd"))
    p = QPainter(out)
    p.drawImage(0, 0, q)
    p.end()
    sortie = os.path.splitext(chemin)[0] + "_fond_uni.png"
    return sortie if out.save(sortie) else chemin


def guider_seedance(cle, m, brouillon, images, consigne, sortie, duree, format_, progression=None, arret=lambda: False, resolution=None):
    """1.4.187 : la méthode de la vidéo suivie par Philippe (10/12) : le brouillon en @Video1 (caméra, places, minutage) et les
    images en @Image1… (l'aspect). Doc fal relevée le 23/12/2026."""
    av = progression_souple(progression)
    av and av(0.02, _("Envoi du brouillon à fal.ai…"))
    corps = {"prompt": consigne, "video_urls": [televerser(cle, brouillon)], "resolution": resolution or "720p", "generate_audio": False,
             "duration": str(int(max(m["durees"][0], min(m["durees"][-1], round(float(duree))))))}
    if format_ in (m.get("formats") or []):
        corps["aspect_ratio"] = format_
    refs = [i for i in (images or []) if i and os.path.exists(i)][: int(m.get("max_images", 9))]
    if refs:
        av and av(0.05, _("Envoi des images de référence…"))
        corps["image_urls"] = [televerser(cle, sur_fond_uni(assez_grande(i))) for i in refs]
    r = demande_fal(cle, m["modele"], corps, progression, arret, attente=900.0)
    url = ((r or {}).get("video") or {}).get("url")
    if not url:
        raise ErreurGenerateur(_("Réponse inattendue de fal.ai : {r}", r=str(r)[:200]))
    return telecharger(url, sortie)


def generer_guide(params, ident, brouillon, images, consigne, sortie, duree, format_="16:9", progression=None,
                  arret=lambda: False, depart=None, dessine=False, resolution=None, voix=None):
    """Le plan final, et sa dépense notée au mois (1.4.249 : les plans guidés n'y étaient pas comptés). voix : voir restyler_muse (Muse seulement)."""
    r = _generer_guide(params, ident, brouillon, images, consigne, sortie, duree, format_, progression, arret, depart, dessine, resolution, voix)
    try:
        m = guide(ident)
        if resolution in (m.get("prix_petit") or {}):
            m = dict(m, prix_s=m["prix_petit"][resolution])
        from .credit_ia import noter_depense
        noter_depense(m["fournisseur"], prix_guide(m, duree) - (0.04 if m.get("muse") else 0))      # la première image (Gemini) est comptée chez Gemini
    except Exception:      # noqa: BLE001 : le compte est un plus
        pass
    return r


def _generer_guide(params, ident, brouillon, images, consigne, sortie, duree, format_="16:9", progression=None,
                   arret=lambda: False, depart=None, dessine=False, resolution=None, voix=None):
    """Le plan final : il suit le brouillon (caméra, gestes) avec l'aspect des images de référence."""
    m = guide(ident)
    if m is None:
        raise ErreurGenerateur(_("Modèle inconnu : {m}", m=ident))
    cle = clef(params, m["fournisseur"])
    if not cle:
        raise ErreurGenerateur(_("Il faut la clef de {f} : Préférences › IA › Connecter une IA.",
                                 f=FOURNISSEURS[m["fournisseur"]]["nom"]))
    if m["fournisseur"] == "xai":
        # 1.4.187 (Philippe, 23/12 : « l'IA veut absolument suivre les modèles Blender ») : la phrase « tout le reste comme dans la
        # vidéo d'origine », faite pour les retouches, partait aussi avec le brouillon : on demandait de GARDER les formes grises
        return retoucher_xai(params, brouillon, consigne, sortie, progression, arret, conserver=False)
    if m.get("seedance"):
        return guider_seedance(cle, m, brouillon, images, consigne, sortie, duree, format_, progression, arret,
                               **({"resolution": resolution} if resolution else {}))
    if m.get("muse"):
        # les rôles des images sont déjà écrits dans la consigne (brouillon3d.consigne_video), dans le même ordre
        return restyler_muse(params, brouillon, consigne, sortie, [("", ch) for ch in images or []], depart, progression,
                             arret, dessine=dessine, **({"voix": voix} if voix else {}))
    if m["fournisseur"] == "google":
        from .fabrique import generer_omni
        refs = [i for i in (images or []) if i and os.path.exists(i)][: int(m.get("max_images", 4))]
        texte = re.sub(r"@Video1\b", "the shot", consigne) + ("\n\nThe attached images show how the subjects must look (same design, colours and style)."
                            if refs else "")
        try:
            return generer_omni(cle, texte, sortie, m["modele"], duree, format_, refs or None, "720p",
                                progression_souple(progression), arret)
        except InterruptedError:
            raise
        except Exception as e:                    # noqa: BLE001 : 1.2 pas encore ouverte à cette clef : la 1.1
            if m.get("repli") and any(x in str(e) for x in ("404", "NOT_FOUND", "not found", "not supported")):
                return generer_omni(cle, texte, sortie, m["repli"], duree, format_, refs or None, "720p",
                                    progression_souple(progression), arret)
            raise
    av = progression_souple(progression)
    av and av(0.02, _("Envoi du brouillon à fal.ai…"))
    corps = {"prompt": consigne, "video_url": televerser(cle, brouillon), "keep_audio": False,
             "duration": str(int(max(m["durees"][0], min(m["durees"][-1], round(float(duree))))))}
    if format_ in (m.get("formats") or []):
        corps["aspect_ratio"] = format_
    refs = [i for i in (images or []) if i and os.path.exists(i)][: int(m.get("max_images", 4))]
    if refs:
        av and av(0.05, _("Envoi des images de référence…"))
        corps["image_urls"] = [televerser(cle, i) for i in refs]
    r = demande_fal(cle, m["modele"], corps, progression, arret, attente=900.0)
    url = ((r or {}).get("video") or {}).get("url")
    if not url:
        raise ErreurGenerateur(_("Réponse inattendue de fal.ai : {r}", r=str(r)[:200]))
    return telecharger(url, sortie)
