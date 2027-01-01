"""IA locale 100 % portable : moteurs et modèles rangés dans le dossier de données de PhilCut, rien d'installé.

- Moteurs : llama.cpp (llama-server, vision) et whisper.cpp (whisper-cli, voix), versions officielles reprises par
  la fabrication GitHub de PhilCut (release « moteurs-ia »). Le détourage passe par onnxruntime, embarqué dans PhilCut.
- Modèles : téléchargés chez leurs auteurs quand on coche la case, avec la taille affichée avant ; vérifiés par
  empreinte quand elle est connue ; reprise d'un téléchargement interrompu.
- Lancement : seulement à la demande, en priorité basse, avec un nombre de cœurs limité en mode « poste léger » ;
  arrêt à la fin du travail. Rien ne démarre avec le système, rien ne va dans le registre.
- Supprimer le dossier de PhilCut (ou décocher) efface tout.
"""
import http.client
import base64, hashlib, json, os, shutil, socket, subprocess, sys, tarfile, tempfile, threading, time, urllib.error, urllib.request, zipfile

from .config import dossier_donnees
from .langue import _

MANIFESTE_URL = "https://github.com/PhilouElChapo/PhilCut/releases/download/moteurs-ia/moteurs-ia.json"
# moteurs créatifs (0.6) : images et vidéo (stable-diffusion.cpp), musique (acestep.cpp), agrandissement (Real-ESRGAN),
# ralenti (RIFE), modèles ONNX (dessin animé, profondeur) ; catalogue séparé, publié dans la même release
MANIFESTE2_URL = "https://github.com/PhilouElChapo/PhilCut/releases/download/moteurs-ia/moteurs-creatifs.json"
GENRES = {"vision": _("Vision (idées de montage)"), "whisper": _("Voix (sous-titres automatiques)"), "detourage": _("Détourage de personne"),
          "voix": _("Voix de synthèse (voix off, doublage)"), "image": _("Images IA (retouche par une phrase, logos, miniatures)"),
          "video": _("Vidéo IA (animer une image, expérimental)"), "musique": _("Musique IA (morceau selon un style)"),
          "anime": _("Effet dessin animé (vidéo)"), "profondeur": _("Profondeur (photo 3D, flou d'arrière-plan, lumière de l'Atelier image)"),
          "masque": _("Atelier image : choisir un objet d'un clic"), "effacer": _("Atelier image : effacer et remplir"),
          "debruiter": _("Atelier image : débruiter une photo"),
          "deflouter": _("Atelier image : déflouter une photo (bougé, mise au point)"),
          "upscale": _("Agrandissement IA (vidéo, image)"), "interpolation": _("Ralenti fluide IA"),
          "separation": _("Voix seule d'un morceau (voix de référence de la musique, expérimental)"),
          "stems": _("Séparer voix, musique et bruits"), "voix_clone": _("Continuer avec ma voix"),
          "levres": _("Lèvres synchronisées sur ce poste (carte NVIDIA)"),
          "voixchant": _("Chanter avec ma voix (sur ce poste)"),
          "lumiere": _("Atelier image : refaire la lumière d'un objet (sur ce poste)"),
          "masques_video": _("Suivre un objet sur tout un plan (pour l'effacer)"),
          "effacer_video": _("Effacer un objet dans une vidéo (soigné, usage non commercial)"),
          "instruments": _("Séparer 12 instruments (musique et clip, usage non commercial)"),
          "motion": _("Animations HyperFrames et Remotion (motion design)"),
          "bouches": _("Bouches des personnages animés (synchro sur la voix)"),
          "visages": _("Visages : plus nets, retouche beauté (personnages)"),
          "objet3d": _("Atelier image : tourner un objet en 3D (sur ce poste)"),
          "voix_zonos": _("Voix ZONOS3 : dire un texte avec ma voix (sur ce poste, 43 langues)"),
          "restaurer_voix": _("Restaurer une voix chantée (table de mixage de la voix)"),
          # 1.4.242 : genre à part, pour que les versions d'avant (qui ne savent pas le lancer) ne le proposent pas
          "chanson": _("Chansons complètes (ACE Music V1 Flash, sur ce poste)")}
DEFAUT = {"vision": "vision_leger", "whisper": "whisper_leger", "detourage": "detourage_leger", "voix": "voix_fr_femme"}
MOTEURS_GENRE = ("vision", "whisper", "voix")          # genres qui ont un programme à télécharger
UA = {"User-Agent": "PhilCut"}


class ErreurIA(Exception):
    pass


# ------------------------------------------------------------------ emplacements
def dossier():
    d = os.path.abspath(os.environ.get("PHILCUT_IA_DOSSIER") or os.path.join(dossier_donnees(), "ia"))
    os.makedirs(d, exist_ok=True)
    return d


def systeme():
    return "windows" if sys.platform == "win32" else "linux"


def _exe(nom):
    return nom + (".exe" if sys.platform == "win32" else "")


def dossier_moteur(genre):
    return os.path.join(dossier(), "moteurs", genre)


def executable(genre):
    noms = {"vision": "llama-server", "vision_gpu": "llama-server", "whisper": "whisper-cli", "voix": "piper", "image": "sd-cli",
            "image_gpu": "sd-cli", "musique": "ace-synth", "musique_gpu": "ace-synth", "upscale": "realesrgan-ncnn-vulkan",
            "interpolation": "rife-ncnn-vulkan",
            "levres": "python/python" if sys.platform == "win32" else "python/bin/python3",   # 0.9.92 : Python portable
            "motion": "node/node" if sys.platform == "win32" else "node/bin/node",             # 0.9.99 : Node portable
            "bouches": "rhubarb",                                                            # 1.3.0 : Rhubarb Lip Sync
            "voix_zonos": "zonos3-cli",                                                      # 1.4.99 : ZONOS3-Mini
            "acemusic": "am-synth", "acemusic_gpu": "am-synth",                             # 1.4.242 : acemusic.cpp (ACE Music V1 Flash)
            "labo": "philcut_labo.py"}                         # 1.4.73 : script lancé par le Python du moteur « levres »
    if genre == "labo":
        return os.path.join(dossier_moteur(genre), noms[genre])
    base = os.path.join(dossier_moteur(genre), _exe(noms[genre]))
    if not os.path.exists(base) and genre in ("image", "image_gpu"):           # anciennes versions : « sd »
        ancien = os.path.join(dossier_moteur(genre), _exe("sd"))
        if os.path.exists(ancien):
            return ancien
    return base


