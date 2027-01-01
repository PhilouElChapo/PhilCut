"""1.4.26 : CONSTRUCTION PAS A PAS d'une séquence de l'assistant (idée de Philippe, 01/12 : « on lance d'abord la vidéo du
plan 1 ; on reprend son image de fin, qui devient l'image de départ du plan 2, etc. »).

Avant, toutes les images de départ et de fin étaient inventées à l'avance, puis toutes les vidéos partaient d'un coup : la
vidéo n'avait jamais « vu » ces images (faux lieux, objets disparus, personnes en double). Ici :
  - une seule image est composée avant la vidéo : le départ du plan 1 ;
  - un plan est fabriqué, regardé, puis gardé ; l'utilisateur choisit parmi ses dernières images celle sur laquelle le plan
    suivant démarre (la vidéo du plan est coupée exactement là) ;
  - si le plan suivant change de cadrage, son départ est recomposé A PARTIR de cette image (même décor, même tenue) ;
  - les fiches des personnes et du lieu restent jointes à chaque plan : elles freinent la dérive d'image en image ;
  - refaire un plan défait ceux d'après (leurs vidéos restent dans les prises) : ils repartiront de sa nouvelle fin.
Rien n'est payé sans clic : chaque plan a son bouton, avec son prix."""
import os
import subprocess
import re
import shutil
import time

from .langue import _

N_IMAGES = 4          # images proposées à la fin d'un plan
FENETRE = 0.6         # secondes de la fin du plan où on les prend


def actif(seq):
    return bool(seq.get("pas_a_pas"))


def activer(seq, on=True):
    """Passe la séquence en construction pas à pas (ou en revient). Ce qui était réglé avant est gardé et rendu au retour."""
    plans = seq.get("plans") or []
    if on:
        seq["pas_a_pas"] = True
        if "continu" in seq and "_continu_avant" not in seq:
            seq["_continu_avant"] = seq["continu"]
        seq["continu"] = False                              # un plan par calcul
        for i, pl in enumerate(plans):
            _regler(seq, i, pl)
    elif not seq.get("pas_a_pas"):
        seq["pas_a_pas"] = False
    else:
        seq["pas_a_pas"] = False
        if "_continu_avant" in seq:
            seq["continu"] = seq.pop("_continu_avant")
        else:
            seq.pop("continu", None)
        for pl in plans:
            av = pl.pop("_avant_pas", None)
            if av and not (pl.get("fichier") and os.path.exists(pl["fichier"])):
                pl.update(av)
    return seq


def _regler(seq, i, pl):
    """Un plan de la construction pas à pas : pas d'image clef inventée ; à partir du plan 2, départ = fin du plan d'avant."""
    if pl.get("fin_reelle"):                                # la fin réelle d'un raccord entre deux rushes reste imposée
        return
    if "_avant_pas" not in pl:
        pl["_avant_pas"] = {k: pl.get(k) for k in ("image", "image_fin", "enchainer", "clef", "sans_fin")}
    pl["clef"], pl["sans_fin"], pl["image_fin"] = False, True, ""
    if i > 0:
        pl["enchainer"] = True
        if not pl.get("depart_suite") and not (pl.get("fichier") and os.path.exists(pl["fichier"])):
            pl["image"] = ""                                # une image de départ inventée à l'avance ne sert plus


def regler(seq):
    """A appeler quand les plans ont changé (ajout, analyse refaite) : les nouveaux plans suivent la même règle."""
    if not actif(seq):
        return seq
    plans = seq.get("plans") or []
    for i, pl in enumerate(plans):
        _regler(seq, i, pl)
    # 1.4.228 (Philippe, 28/12 23h33 : « il reste à fabriquer le plan 1 alors que le 2 a été fait ? ») : un plan dont la suite est déjà filmée
    # est gardé de fait ; avant, la vidéo du plan 2, faite d'après un tracé, repartait dans ses prises
    for i, pl in enumerate(plans[:-1]):
        if _fait(pl) and not pl.get("garde") and _fait(plans[i + 1]) and plans[i + 1].get("suit_plan_avant"):
            pl["garde"] = True
    # la chaîne reste entière : après le premier plan à faire ou à regarder, rien n'est fait ni préparé
    k = next((i for i, pl in enumerate(plans) if not (_fait(pl) and pl.get("garde"))), len(plans))
    if k < len(plans) and any(_fait(pl) or pl.get("image") or pl.get("garde") for pl in plans[k + 1:]):
        defaire_apres(seq, k)
    elif k < len(plans) and not _fait(plans[k]):
        plans[k]["garde"] = False
    return seq


def _fait(pl):
    return bool(pl.get("fichier") and os.path.exists(pl["fichier"]))


def etape(seq):
    """Où en est la construction : {"plan": i, "quoi": "fabriquer" | "regarder" | "fini"}.
    « regarder » : la vidéo du plan i est faite, il reste à la garder (et choisir sa dernière image) ou à la refaire."""
    plans = seq.get("plans") or []
    for i, pl in enumerate(plans):
        if not _fait(pl):
            return {"plan": i, "quoi": "fabriquer"}
        if not pl.get("garde"):
            return {"plan": i, "quoi": "regarder"}
    return {"plan": len(plans) - 1, "quoi": "fini"}


def reprendre_depart(seq, i):
    """1.4.249 (Philippe, 01/01 : « pas de bouton ?? on tourne en boucle sur l'erreur que le plan n'a pas d'image ») : le plan d'avant est gardé : le
    plan i reprend la fin qui y a été choisie, sinon sa toute dernière image. Renvoie True si l'image a été remise."""
    from . import sequence_ia as Q
    plans = seq.get("plans") or []
    if not 0 < i < len(plans) or not plans[i - 1].get("garde") or not _fait(plans[i - 1]):
        return False
    pl, av = plans[i], plans[i - 1]
    if pl.get("image") and os.path.exists(pl["image"]):
        return False
    if av.get("fin_choisie") and os.path.exists(av["fin_choisie"]):
        return bool(meme_image(seq, i))
    dest = os.path.join(Q.dossier(seq), f"plan{i + 1:02d}_depart_suite_{int(time.time() * 1000) % 10 ** 9}.png")
    try:
        Q.derniere_image(av["fichier"], dest)
    except Exception:                                # noqa: BLE001 : le bouton « Choisir le départ… » reste
        return False
    if not os.path.exists(dest):
        return False
    pl["image"], pl["depart_suite"], pl["image_enchainee"], pl["cadrage_depart"] = dest, True, True, ""
    return True


def peut_fabriquer(seq, i):
    """(oui, pourquoi pas) : un plan ne part que si celui d'avant est gardé et que son image de départ existe."""
    plans = seq.get("plans") or []
    if not 0 <= i < len(plans):
        return False, _("Ce plan n'existe pas.")
    if i == 0:
        return True, ""
    av = plans[i - 1]
    if not _fait(av):
        return False, _("Le plan {n} n'est pas encore fabriqué.", n=i)
    if not av.get("garde"):
        return False, _("Regardez d'abord le plan {n}, puis « Garder ce plan… » : sa dernière image sera le départ du plan {s}.",
                        n=i, s=i + 1)
    im = plans[i].get("image")
    if not (im and os.path.exists(im)):
        return False, _("Le plan {s} n'a pas son image de départ : « Garder ce plan… » sur le plan {n} la choisit.", n=i, s=i + 1)
    return True, ""


