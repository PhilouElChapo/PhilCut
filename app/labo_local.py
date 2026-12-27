"""1.4.73 : calculs « Labo » sur ce poste, gratuits, lancés par le Python portable du moteur « levres ».

- chanter_avec_ma_voix : la voix d'un morceau est séparée de la musique (Demucs), convertie vers le timbre d'une voix de
  référence (Seed-VC, modèle fait pour le chant : mélodie et paroles gardées), puis remise sur la musique ;
- refaire_lumiere : IC-Light refait l'éclairage d'un objet détouré (son contour est gardé).

Les modèles s'installent dans Préférences › IA locale (dossier commun à tous les logiciels PhilFactory) ; seul le petit
moteur Labo (quelques Mo) se met à jour au clic qui lance un calcul. Un calcul n'est jamais lancé tout seul.
"""
import os, shutil, subprocess, sys, tempfile

from .langue import _

MODELES = {"voixchant": "voixchant_local", "lumiere": "lumiere_local", "masques_video": "suivi_sam2_local",
           "effacer_video": "effacer_video_local", "instruments": "instruments_deformer"}
COMMANDES = {"voixchant": "voix", "lumiere": "lumiere", "masques_video": "masques", "effacer_video": "effacer", "instruments": "instruments"}
NOMS = {"voixchant": _("Chanter avec ma voix (sur ce poste)"),
        "lumiere": _("Refaire la lumière d'un objet (sur ce poste)"),
        "masques_video": _("Suivre un objet sur tout un plan (SAM 2.1, sur ce poste)"),
        "effacer_video": _("Effacer un objet dans une vidéo (MiniMax-Remover, sur ce poste)"),
        "instruments": _("Séparer 12 instruments (DeFormer, sur ce poste)")}
TAILLES = {"voixchant": _("environ 2,5 Go, plus le moteur « Lèvres » s'il n'est pas déjà là"),
           "lumiere": _("environ 4 Go, plus le moteur « Lèvres » s'il n'est pas déjà là"),
           "masques_video": _("environ 160 Mo, plus le moteur « Lèvres » s'il n'est pas déjà là"),
           "effacer_video": _("environ 3 Go, plus le moteur « Lèvres » s'il n'est pas déjà là"),
           "instruments": _("environ 200 Mo, plus le moteur « Lèvres » s'il n'est pas déjà là")}
# ressemblance : de « libre » à « très proche » (force du guidage de Seed-VC vers la voix de référence)
RESSEMBLANCE = {"libre": 0.3, "proche": 0.7, "tres_proche": 1.0}


def pret(genre):
    from . import packs_ia as P
    return P.installe(MODELES[genre]) and P.moteur_installe("labo") and P.moteur_installe("levres")


def manque(genre):
    """Phrase qui dit ce qui manque pour calculer sur ce poste, ou ""."""
    if sys.platform != "win32" and not os.environ.get("PHILCUT_LABO_PYTHON"):
        return _("Ce calcul sur ce poste existe pour l'instant sous Windows seulement.")
    if not os.environ.get("PHILCUT_LABO_PYTHON") and not pret(genre):
        return _("A installer une fois : Edition › Préférences › IA locale, « {n} » ({t}).", n=NOMS[genre], t=TAILLES[genre])
    return ""


def a_completer(cle_genre, role):
    """1.4.75 : un modèle déjà installé auquel le catalogue a ajouté un fichier (ex. IC-Light « fbc » pour Harmoniser).
    Renvoie la taille à télécharger (octets), ou 0."""
    if os.environ.get("PHILCUT_LABO_MODELES"):
        return 0
    from . import packs_ia as P
    cle = MODELES[cle_genre]
    if not P.installe(cle):
        return 0
    if role in ((P.etat().get(cle) or {}).get("roles") or {}):
        return 0
    m = P.modeles(avec_essai=True).get(cle) or {}
    return sum(f.get("taille", 0) for f in m.get("fichiers", []) if f.get("role") == role) or 1


def completer(cle_genre, progression=None, arret=lambda: False):
    """Télécharge seulement les fichiers qui manquent (les autres sont gardés)."""
    from . import packs_ia as P
    return P.installer(MODELES[cle_genre], progression, arret)