def moteur_du_modele(m):
    """Moteur (programme) qu'un modèle demande, ou None (modèles ONNX lus par onnxruntime)."""
    if m.get("moteur"):
        return m["moteur"]
    return m.get("genre") if m.get("genre") in MOTEURS_GENRE else None


def moteur_gpu_du_modele(m):
    if m.get("genre") == "vision":
        return "vision_gpu"
    return m.get("moteur_gpu")


# ------------------------------------------------------------------ carte graphique (Vulkan)
_carte = None


def carte_graphique():
    """Nom de la carte graphique dédiée (Nvidia, AMD, Intel Arc) si ce poste en a une, sinon ""."""
    global _carte
    if _carte is None:
        try:
            from .ia_locale import materiel
            m = materiel()
            nom = m.get("gpu") or ""
            dediee = m.get("nvidia") or any(x in nom.lower() for x in ("nvidia", "geforce", "rtx", "quadro", "radeon rx", "radeon pro", "arc a", "arc b"))
            _carte = nom if dediee else ""
        except Exception:       # noqa: BLE001
            _carte = ""
    return _carte


_peripherique = None


def peripherique_vulkan():
    """(identifiant, nom) de la carte dédiée vue par le moteur Vulkan, par exemple ("Vulkan1", "NVIDIA GeForce RTX 3070
    Laptop GPU"). Sur un portable à deux cartes (Intel intégrée + Nvidia), c'est la Nvidia qui est choisie."""
    global _peripherique
    if _peripherique is not None:
        return _peripherique or None
    _peripherique = ()
    if not moteur_installe("vision_gpu"):
        return None
    try:
        r = subprocess.run([executable("vision_gpu"), "--list-devices"], cwd=dossier_moteur("vision_gpu"), env=_env("vision_gpu"),
                           capture_output=True, text=True, errors="replace", timeout=60, **{k: v for k, v in _options_processus().items() if k != "preexec_fn"})
        vus = []
        for ligne in (r.stdout + "\n" + r.stderr).splitlines():
            ligne = ligne.strip()
            if ligne.startswith("Vulkan") and ":" in ligne:
                ident, nom = ligne.split(":", 1)
                vus.append((ident.strip(), nom.strip()))
        dedies = [v for v in vus if any(x in v[1].lower() for x in ("nvidia", "geforce", "rtx", "quadro", "radeon", "arc"))
                  and "integrated" not in v[1].lower() and "uhd" not in v[1].lower()]
        _peripherique = (dedies or vus or [()])[0]
    except Exception:       # noqa: BLE001
        _peripherique = ()
    return _peripherique or None


def gpu_voulu(params=None):
    """La version carte graphique du moteur de vision est utilisée si le poste a une carte dédiée et si l'utilisateur
    ne l'a pas désactivée (Préférences › IA locale)."""
    if (params or {}).get("ia_gpu", True) is False:
        return False
    return bool(carte_graphique()) and bool(moteur_info("vision_gpu"))


# 0.9.46 : modèles rangés dans le dossier commun « IA PhilFactory » quand il est choisi (ia_partagee.py) ; les moteurs,
# petits et dont la version peut différer d'un logiciel à l'autre, restent dans le dossier de chaque logiciel
LOGICIEL = "PhilCut"
_COMMUN = None


def regler_commun(chemin):
    """Dossier commun des modèles (ou None : le dossier « ia » de PhilCut)."""
    global _COMMUN
    _COMMUN = chemin or None
    if _COMMUN:
        from . import ia_partagee as IP
        IP.preparer(_COMMUN, LOGICIEL)


def dossier_commun():
    return _COMMUN


def dossier_modeles():
    return os.path.join(_COMMUN, "modeles") if _COMMUN else os.path.join(dossier(), "modeles")


def dossier_modeles_propre():
    return os.path.join(dossier(), "modeles")


def dossier_modele(cle):
    return os.path.join(dossier_modeles(), cle)


def _racines_autres():
    from . import ia_partagee as IP
    from .config import dossier_programme
    return IP.racines_modeles(dossier_programme(), _COMMUN, propre=dossier_modeles())


def deja_ailleurs(f, verifier=False):
    """Un fichier de modèle déjà téléchargé par un logiciel PhilFactory (ou par PhilCut avant le dossier commun)."""
    from . import ia_partagee as IP
    try:
        return IP.chercher_fichier(f["nom"], f.get("taille", 0), f.get("sha256", ""), _racines_autres(), verifier=verifier)
    except Exception:      # noqa: BLE001 : la recherche ne doit jamais empêcher un téléchargement
        return None


# ------------------------------------------------------------------ catalogue
_manifeste = None


def manifeste(rafraichir=False, delai=8):
    """Catalogue des moteurs et modèles. Copie locale gardée un jour ; hors ligne, la dernière copie sert."""
    global _manifeste
    if _manifeste is not None and not rafraichir:
        return _manifeste
    local = os.environ.get("PHILCUT_IA_MANIFESTE")
    if local:
        with open(local, encoding="utf-8") as f:
            _manifeste = json.load(f)
        return _fusionner(_manifeste, rafraichir, delai)
    copie = os.path.join(dossier(), "moteurs-ia.json")
    if rafraichir or _perime(copie):
        try:
            req = urllib.request.Request(MANIFESTE_URL, headers=UA)
            with urllib.request.urlopen(req, timeout=delai) as r:
                donnees = r.read()
            json.loads(donnees.decode("utf-8"))
            with open(copie + ".tmp", "wb") as f:
                f.write(donnees)
            os.replace(copie + ".tmp", copie)
            _noter_version(copie)
        except Exception as e:          # noqa: BLE001 : hors ligne, on garde la copie
            if not os.path.exists(copie):
                raise ErreurIA(_("Catalogue de l'IA locale injoignable : {e}", e=e)) from e
    with open(copie, encoding="utf-8") as f:
        _manifeste = json.load(f)
    return _fusionner(_manifeste, rafraichir, delai)


def _fusionner(man, rafraichir, delai):
    try:
        sup = _manifeste_creatif(rafraichir, delai)
        man.setdefault("moteurs", {}).update(sup.get("moteurs", {}))
        man.setdefault("modeles", {}).update(sup.get("modeles", {}))
    except Exception:            # noqa: BLE001 : sans lui, l'IA locale « classique » marche toujours
        pass
    return man


