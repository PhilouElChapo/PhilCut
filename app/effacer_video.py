"""1.4.74 : effacer un objet dans une vidéo (Philippe, 09/12 : « LaMa, choix à faire » ; « MiniMax-Remover : oui, à mettre »).

1. Les images du passage sont extraites (JPEG, 1920 px de large au plus).
2. L'objet désigné d'un ou plusieurs clics sur une image est suivi sur tout le passage : SAM 2.1 (moteur Labo) donne un
   masque par image.
3. La zone est remplie :
   - « rapide » : LaMa image par image (déjà dans PhilCut), puis lissage dans le temps (médiane de 5 images dans la zone),
     bon sur un plan fixe ; scintille quand la caméra bouge ;
   - « soigné » : MiniMax-Remover (moteur Labo) refait la zone sur tout le plan à la fois, même quand ça bouge.
4. La vidéo est remontée avec le son d'origine ; le plan peut ensuite l'utiliser (Annuler pour revenir).
Tout est calculé sur ce poste, gratuitement, et seulement au clic.
"""
import json
import os
import shutil
import tempfile

import numpy as np

from . import labo_local as LL, moteur
from .langue import _

METHODES = (("rapide", _("Rapide : LaMa image par image (plan fixe)")),
            ("soigne", _("Soigné : MiniMax-Remover (même si la caméra bouge)")))
DUREE_MAX = 20.0             # secondes par passage : au-delà, mémoire et temps de calcul deviennent trop grands


def extraire(video, debut, fin, dossier, largeur_max=1920):
    """Images du passage [debut, fin] (secondes de la source) : 00000.jpg… Renvoie (nombre, cadence)."""
    os.makedirs(dossier, exist_ok=True)
    f = moteur.sonder(video)
    ips = float(((f.get("video") or {}).get("cadence")) or 25.0)
    moteur.lancer(["-y", "-v", "error", "-ss", f"{debut:.3f}", "-i", video, "-t", f"{max(0.04, fin - debut):.3f}",
                   "-vf", f"scale='min({largeur_max},iw)':-2", "-q:v", "2", "-start_number", "0", os.path.join(dossier, "%05d.jpg")])
    n = len([x for x in os.listdir(dossier) if x.endswith(".jpg")])
    if not n:
        raise RuntimeError(_("Aucune image n'a pu être lue dans ce passage."))
    return n, ips


def manque(methode="rapide"):
    """Ce qui manque pour effacer sur ce poste (suivi SAM 2 ; et MiniMax-Remover pour la méthode soignée), ou ""."""
    m = LL.manque("masques_video")
    if m or methode == "rapide":
        return m
    return LL.manque("effacer_video")