def lent():
    """Phrase d'avertissement quand il n'y a pas de carte NVIDIA (le calcul marche, mais sur le processeur), sinon ""."""
    from . import packs_ia as P
    carte = (P.carte_graphique() or "").lower()
    if any(x in carte for x in ("nvidia", "geforce", "rtx", "gtx", "quadro")):
        return ""
    return _("Pas de carte NVIDIA sur ce poste : le calcul se fera sur le processeur, beaucoup plus lentement (plusieurs "
             "minutes, voire bien plus).")


def _commande(genre, arguments, roles_en_plus=None):
    from . import packs_ia as P
    exe = os.environ.get("PHILCUT_LABO_PYTHON") or P.executable("levres")
    script = os.environ.get("PHILCUT_LABO_SCRIPT") or P.executable("labo")
    cle = MODELES[genre]
    roles = (P.etat().get(cle) or {}).get("roles") or {}
    d = P.dossier_modele(cle)
    mod = []
    for r, nom in roles.items():
        mod += ["--modele", f"{r}={os.path.join(d, nom)}"]
    if os.environ.get("PHILCUT_LABO_MODELES"):          # essais : rôles donnés directement
        mod = []
        for x in os.environ["PHILCUT_LABO_MODELES"].split(";"):
            if x:
                mod += ["--modele", x]
    for r, ch in (roles_en_plus or {}).items():          # 1.4.146 : un rôle remplacé (le dernier donné l'emporte)
        if ch:
            mod += ["--modele", f"{r}={ch}"]
    return [exe, script, COMMANDES[genre]] + arguments + mod


# 1.4.201 (Philippe, 25/12 : le chant d'Archangel pas refait, « No module named 'pkg_resources' » malgré la 1.4.163) : le Python portable de
# Windows a un fichier « python310._pth » : il ignore alors PYTHONPATH, et le remplaçant n'était jamais trouvé. Il est donc mis dans le
# chemin de l'intérieur, avant de lancer le même script
AMORCE = ("import os, runpy, sys; s, d = sys.argv[1], sys.argv[2]; sys.argv = [s] + sys.argv[3:]; "
          "sys.path.insert(0, os.path.dirname(os.path.abspath(s))); sys.path.append(d); runpy.run_path(s, run_name='__main__')")


def avec_secours(cmd):
    """La même commande, avec le remplaçant de pkg_resources à portée du script."""
    return [cmd[0], "-c", AMORCE, cmd[1], dossier_secours()] + cmd[2:]


_sans_pkg = False                 # vu manquant une fois : les calculs suivants ne repassent pas par l'échec


def lire_ligne(ligne):
    from .levres import lire_ligne as L
    return L(ligne)


def dossier_secours():
    """1.4.163 : dossier qui contient le remplaçant de pkg_resources (copié depuis pkg_resources_secours.py)."""
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "labo_secours")
    os.makedirs(d, exist_ok=True)
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pkg_resources_secours.py")
    dst = os.path.join(d, "pkg_resources.py")
    try:
        if os.path.exists(src):
            if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
                with open(src, encoding="utf-8") as f, open(dst, "w", encoding="utf-8") as g:
                    g.write(f.read())
        elif not os.path.exists(dst):                     # paquet sans le fichier source : écrit depuis le module
            import inspect
            from . import pkg_resources_secours as P
            with open(dst, "w", encoding="utf-8") as g:
                g.write(inspect.getsource(P))
    except (OSError, TypeError):
        pass
    return d


def manque_pkg_resources(lignes):
    return any("pkg_resources" in x and ("No module named" in x or "ModuleNotFoundError" in x) for x in lignes)


def lancer(genre, arguments, progression=None, arret=lambda: False, debut=0.0, fin=1.0, roles_en_plus=None):
    """Lance le script du Labo ; la progression (0 à 1) est ramenée entre `debut` et `fin`.
    1.4.163 (Philippe, 19/12 : « No module named 'pkg_resources' ») : si le moteur échoue faute de pkg_resources (setuptools
    récent), il est relancé une fois avec un remplaçant de ce module."""
    global _sans_pkg
    if _sans_pkg:
        return _lancer(genre, arguments, progression, arret, debut, fin, roles_en_plus, secours=True)
    try:
        return _lancer(genre, arguments, progression, arret, debut, fin, roles_en_plus, secours=False)
    except _SansPkgResources:
        _sans_pkg = True
        from .journal import ecrire
        ecrire("labo", f"{genre} : pkg_resources absent, nouvel essai avec le remplaçant")
        return _lancer(genre, arguments, progression, arret, debut, fin, roles_en_plus, secours=True)