def _perime(copie):
    """Copie locale d'un catalogue à relire : absente, vieille d'un jour, ou lue par une autre version de PhilCut (0.9.58 :
    une nouvelle version peut demander un modèle publié après la dernière lecture)."""
    if not os.path.exists(copie) or time.time() - os.path.getmtime(copie) > 86400:
        return True
    from .config import VERSION
    try:
        with open(copie + ".version", encoding="utf-8") as f:
            return f.read().strip() != VERSION
    except OSError:
        return True


def _noter_version(copie):
    from .config import VERSION
    try:
        with open(copie + ".version", "w", encoding="utf-8") as f:
            f.write(VERSION)
    except OSError:
        pass


def modele_connu(cle):
    """Le modèle est-il au catalogue ? S'il n'y est pas, le catalogue est relu une fois (modèle publié depuis la dernière
    lecture)."""
    if cle in modeles(avec_essai=True):
        return True
    if cle in _RELUS:
        return False
    _RELUS.add(cle)
    try:
        manifeste(rafraichir=True)
    except Exception:            # noqa: BLE001 : hors ligne
        return False
    return cle in modeles(avec_essai=True)


_RELUS = set()


def _manifeste_creatif(rafraichir=False, delai=8):
    local = os.environ.get("PHILCUT_IA_MANIFESTE2")
    if local:
        with open(local, encoding="utf-8") as f:
            return json.load(f)
    copie = os.path.join(dossier(), "moteurs-creatifs.json")
    if rafraichir or _perime(copie):
        try:
            req = urllib.request.Request(MANIFESTE2_URL, headers=UA)
            with urllib.request.urlopen(req, timeout=delai) as r:
                donnees = r.read()
            json.loads(donnees.decode("utf-8"))
            with open(copie + ".tmp", "wb") as f:
                f.write(donnees)
            os.replace(copie + ".tmp", copie)
            _noter_version(copie)
        except Exception:        # noqa: BLE001
            if not os.path.exists(copie):
                return {}
    with open(copie, encoding="utf-8") as f:
        return json.load(f)


def modeles(genre=None, avec_essai=False):
    try:
        m = manifeste().get("modeles", {})
    except ErreurIA:
        return {}
    return {k: v for k, v in m.items() if (genre is None or v.get("genre") == genre) and (avec_essai or not v.get("essai"))}


def moteur_info(genre):
    return (manifeste().get("moteurs", {}).get(genre) or {}).get(systeme())


# ------------------------------------------------------------------ état local
def _etat_chemin():
    return os.path.join(dossier(), "installe.json")


def etat():
    try:
        with open(_etat_chemin(), encoding="utf-8") as f:
            return json.load(f)
    except Exception:       # noqa: BLE001
        return {}


def _noter(cle, valeur):
    e = etat()
    if valeur is None:
        e.pop(cle, None)
    else:
        e[cle] = valeur
    with open(_etat_chemin() + ".tmp", "w", encoding="utf-8") as f:
        json.dump(e, f, ensure_ascii=False, indent=1)
    os.replace(_etat_chemin() + ".tmp", _etat_chemin())


def moteur_installe(genre):
    if genre == "detourage":
        return onnx_present()
    return f"moteur_{genre}" in etat() and os.path.exists(executable(genre))


def installe(cle):
    e = etat().get(cle)
    if not e:
        return False
    return all(os.path.exists(os.path.join(dossier_modele(cle), f)) for f in e.get("fichiers", []))


def installes(genre=None):
    out = []
    for cle, e in etat().items():
        if cle.startswith("moteur_") or not installe(cle):
            continue
        if genre is None or e.get("genre") == genre:
            out.append(cle)
    return out


def modele_actif(genre, params=None):
    """Modèle choisi pour ce genre : celui des préférences s'il est là, sinon le premier installé."""
    choix = ((params or {}).get("ia_locale_modeles") or {}).get(genre)
    if choix and installe(choix):
        return choix
    ins = [c for c in installes(genre) if not c.endswith("_test")] or installes(genre)
    if genre == "musique" and not ins:                # 1.4.242 : ACE Music seul installé : c'est lui qui fait la musique
        ins = installes("chanson")
    ins = sorted(ins, key=lambda c: 0 if "qualite" in c else 1)      # 1.4.114 : sans choix, le modèle « de qualité » d'abord
    return ins[0] if ins else None


def taille_dossier(chemin=None):
    chemin = chemin or dossier()
    total = 0
    for racine, _d, fichiers in os.walk(chemin):
        for f in fichiers:
            try:
                total += os.path.getsize(os.path.join(racine, f))
            except OSError:
                pass
    return total


def taille_texte(octets):
    if octets >= 1e9:
        return f"{octets / 1e9:.1f} Go".replace(".", ",")
    return f"{max(1, round(octets / 1e6))} Mo"


def a_telecharger(cle):
    """Octets à télécharger pour installer ce modèle (moteur compris s'il manque)."""
    m = modeles(avec_essai=True).get(cle) or {}
    total = 0
    if not installe(cle):
        for f in m.get("fichiers") or []:
            if not os.path.exists(os.path.join(dossier_modele(cle), f["nom"])) and not deja_ailleurs(f):
                total += f.get("taille", 0)
    mg, mgpu = moteur_du_modele(m), moteur_gpu_du_modele(m)
    if mg and not moteur_installe(mg):
        total += (moteur_info(mg) or {}).get("taille", 0)
        requis = (manifeste().get("moteurs", {}).get(mg) or {}).get("requiert")
        if requis and not moteur_installe(requis):
            total += (moteur_info(requis) or {}).get("taille", 0)
    if mgpu and gpu_voulu_pour(mgpu) and not moteur_installe(mgpu):
        total += (moteur_info(mgpu) or {}).get("taille", 0)
    return total


def gpu_voulu_pour(genre_gpu, params=None):
    """Version carte graphique d'un moteur : seulement avec une carte dédiée, si elle existe pour ce système."""
    if (params or {}).get("ia_gpu", True) is False:
        return False
    return bool(carte_graphique()) and bool(moteur_info(genre_gpu))


