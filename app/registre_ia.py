"""1.4.109 (Philippe, 13/12 00h25 : « si des modèles évoluent, il faut que tous les modèles impactés dans PhilCut évoluent ; un
paramètre pour les modèles, et si changement ça diffuse pour tout ce qui est en lien ») : LE registre des modèles d'IA.

Chaque usage a un rôle (« dessins », « retouche d'un objet », « plan 3D guidé »…) ; le code demande le modèle du rôle, jamais
un nom écrit en dur (un garde-fou, tests/test_garde_fous.py G11, refuse tout nom de modèle hors de ce fichier, du catalogue
des services cloud et du tableau des générateurs vidéo). Changer un rôle ici, ou dans le catalogue en ligne
(catalogue/ia.json, rubrique « modeles », relue chaque jour sans nouvelle version), change toutes les fonctions qui s'en
servent. Ordre : choix de l'utilisateur (params["modeles_ia"]) > catalogue en ligne > le plus récent trouvé chez le
fournisseur (rôles « auto ») > valeur livrée.

Les plans vidéo ont en plus leur propre catalogue (generateurs_video.MODELES, catalogue/generateurs.json), dont les entrées
renvoient ici pour les modèles partagés (Omni, Grok)."""
import re

from .langue import _

# rôle -> valeur livrée ; « auto » : le plus récent de cette famille chez le fournisseur, avec la clef de l'utilisateur
ROLES = {
    # texte (écriture, relecture, analyse)
    "texte_claude": {"nom": "Claude Sonnet", "defaut": "claude-sonnet-5-5", "usage": _("Ecriture et analyse (Claude)")},
    "texte_claude_fort": {"nom": "Claude Opus", "defaut": "claude-opus-5-6", "usage": _("Ecriture difficile (Claude)")},
    # 1.4.182 (Philippe, 22/12) : Opus écrit la première scène Blender, le dernier Sonnet la corrige et la relit
    "texte_claude_3d": {"nom": "Claude Sonnet (3D)", "defaut": "claude-sonnet-5-6", "usage": _("Corrections du brouillon 3D (Claude)")},
    "texte_gemini": {"nom": "Gemini Flash", "defaut": "gemini-2.5-flash", "auto": "flash", "usage": _("Ecriture et analyse (Gemini)")},
    "texte_gemini_fort": {"nom": "Gemini Pro", "defaut": "gemini-2.5-pro", "auto": "pro", "usage": _("Ecriture difficile (Gemini)")},
    "texte_gemini_secours": {"nom": "Gemini Flash", "defaut": ["gemini-flash-latest", "gemini-flash-lite-latest"],
                             "usage": _("Secours quand Gemini est surchargé")},
    "texte_grok": {"nom": "Grok", "defaut": "grok-4", "usage": _("Ecriture et analyse (Grok)")},
    # images
    "image_gemini": {"nom": "Nano Banana (Gemini)", "defaut": ["gemini-2.5-flash-image", "gemini-2.5-flash-image-preview"],
                     "auto": "image", "usage": _("Dessins, images de départ, retouches (Gemini)")},
    "image_objet": {"nom": "Nano Banana 3", "defaut": "gemini-nano-banana-3", "usage": _("Changer un seul objet d'une image")},
    "image_objet_fal": {"nom": "Nano Banana 3 (fal.ai)", "defaut": "google/nano-banana-3/edit",
                        "usage": _("Changer un seul objet d'une image (fal.ai)")},
    "image_grok": {"nom": "Grok Imagine Image", "defaut": "grok-imagine-image-2.0", "auto": "grok_image", "usage": _("Images (xAI)")},
    "image_seedream": {"nom": "Seedream 4.5 (fal.ai)", "defaut": "fal-ai/bytedance/seedream/v4.5/edit",
                       "usage": _("Images de départ d'une séquence")},
    # vidéo
    "video_omni": {"nom": "Gemini Omni Flash", "defaut": "gemini-omni-1.2-flash", "repli": "gemini-omni-1.1-flash",
                   "usage": _("Plans vidéo (Google)")},
    "video_grok": {"nom": "Grok Imagine Video", "defaut": "grok-imagine-video-1.5", "auto": "grok_video", "usage": _("Plans vidéo (xAI)")},
    "video_grok_lite": {"nom": "Grok Imagine Video Lite", "defaut": "grok-imagine-video-1.5-lite", "auto": "grok_video_lite",
                        "usage": _("Brouillons vidéo (xAI)")},
    "video_grok_retouche": {"nom": "Grok Imagine (retouche)", "defaut": "grok-imagine-video",
                            "usage": _("Retoucher une vidéo, rendre un brouillon réel (xAI)")},
    "video_guide_kling": {"nom": "Kling O3 vidéo vers vidéo (fal.ai)", "defaut": "fal-ai/kling-video/o3/pro/video-to-video/reference",
                          "usage": _("Plan 3D guidé par le brouillon")},
    "video_guide_seedance": {"nom": "Seedance 2.5 Flash, vidéo et images de référence (fal.ai)",
                             "defaut": "bytedance/seedance-2.5/flash/reference-to-video", "usage": _("Plan 3D guidé par le brouillon")},
    "video_reference": {"nom": "Kling O3 Référence", "defaut": "kling-o3-ref",
                        "usage": _("Plans d'un personnage fidèle à sa fiche (prolonger, corriger, assistant)")},
    "video_reference_grok": {"nom": "Grok Imagine 1.5 Référence", "defaut": "grok-15-ref",
                             "usage": _("Liaisons entre plans, plans avec beaucoup de références")},
    "video_reference_seedance": {"nom": "Seedance 2.6 Flash Référence (fal.ai)", "defaut": "seedance-26-flash-ref",
                                 "usage": _("Plans d'un clip guidés par la chanson (lèvres, gestes)")},
    "video_reference_muse": {"nom": "Muse Video 2 Référence (fal.ai)", "defaut": "muse-2-ref",
                             "usage": _("Scènes complexes : plusieurs personnes, lieu, objets, voix, jusqu'à 30 s")},
    "video_zone": {"nom": "LTX 2.3 (fal.ai)", "defaut": "fal-ai/ltx-2.3-quality/inpaint", "usage": _("Changer une zone d'une vidéo")},
    # 3D, son
    "objet3d_trellis": {"nom": "TRELLIS (fal.ai)", "defaut": "fal-ai/trellis", "usage": _("Objet en vraie 3D")},
    "objet3d_trellis2": {"nom": "TRELLIS 2 (fal.ai)", "defaut": "fal-ai/trellis-2", "usage": _("Objet en vraie 3D, plus fin")},
    # 1.4.134 (Philippe, 14/12 : « reconstruction de voix par un vrai modèle d'IA ») : la voix nettoyée par l'IA cloud (fal)
    "voix_studio_ia": {"nom": "VEED Clean Audio (fal.ai)", "defaut": "veed/clean-audio",
                       "usage": _("Voix nettoyée façon studio (MossFormer2), 48 kHz")},
    "voix_debruit_ia": {"nom": "DeepFilterNet 3 (fal.ai)", "defaut": "fal-ai/deepfilternet3",
                        "usage": _("Bruit de fond retiré d'une voix, 48 kHz")},
    "voix_hd_ia": {"nom": "Lava SR (fal.ai)", "defaut": "fal-ai/lava-sr",
                   "usage": _("Voix sourde ou téléphonique rendue claire : fréquences manquantes recréées, 48 kHz")},
    "pieces3d": {"nom": "OmniPart (fal.ai)", "defaut": "fal-ai/omnipart",
                 "usage": _("Objet 3D en vraies pièces depuis un dessin (éclatés du brouillon 3D)")},
    "objet3d_hunyuan": {"nom": "Hunyuan 3D (fal.ai)", "defaut": "fal-ai/hunyuan-3d/v3.1/rapid/image-to-3d",
                        "usage": _("Objet en vraie 3D, plus fin")},
    "musique_lyria": {"nom": "Lyria (Google)", "defaut": ["lyria-3.5", "lyria-3-pro-preview"],
                      "usage": _("Musique : orchestre, instruments riches (clef Gemini)")},
    # 1.4.244 (Philippe, 01/01/2027 : « mes anciens moteurs gardés en préférentiel ») : Lyria 4 seulement quand on le choisit
    "musique_lyria4": {"nom": "Lyria 4 (Google)", "defaut": "lyria-4",
                       "usage": _("Musique plus longue, retouche d'un instrument, pistes séparées (clef Gemini)")},
    "musique_ace": {"nom": "ACE-Step (fal.ai)", "defaut": "fal-ai/ace-step", "usage": _("Essai d'une voix chantée")},
}