def suivre(images, clics, depart, sortie, progression=None, arret=lambda: False, debut=0.0, fin=1.0):
    """clics : [(x, y, 1 = l'objet | 0 = pas l'objet)] normalisés, sur l'image n° depart. Renvoie les boîtes par image."""
    txt = ";".join(f"{x:.4f},{y:.4f},{int(l)}" for x, y, l in clics)
    LL.lancer("masques_video", ["--images", images, "--clics", txt, "--depart", str(int(depart)), "--sortie", sortie],
              progression, arret, debut, fin)
    try:
        return json.load(open(os.path.join(sortie, "boites.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return []


def masque(masques, nom_image):
    import cv2
    m = cv2.imread(os.path.join(masques, os.path.splitext(nom_image)[0] + ".png"), cv2.IMREAD_GRAYSCALE)
    return m


def apercu(images, masques, i):
    """Image n° i avec l'objet suivi en rouge (pour vérifier le suivi avant d'effacer)."""
    import cv2
    noms = sorted(x for x in os.listdir(images) if x.endswith(".jpg"))
    if not noms:
        return None
    nom = noms[max(0, min(len(noms) - 1, i))]
    img = cv2.imread(os.path.join(images, nom))
    m = masque(masques, nom) if masques else None
    if m is not None:
        rouge = img.copy()
        rouge[m > 127] = (0.45 * rouge[m > 127] + 0.55 * np.array([40, 40, 255])).astype(np.uint8)
        img = rouge
    return img


def remplir_rapide(images, masques, sortie, lisser=True, params=None, progression=None, arret=lambda: False, debut=0.0, fin=1.0):
    """LaMa image par image (OpenCV si LaMa n'est pas installé), puis médiane de 5 images dans la zone effacée."""
    import cv2
    from . import atelier_image as AI
    os.makedirs(sortie, exist_ok=True)
    noms = sorted(x for x in os.listdir(images) if x.endswith(".jpg"))
    remplies, zones = [], []
    for k, nom in enumerate(noms):
        if arret():
            raise InterruptedError
        img = cv2.imread(os.path.join(images, nom))
        m = masque(masques, nom)
        if m is None or not (m > 127).any():
            remplies.append(img)
            zones.append(None)
        else:
            bgra = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
            r, _m = AI.effacer_local_methode(bgra, m, params=params)
            remplies.append(r[:, :, :3])
            zones.append(cv2.dilate((m > 127).astype(np.uint8), np.ones((9, 9), np.uint8)))
        progression and progression(debut + (fin - debut) * 0.8 * (k + 1) / len(noms), _("Remplissage : image {i} sur {n}", i=k + 1, n=len(noms)))
    for k, nom in enumerate(noms):
        out = remplies[k]
        if lisser and zones[k] is not None:
            voisins = np.stack(remplies[max(0, k - 2):k + 3]).astype(np.float32)
            med = np.median(voisins, axis=0)
            a = cv2.GaussianBlur(zones[k].astype(np.float32), (0, 0), 3.0)[..., None]
            out = (out.astype(np.float32) * (1 - a) + med * a).clip(0, 255).astype(np.uint8)
        cv2.imwrite(os.path.join(sortie, nom), out, [cv2.IMWRITE_JPEG_QUALITY, 95])
    progression and progression(fin, _("Remplissage fait"))
    return sortie


def remplir_soigne(images, masques, sortie, pas=6, progression=None, arret=lambda: False, debut=0.0, fin=1.0):
    LL.lancer("effacer_video", ["--images", images, "--masques", masques, "--sortie", sortie, "--pas", str(int(pas))],
              progression, arret, debut, fin)
    return sortie


def remonter(images, ips, video, debut, fin, sortie):
    """La vidéo refaite, avec le son d'origine du passage."""
    f = moteur.sonder(video)
    args = ["-y", "-v", "error", "-framerate", f"{ips:.5f}", "-start_number", "0", "-i", os.path.join(images, "%05d.jpg")]
    if f.get("audio"):
        args += ["-ss", f"{debut:.3f}", "-t", f"{max(0.04, fin - debut):.3f}", "-i", video, "-map", "0:v", "-map", "1:a?",
                 "-c:a", "aac", "-b:a", "192k", "-shortest"]
    args += ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", sortie]
    moteur.lancer(args)
    return sortie


def dossier_sorties():
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "videos_effacees")
    os.makedirs(d, exist_ok=True)
    return d


def ajouter_effets(images, masques, sortie, progression=None, arret=lambda: False, debut=0.0, fin=1.0):
    """1.4.77 : l'ombre portée et le reflet de l'objet, repérés image par image (sans modèle), ajoutés à ses masques ; une
    image voisine sur deux est réunie à la courante pour que la zone ne clignote pas. Renvoie le nombre d'images où
    quelque chose a été trouvé."""
    import cv2
    from . import atelier_image as AI
    os.makedirs(sortie, exist_ok=True)
    noms = sorted(x for x in os.listdir(images) if x.endswith(".jpg"))
    trouves, ajouts = 0, []
    for k, nom in enumerate(noms):
        if arret():
            raise InterruptedError
        m = masque(masques, nom)
        if m is None:
            m = np.zeros(cv2.imread(os.path.join(images, nom)).shape[:2], np.uint8)
        a = np.zeros_like(m)
        if (m > 127).any():
            img = cv2.cvtColor(cv2.imread(os.path.join(images, nom)), cv2.COLOR_BGR2BGRA)
            e = AI.trouver_effets(img, m)
            for v in e.values():
                if v is not None:
                    a = np.maximum(a, v)
            trouves += bool(a.any())
        ajouts.append((m, a))
        progression and progression(debut + (fin - debut) * (k + 1) / len(noms), _("Ombre et reflet : image {i} sur {n}", i=k + 1, n=len(noms)))
    for k, nom in enumerate(noms):
        m, a = ajouts[k]
        for j in (k - 1, k + 1):
            if 0 <= j < len(ajouts):
                a = np.maximum(a, ajouts[j][1])
        cv2.imwrite(os.path.join(sortie, os.path.splitext(nom)[0] + ".png"), np.maximum(m, a))
    return trouves


def effacer(travail, methode, sortie, video, debut, fin, ips, params=None, progression=None, arret=lambda: False, pas=6, lisser=True,
            effets=False):
    """Avec les images et masques déjà faits dans `travail` (dossiers « images » et « masques ») : remplit puis remonte.
    effets (1.4.77) : l'ombre et le reflet de l'objet sont aussi effacés."""
    im, mk = os.path.join(travail, "images"), os.path.join(travail, "masques")
    out = os.path.join(travail, "efface_" + methode)
    shutil.rmtree(out, ignore_errors=True)
    a = 0.0
    if effets:
        mk2 = os.path.join(travail, "masques_effets")
        shutil.rmtree(mk2, ignore_errors=True)
        ajouter_effets(im, mk, mk2, progression, arret, 0.0, 0.1)
        mk, a = mk2, 0.1
    if methode == "soigne":
        remplir_soigne(im, mk, out, pas, progression, arret, a, 0.9)
    else:
        remplir_rapide(im, mk, out, lisser, params, progression, arret, a, 0.9)
    progression and progression(0.92, _("Montage de la vidéo…"))
    remonter(out, ips, video, debut, fin, sortie)
    progression and progression(1.0, _("Terminé"))
    return sortie


def nouveau_travail():
    return tempfile.mkdtemp(prefix="philcut-effacer-")