def octets_partiels(cle):
    """Octets déjà téléchargés (fichiers .part) pour ce modèle et son moteur : la reprise repartira de là."""
    g = moteur_du_modele(modeles(avec_essai=True).get(cle) or {})
    total = 0
    for base, _d, fichiers in os.walk(dossier_modele(cle)):
        total += sum(os.path.getsize(os.path.join(base, f)) for f in fichiers if f.endswith(".part"))
    if g and not moteur_installe(g):
        info = moteur_info(g) or {}
        p = os.path.join(dossier(), "tmp", (info.get("fichier") or "?") + ".part")
        if os.path.exists(p):
            total += os.path.getsize(p)
    return total


# ------------------------------------------------------------------ téléchargement
def _telecharger(url, cible, taille=0, sha256="", progression=None, arret=lambda: False, essais=8):
    """Téléchargement avec reprise (.part), contrôle de taille et d'empreinte. Une coupure (réseau, serveur qui ferme
    la connexion, fichier reçu incomplet) relance tout seul la suite là où elle s'était arrêtée, jusqu'à `essais` fois."""
    import time
    os.makedirs(os.path.dirname(cible), exist_ok=True)
    part = cible + ".part"
    deja = os.path.getsize(part) if os.path.exists(part) else 0
    if taille and deja > taille:
        os.remove(part)
        deja = 0
    if url.startswith("file://") or os.path.exists(url):
        src = url[7:] if url.startswith("file://") else url
        shutil.copyfile(src, part)
    else:
        for essai in range(essais):
            deja = os.path.getsize(part) if os.path.exists(part) else 0
            if taille and deja >= taille:
                break
            try:
                entetes = dict(UA)
                if deja:
                    entetes["Range"] = f"bytes={deja}-"
                req = urllib.request.Request(url, headers=entetes)
                with urllib.request.urlopen(req, timeout=60) as r:
                    if deja and r.status != 206:
                        deja = 0
                    total = taille or (deja + int(r.headers.get("Content-Length") or 0))
                    with open(part, "ab" if deja else "wb") as f:
                        fait = deja
                        while True:
                            if arret():
                                raise InterruptedError()
                            bloc = r.read(1 << 20)
                            if not bloc:
                                break
                            f.write(bloc)
                            fait += len(bloc)
                            if progression and total:
                                progression(fait / total)
                if not taille or os.path.getsize(part) >= taille:
                    break
            except InterruptedError:
                raise
            except urllib.error.HTTPError as e:
                if e.code == 416 and taille and os.path.getsize(part) == taille:
                    break
                if e.code in (401, 403, 404) or essai == essais - 1:
                    raise
            except (OSError, ValueError, http.client.HTTPException):
                if essai == essais - 1:
                    raise
            for _s in range(min(30, 3 * (essai + 1))):      # petite attente avant de reprendre (réseau qui revient)
                if arret():
                    raise InterruptedError()
                time.sleep(1)
    if taille and os.path.getsize(part) != taille:
        raise ErreurIA(_("Téléchargement incomplet ({a} sur {b}) : relancez, il reprendra où il s'est arrêté.",
                         a=taille_texte(os.path.getsize(part)), b=taille_texte(taille)))
    if sha256 and len(sha256) == 64:
        if empreinte(part) != sha256.lower():
            os.remove(part)
            raise ErreurIA(_("Fichier abîmé (empreinte différente) : supprimé, relancez le téléchargement."))
    os.replace(part, cible)
    return cible