_trouves = {}           # (rôle, clef) -> modèle trouvé chez le fournisseur pendant cette session


def _en_ligne():
    from . import catalogue_ia as CI
    return (CI._catalogue().get("modeles") or {}) if isinstance(CI._catalogue(), dict) else {}


def modele(role, params=None, clef=None):
    """Le modèle d'un rôle (texte ; une liste pour les rôles qui en essaient plusieurs, voir modeles())."""
    r = modeles(role, params, clef)
    return r[0] if r else ""


def modeles(role, params=None, clef=None):
    """Les modèles d'un rôle, du préféré au dernier secours."""
    if role not in ROLES:
        raise KeyError(role)
    d = ROLES[role]
    choix = ((params or {}).get("modeles_ia") or {}).get(role) or _en_ligne().get(role)
    if isinstance(choix, dict):
        choix = choix.get("modele")
    if choix:
        out = [choix] if isinstance(choix, str) else list(choix)
    elif d.get("auto") and clef:
        out = _auto(role, d["auto"], clef) or _liste(d["defaut"])
    else:
        out = _liste(d["defaut"])
    if d.get("repli") and d["repli"] not in out:
        out.append(d["repli"])
    return out


def _liste(v):
    return [v] if isinstance(v, str) else list(v)


def nom(role):
    return ROLES.get(role, {}).get("nom") or role