# ------------------------------------------------------------------ les dernières images d'un plan
def nettete(chemin):
    """Mesure simple de netteté (plus grand = plus net) : sert à conseiller une image, jamais à choisir à votre place."""
    try:
        from PIL import Image, ImageFilter, ImageStat
        with Image.open(chemin) as im:
            g = im.convert("L")
            g.thumbnail((480, 480))
            return float(ImageStat.Stat(g.filter(ImageFilter.FIND_EDGES)).var[0])
    except Exception:                                # noqa: BLE001
        return 0.0


def dernieres_images(video, dossier, prefixe, n=N_IMAGES, fenetre=FENETRE):
    """Les n images candidates de la fin d'une vidéo, de la plus ancienne à la toute dernière :
    [{"image", "t" (instant de fin de la vidéo si on s'arrête sur elle), "derniere", "nettete"}]."""
    from . import moteur
    fiche = moteur.sonder(video) or {}
    duree = float(fiche.get("duree") or 0)
    if duree <= 0.05:
        return []
    cad = float((fiche.get("video") or {}).get("cadence") or 0) or 24.0
    tmp = os.path.join(dossier, f"{prefixe}_fin_tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp, exist_ok=True)
    f = min(fenetre, duree)
    try:
        moteur.lancer(["-sseof", f"-{f:.3f}", "-i", video, *moteur.args_images_telles(), "-q:v", "2", os.path.join(tmp, "i_%04d.png")])
    except Exception:                                # noqa: BLE001
        pass
    images = sorted(x for x in os.listdir(tmp) if x.endswith(".png"))
    if not images:
        shutil.rmtree(tmp, ignore_errors=True)
        from . import sequence_ia as Q
        seule = Q.derniere_image(video, os.path.join(dossier, f"{prefixe}_fin_1.png"))
        return [{"image": seule, "t": duree, "derniere": True, "nettete": nettete(seule)}] if seule else []
    m = len(images)
    n = max(1, min(n, m))
    choix = sorted({round((m - 1) * k / (n - 1)) for k in range(n)}) if n > 1 else [m - 1]
    out, marque = [], int(time.time() * 1000) % 10 ** 9
    pas = max(1, int(round(cad * 0.25)))
    for rang, j in enumerate(choix):
        # 1.4.57 (tarmac, 06/12 22h02 : la main restait tendue sur l'image de fin) : ce qui bouge encore autour de l'image
        bouge = ecart_images(os.path.join(tmp, images[max(0, j - pas)]), os.path.join(tmp, images[j])) if j >= 1 else 0.0
        dest = os.path.join(dossier, f"{prefixe}_fin_{marque}_{rang + 1}.png")
        shutil.move(os.path.join(tmp, images[j]), dest)
        out.append({"image": dest, "t": max(0.2, duree - (m - 1 - j) / cad), "derniere": j == m - 1, "nettete": nettete(dest),
                    "bouge": bouge})
    shutil.rmtree(tmp, ignore_errors=True)
    return out


SEUIL_BOUGE = 0.035


def ecart_images(a, b):
    """Écart moyen (0 à 1) entre deux images, en petit et en gris : au-dessus de SEUIL_BOUGE, un geste est en cours."""
    from PySide6.QtCore import Qt as _Qt
    from PySide6.QtGui import QImage
    ia, ib = QImage(a), QImage(b)
    if ia.isNull() or ib.isNull():
        return 0.0
    ia = ia.scaled(64, 36, _Qt.IgnoreAspectRatio, _Qt.SmoothTransformation).convertToFormat(QImage.Format_Grayscale8)
    ib = ib.scaled(64, 36, _Qt.IgnoreAspectRatio, _Qt.SmoothTransformation).convertToFormat(QImage.Format_Grayscale8)
    tot = 0
    for y in range(36):
        for x in range(64):
            tot += abs(ia.pixelColor(x, y).value() - ib.pixelColor(x, y).value())
    return round(tot / (64 * 36 * 255.0), 4)


def bouge(c):
    return float(c.get("bouge") or 0) > SEUIL_BOUGE


def conseillee(candidates):
    """L'indice de l'image conseillée : la plus nette ; à netteté voisine, la plus proche de la fin."""
    if not candidates:
        return -1
    calmes = [k for k, c in enumerate(candidates) if not bouge(c)] or list(range(len(candidates)))   # 1.4.57
    mx = max(candidates[k]["nettete"] for k in calmes)
    return max(k for k in calmes if candidates[k]["nettete"] >= 0.92 * mx)


def ce_qu_on_cherche(seq, i):
    """Le texte montré avec les images proposées à la fin du plan i : ce que doit montrer l'image choisie."""
    plans = seq.get("plans") or []
    lignes = []
    if i + 1 < len(plans):
        s = plans[i + 1]
        # 1.4.57 (tarmac, 06/12 22h07 : la fenêtre annonçait un gros plan de mains, ancien état prévu, au lieu du plan 3) :
        # c'est le texte du plan suivant, tel qu'il est maintenant, qui est montré
        lignes.append(_("Cette image sera la toute première du plan {n} : « {a} »", n=i + 2,
                        a=(s.get("action") or s.get("etat_depart") or "").strip()))
    else:
        lignes.append(_("Cette image sera la dernière de la séquence."))
    lignes += [_("Choisissez celle où :"),
               "  • " + _("les visages sont nets, les yeux ouverts ;"),
               "  • " + _("le geste du plan {n} est fini : personne n'est en plein mouvement ;", n=i + 1),
               "  • " + _("le lieu, les tenues et les objets sont justes, sans rien en double ni disparu.")]
    return "\n".join(lignes)


# ------------------------------------------------------------------ garder un plan, refaire un plan
def sauts(video, largeur=64, hauteur=36):
    """1.4.71 (Philippe, 09/12 : plan Phimax qui « part de l'image du milieu ») : les instants (s) où l'image saute d'un coup
    (une coupe, ou une personne qui se téléporte dans le même décor : le score de scène de FFmpeg ne la voit pas). Ecart moyen
    entre deux images, en petit, comparé à l'écart habituel de la vidéo."""
    import numpy as np
    from . import moteur
    try:
        fiche = moteur.sonder(video)
        cad = float(((fiche or {}).get("video") or {}).get("cadence") or 25.0)
        r = subprocess.run([moteur.ffmpeg(), "-v", "error", "-i", video, "-an", "-vf", f"scale={largeur}:{hauteur},format=gray",
                            "-f", "rawvideo", "-"], capture_output=True, timeout=300, **_options_processus())
        im = np.frombuffer(r.stdout, np.uint8)
        n = len(im) // (largeur * hauteur)
        if n < 3:
            return []
        im = im[: n * largeur * hauteur].reshape(n, hauteur, largeur).astype(np.int16)
    except Exception:      # noqa: BLE001
        return []
    d = np.abs(np.diff(im, axis=0)).mean(axis=(1, 2))
    # 1.4.163 (Philippe, 19/12 : « l'image saute » toutes les 0,17 s, liste qui « n'aide en rien ») : une vidéo à 24 images
    # par seconde remise à une autre cadence a des images doublées ; leur écart nul faisait croire que chaque vrai mouvement
    # était un saut. Les images doublées sont écartées avant de comparer.
    vraies = [k for k in range(len(d)) if d[k] > 0.6]
    if len(vraies) < 3:
        return []
    dv = np.array([d[k] for k in vraies])
    med = float(np.median(dv))
    out = []
    for n, k in enumerate(vraies):
        voisins = [dv[j] for j in (n - 1, n + 1) if 0 <= j < len(dv)]
        if dv[n] > max(8.0, 5.0 * med) and dv[n] > 3.0 * max(voisins or [0.0]):
            out.append(round((k + 1) / cad, 2))
    return out


def regrouper_sauts(liste, ecart=0.8):
    """1.4.163 : les sauts proches les uns des autres (moins de `ecart` s) forment un seul moment : [(début, fin)]."""
    groupes = []
    for t in sorted(liste or []):
        if groupes and t - groupes[-1][1] <= ecart:
            groupes[-1][1] = t
        else:
            groupes.append([t, t])
    return [tuple(g) for g in groupes]


def _options_processus():
    try:
        from .packs_ia import _options_processus as o
        return o()
    except Exception:      # noqa: BLE001
        return {}


def normaliser(video):
    """1.4.71 : la vidéo d'un moteur d'IA est réécrite sans réencodage pour que ses temps partent de 0 sans décalage (liste
    de montage « edit list ») : le lecteur de Windows sautait ses premières images. Rien ne change si la vidéo a des images
    B (les temps ne peuvent alors pas être égalisés) ou si la réécriture perd une image. Renvoie True si elle a été réécrite."""
    from . import moteur
    if not video or not os.path.exists(video):
        return False
    tmp = video + ".norm.mp4"
    try:
        avant = int((((moteur.sonder(video) or {}).get("video")) or {}).get("images") or 0)
        moteur.lancer(["-y", "-i", video, "-map", "0", "-c", "copy", "-bsf:v", "setts=pts=PTS-STARTPTS:dts=PTS-STARTPTS",
                       "-movflags", "+faststart", tmp], delai=300)
        apres = int((((moteur.sonder(tmp) or {}).get("video")) or {}).get("images") or 0)
        if not os.path.exists(tmp) or (avant and apres != avant):
            raise ValueError("images")
        os.replace(tmp, video)
        return True
    except Exception:      # noqa: BLE001
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


def saut_au_debut(video, fenetre=1.0, seuil=0.25):
    """1.4.30 (Philippe, 01/12 : « il aurait été mieux de couper en automatique ou de le signaler ») : l'instant où la
    vidéo saute dans sa première seconde, quand le moteur n'est pas parti de l'image de départ ; 0 s'il n'y a pas de saut."""
    import re
    from . import moteur
    try:
        txt = moteur.lancer(["-t", f"{fenetre + 0.3:.2f}", "-i", video, "-an", "-vf", f"select='gt(scene,{seuil})',showinfo",
                             "-f", "null", "-"], delai=120)
    except Exception as e:                           # noqa: BLE001
        txt = str(e)
    ts = [float(x) for x in re.findall(r"pts_time:\s*([\d.]+)", txt or "")]
    ts += sauts(video)                               # 1.4.71 : aussi les sauts dans le même décor
    ts = [t for t in ts if 0.02 < t <= fenetre]
    return round(max(ts), 2) if ts else 0.0


def _couper(video, t, sortie, debut=0.0):
    """La vidéo arrêtée à l'instant t (image choisie), et commencée à `debut` ; l'originale n'est pas touchée."""
    from . import moteur
    moteur.lancer((["-ss", f"{debut:.3f}"] if debut > 0 else []) + ["-i", video, "-t", f"{max(0.2, t - debut):.3f}", "-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-movflags", "+faststart", sortie])
    return sortie if os.path.exists(sortie) else ""


def garder(seq, i, candidate=None, debut=0.0):
    """Le plan i est gardé. `candidate` (une des dernières_images) : l'image sur laquelle il finit et sur laquelle le plan
    suivant démarre ; la vidéo est coupée là si ce n'est pas sa toute dernière image. `debut` (1.4.30) : le début réglé
    sous l'aperçu (un début qui saute) est coupé aussi. Rend le plan suivant, ou None."""
    from . import sequence_ia as Q
    plans = seq["plans"]
    pl = plans[i]
    d = Q.dossier(seq)
    source = pl.get("entier") if pl.get("entier") and os.path.exists(pl["entier"]) else pl.get("fichier")
    if not (source and os.path.exists(source)):
        raise ValueError(_("Le plan {n} n'est pas fabriqué.", n=i + 1))
    if candidate is None:
        img = Q.derniere_image(source, os.path.join(d, f"plan{i + 1:02d}_fin_{int(time.time() * 1000) % 10 ** 9}.png"))
        candidate = {"image": img, "t": 0.0, "derniere": True}
    debut = max(0.0, float(debut or 0))
    if i > 0 and pl.get("image_enchainee"):
        # 1.4.31 (Philippe, 02/12 : « on a l'impression que ça saute » entre les plans) : ce plan commence par l'image même
        # qui finit le plan d'avant ; posés bout à bout, elle passait deux fois (un micro-arrêt à chaque raccord)
        from . import moteur
        cad = float(((moteur.sonder(source) or {}).get("video") or {}).get("cadence") or 0) or 24.0
        debut = max(debut, 1.0 / cad - 0.004)       # juste avant la 2e image : c'est elle que FFmpeg prend en premier
    if debut > 0.02:
        from . import moteur
        fin = float(candidate.get("t") or 0) if not candidate.get("derniere") else float(
            (moteur.sonder(source) or {}).get("duree") or 0)
        coupe = _couper(source, fin, os.path.join(d, f"plan{i + 1:02d}_{int(time.time())}_coupe.mp4"), debut) \
            if fin - debut >= 0.5 else ""
        if coupe:
            pl["entier"], pl["fichier"], pl["debut_coupe"] = source, coupe, debut
        else:
            pl["fichier"] = source
    elif candidate.get("derniere"):
        pl["fichier"] = source
        pl.pop("entier", None)
    else:
        coupe = _couper(source, float(candidate["t"]), os.path.join(d, f"plan{i + 1:02d}_{int(time.time())}_coupe.mp4"))
        if coupe:
            pl["entier"], pl["fichier"] = source, coupe
    pl["garde"] = True
    pl["fin_choisie"] = candidate.get("image") or ""
    if i + 1 >= len(plans):
        return None
    s = plans[i + 1]
    dest = os.path.join(d, f"plan{i + 2:02d}_depart_suite_{int(time.time() * 1000) % 10 ** 9}.png")
    if pl["fin_choisie"] and os.path.exists(pl["fin_choisie"]):
        shutil.copyfile(pl["fin_choisie"], dest)
        s["image"], s["depart_suite"], s["image_enchainee"] = dest, True, True
        s.pop("entres", None)
    s["enchainer"], s["cadrage_depart"], s["images_ok"] = True, "", True
    return s


def garder_ceux_d_avant(seq, i):
    """Le plan i va être fait : ceux d'avant, déjà fabriqués et regardés, sont gardés sur leur toute dernière image (gratuit). Rend leurs
    numéros. S'arrête au premier plan qui n'est pas fabriqué."""
    faits = []
    for k in range(i):
        pl = seq["plans"][k]
        if not _fait(pl):
            break
        if not pl.get("garde"):
            garder(seq, k)
            faits.append(k)
    return faits


def ranger(pl):
    """La vidéo du plan passe dans ses prises (l'entière si elle a été coupée) et le plan redevient à fabriquer."""
    f = pl.get("entier") if pl.get("entier") and os.path.exists(pl["entier"]) else pl.get("fichier")
    if f and os.path.exists(f) and f not in (pl.get("prises") or []):
        pl["prises"] = [x for x in pl.get("prises") or [] if x != pl.get("fichier")] + [f]
    pl["fichier"], pl["verdict"] = "", None
    pl.pop("entier", None)
    pl.pop("suit_plan_avant", None)
    for k in ("levres", "video_brute", "parole_wav"):    # 1.4.37 : la parole était posée sur l'ancienne vidéo ; le texte reste
        pl.pop(k, None)
    if (pl.get("dit") or {}).pop("voix_dessus_ok", None):  # 1.4.46 : la voix calée l'était sur l'ancienne prise
        pl["voix"] = []
    return pl


def defaire_apres(seq, i):
    """Le plan i change (autre prise, texte modifié) : il n'est plus gardé et les plans d'après, qui partaient de sa fin, sont
    à refaire. Leurs vidéos ne sont pas perdues : elles restent dans leurs prises. Rend les numéros des plans défaits."""
    plans = seq.get("plans") or []
    defaits = []
    for j in range(max(0, i), len(plans)):
        pl = plans[j]
        if j > i:
            if _fait(pl) or pl.get("garde"):
                defaits.append(j)
            ranger(pl)
            pl["image"], pl["depart_suite"], pl["cadrage_depart"] = "", False, ""
            pl.pop("entres", None)                       # ceux qu'on avait fait entrer dans son image de départ
        pl["garde"], pl["fin_choisie"] = False, ""
    return defaits


def tout_refaire(seq, moteur_video=None):
    """Brouillon puis vraie qualité : toute la séquence repart du plan 1 (son image de départ est gardée), avec un autre
    moteur si demandé. Les vidéos déjà faites restent dans les prises."""
    plans = seq.get("plans") or []
    if plans:
        ranger(plans[0])
    defaire_apres(seq, 0)
    if moteur_video:
        seq["moteur"] = moteur_video
    return seq


# ------------------------------------------------------------------ changement de cadrage
CONSIGNE_CADRAGE = ("Compose the first frame of the next video shot as one photorealistic still image. The FIRST reference image "
                    "is the last frame of the previous shot: it is the SAME moment. Keep EXACTLY the same place, the same light, "
                    "the same people with the same faces, hair and outfits, the same objects at the same places, and the same "
                    "pose of everyone. ONLY THE CAMERA CHANGES: {c}. The other reference images are the model sheets of the "
                    "people and of the place: use them only to keep the faces, the outfits and the decor identical; the "
                    "image holds exactly the people and objects of the FIRST image. Each character appears EXACTLY ONCE. ")


CONSIGNE_INSTANT = ("Compose one photorealistic still image: a LATER MOMENT of the same video shot as the FIRST reference image. "
                    "It is the SAME scene: keep exactly the same place, the same light, the same people with the same faces, "
                    "hair and outfits, the same objects. At this later moment: {m}. The other reference images are the model "
                    "sheets and close-ups of the people: reproduce their faces exactly. Each character appears EXACTLY ONCE. ")
MAX_INSTANTS = 4


def instant_cle(seq, i, params, moment, t):
    """1.4.54 (Philippe, 06/12, la marina : « on n'a pas généré mon moment ») : un instant clé du plan i — une image du
    moment voulu (la rencontre, la poignée de main), composée d'après l'image de départ du plan et les fiches, que Grok
    traversera exactement à l'instant t (xAI : keyframes, 4 au plus, strictement dans la durée). On la regarde (environ
    0,04 $) avant de payer la vidéo. Rend le chemin de l'image."""
    from . import ia, sequence_ia as Q
    from .assistant_creation import compositeur
    pl = seq["plans"][i]
    duree = float(pl.get("duree") or Q.DUREE_PLAN)
    if not 0 < float(t) < duree:
        raise ValueError(_("L'instant doit être entre 0 et {d} s, sans les toucher.", d=int(duree)))
    if len(pl.get("instants") or []) >= MAX_INSTANTS:
        raise ValueError(_("{m} instants clés au plus par plan.", m=MAX_INSTANTS))
    base = pl.get("image") if pl.get("image") and os.path.exists(pl["image"]) else Q.depart_enchaine(seq, i)
    if not base:
        raise ValueError(_("Il faut d'abord l'image de départ du plan."))
    entrent = [n.lower() for n in revenants(seq, i)]
    gens = sorted((p for p in seq["personnages"] if p["nom"].lower() in {n.lower() for n in Q.visibles(seq, pl)}),
                  key=lambda p: p["nom"].lower() not in entrent)
    rangs = {p["nom"].lower(): k for k, p in enumerate(seq["personnages"])}
    vues = {base: "the first frame of the shot: same scene, a few seconds earlier"}
    for p in gens:
        label = f"Character {chr(65 + rangs[p['nom'].lower()])}"
        for x in Q.gros_plans(p)[:1]:
            if x and os.path.exists(x):
                vues.setdefault(x, f"close-up of {label}: reproduce exactly this face (or this detail).")
        if p.get("planche") and os.path.exists(p["planche"]):
            vues.setdefault(p["planche"], f"model sheet of {label}: face, hair, body and outfit. Its plain background is not "
                                          "the place.")
    moteur = compositeur(seq, params)
    refs = list(vues)[:ia.max_refs_image(params, moteur)]
    texte = moment
    for n, k in rangs.items():
        texte = re.sub(r"(?i)\b" + re.escape(n) + r"\b", f"Character {chr(65 + k)}", texte)
    png = ia.generer_image_refs(params, CONSIGNE_INSTANT.format(m=Q._anglais(texte, True).rstrip(".")), refs,
                                format_=seq.get("format", "16:9"), legendes=[vues[x] for x in refs], moteur=moteur)
    sortie = os.path.join(Q.dossier(seq), f"plan{i + 1:02d}_instant_{int(time.time() * 1000) % 10 ** 9}.png")
    with open(sortie, "wb") as f:
        f.write(png)
    pl.setdefault("instants", []).append({"image": sortie, "t": round(float(t), 1), "texte": moment})
    pl["instants"].sort(key=lambda x: x["t"])
    return sortie


def _recomposer(seq, i, params, tete, noms=None):
    """L'image de départ du plan i recomposée par Gemini à partir de la dernière image choisie du plan d'avant (la base),
    avec comme repères la fiche et le gros plan des personnes (celles de `noms` d'abord) et le lieu. Rend les octets."""
    from . import images_fiche, sequence_ia as Q, ia
    plans = seq["plans"]
    if i <= 0:
        raise ValueError(_("Le plan 1 n'a pas de plan avant lui."))
    base = plans[i - 1].get("fin_choisie")
    if not (base and os.path.exists(base)):
        raise ValueError(_("Gardez d'abord le plan {n} : sa dernière image sert de base.", n=i))
    pl = plans[i]
    vus = {n.lower() for n in Q.visibles(seq, pl)} | {n.lower() for n in noms or []}
    cartes = [(f"Character {chr(65 + k)}", p) for k, p in enumerate(seq["personnages"]) if p["nom"].lower() in vus]
    devant = {n.lower() for n in noms or []}
    cartes.sort(key=lambda x: (x[1]["nom"].lower() not in devant, x[1].get("genre") == "objet"))
    fiches, gros = [], []
    for label, p in cartes:
        if p.get("planche") and os.path.exists(p["planche"]):
            fiches.append((label, p["planche"]))
        elif images_fiche.photos(p):
            fiches.append((label, images_fiche.photos(p)[0]))
        gp = Q.gros_plans(p)
        if gp:
            gros.append((label, gp[0]))
    li = Q.lieu_du_plan(seq, pl)
    lieux = [x for x in ([li.get("planche")] if li else []) + list((li or {}).get("images") or []) if x and os.path.exists(x)]
    if not lieux and plans[0].get("image") and os.path.exists(plans[0]["image"]):      # 1.4.228 : sans photo du lieu, le début du film le montre
        lieux = [plans[0]["image"]]
    vues = {}                                            # image → légende ; la base d'abord, le lieu toujours
    vues[base] = "the LAST FRAME of the previous shot: the base of the new image (same place, people, outfits, objects, instant)."
    for label, x in fiches[:2]:
        vues.setdefault(x, f"model sheet of {label}: face, hair, body and OUTFIT, to keep identical. Its plain background is not "
                           "the place.")
    for label, x in gros[:len(devant)]:              # 1.4.52 : le visage de ceux qui entrent juste après leur fiche
        vues.setdefault(x, f"close-up of {label}: reproduce exactly this face (or this detail).")
    for x in lieux[:1]:
        vues.setdefault(x, "THE PLACE of the shot: this exact room, to keep identical.")
    for label, x in gros + fiches[2:]:
        vues.setdefault(x, f"close-up of {label}: reproduce exactly this face (or this detail)." if (label, x) in gros else
                           f"model sheet of {label}: face, hair, body and OUTFIT, to keep identical.")
    # 1.4.52 : 8 images avec un Gemini récent (l'image d'avant, fiche et gros plan de ceux qui entrent, gros plan des autres,
    # le lieu), 5 avec Grok Imagine Image, 4 sinon
    from .assistant_creation import compositeur
    moteur = compositeur(seq, params)
    refs = list(vues)[:ia.max_refs_image(params, moteur)]
    texte = tete + Q.consigne(seq, pl, params, courte=False)      # une image à composer : la consigne détaillée
    return ia.generer_image_refs(params, texte, refs, format_=seq.get("format", "16:9"), legendes=[vues[x] for x in refs],
                                 moteur=moteur)


def recadrer(seq, i, params, cadrage):
    """Le plan i change de cadrage : son image de départ est recomposée à partir de la dernière image choisie du plan d'avant
    (même décor, même tenue, même instant), avec les fiches et le lieu comme repères. Rend le chemin de l'image."""
    from . import sequence_ia as Q
    # 1.4.49 (Philippe, 05/12 21h18, le tarmac : cadrage du plan 2, le pilote n'est pas Maxime, l'hôtesse est blonde) : Gemini
    # reçoit 4 images au plus ; les fiches des deux amies, déjà sur la base, prenaient les places, et Maxime et l'hôtesse,
    # qui entrent dans ce plan, n'avaient rien : Gemini les inventait d'après le texte. Ceux qui entrent passent d'abord.
    png = _recomposer(seq, i, params, CONSIGNE_CADRAGE.format(c=Q._anglais(cadrage, True).rstrip(".")), revenants(seq, i))
    pl = seq["plans"][i]
    sortie = os.path.join(Q.dossier(seq), f"plan{i + 1:02d}_depart_cadrage_{int(time.time() * 1000) % 10 ** 9}.png")
    with open(sortie, "wb") as f:
        f.write(png)
    pl["image"], pl["depart_suite"], pl["image_enchainee"], pl["cadrage_depart"] = sortie, True, False, cadrage
    return sortie


# ------------------------------------------------------------------ 1.4.34 : le retour d'un personnage
CONSIGNE_ENTREE = ("Compose the first frame of the next video shot as one photorealistic still image. The FIRST reference image is "
                   "the last frame of the previous shot: it is the SAME moment and the SAME framing. Keep EXACTLY everything it "
                   "shows: the place, the light, the people already there with their faces, hair, outfits and poses, every "
                   "object at its place. The ONLY change: ADD {qui}, who {mot} not in that frame, exactly as on {leur} model sheet "
                   "and close-up (same face, hair, body, outfit, shoes, jewellery), at the right scale and in the right "
                   "perspective, feet on the floor, lit by the light of the place{ou}. Each character appears EXACTLY ONCE. ")


def revenants(seq, i):
    """(Philippe, 02/12, le tarmac : « les personnages s'en vont et reviennent, il faudra retrouver les bons visages ») : les
    personnes et objets visibles au plan i qui ne l'étaient pas au plan d'avant, donc absents de sa dernière image : le
    moteur vidéo les réinventerait. Rien à signaler au plan 1, ni pour ceux déjà entrés dans l'image de départ."""
    from . import sequence_ia as Q
    plans = seq.get("plans") or []
    if not 0 < i < len(plans):
        return []
    avant = {n.lower() for n in Q.visibles(seq, plans[i - 1])}
    entres = {n.lower() for n in plans[i].get("entres") or []}
    return [n for n in Q.visibles(seq, plans[i]) if n.lower() not in avant and n.lower() not in entres]


def faire_entrer(seq, i, params, noms, ou=""):
    """Ceux qui reviennent au plan i entrent dans son image de départ AVANT la vidéo : la dernière image du plan d'avant est
    reprise telle quelle, et Gemini y ajoute seulement ces personnes, d'après leur fiche et leur gros plan. L'utilisateur
    valide l'image, puis fabrique le plan. Rend le chemin de l'image."""
    from . import sequence_ia as Q
    pl = seq["plans"][i]
    rangs = {p["nom"].lower(): k for k, p in enumerate(seq["personnages"])}
    labels = [f"Character {chr(65 + rangs[n.lower()])}" for n in noms if n.lower() in rangs]
    if not labels:
        raise ValueError(_("Personne à faire entrer."))
    tete = CONSIGNE_ENTREE.format(qui=" and ".join(labels), mot="is" if len(labels) == 1 else "are",
                                  leur="its" if len(labels) == 1 else "their",
                                  ou=(": " + Q._anglais(ou, True).rstrip(".")) if (ou or "").strip() else "")
    png = _recomposer(seq, i, params, tete, noms)
    sortie = os.path.join(Q.dossier(seq), f"plan{i + 1:02d}_depart_entree_{int(time.time() * 1000) % 10 ** 9}.png")
    with open(sortie, "wb") as f:
        f.write(png)
    pl["image"], pl["depart_suite"], pl["image_enchainee"] = sortie, True, False
    pl["entres"] = list(dict.fromkeys(list(pl.get("entres") or []) + list(noms)))
    pl["entree_ou"] = ou
    return sortie


def meme_image(seq, i):
    """Annule le changement de cadrage du plan i : il repart de la dernière image choisie du plan d'avant, telle quelle."""
    from . import sequence_ia as Q
    base = seq["plans"][i - 1].get("fin_choisie") if i > 0 else ""
    if not (base and os.path.exists(base)):
        return ""
    dest = os.path.join(Q.dossier(seq), f"plan{i + 1:02d}_depart_suite_{int(time.time() * 1000) % 10 ** 9}.png")
    shutil.copyfile(base, dest)
    pl = seq["plans"][i]
    pl["image"], pl["depart_suite"], pl["image_enchainee"], pl["cadrage_depart"] = dest, True, True, ""
    pl.pop("entres", None)
    return dest


# ------------------------------------------------------------------ 1.4.37 : « elle dit : … »
# Philippe (01/12) : « créer une vidéo IA où la personne IA fait semblant de narrer le texte » ; (02/12) : « reprendre les
# voix de la bibliothèque ». Le texte et la voix se notent sur le plan (avant ou après sa vidéo) ; une fois le plan gardé,
# « Faire parler » dit le texte avec la voix choisie, puis cale les lèvres de la personne sur cette voix. Rien ne part sans
# clic ; le calcul des lèvres sur ce poste est gratuit, celui de fal.ai est annoncé avec son prix.
MOTS_PAR_SECONDE = 2.5
DEBUT_PAROLE = 0.4        # la phrase commence un peu après le début du plan


def duree_estimee(texte):
    """Durée approximative de la phrase dite (secondes)."""
    n = len((texte or "").split())
    return round(n / MOTS_PAR_SECONDE + 0.3 * (texte or "").count(".") , 1) if n else 0.0


def duree_plan(pl):
    from . import moteur
    f = pl.get("video_brute") or pl.get("fichier")
    if f and os.path.exists(f):
        return float((moteur.sonder(f) or {}).get("duree") or 0)
    return float(pl.get("duree") or 0)


def trop_long(pl, texte, duree_reelle=None):
    """Phrase d'alerte si la phrase ne tient pas dans le plan, sinon ""."""
    d = duree_plan(pl)
    dp = duree_reelle if duree_reelle is not None else duree_estimee(texte)
    if d and dp and DEBUT_PAROLE + dp + 0.3 > d:
        return _("La phrase dure environ {p} s et le plan {d} s : raccourcissez-la, ou allongez le plan avant de le fabriquer "
                 "(« Elle dit… », « Durée du plan »).", p=f"{dp:.1f}".replace(".", ","), d=f"{d:.1f}".replace(".", ","))
    return ""


def duree_pour(parole):
    """La durée du plan, en secondes entières (les moteurs n'en font pas d'autres), où cette parole tient avec un peu d'air."""
    import math
    return max(4, math.ceil(DEBUT_PAROLE + float(parole) + 0.3))


def visage_permis(seq, qui):
    """Les lèvres ne se calent que sur un visage inventé, le sien, ou celui d'une personne d'accord (sa déclaration fait foi)."""
    p = next((x for x in seq.get("personnages") or [] if x["nom"].lower() == (qui or "").lower()), None)
    if not p:
        return False
    return p.get("source", "inventer") == "inventer" or bool(p.get("accord"))


def noter_parole(seq, i, qui, texte, voix=None, accord=False):
    """Note sur le plan i qui parle, ce qu'il dit et avec quelle voix ({nom, chemin} de la bibliothèque, ou None : voix de
    synthèse du poste). Texte vide : le plan ne parle plus."""
    pl = seq["plans"][i]
    texte = (texte or "").strip()
    if not texte:
        pl.pop("dit", None)
        return pl
    dite = (pl.get("dit") or {}).get("dite")
    pl["dit"] = {"qui": qui, "texte": texte, "voix": dict(voix) if voix else None}
    if dite:
        pl["dit"]["dite"] = dite                     # refaite seulement si le texte, la voix ou le moteur ont changé
    if accord:
        p = next((x for x in seq.get("personnages") or [] if x["nom"].lower() == (qui or "").lower()), None)
        if p is not None:
            p["accord"] = True
    return pl


def clef_dite(dit, params):
    from . import voix as V
    v = dit.get("voix") or {}
    return [dit.get("texte") or "", v.get("gemini") or v.get("chemin") or "", V.moteur_clone(params) if v.get("chemin") else ""]


def dire_texte(seq, i, params, sortie=None, progression=None, arret=lambda: False):
    """La phrase du plan i dite avec sa voix ; WAV. Renvoie (chemin, durée). 1.4.248 : la phrase écoutée est gardée : c'est elle, telle quelle, qui
    part à la vidéo. Si le moteur s'arrête avant la fin, l'autre est essayé ; dit["dite"]["souci"] dit ce qui cloche encore."""
    from . import sequence_ia as Q, voix as V, moteur
    pl = seq["plans"][i]
    dit = pl.get("dit") or {}
    if not dit.get("texte"):
        raise ValueError(_("Ecrivez d'abord ce que dit la personne."))
    cle, deja = clef_dite(dit, params), dit.get("dite") or {}
    if deja.get("cle") == cle and os.path.exists(deja.get("wav") or ""):
        return deja["wav"], float(deja["duree"])
    sortie = sortie or os.path.join(Q.dossier(seq), f"plan{i + 1:02d}_parole_{time.time_ns() // 1000}.wav")
    v, souci = dit.get("voix") or {}, ""
    if v.get("gemini"):
        V.lire_gemini(dit["texte"], sortie, params, v["gemini"])
    elif v.get("chemin"):
        choisi = V.moteur_clone(params)
        prets = [m for m in [choisi] + [x for x, _n in V.MOTEURS_CLONE if x != choisi] if not V.manque_clone(m, params)]
        for m in prets or [choisi]:
            manques = []
            V.lire_ma_voix(dit["texte"], sortie, params, v["chemin"], progression=progression, arret=arret, manques=manques, moteur=m)
            souci = _("on n'entend pas la fin : « {t} »", t=manques[-1]) if manques else \
                V.phrase_incomplete(sortie, dit["texte"], params=params, ecouter=m == "zonos")
            if not souci or arret():
                break
    else:
        V.lire(dit["texte"], sortie, params, "local", V.voix_locale_langue("fr"))
    duree = float((moteur.sonder(sortie) or {}).get("duree") or 0)
    dit["dite"] = {"cle": cle, "wav": sortie, "duree": duree, "souci": souci}
    return sortie, duree


def refuser_incomplete(dit):
    """Une phrase coupée ne part pas à la vidéo, sauf si vous l'avez écoutée et gardée ainsi."""
    d = dit.get("dite") or {}
    if d.get("souci") and not d.get("ecoutee"):
        raise ValueError(_("La voix n'a pas tout dit ({s}) : rien n'a été envoyé ni payé. « Elle dit… » › « Ecouter la phrase », puis changez de voix ou de "
                           "moteur, ou coupez la phrase par des points.", s=d["souci"]))


def faire_parler(seq, i, params, ou="local", progression=None, arret=lambda: False):
    """Le plan i (gardé) dit sa phrase : voix, puis lèvres calées dessus. ou : « local » (gratuit) ou « cloud » (fal.ai).
    La vidéo sans parole reste (« video_brute ») : « Retirer la parole » la remet."""
    from . import sequence_ia as Q, levres as LV, moteur
    pl = seq["plans"][i]
    dit = pl.get("dit") or {}
    if not pl.get("garde"):
        raise ValueError(_("Gardez d'abord le plan {n} : la parole se pose sur la vidéo gardée.", n=i + 1))
    if not visage_permis(seq, dit.get("qui")):
        raise ValueError(_("Les lèvres ne se calent que sur un visage inventé, le vôtre, ou celui d'une personne qui a donné "
                           "son accord (case à cocher)."))
    brute = pl.get("video_brute") or pl.get("fichier")
    if not (brute and os.path.exists(brute)):
        raise ValueError(_("Le plan {n} n'est pas fabriqué.", n=i + 1))
    av = lambda f, t="": progression and progression(f, t)
    d = Q.dossier(seq)
    av(0.02, _("La voix dit la phrase…"))
    wav, dp = dire_texte(seq, i, params)
    refuser_incomplete(dit)
    dv = float((moteur.sonder(brute) or {}).get("duree") or 0)
    alerte = trop_long(dict(pl, video_brute=brute), dit["texte"], dp)
    if alerte:
        raise ValueError(alerte)
    son = os.path.join(d, f"plan{i + 1:02d}_parole_calee.wav")
    ms = int(DEBUT_PAROLE * 1000)
    moteur.lancer(["-y", "-v", "error", "-i", wav, "-af", f"adelay={ms}|{ms},apad=whole_dur={dv:.2f}", "-ac", "1", "-ar",
                   "48000", "-t", f"{dv:.2f}", son])
    lv = os.path.join(d, f"plan{i + 1:02d}_parle_{int(time.time())}.mp4")
    av(0.15, _("Les lèvres se calent sur la voix ({o})…", o=_("sur ce poste") if ou == "local" else "fal.ai"))
    if ou == "local":
        LV.fabriquer_local(params, son, brute, lv, progression=lambda f, t="": av(0.15 + 0.83 * f, t), arret=arret)
    else:
        LV.fabriquer(params, "latentsync", son, lv, video=brute, arret=arret)
    vieux = pl.get("levres")
    if vieux and os.path.exists(vieux):
        pl["prises_parole"] = [x for x in pl.get("prises_parole") or [] if os.path.exists(x)] + [vieux]
    pl.update(video_brute=brute, levres=lv, fichier=lv, parole_wav=wav)
    av(1.0, _("Le plan {n} parle.", n=i + 1))
    return lv


def retirer_parole(seq, i):
    """Le plan i redevient muet (sa vidéo gardée sans la parole) ; le texte noté reste."""
    pl = seq["plans"][i]
    if pl.get("video_brute") and os.path.exists(pl["video_brute"]):
        pl["fichier"] = pl["video_brute"]
    for k in ("levres", "video_brute", "parole_wav"):
        pl.pop(k, None)
    return pl


# 1.4.46 (Philippe, 04/12 : « pour les lèvres il suffirait de laisser faire Grok, de le mettre en muet, et nous on met notre
# voix : ça collera en théorie ; choix à proposer comme expérimental ») : Grok dit la phrase (ses lèvres bougent sur sa voix) ;
# PhilCut repère quand il parle, dit la même phrase avec la voix choisie, l'étire ou la resserre pour qu'elle tienne au même
# endroit, et la pose à la place du son de Grok, coupé. Les syllabes ne tombent pas exactement : c'est un essai.
TEMPO_MIN, TEMPO_MAX = 0.75, 1.35


def parole_de_grok(video):
    """(début, fin) de la parole dans le son du plan fabriqué par Grok ; None s'il n'y a pas de son."""
    import re as _re
    from . import moteur
    f = moteur.sonder(video) or {}
    if not f.get("audio"):
        return None
    d = float(f.get("duree") or 0)
    try:
        txt = moteur.lancer(["-i", video, "-vn", "-af", "silencedetect=n=-35dB:d=0.25", "-f", "null", "-"], delai=120)
    except moteur.ErreurMoteur as e:
        txt = str(e)
    debuts = [float(x) for x in _re.findall(r"silence_start:\s*([\d.]+)", txt or "")]
    fins = [float(x) for x in _re.findall(r"silence_end:\s*([\d.]+)", txt or "")]
    t0 = fins[0] if debuts and debuts[0] < 0.05 and fins else 0.0
    # le dernier silence qui n'est suivi d'aucune parole (pas de fin, ou fin au bout du plan) marque la fin de la phrase
    t1 = d
    for k, s_ in enumerate(debuts):
        fin_k = fins[k] if k < len(fins) else d
        if s_ > t0 + 0.3 and fin_k >= d - 0.1:
            t1 = s_
            break
    return (round(t0, 2), round(max(t0 + 0.3, t1), 2))


def caler_voix_sur_grok(seq, i, params):
    """La phrase dite avec la voix choisie, calée sur l'endroit où Grok parle ; le son de Grok sera coupé au montage."""
    from . import sequence_ia as Q, moteur
    pl = seq["plans"][i]
    zone = parole_de_grok(pl.get("fichier") or "")
    if not zone:
        raise ValueError(_("Le plan {n} n'a pas de son de Grok : fabriquez-le avec « Grok fait les lèvres ».", n=i + 1))
    wav, dp = dire_texte(seq, i, params)
    place = zone[1] - zone[0]
    tempo = max(TEMPO_MIN, min(TEMPO_MAX, dp / place)) if place > 0 and dp > 0 else 1.0
    cale = os.path.join(Q.dossier(seq), f"plan{i + 1:02d}_voix_calee_{int(time.time())}.wav")
    ms = int(zone[0] * 1000)
    moteur.lancer(["-y", "-v", "error", "-i", wav, "-af", f"atempo={tempo:.3f},adelay={ms}|{ms}", "-ac", "1", "-ar", "48000",
                   cale])
    pl["voix"] = [(0.0, cale)]
    pl["dit"]["voix_dessus_ok"] = True
    pl["dit"]["calage"] = {"debut": zone[0], "fin": zone[1], "tempo": round(tempo, 3)}
    return cale, tempo


def prolonger(seq, i, params, progression=None, arret=lambda: False):
    """1.4.45 : le plan i est la suite de la vidéo du plan i-1, imaginée par Grok à partir de sa fin (geste continu, sans
    image de départ ni images jointes : le modèle de prolongation n'en prend pas). Le plan i garde seulement la suite."""
    from . import sequence_ia as Q, generateurs_video as GV, moteur
    if i < 1:
        raise ValueError(_("Le premier plan n'a rien à prolonger."))
    av_ = seq["plans"][i - 1]
    src = av_.get("fichier")
    if not (src and os.path.exists(src)):
        raise ValueError(_("Le plan {n} n'est pas fabriqué : rien à prolonger.", n=i))
    pl = seq["plans"][i]
    duree = max(2, min(10, int(pl.get("duree") or 6)))
    d = Q.dossier(seq)
    entier = os.path.join(d, f"plan{i + 1:02d}_prolonge_entier_{int(time.time())}.mp4")
    texte = pl.get("consigne") or Q.consigne(seq, pl, params)
    suite = os.path.join(d, f"plan{i + 1:02d}_prolonge_{int(time.time())}.mp4")
    if par_muse(seq, params):
        # 1.4.157 : Muse Video 2 prolonge avec les fiches et la voix (Grok, sans images jointes, inventait l'escalier) ; il
        # ne rend que la suite, jusqu'à 30 s
        refs = Q.references_du_plan(seq, pl)
        texte, voix = Q.parole_muse(seq, pl, texte)
        GV.prolonger_muse(params, src, texte, max(4, min(30, int(pl.get("duree") or 6))), suite, progression, arret, refs, voix,
                          seq.get("format"))
    else:
        entier, d0 = GV.prolonger_xai(params, src, texte, duree, entier, progression, arret)
        moteur.lancer(["-y", "-v", "error", "-ss", f"{d0 + 1 / 24:.3f}", "-i", entier, "-c:v", "libx264", "-crf", "17", "-preset",
                       "veryfast", "-c:a", "aac", suite])
    if pl.get("fichier") and os.path.exists(pl["fichier"]):
        pl["prises"] = [x for x in pl.get("prises") or [] if os.path.exists(x)] + [pl["fichier"]]
    pl.update(fichier=suite, prolonge=True, verdict=None, image_enchainee=False)
    pl.pop("entier", None)
    return suite


def par_muse(seq, params):
    """1.4.157 : prolonger et retoucher passent par Muse Video 2 quand c'est le moteur de la création, ou quand il n'y a pas
    de clef xAI mais une clef fal.ai."""
    from . import generateurs_video as GV
    m = GV.modele((seq or {}).get("moteur") or "", params) or {}
    if m.get("muse") and GV.clef(params, "fal"):
        return True
    return not GV.clef(params, "xai") and bool(GV.clef(params, "fal"))


def prix_prolonger(seq, i, params=None):
    from . import generateurs_video as GV, moteur
    if params is not None and par_muse(seq, params):
        src = seq["plans"][i - 1].get("fichier") if i >= 1 else ""
        d0 = float((moteur.sonder(src) or {}).get("duree") or 8) if src and os.path.exists(src) else 8.0
        return GV.prix_muse_prolonger(d0, max(4, min(30, int(seq["plans"][i].get("duree") or 6))))
    return GV.prix_retouche(max(2, min(10, int(seq["plans"][i].get("duree") or 6))) + 8)


def ou_levres(params):
    """« local » si ce poste sait caler les lèvres, sinon « cloud » s'il y a une clef fal.ai, sinon ""."""
    from . import levres as LV
    if not LV.local_manque():
        return "local"
    return "cloud" if LV.clef(params) else ""


# ------------------------------------------------------------------ 1.4.57 : le conseiller
def conseil(seq, params=None):
    """1.4.57 (Philippe, 06/12 22h09 : « si on ne discutait pas, comment j'aurais fait pour trouver les bonnes actions ») :
    le bouton conseillé pour avancer, avec sa raison, d'après les règles trouvées au tarmac. Rend
    {"bouton": "garder" | "cadrage" | "prolonger" | "fabriquer" | "question" | "", "raison": "..."}.
    "question" : PhilCut ne peut pas savoir seul ; la réponse (pl["suite"] = "continue" / "change") décide."""
    from . import sequence_ia as Q
    plans = seq.get("plans") or []
    if not actif(seq) or not plans:
        return {"bouton": "", "raison": ""}
    e = etape(seq)
    i = e.get("plan", 0)
    if e.get("quoi") == "regarder":
        return {"bouton": "garder", "raison": _("Si le plan vous convient, gardez-le en choisissant une image de fin où personne "
                                                "ne bouge ; un défaut à la fin : coupez avant (« Fin ici ] »).")}
    if e.get("quoi") != "fabriquer" or not 0 <= i < len(plans):
        return {"bouton": "", "raison": ""}
    pl = plans[i]
    if i == 0:
        return {"bouton": "fabriquer", "raison": _("Premier plan : il part de l'image de départ.")}
    entrent = revenants(seq, i)
    if entrent and not pl.get("cadrage_depart"):
        return {"bouton": "cadrage", "raison": _("{n} entre(nt) dans ce plan : placez-le d'abord sur l'image de départ (moins de "
                                                 "dérive des visages), regardez l'image, puis fabriquez.", n=", ".join(entrent))}
    if pl.get("cadrage_depart") or pl.get("instants"):
        return {"bouton": "fabriquer", "raison": _("L'image de départ est prête : fabriquez avec les images jointes.")}
    grok = Q.moteur_grok(seq, params)
    av = plans[i - 1]
    if not grok or not (av.get("fichier") and os.path.exists(av["fichier"])):
        return {"bouton": "fabriquer", "raison": _("Le plan repart de la dernière image du plan {p}, avec les images jointes.",
                                                   p=i)}
    suite = pl.get("suite")
    if suite == "continue":
        return {"bouton": "prolonger", "raison": _("Mêmes personnes, le geste continue et tout ce qu'il faut se voit déjà : "
                                                   "« Prolonger » enchaîne sans saut au raccord.")}
    if suite == "change":
        return {"bouton": "cadrage", "raison": _("Nouvel angle ou nouvel élément (une porte, un escalier…) : « Cadrage du "
                                                 "départ… » le montre d'abord, puis « Fabriquer ».")}
    return {"bouton": "question", "raison": _("Au plan {n}, la scène continue-t-elle telle quelle (mêmes personnes, et tout ce "
                                              "dont le plan a besoin se voit déjà sur la dernière image), ou faut-il montrer autre "
                                              "chose (un autre angle, la porte, l'escalier…) ?", n=i + 1)}