class _SansPkgResources(RuntimeError):
    pass


def _lancer(genre, arguments, progression=None, arret=lambda: False, debut=0.0, fin=1.0, roles_en_plus=None, secours=False):
    from .journal import ecrire
    m = manque(genre)
    if m:
        raise RuntimeError(m)
    if not os.environ.get("PHILCUT_LABO_SCRIPT"):
        from . import packs_ia as P
        try:
            perime = P.moteur_perime("labo")
        except Exception:      # noqa: BLE001
            perime = False
        if perime:              # petit moteur (quelques Mo) : mis à jour au clic qui lance le calcul, annoncé
            progression and progression(debut, _("Mise à jour du moteur Labo (quelques Mo)…"))
            P.installer_moteur("labo", None, arret, forcer=True)
    cmd = _commande(genre, arguments, roles_en_plus)
    dossier = os.path.dirname(cmd[1])
    if secours:
        cmd = avec_secours(cmd)
    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    options = {"creationflags": 0x08000000} if os.name == "nt" else {}
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                         env=env, cwd=dossier, **options)
    message, dernieres = "", []
    try:
        for ligne in p.stdout:
            dernieres = (dernieres + [ligne.rstrip()])[-40:]
            if arret():
                p.kill()
                raise InterruptedError
            lu = lire_ligne(ligne)
            if lu is None:
                continue
            f, texte = lu
            if f is None:
                message = texte
            elif progression:
                progression(debut + (fin - debut) * f, texte)
        code = p.wait()
    finally:
        if p.poll() is None:
            p.kill()
        p.stdout.close()
    if code != 0:
        ecrire("labo", f"{genre} : " + " | ".join(dernieres[-12:]))
        if not secours and (manque_pkg_resources(dernieres) or "pkg_resources" in (message or "")):
            raise _SansPkgResources(message)
        raise RuntimeError(message or _("Le calcul sur ce poste a échoué (voir le journal des plantages et erreurs)."))


# ------------------------------------------------------------------------------------------------------ chanter

def convertir_voix(source, reference, sortie, ressemblance=0.7, demi_tons=0, pas=30, progression=None, arret=lambda: False,
                   debut=0.0, fin=1.0, modele=""):
    """La voix chantée `source` prend le timbre de `reference` ; mélodie et paroles gardées. Renvoie `sortie` (WAV).
    1.4.146 : `modele` : le modèle entraîné sur cette voix (fiche de la bibliothèque), à la place du modèle général."""
    lancer("voixchant", ["--source", source, "--reference", reference, "--sortie", sortie, "--pas", str(int(pas)),
                         "--ressemblance", f"{float(ressemblance):.2f}", "--demi-tons", str(int(demi_tons))],
           progression, arret, debut, fin, roles_en_plus={"dit": modele} if modele else None)
    if not os.path.exists(sortie):
        raise RuntimeError(_("Aucune voix n'a été produite."))
    return sortie


def hauteur_mediane(chemin, secondes=90):
    """La hauteur habituelle d'une voix seule (Hz), 0 si on n'entend pas de voix."""
    import numpy as np
    from . import autotune as AT
    _t, f = AT.hauteurs(AT.lire_mono(chemin)[: int(secondes * AT.TAUX)])
    f = f[f > 0]
    return float(np.median(f)) if len(f) >= 20 else 0.0


def sans_chant(voix, musique):
    """La piste voix d'un morceau séparé ne contient-elle que des restes ? (très faible, ou 25 dB sous la musique) ; False si illisible."""
    import numpy as np
    from . import atelier_son as S

    def fort(f):
        y = np.abs(S.lire_tableau(f, 16000)).max(axis=1)
        n = len(y) // 1600                                   # par dixièmes de seconde : un couplet suffit, même après une longue introduction
        return 20 * np.log10(float(np.percentile(y[:n * 1600].reshape(n, 1600).max(axis=1), 90)) + 1e-9) if n else -180.0
    try:
        v, m = fort(voix), fort(musique)
    except Exception:      # noqa: BLE001
        return False
    return v < -45 or v < m - 25