def empreinte(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def moteur_perime(genre):
    """1.4.74 : le moteur installé est plus ancien que celui du catalogue (version différente)."""
    if not moteur_installe(genre):
        return False
    v = (manifeste().get("moteurs", {}).get(genre) or {}).get("version")
    return bool(v) and (etat().get(f"moteur_{genre}") or {}).get("version") != v


def installer_moteur(genre, progression=None, arret=lambda: False, forcer=False):
    if genre == "detourage" or (moteur_installe(genre) and not forcer):
        return True
    info = moteur_info(genre)
    if not info:                 # 1.4.202 : la copie du catalogue date (gardée un jour) ; on relit celui en ligne avant de refuser
        manifeste(rafraichir=True)
        info = moteur_info(genre)
    if not info:
        raise ErreurIA(_("Ce moteur ({g}) n'est pas proposé pour votre système dans le catalogue en ligne. Rien n'est perdu : "
                         "réessayez plus tard avec « Reprendre ».", g=genre))
    requis = (manifeste().get("moteurs", {}).get(genre) or {}).get("requiert")
    if requis and not moteur_installe(requis):      # 1.4.73 : le Labo se sert du Python portable du moteur « levres »
        installer_moteur(requis, progression, arret)
    tmp = os.path.join(dossier(), "tmp")
    archive = os.path.join(tmp, info["fichier"])
    source = os.environ.get("PHILCUT_IA_ARCHIVES")
    if info.get("parties"):
        # 0.9.92 : gros moteur (plus de 2 Go) publié en parties ; chacune reprend où elle s'est arrêtée, puis on les recolle
        total = sum(int(x.get("taille") or 0) for x in info["parties"]) or 1
        fait = 0
        morceaux = []
        for x in info["parties"]:
            f = os.path.join(tmp, x["fichier"])
            if not (os.path.exists(f) and os.path.getsize(f) == int(x.get("taille") or -1)):
                url = os.path.join(source, x["fichier"]) if source else x["url"]
                _telecharger(url, f, x.get("taille", 0), x.get("sha256", ""),
                             (lambda v, a=fait, t=int(x.get("taille") or 0): progression((a + v * t) / total)) if progression else None,
                             arret)
            fait += int(x.get("taille") or 0)
            progression and progression(fait / total)
            morceaux.append(f)
        with open(archive, "wb") as o:
            for f in morceaux:
                with open(f, "rb") as i:
                    shutil.copyfileobj(i, o, 1 << 22)
        for f in morceaux:
            os.remove(f)
    else:
        url = os.path.join(source, info["fichier"]) if source else info["url"]
        _telecharger(url, archive, info.get("taille", 0), info.get("sha256", ""), progression, arret)
    cible = dossier_moteur(genre)
    shutil.rmtree(cible, ignore_errors=True)
    os.makedirs(cible, exist_ok=True)
    extraire(archive, cible)
    os.remove(archive)
    if not os.path.exists(executable(genre)):
        raise ErreurIA(_("Archive du moteur « {g} » incomplète.", g=genre))
    if sys.platform != "win32":
        for f in os.listdir(cible):
            p = os.path.join(cible, f)
            if os.path.isfile(p) and not os.path.islink(p):
                os.chmod(p, 0o755)
    _noter(f"moteur_{genre}", {"genre": genre, "version": manifeste().get("moteurs", {}).get(genre, {}).get("version", ""), "date": time.strftime("%Y-%m-%d")})
    return True


def extraire(archive, cible):
    """Extrait à plat (un éventuel dossier racine unique est retiré), sans sortir de la cible."""
    racine_cible = os.path.realpath(cible)

    def sur(nom):
        p = os.path.realpath(os.path.join(cible, nom))
        if not (p == racine_cible or p.startswith(racine_cible + os.sep)):
            raise ErreurIA(_("Archive refusée (chemin suspect) : {n}", n=nom))
        return p
    if archive.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            noms = [n for n in z.namelist() if not n.endswith("/")]
            prefixe = _prefixe_commun(noms)
            for n in noms:
                dest = sur(n[len(prefixe):])
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with z.open(n) as s, open(dest, "wb") as d:
                    shutil.copyfileobj(s, d)
    else:
        with tarfile.open(archive) as t:
            membres = [m for m in t.getmembers() if m.isfile() or m.issym()]
            prefixe = _prefixe_commun([m.name for m in membres])
            for m in membres:
                dest = sur(m.name[len(prefixe):])
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                if m.issym():
                    if os.path.isabs(m.linkname) or ".." in m.linkname.split("/"):
                        continue
                    if os.path.lexists(dest):
                        os.remove(dest)
                    os.symlink(m.linkname, dest)
                else:
                    with t.extractfile(m) as s, open(dest, "wb") as d:
                        shutil.copyfileobj(s, d)


def _prefixe_commun(noms):
    tetes = {n.split("/", 1)[0] for n in noms}
    if len(tetes) == 1 and all("/" in n for n in noms):
        return tetes.pop() + "/"
    return ""


def installer(cle, progression=None, arret=lambda: False):
    """Installe un modèle (et son moteur s'il manque). progression(fraction, texte)."""
    m = modeles(avec_essai=True).get(cle)
    if not m:
        raise ErreurIA(_("Modèle inconnu : {c}", c=cle))
    g = m["genre"]
    if g == "detourage" and not onnx_present():
        raise ErreurIA(_("Le détourage demande onnxruntime, présent dans PhilCut à partir de la version 0.2."))
    total = max(1, a_telecharger(cle))
    fait = [0]

    def prog_part(taille, texte):
        def p(f):
            progression and progression(min(0.99, (fait[0] + f * taille) / total), texte)
        return p
    mg, mgpu = moteur_du_modele(m), moteur_gpu_du_modele(m)
    if mg and not moteur_installe(mg):
        t = (moteur_info(mg) or {}).get("taille", 0)
        installer_moteur(mg, prog_part(t, _("moteur {g}", g=mg)), arret)
        fait[0] += t
    if mgpu and gpu_voulu_pour(mgpu) and not moteur_installe(mgpu):
        t = (moteur_info(mgpu) or {}).get("taille", 0)
        try:        # facultatif : sans lui, le processeur prend le relais
            installer_moteur(mgpu, prog_part(t, _("moteur carte graphique")), arret)
        except InterruptedError:
            raise
        except Exception as e:      # noqa: BLE001
            from .journal import ecrire
            ecrire("ia locale", f"moteur carte graphique non installé : {e}")
        fait[0] += t
    noms = []
    from . import ia_partagee as IP
    for f in m["fichiers"]:
        cible = os.path.join(dossier_modele(cle), f["nom"])
        if not os.path.exists(cible):
            src = deja_ailleurs(f, verifier=True)          # déjà téléchargé par un logiciel PhilFactory : repris, pas retéléchargé
            if src:
                progression and progression(min(0.99, fait[0] / total), _("Repris de {d} (déjà téléchargé)", d=os.path.dirname(os.path.dirname(src))))
                IP.placer(src, cible, None, arret)
            else:
                _telecharger(f["url"], cible, f.get("taille", 0), f.get("sha256", ""), prog_part(f.get("taille", 0), m["nom"]), arret)
                fait[0] += f.get("taille", 0)
        noms.append(f["nom"])
    if _COMMUN:
        IP.noter(_COMMUN, cle, LOGICIEL, [{"nom": f["nom"], "taille": f.get("taille", 0), "sha256": f.get("sha256", "")} for f in m["fichiers"]])
    _noter(cle, {"genre": g, "nom": m["nom"], "fichiers": noms, "roles": {f["role"]: f["nom"] for f in m["fichiers"]},
                 "taille": m.get("taille", 0), "date": time.strftime("%Y-%m-%d"),
                 "empreintes": {f["nom"]: f.get("sha256", "") for f in m["fichiers"]}, "version": m.get("version", "")})
    progression and progression(1.0, m["nom"])
    return True


def adopter():
    """Modèles déjà présents dans le dossier commun (téléchargés par un autre logiciel PhilFactory) : notés installés
    ici quand leur moteur l'est aussi. Renvoie les clefs reprises."""
    if not _COMMUN:
        return []
    pris = []
    for cle, m in modeles(avec_essai=True).items():
        if installe(cle) or not m.get("fichiers"):
            continue
        d = dossier_modele(cle)
        if not all(os.path.isfile(os.path.join(d, f["nom"])) and (not f.get("taille") or os.path.getsize(os.path.join(d, f["nom"])) == f["taille"])
                   for f in m["fichiers"]):
            continue
        mg = moteur_du_modele(m)
        if mg and not moteur_installe(mg):
            continue
        _noter(cle, {"genre": m["genre"], "nom": m["nom"], "fichiers": [f["nom"] for f in m["fichiers"]],
                     "roles": {f["role"]: f["nom"] for f in m["fichiers"]}, "taille": m.get("taille", 0),
                     "date": time.strftime("%Y-%m-%d"), "repris": True,
                     "empreintes": {f["nom"]: f.get("sha256", "") for f in m["fichiers"]}, "version": m.get("version", "")})
        from . import ia_partagee as IP
        IP.noter(_COMMUN, cle, LOGICIEL)
        pris.append(cle)
    return pris


def supprimer(cle):
    """Retire un modèle ; quand plus aucun modèle d'un genre ne reste, son moteur part aussi."""
    e = etat().get(cle) or {}
    autres = []
    if _COMMUN:                                        # dossier commun : jamais effacé sous les pieds d'un autre logiciel
        from . import ia_partagee as IP
        IP.noter(_COMMUN, cle, LOGICIEL, utilise=False)
        autres = IP.autres_utilisateurs(_COMMUN, cle, LOGICIEL)
    if not autres:
        shutil.rmtree(dossier_modele(cle), ignore_errors=True)
    _noter(cle, None)
    info = modeles(avec_essai=True).get(cle) or {"genre": e.get("genre")}
    mg, mgpu = moteur_du_modele(info), moteur_gpu_du_modele(info)
    if mg and not any(moteur_du_modele(modeles(avec_essai=True).get(c) or {"genre": etat()[c].get("genre")}) == mg for c in installes()):
        for m in (mg, mgpu) if mgpu else (mg,):
            shutil.rmtree(dossier_moteur(m), ignore_errors=True)
            _noter(f"moteur_{m}", None)
    shutil.rmtree(os.path.join(dossier(), "tmp"), ignore_errors=True)


# ------------------------------------------------------------------ ménagement du poste
def coeurs(params=None):
    n = os.cpu_count() or 2
    if (params or {}).get("ia_poste_leger", True):
        return max(1, n // 2)
    return max(1, n - 1)


def _options_processus():
    """Priorité basse, pas de fenêtre de console."""
    if sys.platform == "win32":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        return {"startupinfo": si, "creationflags": 0x08000000 | 0x00004000}     # CREATE_NO_WINDOW | BELOW_NORMAL
    return {"preexec_fn": lambda: os.nice(10)}


def _env(genre):
    env = dict(os.environ)
    d = dossier_moteur(genre)
    cle = "PATH" if sys.platform == "win32" else "LD_LIBRARY_PATH"
    env[cle] = d + (os.pathsep + env[cle] if env.get(cle) else "")
    return env


def _port_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


# ------------------------------------------------------------------ vision (llama-server)
class ServeurVision:
    """Lance llama-server pour la durée d'un travail, puis l'arrête :

        with ServeurVision("vision_leger", params) as s:
            texte = s.generer("Décris", [png])
    """

    def __init__(self, cle=None, params=None, contexte=8192):
        self.params = params or {}
        self.cle = cle or modele_actif("vision", self.params)
        if not self.cle or not installe(self.cle):
            raise ErreurIA(_("Aucun modèle de vision installé sur ce poste (Préférences › IA locale)."))
        if not moteur_installe("vision"):
            raise ErreurIA(_("Moteur de vision absent : décochez puis recochez le modèle dans Préférences › IA locale."))
        self.contexte = contexte
        self.mode = ""          # "gpu" (carte graphique, Vulkan) ou "cpu"
        self.peripherique = None
        self.proc = None
        self.port = None
        self.journal = os.path.join(dossier(), "journal_vision.txt")

    def __enter__(self):
        self.demarrer()
        return self

    def __exit__(self, *exc):
        self.arreter()

    def demarrer(self, delai=300):
        """Carte graphique d'abord si elle est là ; au moindre souci, le processeur prend le relais."""
        if self.params.get("ia_gpu", True) is not False and moteur_installe("vision_gpu") and carte_graphique():
            try:
                self._demarrer("vision_gpu", delai)
                self.mode = "gpu"
                return
            except ErreurIA as e:
                from .journal import ecrire
                ecrire("ia locale", f"carte graphique indisponible, passage au processeur : {e}")
                self.arreter()
        self._demarrer("vision", delai)
        self.mode = "cpu"

    def _demarrer(self, moteur, delai):
        roles = etat()[self.cle]["roles"]
        d = dossier_modele(self.cle)
        self.port = _port_libre()
        cmd = [executable(moteur), "-m", os.path.join(d, roles["modele"]), "--mmproj", os.path.join(d, roles["mmproj"]),
               "--host", "127.0.0.1", "--port", str(self.port), "-t", str(coeurs(self.params)), "-c", str(self.contexte), "-np", "1",
               "-ngl", "99" if moteur == "vision_gpu" else "0"]
        if moteur == "vision_gpu":
            self.peripherique = peripherique_vulkan()
            if self.peripherique:            # portables à deux cartes : la carte dédiée, jamais la puce Intel intégrée
                cmd += ["--device", self.peripherique[0]]
        self._log = open(self.journal, "w", encoding="utf-8", errors="replace")
        self.proc = subprocess.Popen(cmd, cwd=dossier_moteur(moteur), env=_env(moteur), stdout=self._log, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL, **_options_processus())
        debut = time.time()
        while time.time() - debut < delai:
            if self.proc.poll() is not None:
                raise ErreurIA(_("Le moteur de vision s'est arrêté au démarrage : {t}", t=self._fin_journal()))
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=3) as r:
                    if r.status == 200:
                        return
            except Exception:       # noqa: BLE001 : modèle en cours de chargement
                pass
            time.sleep(0.5)
        self.arreter()
        raise ErreurIA(_("Le moteur de vision met trop de temps à démarrer."))

    def _fin_journal(self):
        try:
            self._log.flush()
            with open(self.journal, encoding="utf-8", errors="replace") as f:
                return f.read()[-400:]
        except OSError:
            return ""

    def generer(self, consigne, images=(), systeme="", json_attendu=False, delai=900, max_jetons=2000):
        contenu = [{"type": "text", "text": consigne}]
        for img in images:
            mime = "image/png" if img[:4] == b"\x89PNG" else "image/jpeg"
            contenu.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64," + base64.b64encode(img).decode()}})
        messages = ([{"role": "system", "content": systeme}] if systeme else []) + [{"role": "user", "content": contenu}]
        corps = {"messages": messages, "temperature": 0.4, "max_tokens": max_jetons, "stream": False}
        if json_attendu:
            corps["response_format"] = {"type": "json_object"}
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/v1/chat/completions", data=json.dumps(corps).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=delai) as r:
                d = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise ErreurIA(_("Le moteur de vision a refusé : {e}", e=e.read().decode("utf-8", "replace")[:300])) from e
        global DERNIERE_FIN
        DERNIERE_FIN = d["choices"][0].get("finish_reason") or ""          # 1.4.16 : "length" = réponse coupée
        return d["choices"][0]["message"]["content"] or ""

    def arreter(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(5)
        self.proc = None
        try:
            self._log.close()
        except Exception:       # noqa: BLE001
            pass


DERNIERE_FIN = ""


def generer_vision(consigne, images=(), systeme="", json_attendu=False, params=None, cle=None, delai=900):
    """Un travail complet : démarrer, demander, arrêter."""
    with ServeurVision(cle, params) as s:
        return s.generer(consigne, images, systeme, json_attendu, delai)


# ------------------------------------------------------------------ voix (whisper-cli)
def transcrire(wav, cle=None, langue="fr", params=None, progression=None, arret=lambda: False, mots=False):
    """Transcription d'un WAV 16 kHz mono : [(debut_s, fin_s, texte)] ; avec mots=True :
    [(debut_s, fin_s, texte, [(debut_s, fin_s, mot), ...])] (karaoké, doublage)."""
    cle = cle or modele_actif("whisper", params)
    if not cle or not installe(cle):
        raise ErreurIA(_("Aucun modèle de voix installé sur ce poste (Préférences › IA locale)."))
    if not moteur_installe("whisper"):
        raise ErreurIA(_("Moteur de voix absent : décochez puis recochez le modèle dans Préférences › IA locale."))
    modele = os.path.join(dossier_modele(cle), etat()[cle]["roles"]["modele"])
    racine_tmp = os.path.join(dossier(), "tmp")
    os.makedirs(racine_tmp, exist_ok=True)
    tmp = tempfile.mkdtemp(dir=racine_tmp)
    base = os.path.join(tmp, "transcription")
    cmd = [executable("whisper"), "-m", modele, "-f", wav, "-l", langue or "auto", "-t", str(coeurs(params)), "-ojf" if mots else "-oj", "-of", base, "-pp"]
    proc = subprocess.Popen(cmd, cwd=dossier_moteur("whisper"), env=_env("whisper"), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                            stdin=subprocess.DEVNULL, text=True, errors="replace", **_options_processus())
    fin = []

    def lire():
        for ligne in proc.stderr:
            fin.append(ligne)
            del fin[:-20]
            if "progress" in ligne and "%" in ligne and progression:
                try:
                    progression(int(ligne.rsplit("=", 1)[-1].strip().rstrip("%")) / 100)
                except ValueError:
                    pass
    t = threading.Thread(target=lire, daemon=True)
    t.start()
    try:
        while proc.poll() is None:
            if arret():
                proc.kill()
                raise InterruptedError()
            time.sleep(0.3)
        t.join(5)
        if proc.returncode != 0 or not os.path.exists(base + ".json"):
            raise ErreurIA(_("La transcription a échoué : {t}", t="".join(fin)[-400:]))
        with open(base + ".json", encoding="utf-8", errors="replace") as f:
            d = json.load(f)
        out = []
        for s in d.get("transcription", []):
            o = s.get("offsets") or {}
            texte = (s.get("text") or "").strip()
            if texte and not (texte.startswith("[") and texte.endswith("]")):
                seg = (o.get("from", 0) / 1000.0, o.get("to", 0) / 1000.0, texte)
                out.append(seg + (mots_segment(s.get("tokens") or [], seg),) if mots else seg)
        return out
    finally:
        try:
            proc.stderr.close()
        except Exception:       # noqa: BLE001
            pass
        shutil.rmtree(tmp, ignore_errors=True)


def mots_segment(jetons, seg):
    """Regroupe les jetons de whisper.cpp (morceaux de mots, l'espace en tête marque un nouveau mot) en mots datés."""
    out = []
    for j in jetons:
        t = j.get("text") or ""
        if not t.strip() or (t.strip().startswith("[_") and t.strip().endswith("]")) or t.strip().startswith("<|"):
            continue
        o = j.get("offsets") or {}
        a, b = o.get("from", 0) / 1000.0, o.get("to", 0) / 1000.0
        if out and not t.startswith(" "):           # suite du mot précédent (ou ponctuation collée)
            out[-1] = (out[-1][0], max(out[-1][1], b), out[-1][2] + t)
        else:
            out.append((a, b, t.strip()))
    if not out:     # pas de jetons : mots répartis à parts égales
        m = seg[2].split()
        pas = (seg[1] - seg[0]) / max(1, len(m))
        out = [(seg[0] + i * pas, seg[0] + (i + 1) * pas, w) for i, w in enumerate(m)]
    return out


# ------------------------------------------------------------------ voix de synthèse (Piper)
def synthese(texte, sortie_wav, cle=None, params=None, vitesse=1.0, silence=None, expressivite=None):
    """Lit le texte avec une voix locale (Piper) ; écrit un WAV. vitesse > 1 : plus rapide. silence : pause entre les
    phrases (s) ; expressivite : 0 (plat) à 1 (très varié), pour le phrasé (0.9.21)."""
    cle = cle or modele_actif("voix", params)
    if not cle or not installe(cle):
        raise ErreurIA(_("Aucune voix de synthèse installée sur ce poste (Préférences › IA locale)."))
    if not moteur_installe("voix"):
        raise ErreurIA(_("Moteur de voix absent : décochez puis recochez la voix dans Préférences › IA locale."))
    roles = etat()[cle]["roles"]
    modele = os.path.join(dossier_modele(cle), roles["modele"])
    cmd = [executable("voix"), "--model", modele, "--output_file", sortie_wav, "--length_scale", f"{1.0 / max(0.5, min(2.0, vitesse)):.3f}"]
    if roles.get("config"):
        cmd += ["--config", os.path.join(dossier_modele(cle), roles["config"])]
    if expressivite is not None:
        e = max(0.0, min(1.0, float(expressivite)))
        cmd += ["--noise_scale", f"{0.35 + 0.6 * e:.3f}", "--noise_w", f"{0.4 + 0.6 * e:.3f}"]
    opts = dict(cwd=dossier_moteur("voix"), env=_env("voix"), capture_output=True, timeout=600,
                **{k: v for k, v in _options_processus().items() if k != "preexec_fn"})
    phrases = decouper_phrases(texte) if silence is not None else []
    if len(phrases) > 1:
        # 1.2.3 : le nouveau Piper (piper1-gpl) n'a plus --sentence_silence ; une phrase par ligne, un fichier par phrase
        # (--output_dir, valable aussi pour l'ancien moteur), recollés ici avec la pause demandée
        i = cmd.index("--output_file")
        dossier_phrases = sortie_wav + ".phrases"
        shutil.rmtree(dossier_phrases, ignore_errors=True)
        os.makedirs(dossier_phrases)
        cmd_d = cmd[:i] + ["--output_dir", dossier_phrases] + cmd[i + 2:]
        try:
            r = subprocess.run(cmd_d, input="\n".join(phrases).encode("utf-8") + b"\n", **opts)
            wavs = [x.strip() for x in r.stdout.decode("utf-8", "replace").splitlines() if x.strip().lower().endswith(".wav")]
            wavs = [w if os.path.isabs(w) else os.path.join(dossier_phrases, os.path.basename(w)) for w in wavs]
            if len(wavs) != len(phrases):      # chemins non écrits : les fichiers portent l'heure, l'ordre suffit
                wavs = sorted((os.path.join(dossier_phrases, f) for f in os.listdir(dossier_phrases) if f.endswith(".wav")),
                              key=lambda f: (len(os.path.basename(f)), os.path.basename(f)))
            if r.returncode != 0 or len(wavs) != len(phrases) or not all(os.path.exists(w) for w in wavs):
                raise ErreurIA(_("La voix de synthèse a échoué : {t}", t=r.stderr.decode("utf-8", "replace")[-300:]))
            for w in wavs:
                en_pcm16(w)
            recoller_wav(wavs, sortie_wav, max(0.0, float(silence)))
        finally:
            shutil.rmtree(dossier_phrases, ignore_errors=True)
        return sortie_wav
    r = subprocess.run(cmd, input=texte.encode("utf-8"), **opts)
    if r.returncode != 0 or not os.path.exists(sortie_wav):
        raise ErreurIA(_("La voix de synthèse a échoué : {t}", t=r.stderr.decode("utf-8", "replace")[-300:]))
    en_pcm16(sortie_wav)
    return sortie_wav


def en_pcm16(chemin):
    """1.2.3 : le nouveau Piper écrit des WAV en virgule flottante (format 3), que le module wave ne lit pas : on les remet
    en 16 bits entiers, sur place. Un WAV déjà en entiers n'est pas touché."""
    import struct
    with open(chemin, "rb") as f:
        donnees = f.read()
    if donnees[:4] != b"RIFF" or donnees[8:12] != b"WAVE":
        return chemin
    i, fmt, pcm = 12, None, None
    while i + 8 <= len(donnees):
        nom, taille = donnees[i:i + 4], struct.unpack("<I", donnees[i + 4:i + 8])[0]
        corps = donnees[i + 8:i + 8 + taille]
        if nom == b"fmt ":
            fmt = corps
        elif nom == b"data":
            pcm = corps        # taille « en flux » (0x7FFFFFFF) dans l'en-tête du nouveau Piper : la tranche s'arrête au bout du fichier
        i += 8 + taille + (taille & 1)
    if not fmt or pcm is None:
        return chemin
    code, canaux, taux = struct.unpack("<HHI", fmt[:8])
    bits = struct.unpack("<H", fmt[14:16])[0]
    if code == 0xFFFE and len(fmt) >= 26:          # WAVE_FORMAT_EXTENSIBLE : le vrai format est dans le sous-format
        code = struct.unpack("<H", fmt[24:26])[0]
    if code != 3 or bits not in (32, 64):
        return chemin
    import numpy as np
    x = np.frombuffer(pcm[:len(pcm) - len(pcm) % (bits // 8)], dtype="<f4" if bits == 32 else "<f8")
    x = (np.clip(np.nan_to_num(x), -1.0, 1.0) * 32767.0).round().astype("<i2")
    import wave
    with wave.open(chemin, "wb") as w:
        w.setnchannels(canaux)
        w.setsampwidth(2)
        w.setframerate(taux)
        w.writeframes(x.tobytes())
    return chemin


def decouper_phrases(texte):
    """Phrases d'un texte (fin : . ! ? … ou retour à la ligne), sans les vides."""
    import re
    morceaux = re.split(r"(?<=[.!?…])\s+|\n+", texte or "")
    return [m.strip() for m in morceaux if m and m.strip()]


def recoller_wav(wavs, sortie, silence):
    """Recolle des WAV de même format, avec `silence` secondes de silence entre deux."""
    import wave
    with wave.open(wavs[0]) as w0:
        p = w0.getparams()
    blanc = b"\x00" * (int(p.framerate * silence) * p.sampwidth * p.nchannels)
    with wave.open(sortie, "wb") as o:
        o.setnchannels(p.nchannels)
        o.setsampwidth(p.sampwidth)
        o.setframerate(p.framerate)
        for k, f in enumerate(wavs):
            with wave.open(f) as w:
                if k:
                    o.writeframes(blanc)
                o.writeframes(w.readframes(w.getnframes()))


# ------------------------------------------------------------------ détourage (onnxruntime)
_sessions = {}


def onnx_present():
    try:
        import onnxruntime    # noqa: F401
        return True
    except ImportError:
        return False


def masque_personne(img_bgr, cle=None, params=None):
    """Masque 0..255 (H x L) de la personne, avec un modèle U²-Net installé. None si aucun modèle."""
    import numpy as np
    cle = cle or modele_actif("detourage", params)
    if not cle or not installe(cle) or not onnx_present():
        return None
    s = _sessions.get(cle)
    if s is None:
        import onnxruntime as ort
        o = ort.SessionOptions()
        o.intra_op_num_threads = coeurs(params)
        o.inter_op_num_threads = 1
        s = ort.InferenceSession(os.path.join(dossier_modele(cle), etat()[cle]["roles"]["modele"]), o, providers=["CPUExecutionProvider"])
        _sessions[cle] = s
    import cv2
    H, L = img_bgr.shape[:2]
    rgb = cv2.cvtColor(cv2.resize(img_bgr, (320, 320), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB).astype(np.float32)
    rgb /= max(float(rgb.max()), 1e-6)
    rgb = (rgb - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
    x = rgb.transpose(2, 0, 1)[None].astype(np.float32)
    sortie = s.run(None, {s.get_inputs()[0].name: x})[0][0, 0]
    mi, ma = float(sortie.min()), float(sortie.max())
    m = (sortie - mi) / max(ma - mi, 1e-6)
    m = np.clip((m - 0.3) / 0.4, 0.0, 1.0)      # contraste : pas de personne à moitié transparente ni de fond fantôme
    return cv2.resize((m * 255).astype(np.uint8), (L, H), interpolation=cv2.INTER_LINEAR)