def repli(role):
    return ROLES.get(role, {}).get("repli") or ""


def _auto(role, famille, clef):
    """Le plus récent de la famille chez Google (liste des modèles ouverts à cette clef), stables avant les aperçus."""
    if (role, clef) in _trouves:
        return _trouves[(role, clef)]
    if famille.startswith("grok"):
        return _auto_xai(role, famille, clef)
    from . import ia
    try:
        d = ia._http(f"{ia.GEMINI_API}/models?pageSize=200&key={clef}", delai=20)
        ids = [m["name"].split("/")[-1] for m in d.get("models", [])
               if "generateContent" in m.get("supportedGenerationMethods", [])]
    except Exception:      # noqa: BLE001 : hors ligne ou clef refusée : la valeur livrée
        return []
    _trouves[(role, clef)] = choisir(ids, famille)
    return _trouves[(role, clef)]


def choisir(ids, famille):
    """Classement des modèles Gemini d'une famille (« flash », « pro », « image ») : le plus récent d'abord."""
    def version(i):
        nb = re.search(r"nano-banana-(\d+(?:\.\d+)?)", i)
        if nb:
            return 100.0 + float(nb.group(1))
        m = re.search(r"gemini-(\d+(?:\.\d+)?)", i)
        return float(m.group(1)) if m else 0.0
    exclus = ("embedding", "tts", "audio", "live", "omni", "robotics", "transcribe", "translate")
    ids = [i for i in ids if i.startswith("gemini") and not any(x in i for x in exclus)]
    if famille == "image":
        choix = [i for i in ids if ("image" in i or "nano-banana" in i) and "imagen" not in i]
    else:
        choix = [i for i in ids if famille in i and "image" not in i and "nano-banana" not in i
                 and (famille != "flash" or "lite" not in i)]
    return sorted(choix, key=lambda i: ("exp" not in i and "preview" not in i, version(i)), reverse=True)


# 1.4.144 (Philippe, 15/12 11h49 : « nous passons par Grok, mais si le modèle change on doit avoir le meilleur modèle, comme
# avec Gemini ») : les modèles d'images et de vidéo de xAI suivent la liste de la clef (GET /v1/models), comme Gemini.
def _auto_xai(role, famille, clef):
    from . import ia
    try:
        d = ia._http(f"{ia.XAI_API}/models", None, {"Authorization": f"Bearer {clef}"}, methode="GET", delai=20)
        ids = []
        for x in d.get("data") or []:
            if isinstance(x, dict):
                ids += [x.get("id", "")] + list(x.get("aliases") or [])
    except Exception:      # noqa: BLE001 : hors ligne ou clef refusée : la valeur livrée
        return []
    _trouves[(role, clef)] = choisir_xai(ids, famille)
    return _trouves[(role, clef)]


def deja_trouve(role, clef):
    """Le modèle trouvé chez le fournisseur pendant cette session (sans appel réseau), sinon ""."""
    r = _trouves.get((role, clef)) or []
    return r[0] if r else ""


def choisir_xai(ids, famille):
    """Classement des modèles Grok Imagine d'une famille (« grok_image », « grok_video », « grok_video_lite ») : la plus haute
    version d'abord, les versions stables avant les aperçus (preview, beta) ; « grok-imagine-video » sans numéro en dernier."""
    def version(i):
        m = re.search(r"-(\d+(?:\.\d+)?)(?:-|$)", i)
        return float(m.group(1)) if m else 0.0
    ids = [i for i in dict.fromkeys(ids) if i and i.startswith("grok-imagine")]
    if famille == "grok_image":
        choix = [i for i in ids if "image" in i]
    elif famille == "grok_video_lite":
        choix = [i for i in ids if "video" in i and "lite" in i]
    else:
        choix = [i for i in ids if "video" in i and "lite" not in i and "ref" not in i]
    return sorted(choix, key=lambda i: ("preview" not in i and "beta" not in i, version(i)), reverse=True)


def liste():
    """Tous les rôles, pour la fenêtre des préférences et la veille : (rôle, nom, modèle actuel, usage)."""
    return [(r, d["nom"], modele(r), d.get("usage", "")) for r, d in ROLES.items()]