def octave_pour(voix, reference):
    """1.4.197 (Philippe, 25/12 : voix de femme choisie, voix d'homme entendue) : un timbre de femme posé sur un chant d'homme, à la même
    hauteur, garde l'air d'un homme. L'octave (0, +12 ou -12 demi-tons) qui rapproche le chant de la voix choisie ; la mélodie ne change pas."""
    import math
    try:
        a, b = hauteur_mediane(voix), hauteur_mediane(reference)
    except Exception:      # noqa: BLE001 : hauteur illisible : la mélodie reste où elle est
        return 0
    if not a or not b:
        return 0
    ecart = 12 * math.log2(b / a)
    return 12 if ecart > 7 else -12 if ecart < -7 else 0


def pistes_de(sortie):
    """Où sont gardées, à part, la voix refaite et la musique d'un morceau chanté : {"voix": …, "musique": …} (chemins, présents ou non)."""
    d = os.path.join(dossier_sorties(), "pistes", os.path.splitext(os.path.basename(sortie))[0])
    return {"voix": os.path.join(d, "voix.flac"), "musique": os.path.join(d, "musique.flac")}


def chanter_avec_ma_voix(morceau, reference, sortie, ressemblance=0.7, demi_tons=0, garder=0.0, params=None,
                         progression=None, arret=lambda: False, separer=None, pas=30, modele=None):
    """Le morceau `morceau` chanté avec la voix de `reference` : voix séparée (Demucs), convertie (Seed-VC), remise sur la
    musique. demi_tons : un nombre, ou "auto" (l'octave de la voix choisie). `garder` (0 à 0,5) laisse entendre un peu de la voix d'origine sous la nouvelle. Renvoie `sortie` (WAV)."""
    from . import moteur
    from . import separation as S
    av = lambda f, t="": progression and progression(f, t)
    tmp = tempfile.mkdtemp(prefix="philcut-chant-")
    av(0.01, _("Séparation de la voix et de la musique…"))
    pistes = (separer or S.separer)(morceau, tmp, params=params,
                                    progression=lambda f, t="": av(0.01 + 0.24 * f, _("Séparation : {t}", t=t)), arret=arret)
    if sans_chant(pistes["voix"], pistes["musique"]):          # 1.4.213 : sinon la conversion rend un morceau sans voix, sans rien dire
        raise RuntimeError(_("On n'entend aucun chant dans ce morceau : il n'y a pas de voix à remplacer. Choisissez un morceau chanté, ou un "
                             "autre passage."))
    ref = os.path.join(tmp, "reference.wav")
    from . import voix_entrainement as VE
    try:                                   # 1.4.203 : 25 s où l'on entend vraiment la voix (avant : les 25 premières, souvent l'introduction)
        trouve = VE.echantillon(reference, ref)
    except Exception:      # noqa: BLE001 : fichier que le lecteur interne ne lit pas : on garde l'ancienne façon
        trouve = False
    if not trouve:
        moteur.lancer(["-y", "-v", "error", "-i", reference, "-t", "25", "-ac", "1", "-ar", "44100", ref])
    if demi_tons == "auto":
        demi_tons = octave_pour(pistes["voix"], ref)
        if demi_tons:
            av(0.25, _("Chant monté d'une octave pour cette voix…") if demi_tons > 0 else _("Chant descendu d'une octave pour cette voix…"))
    nouvelle = os.path.join(tmp, "voix_convertie.wav")
    if modele is None:                     # 1.4.146 : la voix entraînée de la fiche, si elle l'a été
        modele = VE.modele_de_reference(params, reference)
    convertir_voix(pistes["voix"], ref, nouvelle, ressemblance, demi_tons, pas, progression=progression, arret=arret,
                   debut=0.25, fin=0.95, modele=modele)
    av(0.96, _("Voix remise sur la musique…"))
    entrees = ["-i", pistes["musique"], "-i", nouvelle]
    filtre = "[0:a][1:a]amix=inputs=2:duration=longest:normalize=0[m]"
    g = max(0.0, min(0.5, float(garder)))
    if g > 0:
        entrees += ["-i", pistes["voix"]]
        filtre = f"[2:a]volume={g:.2f}[o];[0:a][1:a][o]amix=inputs=3:duration=longest:normalize=0[m]"
    # les « bruits » séparés (souffle, réverbération de l'ancienne voix) ne sont pas remis : la nouvelle voix reste nette
    moteur.lancer(["-y", "-v", "error"] + entrees + ["-filter_complex", filtre + ";[m]alimiter=limit=0.95[s]", "-map", "[s]",
                                                     "-ar", "44100", "-ac", "2", sortie])
    p = pistes_de(sortie)                      # 1.4.215 : la voix seule et la musique restent, pour les enregistrer ou les reprendre
    os.makedirs(os.path.dirname(p["voix"]), exist_ok=True)
    d = os.path.dirname(p["voix"])
    for src, cible in ((nouvelle, p["voix"]), (pistes["musique"], p["musique"]), (pistes["voix"], os.path.join(d, "origine.flac")),
                       (ref, os.path.join(d, "reference.wav"))):       # 1.4.217 : de quoi refaire un seul passage (table_voix)
        moteur.lancer(["-y", "-v", "error", "-i", src, "-ar", "44100", cible])
    from . import table_voix as TV
    TV.ecrire_recette(sortie, ressemblance=float(ressemblance), demi_tons=int(demi_tons), modele=modele or "")
    shutil.rmtree(tmp, ignore_errors=True)
    av(1.0, _("Terminé"))
    return sortie


def dossier_sorties():
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "chants")
    os.makedirs(d, exist_ok=True)
    return d


# ------------------------------------------------------------------------------------------------------ lumière

DIRECTIONS = (("gauche", _("De la gauche")), ("droite", _("De la droite")), ("haut", _("D'en haut")), ("bas", _("D'en bas")),
              ("aucune", _("Sans direction (la phrase seule)")))


def harmoniser(fond, compo, masque, consigne="", graine=12345, pas=20, progression=None, arret=lambda: False):
    """1.4.75 : IC-Light « fbc » : l'objet collé (masque) reprend la lumière du décor qui l'entoure ; puis une ombre de
    contact et un léger accord des couleurs. fond : l'image sans l'objet ; compo : l'image avec l'objet. Renvoie la compo."""
    import cv2
    import numpy as np
    from . import atelier_image as AI
    ys, xs = np.nonzero(masque > 30)
    if not len(xs):
        return compo
    h, w = masque.shape[:2]
    bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
    mx, my = int(bw * 0.6) + 16, int(bh * 0.6) + 16
    x0, y0, x1, y1 = max(0, xs.min() - mx), max(0, ys.min() - my), min(w, xs.max() + 1 + mx), min(h, ys.max() + 1 + my)
    tmp = tempfile.mkdtemp(prefix="philcut-harmoniser-")
    obj = np.dstack([compo[y0:y1, x0:x1, :3], masque[y0:y1, x0:x1]])
    e, f, s_ = (os.path.join(tmp, n) for n in ("objet.png", "decor.png", "sortie.png"))
    cv2.imwrite(e, obj)
    cv2.imwrite(f, fond[y0:y1, x0:x1, :3])
    lancer("lumiere", ["--image", e, "--fond", f, "--sortie", s_, "--consigne", consigne or "", "--graine", str(int(graine)),
                       "--pas", str(int(pas))], progression, arret, 0.0, 0.95)
    relit = cv2.imread(s_, cv2.IMREAD_UNCHANGED)
    if relit is None:
        raise RuntimeError(_("Aucune image n'a été produite."))
    out = compo.copy()
    a = masque[y0:y1, x0:x1].astype(np.float32)[..., None] / 255.0
    out[y0:y1, x0:x1, :3] = (relit[..., :3].astype(np.float32) * a + out[y0:y1, x0:x1, :3].astype(np.float32) * (1 - a)).astype(np.uint8)
    progression and progression(0.97, _("Ombre de contact…"))
    return AI.harmoniser_compo(fond, out, masque, force=0.25, ombre=True)


def refaire_lumiere(img, direction="gauche", consigne="", graine=12345, pas=25, progression=None, arret=lambda: False):
    """Image BGRA d'un objet détouré → même objet, lumière refaite (même contour). Renvoie l'image BGRA."""
    import cv2
    tmp = tempfile.mkdtemp(prefix="philcut-lumiere-")
    e, s = os.path.join(tmp, "objet.png"), os.path.join(tmp, "lumiere.png")
    cv2.imwrite(e, img)
    lancer("lumiere", ["--image", e, "--sortie", s, "--direction", direction, "--consigne", consigne or "",
                       "--graine", str(int(graine)), "--pas", str(int(pas))], progression, arret)
    out = cv2.imread(s, cv2.IMREAD_UNCHANGED)
    if out is None:
        raise RuntimeError(_("Aucune image n'a été produite."))
    if out.shape[2] == 3:
        out = cv2.cvtColor(out, cv2.COLOR_BGR2BGRA)
        out[..., 3] = img[..., 3] if img.shape[2] == 4 else 255
    return out
