"""Assistant de création (0.9.79) : le mode assisté de la vidéo par IA.

Philippe (17/11) : « tu as vu tout ce que l'on a été obligé de faire pour rallonger le rush… il faut être assisté ». Les
règles apprises à la main (un personnage par personne, une action par plan, fiches, images de départ et d'arrivée, plan
enchaîné sur une image validée, caméra jamais de dos) sont ici appliquées par le logiciel : on raconte la suite d'un
trait, une IA la lit avec l'image de départ et propose personnages, objets et plans ; on corrige en clair ; PhilCut
prépare fiches et images, fabrique, puis fait relire chaque plan par l'IA. Un budget (prévu, dépensé) suit tout.

Ce module ne dépend pas de l'interface ; il s'appuie sur sequence_ia (la séquence reste ouvrable en mode manuel).
"""
import copy
import os
import re

from . import sequence_ia as Q
from .langue import _

PRIX_IMAGE = 0.04
# 0.9.98 : le Réalisateur enchaîne tout par défaut ; les tests le coupent (PHILCUT_REALISATEUR=0), ainsi que la question de relecture
REALISATEUR_DEFAUT = os.environ.get("PHILCUT_REALISATEUR", "1") == "1"
MODE_SCENES = True             # 1.3.5 : False seulement dans les tests de l'ancien découpage geste par geste
PRIX_LECTURE = 0.01            # une lecture par l'IA cloud (analyse, correction, vérification) : ordre de grandeur


class ErreurAssistant(Exception):
    pass


CONSIGNE_ANALYSE = """Tu es réalisateur et tu prépares une courte séquence vidéo fabriquée par une IA vidéo, plan par plan.
{contexte}
A partir de l'histoire de l'utilisateur, rends un objet JSON :
{{"personnages": [{{"nom": "...", "genre": "personne" ou "objet", "sur_image": true ou false, "position": "gauche", "droite",
"centre" ou "", "boite": [x0, y0, x1, y1] en pourcentages de l'image (0 à 100) pour ce qui est sur l'image, sinon [],
"description": "..."}}],
 "lieux": [{{"nom": "...", "sur_image": true si c'est le décor de l'image de départ, "description": "lumière, matières, détails"}}],
 "plans": [{{"action": "...", "personnages": ["nom", ...], "hors_champ": "où sont ceux qu'on ne voit plus, ou vide",
 "depart": "état de la scène à sa première image",
 "enchainer": true ou false, "pourquoi_lien": "…",
 "visages": ["nom", ...], "coupe": true ou false,
 "lieu": "nom du lieu ou vide", "duree": 4 à {dmax}, "camera": "cadrage et mouvement : plan large, plan moyen, gros plan ; fixe,
 recule, s'approche, accompagne…", "image_clef": true ou false, "pourquoi_clef": "si image_clef : en quelques mots, ce
 qu'elle doit fixer (« elles sont déjà dans la voiture »), sinon vide"}}],
 "remarques": "une phrase pour l'utilisateur, ou vide"}}
Règles impératives :
- Un personnage = UNE seule personne (jamais « les deux femmes » comme un seul personnage). Donne à chacun un nom court et
  neutre (« Femme brune », « Chauffeur »), jamais le nom d'une personne réelle ou célèbre.
- Les personnes visibles sur l'image de départ : sur_image = true, avec leur position sur l'image et une description qui
  les distingue (cheveux, vêtements, accessoires). Les personnes inventées par l'histoire : sur_image = false, avec une
  description physique complète (âge, allure, vêtements).
- Un objet important qui revient dans plusieurs plans (véhicule, accessoire) : genre = "objet", décrit précisément (couleur,
  forme), sans marque.
- DES PLANS DE MONTAGE (1.3.11, choix de Philippe le 27/11) : la séquence est montée comme au cinéma, en plans
  filmés d'une traite, de {dmax} secondes au plus. Son « action » raconte ce qui s'y passe en 1 à 3 phrases courtes ; ce qui se
  passe EN MEME TEMPS reste dans le même plan (« le pilote serre la main des deux femmes pendant que l'hôtesse sourit »).
- DUREE VRAIE (1.4.245, Philippe le 01/01/2027 : « des plans trop courts génèrent des soucis ») : compte le temps réel des gestes et donne au
  plan leur somme, avec une seconde d'air : se lever 2 s, faire quelques pas 3 s, traverser une pièce 5 s, contourner un meuble 4 s, s'asseoir
  2 s, ouvrir une porte 2 s, descendre d'une voiture 4 s, une voiture qui arrive et s'arrête 6 s, un mouvement de caméra 3 s. « Elle se lève,
  contourne le bureau et s'arrête » = 9 à 12 s. Ce qui se suit au même endroit, avec les mêmes personnes, reste dans LE MEME plan : on ne
  coupe qu'à un changement de lieu, de moment ou de point de vue, ou quand la somme dépasse {dmax} s.
- AU PLUS DEUX VISAGES par plan : « visages » liste les personnes dont on voit le visage (0, 1 ou 2). Les autres personnes
  du plan (dans « personnages ») sont vues de dos, de loin ou en amorce floue, jamais de face. Pour un moment à quatre
  personnes, fais deux plans (un champ, un contrechamp) ou cadre deux visages et garde les autres de dos.
- FIDELE A L'IDEE (1.4.20, Philippe le 01/12 : « on a fait simple et le réalisateur fait compliqué ») : autant de plans que
  de moments décrits par l'utilisateur, pas plus ; n'invente ni plan, ni geste, ni vêtement, ni objet qu'il n'a pas dits.
  Un plan de coupe n'est ajouté QUE si l'utilisateur en parle, ou si la scène décrite compte au moins quatre moments.
- DES PLANS DE COUPE : entre deux plans à visages, ajoute quand c'est utile un plan de coupe de 4 à 5 s, SANS AUCUN
  VISAGE (« coupe »: true, « visages » vide) : deux mains qui se serrent, des pieds sur les marches, une main sur la
  rampe, la porte qui se ferme, une roue, un réacteur, un détail du décor. Il fait avancer l'histoire et cache les
  raccords. Ses « personnages » sont ceux dont on voit une partie (mains, pieds, tenue) ; jamais leur visage.
- PERSONNE SANS FICHE (1.4.4) : n'ajoute jamais une personne qui n'est pas un des personnages (agents de piste,
  passagers, passants, foule, personnel) : le moteur vidéo l'invente et elle change d'un plan à l'autre. Le décor réel
  vient déjà de l'image de départ ; n'écris que ce que font les personnages.
- PLANS PRECIS (1.4.168, méthode de Philippe le 20/12, celle du tarmac réussi) : l'« action » de chaque plan dit, pour
  chaque personne, OU elle est au début du plan par rapport à l'image de départ ou à la fin du plan d'avant : déjà dans
  l'image (« le pilote et l'hôtesse, déjà debout à côté des deux femmes devant l'avion, leur sourient… »), ou hors champ
  et qui entre (« le pilote et l'hôtesse, qui se tenaient près de l'avion hors champ, entrent dans le cadre et
  s'approchent d'elles »). Puis les gestes, dans l'ordre, chacun avec son sujet nommé. Une personne ne sort pas d'un
  véhicule ou d'un bâtiment qu'on n'a pas vu s'ouvrir : fais-la plutôt se tenir à côté. Sois précis sur qui, où et quoi ;
  laisse libres les détails (expressions, petits gestes).
- UN PLAN DE COUPE = UNE SEULE ACTION, 4 à 5 s (pas « puis » ni deux gestes).
- PRESENCE CONTINUE (1.4.6) : une personne présente dans le plan d'avant et dans le plan d'après est aussi dans
  « personnages » du plan entre les deux (de dos ou en amorce si elle n'a pas de visage), sinon elle disparaît.
- ORDRE DU TEMPS (1.4.6) : une personne qui monte ou entre quelque part (avion, voiture, maison) n'est plus dehors dans
  le plan suivant ; ce qui se passe avant (saluer, serrer la main) vient AVANT ce plan.
- Le moins de plans possible pour tout raconter, 10 au plus.
- « depart » : l'état exact de la scène à sa PREMIERE image, avant toute action (qui est où, dans quelle posture, ce
  qu'on voit du décor) : « Les deux femmes debout devant l'avion, porte ouverte, escalier sorti ; le pilote et
  l'hôtesse à droite, à dix mètres ». Chaque scène repart d'une image neuve : écris « depart » pour qu'il prolonge la
  fin de la scène d'avant.
- Un véhicule qui s'en va (roule, décolle, démarre) a SA scène, sans aucun personnage visible (liste vide) : seulement
  le véhicule et le décor.
- Chaque plan liste seulement les personnages et objets qu'on y VOIT, par leur nom exact. Suis la continuité d'un plan à
  l'autre : quelqu'un qui monte dans un véhicule, entre dans un bâtiment ou sort du champ n'apparaît plus dans les plans
  suivants tant que l'histoire ne le fait pas ressortir ; dis où il est dans « hors_champ » (« les deux femmes sont dans la
  voiture »). Une liste vide = on ne voit aucun personnage (seulement le décor ou un objet).
- Le lien entre deux scènes (« enchainer », sur la scène qui suit) : true quand elle continue EXACTEMENT le même moment
  au même endroit (mêmes personnes, mêmes places : « elles montent l'escalier » juste après « elles arrivent au pied de
  l'escalier ») ; elle part alors de la vraie dernière image de la scène d'avant. false quand on change de lieu, de
  moment ou d'angle (un raccord de cinéma) : elle part de sa propre image, décrite dans « depart ». La première scène :
  false. « pourquoi_lien » : en quelques mots, pourquoi.
- « image_clef » (sur une scène) : true seulement quand l'état à la FIN de cette scène doit être exact, surtout quand la
  scène suivante s'y enchaîne (« elles sont en haut de l'escalier, la porte ouverte ») : cette image finira la scène et
  commencera la suivante. Sinon false (le moteur joue librement). « pourquoi_clef » : ce qu'elle doit fixer.
- Le cadrage suit l'action : plan large quand on se déplace d'un lieu à l'autre ou quand un véhicule doit tenir dans
  l'image, plus serré pour un geste ; dis-le dans « camera ».
- Caméra : simple et stable (recule, accompagne de côté, fixe) ; jamais de dos quand les visages doivent rester
  reconnaissables.
- Un lieu = un décor où se passent un ou plusieurs plans (l'escalier, la rue devant l'entrée…) ; au plus 4 lieux.
- Chaque événement de l'histoire est dans une scène, dans l'ordre, jusqu'au DERNIER (un départ, un roulage, un décollage,
  une porte qui se ferme comptent chacun) : relis l'histoire à la fin et ajoute ce qui manque. Au plus 10 plans. Ecris nom,
  description, action, depart et caméra en {langue}.
"""

CONSIGNE_MODIFIER = """Tu aides à préparer une séquence vidéo par IA. Voici son état (JSON) et une demande de l'utilisateur.
Rends l'état modifié, au même format : {{"personnages": [...], "plans": [...], "message": "ce que tu as changé, en une
phrase"}}. Ne change que ce qui est demandé ; garde mot pour mot les noms, descriptions et actions qui ne sont pas concernés.
Mêmes règles : un personnage = une personne ; chaque plan dure le temps réel de ses gestes, {dmax} s au plus (3 à 5 s pour un plan de coupe), filmé d'une
traite (les actions simultanées ensemble, jamais une phrase coupée en deux plans), avec « depart » (l'état de sa première
image), « visages » (au plus deux personnes vues de face, les autres de dos ou de loin) et « coupe » (true : plan de coupe
sans aucun visage : mains, pieds, porte, roue, détail) ; un véhicule qui s'en va a sa scène sans personnage ; chaque plan liste ses personnages ; une personne présente
au plan d'avant et au plan d'après reste dans celui du milieu ; une personne entrée dans un véhicule ou un bâtiment n'est
plus dehors au plan suivant (ce qui précède son entrée se place avant) ; aucun nom de personne réelle. Ecris en {langue}."""

CONSIGNE_VERIFIER = """Tu contrôles un plan vidéo fabriqué par une IA. Les {n} premières images sont les fiches de référence
des personnages ({noms}). Les trois dernières sont le début, le milieu et la fin du plan fabriqué. Action demandée : « {action} ».
Rends un objet JSON : {{"visages": true si les personnes du plan ressemblent bien à leurs fiches du début à la fin (visage,
cheveux, vêtements), "action": true si l'action demandée est visible et plausible (personne ne traverse un objet, pas de
membre en trop), "probleme": "en une phrase courte, en {langue}, ce qui ne va pas ; vide si tout va bien"}}."""


def _langue():
    from . import langue
    return {"fr": "français", "en": "English", "de": "Deutsch", "es": "español", "it": "italiano"}.get(langue.LANGUE or "fr", "français")


def niveaux(params):
    """[(clef, libellé)] des IA qui peuvent mener l'assistance : cloud d'abord (le plus fiable), puis ce poste."""
    from . import ia
    clefs = {m for m, _k in ia.moteurs(dict(params, ia_moteur="claude"))}
    out = []
    if "claude" in clefs:
        out.append(("claude", _("Claude (cloud, le plus fiable)")))
    if "gemini" in clefs:
        out.append(("gemini", _("Gemini (cloud)")))
    out.append(("locale", _("IA locale (sur ce poste, gratuit)")))
    return out


def _jpeg(chemin, cote=1024):
    """L'image en JPEG réduit (octets) : assez pour être lue par une IA, légère à envoyer."""
    import tempfile
    from . import moteur
    sortie = os.path.join(tempfile.gettempdir(), f"philcut_assist_{os.getpid()}_{abs(hash(chemin)) % 10 ** 8}.jpg")
    moteur.lancer(["-y", "-i", chemin, "-vf", f"scale='min({cote},iw)':-2", "-frames:v", "1", "-q:v", "4", sortie])
    with open(sortie, "rb") as f:
        return f.read()


def demander(params, consigne, texte, images=(), niveau="claude", max_jetons=3000):
    """Objet JSON rendu par l'IA choisie ; les images sont des chemins de fichiers."""
    octets = [_jpeg(i) for i in images if i and os.path.exists(i)]
    if niveau == "locale":
        from . import ia_locale, analyse_locale
        modele = ia_locale.modele_actif(params)
        if not modele:
            raise ErreurAssistant(_("Aucune IA sur ce poste : Edition › Préférences › IA locale, ou choisissez Claude ou Gemini."))
        return analyse_locale.lire_json(ia_locale.generer(modele, consigne + "\n\n" + texte, octets, json_attendu=True, params=params))
    from . import ia
    ancien = ia.MOTEUR_FORCE
    ia.MOTEUR_FORCE = niveau if niveau in ("claude", "gemini") else ancien
    try:
        return ia.demander(params, consigne, texte, images=octets or None, json_attendu=True, max_jetons=max_jetons)
    finally:
        ia.MOTEUR_FORCE = ancien


# ------------------------------------------------------------------ lecture des réponses (tout est borné)
def _texte(v, n=400):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n]


def lire_analyse(d, duree_max=15):
    """Réponse de l'IA rendue sûre : noms uniques, genres connus, durées bornées, plans qui citent des noms existants."""
    d = d if isinstance(d, dict) else {}
    persos, vus = [], set()
    for p in (d.get("personnages") or [])[:8]:
        if not isinstance(p, dict):
            continue
        nom = _texte(p.get("nom"), 40)
        if not nom or nom.lower() in vus:
            continue
        vus.add(nom.lower())
        persos.append({"nom": nom, "genre": "objet" if str(p.get("genre", "")).lower().startswith("obj") else "personne",
                       "sur_image": bool(p.get("sur_image")),
                       "position": _texte(p.get("position"), 12).lower() if _texte(p.get("position"), 12).lower() in
                       ("gauche", "droite", "centre", "left", "right", "center") else "",
                       "description": _texte(p.get("description")), "style": _texte(p.get("style"), 60),
                       "boite": lire_boite(p.get("boite")) if p.get("sur_image") else None})
    lieux, vus_l = [], set()
    for li in (d.get("lieux") or [])[:4]:
        if isinstance(li, dict) and _texte(li.get("nom"), 40) and _texte(li.get("nom"), 40).lower() not in vus_l:
            vus_l.add(_texte(li.get("nom"), 40).lower())
            lieux.append({"nom": _texte(li.get("nom"), 40), "sur_image": bool(li.get("sur_image")), "description": _texte(li.get("description")),
                          "image_n": 2 if str(li.get("image") or "") == "2" else 1})
    plans = []
    for pl in (d.get("plans") or [])[:16]:
        if not isinstance(pl, dict) or not _texte(pl.get("action")):
            continue
        try:
            duree = int(round(float(pl.get("duree") or Q.DUREE_PLAN)))
        except (TypeError, ValueError):
            duree = Q.DUREE_PLAN
        noms = []
        for n in (_texte(x, 40) for x in (pl.get("personnages") or []) if x):
            if n.lower() in vus:
                noms.append(n)
            elif relier_noms([n], [x["nom"] for x in persos])[0].lower() in vus:
                noms.append(relier_noms([n], [x["nom"] for x in persos])[0])
            elif len(persos) < 8 and not re.search(FIGURANTS, n, re.I):
                # 1.4.25 (banc d'essai) : un nom cité par un plan sans carte (l'ordinateur portable, IA locale) en reçoit une ;
                # jamais une foule (agents, passagers : le moteur les inventerait)
                vus.add(n.lower())
                persos.append({"nom": n, "genre": "personne" if re.search(PERSONNES, n, re.I) else "objet", "sur_image": False,
                               "position": "", "description": n, "style": "", "boite": None})
                noms.append(n)
        lieu = _texte(pl.get("lieu"), 40)
        if lieu and lieu.lower() not in vus_l and lieux:   # 1.4.25 : « la cuisine » pour « Cuisine » : relié, pas perdu
            lieu = relier_noms([lieu], [x["nom"] for x in lieux])[0]
        plans.append({"action": _texte(pl.get("action"), 3000), "personnages": noms, "duree": max(3, min(duree_max, duree)),
                      "depart": _texte(pl.get("depart"), 400), "coupe": bool(pl.get("coupe")),
                      "visages": [n for n in (_texte(x, 40) for x in (pl.get("visages") or []) if x) if n.lower() in vus][:2],
                      "enchainer_ia": bool(pl.get("enchainer")) and bool(plans), "lien_pourquoi": _texte(pl.get("pourquoi_lien"), 160),
                      "camera": _texte(pl.get("camera"), 160), "lieu": lieu if lieu.lower() in vus_l else "",
                      "hors_champ": _texte(pl.get("hors_champ"), 200), "visibles_fixes": True,
                      "clef": bool(pl.get("image_clef")), "clef_pourquoi": _texte(pl.get("pourquoi_clef"), 160)})
    return {"personnages": persos, "lieux": lieux, "plans": plans, "remarques": _texte(d.get("remarques") or d.get("message"), 300)}


PERSONNES = (r"\b(homme|femme|fille|garçon|enfant|monsieur|madame|pilote|hôtesse|secrétaire|directeur|directrice|chanteu[rs]e?|"
             r"musicien(ne)?|ami(e)?|mère|père|frère|sœur|soeur)s?\b")


def lire_boite(b):
    """[x0, y0, x1, y1] en fractions (0..1), rangées et assez grandes ; None si la boîte n'est pas lisible."""
    try:
        x0, y0, x1, y1 = (float(v) for v in list(b)[:4])
    except (TypeError, ValueError):
        return None
    if max(x0, y0, x1, y1) > 1.5:                       # pourcentages (ou 0..1000 à la façon de Gemini)
        k = 1000.0 if max(x0, y0, x1, y1) > 100.5 else 100.0
        x0, y0, x1, y1 = x0 / k, y0 / k, x1 / k, y1 / k
    x0, x1 = sorted((max(0.0, min(1.0, x0)), max(0.0, min(1.0, x1))))
    y0, y1 = sorted((max(0.0, min(1.0, y0)), max(0.0, min(1.0, y1))))
    return [round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4)] if x1 - x0 > 0.03 and y1 - y0 > 0.03 else None


BOITES_POSITION = {"gauche": [0.04, 0.08, 0.46, 0.98], "left": [0.04, 0.08, 0.46, 0.98], "droite": [0.54, 0.08, 0.96, 0.98],
                   "right": [0.54, 0.08, 0.96, 0.98], "centre": [0.3, 0.08, 0.7, 0.98], "center": [0.3, 0.08, 0.7, 0.98]}


def boite_par_defaut(p):
    return BOITES_POSITION.get(p.get("position") or "", [0.3, 0.08, 0.7, 0.98])


def boite_autour(x, y, larg=0.3, haut=0.85):
    """Un clic sur l'image (fractions) : un cadre de personne debout centré sur le clic, gardé dans l'image."""
    x0 = max(0.0, min(1.0 - larg, x - larg / 2))
    y0 = max(0.0, min(1.0 - haut, y - haut / 2))
    return [round(x0, 4), round(y0, 4), round(x0 + larg, 4), round(y0 + haut, 4)]


def decouper(image, boite, sortie, marge=0.12, detourer=True, personne=True):
    """La personne ou l'objet découpé dans l'image (avec un peu de marge) : c'est cette découpe qui fait la fiche, et non
    plus toute la photo de groupe. 0.9.96 : détourée seulement pour une personne et avec le modèle « Détourage de personne »
    de ce poste ; sinon le cadre reste tel quel (le détourage approximatif mélangeait les voisins à l'objet)."""
    from . import moteur
    from PySide6.QtGui import QImage
    q = QImage(image)
    w, h = q.width(), q.height()
    if not (w and h):
        return ""
    x0, y0, x1, y1 = boite
    mx, my = (x1 - x0) * marge, (y1 - y0) * marge
    x0, y0, x1, y1 = max(0.0, x0 - mx), max(0.0, y0 - my), min(1.0, x1 + mx), min(1.0, y1 + my)
    cw, ch = max(16, int((x1 - x0) * w)) // 2 * 2, max(16, int((y1 - y0) * h)) // 2 * 2
    moteur.lancer(["-y", "-i", image, "-vf", f"crop={cw}:{ch}:{int(x0 * w)}:{int(y0 * h)}", "-frames:v", "1", sortie])
    if not os.path.exists(sortie):
        return ""
    if detourer and personne:
        detourer_decoupe(sortie, marge / (1 + 2 * marge))
    return sortie


def detourage_local_possible():
    """Le modèle « Détourage de personne » est-il installé ? (sans lui, pas de détourage sur ce poste)"""
    try:
        from . import segmentation
        return bool(segmentation._portable())
    except Exception:      # noqa: BLE001
        return False


def detourer_decoupe(chemin, marge=0.1):
    """Une personne détourée dans son cadre par le modèle « Détourage de personne » de ce poste, posée sur un fond blanc uni,
    ce que les IA lisent le mieux. 0.9.96 : plus de GrabCut (il gardait des morceaux de décor et de voisins). Renvoie True si
    le détourage a été fait (sinon la découpe reste telle quelle)."""
    try:
        import cv2
        import numpy as np
        from . import segmentation
        if not segmentation._portable():
            return False
        img = cv2.imread(chemin)
        if img is None:
            return False
        H, L = img.shape[:2]
        m = segmentation.masque_image(img)
        if m is None:
            return False
        part = (m > 127).mean()
        if not 0.12 < part < 0.97:            # rien ou tout : on garde la découpe
            return False
        a = cv2.GaussianBlur(m, (0, 0), 1.2).astype(np.float32)[..., None] / 255.0
        blanc = np.full_like(img, 255)
        cv2.imwrite(chemin, (img * a + blanc * (1 - a)).astype(np.uint8))
        return True
    except Exception:          # noqa: BLE001
        return False


CONSIGNE_ISOLER = ("Keep ONLY the main {quoi} in the centre of this image, exactly identical: same face, hair, body, clothes, "
                   "colours, shape, markings and proportions. Remove everything else (other people, other objects, background) "
                   "and place it whole and uncropped on a plain pure white background, same angle. It stays exactly as in the "
                   "photo; clean picture.")
PRIX_ISOLER = 0.04


def isoler_gemini(chemin, quoi, params):
    """0.9.96 : Gemini garde seulement le sujet du cadre, entier, sur fond blanc (environ 0,04 $) ; remplace le fichier."""
    from . import ia
    with open(chemin, "rb") as f:
        octets = f.read()
    r = ia.retoucher_image(params, octets, CONSIGNE_ISOLER.format(quoi=quoi))
    if not r:
        raise ErreurAssistant(_("Gemini n'a pas rendu d'image."))
    with open(chemin, "wb") as f:
        f.write(r)
    return chemin


CONSIGNE_DECRIRE = """Tu aides à décrire {quoi} pour qu'une IA le dessine puis le garde identique d'un plan vidéo à l'autre. Voici ce
qu'en dit l'utilisateur et l'histoire. Rends un objet JSON {{"description": "description physique précise et complète en une ou
deux phrases ({details}), sans aucun nom de personne réelle ni marque"}}. Garde tout ce que l'utilisateur a écrit. Ecris en {langue}."""


def aider_a_decrire(params, p, histoire="", niveau="claude", image=None):
    """Complète la description d'un personnage ou d'un objet (inventé, ou vu sur l'image jointe)."""
    objet = p.get("genre") == "objet"
    r = demander(params, CONSIGNE_DECRIRE.format(quoi=_("un objet") if objet else _("une personne"), langue=_langue(),
                                                 details="couleur, forme, matière, état" if objet else
                                                 "âge, allure, visage, cheveux, vêtements, chaussures"),
                 f"Nom : {p.get('nom', '')}\nCe qu'en dit l'utilisateur : {p.get('description', '')}\nHistoire : {histoire}",
                 [image] if image else [], niveau, max_jetons=600)
    return _texte((r or {}).get("description"), 500) if isinstance(r, dict) else ""


CONTEXTE_RACCORD = ("L'image jointe montre DEUX images côte à côte : à gauche la DERNIERE image d'un rush filmé, à droite la "
                    "PREMIERE image du rush filmé ensuite. Entre les deux, rien n'a été filmé : la séquence reconstitue ce qui s'est "
                    "passé. Le premier plan part exactement de l'image de gauche, le dernier plan arrive exactement sur l'image de "
                    "droite (même cadrage, mêmes personnes, même lieu). Les boîtes sont en pourcentages de l'image entière (les deux "
                    "côte à côte). Pour chaque lieu, ajoute \"image\": 1 (décor de gauche) ou 2 (décor de droite). Prévois une "
                    "image clef partout où l'état doit être respecté pour arriver à droite (quelqu'un qui attend, qui arrive, un "
                    "changement de lieu).")


def image_raccord(gauche, droite, sortie):
    """Les deux images réelles côte à côte, même hauteur, séparées d'un trait blanc (0.9.87) : une seule image pour que
    l'assistant voie l'avant et l'après, et pour tracer les cadres des personnes de l'un ou l'autre côté."""
    from PySide6.QtGui import QImage, QPainter, QColor
    a, b = QImage(gauche), QImage(droite)
    if a.isNull() or b.isNull():
        return gauche
    H = min(720, max(a.height(), b.height()))
    a = a.scaledToHeight(H)
    b = b.scaledToHeight(H)
    sep = max(6, H // 90)
    img = QImage(a.width() + sep + b.width(), H, QImage.Format_RGB32)
    img.fill(QColor("#ffffff"))
    p = QPainter(img)
    p.drawImage(0, 0, a)
    p.drawImage(a.width() + sep, 0, b)
    p.end()
    img.save(sortie)
    return sortie


# 1.4.245 (Philippe, 01/01/2027 : « video longue automatique ia avec risque de perte d'infos, et on balance les 45 secondes » ; « suivant le
# prompt, plusieurs de 45 si 45 est trop court ») : les mêmes cartes, mais l'histoire tient dans une vidéo, ou dans quelques-unes
CONSIGNE_LONGUE = """
CETTE FOIS, UNE VIDEO LONGUE. Ces règles remplacent celles du découpage ci-dessus :
- Toute l'histoire tient dans UN SEUL élément de « plans », fabriqué en une fois, de {dmax} s au plus. Compte d'abord le temps réel de toute
  l'histoire ; si elle a besoin de plus de {dmax} s, fais-en plusieurs, chacun de {dmax} s au plus et d'au moins 12 s, coupés là où le lieu ou le
  moment change ; chacun suit le précédent (« enchainer » : true si c'est le même moment).
- « action » est le déroulé minuté, sans trou, de 0 à la durée : « [0-7 s] La limousine arrive par la droite et s'arrête, la caméra recule.
  [7-13 s] Le chauffeur descend et ouvre la porte arrière. [13-22 s] … ». Chaque moment dit qui, où, le geste, et le mouvement de caméra. Les
  changements de lieu ou de point de vue se font dedans (« la caméra tourne et découvre l'entrée du restaurant »).
- Ni plan de coupe, ni image_clef (« coupe » et « image_clef » : false). « visages » : les deux personnes principales au plus.
"""


def moteur_long(params):
    """Le moteur des vidéos longues : le plus long des moteurs à fiches dont la clef est là (HappyWan, 45 s), le moins cher à durée égale."""
    from . import generateurs_video as GV
    ms = [m for m in GV.disponibles(params) if m.get("ref_images") and m.get("durees") and not m.get("suite") and max(m["durees"]) >= 30]
    return max(ms, key=lambda m: (max(m["durees"]), -float(m.get("prix_s") or 9)))["id"] if ms else ""


def analyser(params, histoire, image=None, niveau="claude", image_fin=None, longue=False, duree_max=15):
    """L'IA lit l'histoire (et regarde l'image de départ) : personnages, objets, plans d'une action. image_fin (0.9.87) : la
    première image du rush suivant ; `image` est alors l'image double (avant | après)."""
    contexte = (CONTEXTE_RACCORD if image and image_fin else
                "L'image jointe est la DERNIERE image d'un plan déjà tourné : la séquence en est la suite directe ; le premier plan "
                "part exactement de cette image." if image else
                "Il n'y a pas d'image de départ : tous les personnages sont inventés (sur_image = false).")
    consigne = lambda c: CONSIGNE_ANALYSE.format(contexte=c, langue=_langue(), dmax=duree_max) + (       # noqa: E731
        CONSIGNE_LONGUE.format(dmax=duree_max) if longue else "")
    try:
        r = lire_analyse(demander(params, consigne(contexte), "Histoire : " + histoire.strip(), [image] if image else [], niveau,
                                  max_jetons=7000), duree_max)
    except Exception as e:      # noqa: BLE001 : 0.9.86 : image refusée → on redemande sans l'image avant d'abandonner
        if not image or "clef" in str(e).lower() or "refusée" in str(e).lower():
            raise
        contexte = ("L'image de départ n'a pas pu être lue : déduis les personnes de l'histoire (sur_image = true pour celles "
                    "qui y sont déjà au début, position et boîte vides).")
        r = lire_analyse(demander(params, consigne(contexte), "Histoire : " + histoire.strip(), [], niveau, max_jetons=7000), duree_max)
    if not r["plans"]:
        raise ErreurAssistant(_("L'IA n'a pas proposé de plan utilisable : reformulez l'histoire, ou changez d'IA."))
    return r


CONSIGNE_CONTINUITE = """Tu es scripte (continuité) sur une séquence vidéo fabriquée par une IA, plan par plan. Voici les
personnages et objets (noms exacts) et les plans dans l'ordre. Pour CHAQUE plan, dis qui et quoi on VOIT réellement à l'image,
en suivant l'histoire : quelqu'un qui monte dans un véhicule, entre quelque part ou sort du champ n'est plus visible dans les
plans suivants tant qu'il n'en ressort pas. Dis où sont ceux qu'on ne voit pas. Propose le cadrage qui permet l'action (plan
large pour un déplacement ou un véhicule entier, plus serré pour un geste ; fixe, recule, s'approche, accompagne).
Rends un objet JSON {{"plans": [{{"personnages": ["nom", ...], "hors_champ": "...", "camera": "..."}}]}} avec exactement
{n} plans, dans le même ordre. Ecris en {langue}."""


def continuite(params, seq, niveau="claude"):
    """0.9.86 : la scripte. Remplit, plan par plan, qui est visible, où sont les autres, et le cadrage (texte seul, peu
    coûteux). Les plans gardent leur action. Renvoie le nombre de plans changés."""
    noms = [p["nom"] for p in seq["personnages"]]
    texte = ("Personnages et objets : " + "; ".join(f"{p['nom']} ({(p.get('description') or '')[:120]})" for p in seq["personnages"]) +
             "\nPlans :\n" + "\n".join(f"{i + 1}. {pl.get('action', '')}" for i, pl in enumerate(seq["plans"])))
    r = demander(params, CONSIGNE_CONTINUITE.format(n=len(seq["plans"]), langue=_langue()), texte, [], niveau, max_jetons=1500)
    lignes = (r or {}).get("plans") if isinstance(r, dict) else None
    if not isinstance(lignes, list) or len(lignes) != len(seq["plans"]):
        raise ErreurAssistant(_("La continuité n'a pas pu être établie : réessayez, ou remplissez la colonne « Qui »."))
    bas = {n.lower(): n for n in noms}
    change = 0
    for pl, l in zip(seq["plans"], lignes):
        if not isinstance(l, dict):
            continue
        vus = [bas[x.lower()] for x in (_texte(y, 40) for y in l.get("personnages") or [] if y) if x.lower() in bas]
        avant = (pl.get("personnages"), pl.get("hors_champ"), pl.get("camera"))
        pl["personnages"] = vus
        pl["hors_champ"] = _texte(l.get("hors_champ"), 200)
        if l.get("camera"):
            pl["camera"] = _texte(l.get("camera"), 160)
        pl["visibles_fixes"] = True
        if avant != (pl["personnages"], pl["hors_champ"], pl.get("camera")):
            change += 1
    return change


def analyse_simple(histoire):
    """Sans IA : une phrase ou un « puis » = un plan ; les personnages restent à ajouter à la main."""
    return {"personnages": [], "remarques": "",
            "plans": [{"action": pl["action"], "personnages": [], "duree": Q.DUREE_PLAN, "camera": ""} for pl in Q.decouper_simple(histoire)]}


# ------------------------------------------------------------------ de l'analyse à la séquence
_POSITIONS = {"gauche": _("à gauche sur l'image"), "left": _("à gauche sur l'image"), "droite": _("à droite sur l'image"),
              "right": _("à droite sur l'image"), "centre": _("au centre de l'image"), "center": _("au centre de l'image")}


def description_complete(p):
    """« à gauche sur l'image, cheveux longs bruns… » : la position sert à choisir la bonne personne d'une photo de groupe."""
    pos = _POSITIONS.get(p.get("position") or "", "") if p.get("sur_image") else ""
    d = (p.get("description") or "").strip()
    return ", ".join(x for x in (pos, d) if x and not (pos and d.lower().startswith(pos.lower())))


def _sans_accent(t):
    import unicodedata
    t = unicodedata.normalize("NFD", (t or "").lower())
    return " ".join("".join(c for c in t if unicodedata.category(c) != "Mn" and (c.isalnum() or c == " ")).split())


def relier_noms(noms, connus):
    """1.0.6 : les noms cités par les plans, ramenés aux noms des cartes. Une carte renommée (prise dans la bibliothèque :
    « Maxime » devenu « Pilote Maxime ») gardait ses plans sous l'ancien nom : le pilote n'apparaissait plus nulle part et
    n'avait pas de fiche. Même nom sans accents, nom contenu dans l'autre, ou un mot de plus de 3 lettres en commun."""
    vus, sortie = set(), []
    nets = [(c, _sans_accent(c)) for c in connus]
    for n in noms or []:
        m = _sans_accent(n)
        trouve = next((c for c, x in nets if x == m), None) or \
            next((c for c, x in nets if len(m) > 3 and len(x) > 3 and (m in x or x in m)), None)
        if trouve is None:
            mots = {w for w in m.split() if len(w) > 3}
            cand = [c for c, x in nets if mots & {w for w in x.split() if len(w) > 3}]
            trouve = cand[0] if len(cand) == 1 else None
        nom = trouve or n
        if nom not in vus:
            vus.add(nom)
            sortie.append(nom)
    return sortie


# 1.4.247 : ce qui appartient à la vidéo ou aux mots d'avant, et ne suit pas un plan dont le texte a changé
DU_TEXTE = ("consigne", "precision", "precision_fin", "fichier", "verdict", "images_ok", "garde", "fin_choisie", "video_brute", "entrees_vues", "entrent",
            "entier", "instants", "levres", "parole_wav", "prises_parole", "saut_debut", "debut_coupe", "image_fin", "fin_reelle", "suit_plan_avant",
            "sans_fin", "clef", "clef_pourquoi", "comparaison", "fait_par")
# ce que la nouvelle lecture du plan décide elle-même
DE_LA_LECTURE = ("action", "personnages", "camera", "duree", "lieu", "hors_champ", "visibles_fixes", "etat_depart", "coupe", "visages", "enchainer", "enchainer_ia",
                 "lien_pourquoi", "groupe", "erreur", "repliques", "voix")


def meme_plan(action, rang, libres):
    """Le rang, parmi `libres` [(rang, plan d'avant)], du plan dont le texte vient d'être corrigé ; None si c'est un autre plan."""
    import difflib
    mots = lambda t: re.findall(r"\w+", (t or "").lower())      # noqa: E731
    notes = [(difflib.SequenceMatcher(None, mots(action), mots(pl.get("action"))).ratio() + (0.3 if k == rang else 0.0), -abs(k - rang), k)
             for k, pl in libres]
    return max(notes)[2] if notes and max(notes)[0] >= 0.6 else None


def appliquer(seq, analyse, image=None, image_cartes=None):
    """Met l'analyse dans la séquence en gardant ce qui est déjà fait pour ce qui n'a pas changé (fiches, images, vidéos)."""
    anciens = {p["nom"].lower(): p for p in seq.get("personnages") or []}
    persos = []
    for a in analyse["personnages"]:
        p = Q.personnage(a["nom"], description_complete(a), a.get("style", ""))
        vieux = anciens.get(a["nom"].lower())
        for cle in ("source", "boite", "photo", "decoupe", "accord", "biblio", "planche", "images", "tenue", "mode",
                    "gros_plans"):                        # ce que la carte a fixé suit
            if a.get(cle) is None and vieux and vieux.get(cle) is not None:
                if cle == "decoupe" and (a.get("boite") or vieux.get("boite")) != vieux.get("boite"):
                    continue                              # cadre changé : la découpe est refaite
                a[cle] = vieux[cle]
        source = a.get("source") or ("image" if a["sur_image"] and image else "inventer")
        for cle in ("tenue", "mode", "planche_tenue", "de_cote"):        # 0.9.88 : tenue de la scène, façon de créer
            val = a.get(cle) or (vieux or {}).get(cle)
            if val:
                p[cle] = val
        p.update(genre=a["genre"], sur_image=source == "image", position=a.get("position", ""), brut=a.get("description", ""),
                 source=source, boite=a.get("boite") or (boite_par_defaut(a) if source == "image" else None))
        if source == "bibliotheque":                      # 0.9.81 : repris tel quel de la bibliothèque (fiche comprise)
            p["images"] = [x for x in a.get("images") or [] if x and os.path.exists(x)]
            if a.get("planche") and os.path.exists(a["planche"]):
                p["planche"] = a["planche"]
            p["biblio"] = a.get("biblio", "")
        elif source == "image" and (image_cartes or image):
            dec = a.get("decoupe") if a.get("decoupe") and os.path.exists(a["decoupe"]) else ""
            if not dec and p["boite"]:
                try:
                    dec = decouper(image_cartes or image, p["boite"], os.path.join(Q.dossier(seq), "decoupe_" + re.sub(r"[^\w-]+", "_", a["nom"])[:30] + ".png"), personne=a.get("genre") != "objet")
                except Exception:      # noqa: BLE001 : sans découpe, la photo entière et la position suffisent
                    dec = ""
            p["decoupe"] = dec
            p["images"] = [x for x in (dec, image_cartes or image) if x]
        elif source == "photo" and a.get("photo"):
            p["photo"] = a["photo"]
            p["images"] = [a["photo"]]
        if a.get("accord"):
            p["accord"] = True
        if a.get("gros_plans"):                           # 1.4.34 : les gros plans de la carte (visage, détail)
            p["gros_plans"] = [x for x in a["gros_plans"] if x and os.path.exists(x)]
        if vieux and vieux.get("description") == p["description"] and vieux.get("style", "") == p["style"] and \
                vieux.get("images") == p["images"]:
            for cle in ("planche", "accord"):
                if vieux.get(cle):
                    p[cle] = vieux[cle]
        persos.append(p)
    if "lieux" in analyse:                                  # 0.9.81 : les lieux (décor de l'image, photo, décrit, bibliothèque)
        anciens_l = {x["nom"].lower(): x for x in seq.get("lieux") or []}
        if not analyse.get("_cartes"):
            # 1.4.29 (Philippe, 01/12 : le Bureau Phimax de la bibliothèque avait disparu) : une réponse de l'IA ne retire ni
            # ne remplace un lieu que l'utilisateur a choisi (bibliothèque, photo, image). Nommé autrement (« bureau »), il
            # est relié ; oublié, il est remis. Seul l'utilisateur le retire, en retirant sa carte.
            tenus = [x for x in seq.get("lieux") or [] if x.get("source") in ("bibliotheque", "photo", "image")
                     or x.get("planche") or x.get("images")]
            noms_tenus = [x["nom"] for x in tenus]
            renommes, garde = {}, []
            for a in analyse["lieux"]:
                if a["nom"].lower() not in anciens_l and noms_tenus:
                    proche = relier_noms([a["nom"]], noms_tenus)[0]
                    if proche in noms_tenus:
                        renommes[a["nom"].lower()] = proche
                        a = dict(a, nom=proche, description=anciens_l[proche.lower()].get("description") or a.get("description", ""))
                if a["nom"].lower() not in {x["nom"].lower() for x in garde}:
                    garde.append(a)
            for x in tenus:
                if x["nom"].lower() not in {y["nom"].lower() for y in garde}:
                    garde.append({"nom": x["nom"], "description": x.get("description", "")})
            if len(tenus) == 1 and len(garde) > 1 and len(seq.get("lieux") or []) == 1:
                # la création n'avait qu'un lieu, choisi par l'utilisateur : les plans y restent, l'IA n'en invente pas d'autre
                for a in garde:
                    if a["nom"] != tenus[0]["nom"]:
                        renommes[a["nom"].lower()] = tenus[0]["nom"]
                garde = [a for a in garde if a["nom"] == tenus[0]["nom"]]
            analyse["lieux"] = garde
            for pl in analyse.get("plans") or []:
                if (pl.get("lieu") or "").lower() in renommes:
                    pl["lieu"] = renommes[pl["lieu"].lower()]
        lieux = []
        for a in analyse["lieux"]:
            li = Q.lieu(a["nom"], a.get("description", ""))
            vieux = anciens_l.get(a["nom"].lower()) or {}
            source = a.get("source") or vieux.get("source") or ("image" if a.get("sur_image") and image else "inventer")
            li["source"] = source
            if source == "image" and image:
                rac = seq.get("raccord") or {}
                li["images"] = [rac["image_fin"] if a.get("image_n") == 2 and rac.get("image_fin") else image]
            elif source == "photo" and (a.get("photo") or vieux.get("photo")):
                li["photo"] = a.get("photo") or vieux.get("photo")
                li["images"] = [li["photo"]]
            elif source == "bibliotheque":
                li["images"] = [x for x in (a.get("images") or vieux.get("images") or []) if os.path.exists(x)]
                li["biblio"] = a.get("biblio") or vieux.get("biblio", "")
                if (a.get("planche") or vieux.get("planche")) and os.path.exists(a.get("planche") or vieux.get("planche")):
                    li["planche"] = a.get("planche") or vieux.get("planche")      # 0.9.88 : la planche du lieu suit
            lieux.append(li)
        seq["lieux"] = lieux
    cle_plan = lambda pl: (pl.get("action"), tuple(pl.get("personnages") or []), pl.get("camera") or "")
    vieux_plans = {cle_plan(pl): pl for pl in seq.get("plans") or []}
    # 1.4.247 (Philippe, 01/01 : « il m'a planté l'image de départ sans rien refaire ») : un plan corrigé reste le même plan : son image, son tracé, ses
    # essais et ses prises le suivent. Avant, un mot changé en faisait un plan neuf, et l'image du rush reprenait sa place.
    corrige = bool(analyse.get("_cartes") or analyse.get("_corrige"))
    clefs_neuves = {cle_plan(a) for a in analyse["plans"]}
    libres = [(k, pl) for k, pl in enumerate(seq.get("plans") or []) if cle_plan(pl) not in clefs_neuves] if corrige else []
    plans = []
    precedent_change = False
    connus = [x["nom"] for x in persos]
    # 1.4.22 (Philippe, 01/12 : avec l'IA locale, l'ordinateur portable était dans les plans mais sans carte) : un objet nommé
    # dans « Qui » d'un plan et sans carte en reçoit une (décrite), pour rester le même d'un plan à l'autre
    lieux_noms = {x["nom"].lower() for x in seq.get("lieux") or []}
    for a in analyse["plans"]:
        for n in relier_noms(a.get("personnages"), connus):
            if n and n not in connus and n.lower() not in lieux_noms and not re.search(FIGURANTS, n, re.I) \
                    and not re.search(r"\b(homme|femme|fille|garçon|enfant|monsieur|madame|pilote|hôtesse|secrétaire|"
                                      r"directeur|directrice|chanteu[rs]e?)\b", n, re.I):
                p = Q.personnage(n, n, "")
                p.update(genre="objet", sur_image=False, position="", brut=n, source="inventer", boite=None)
                persos.append(p)
                connus.append(n)
    seq["personnages"] = persos
    for rang, a in enumerate(analyse["plans"]):
        a["personnages"] = relier_noms(a.get("personnages"), connus)
        for cle in ("hors_champ", "visibles_fixes"):
            if isinstance(a.get(cle), list):
                a[cle] = relier_noms(a[cle], connus)
        pl = Q.plan(a["action"], a["personnages"], a.get("lieu", ""), a["duree"], camera=a.get("camera", ""))
        for cle in ("hors_champ", "visibles_fixes"):
            if a.get(cle):
                pl[cle] = a[cle]
        pl["etat_depart"] = a.get("depart", "")     # 1.3.5 : l'état de la première image de la scène
        pl["coupe"] = bool(a.get("coupe"))          # 1.3.11 : plan de coupe, sans visage
        if a.get("coupe"):
            pl["visages"] = []
        elif a.get("visages") is not None:
            # 1.4.50 : le tableau de l'utilisateur (_cartes) fait foi ; la règle des deux visages vaut pour l'IA
            pl["visages"] = relier_noms(a.get("visages"), connus)[:None if analyse.get("_cartes") else 2]
        pl["enchainer_ia"] = bool(a.get("enchainer_ia"))       # 1.3.8 : le lien proposé par l'IA
        pl["lien_pourquoi"] = a.get("lien_pourquoi", "")
        pl["clef"] = bool(a.get("clef"))            # 0.9.87 : image de fin imposée seulement aux images clefs
        pl["clef_pourquoi"] = a.get("clef_pourquoi", "")
        pl["sans_fin"] = not pl["clef"]
        vieux = vieux_plans.get(cle_plan(a))
        if vieux and vieux.get("etat_depart", "") != pl["etat_depart"] and pl["etat_depart"]:
            # départ décrit autrement : image à refaire ; 1.4.247 : dans une correction, elle reste là et c'est dit
            from .pas_a_pas import ranger
            vieux = ranger(dict(vieux, images_ok=False, **({"depart_a_revoir": vieux.get("image") or ""} if corrige else {"image": ""})))
            vieux.pop("entrent", None)
        if vieux and precedent_change and vieux.get("enchainer", True):
            vieux = dict(vieux, image_fin="", images_ok=False)    # son départ a changé : arrivée à refaire
            from .pas_a_pas import ranger
            ranger(vieux)                                  # 1.4.247 : sa vidéo reste dans ses prises
        proche = None
        if not vieux and libres:
            k = meme_plan(a["action"], rang, libres)
            if k is None and rang == 0 and libres[0][0] == 0 and libres[0][1].get("image"):
                proche = {"image": libres[0][1]["image"]}      # tout autre texte : l'image que vous aviez reste, celle du rush ne revient pas
            elif k is not None:
                from .pas_a_pas import ranger
                proche = ranger(copy.deepcopy(next(x for n, x in libres if n == k)))
                if proche.get("clef_main"):
                    proche["_fin_gardee"] = {c: proche.get(c) for c in ("image_fin", "clef", "sans_fin")}
                proche = {**{c: v for c, v in proche.items() if c not in DU_TEXTE + DE_LA_LECTURE and c != "_fin_gardee"}, **(proche.get("_fin_gardee") or {})}
                libres = [x for x in libres if x[0] != k]
            if proche:
                if proche.get("image"):
                    proche["depart_a_revoir"] = proche["image"]
                pl.update(proche)
                if proche.get("enchaine_main"):
                    pl["enchainer"] = bool(next((x.get("enchainer") for x in seq["plans"] if x.get("image") == proche.get("image")), False))
        precedent_change = not vieux                # 0.9.86 : seul ce qui a changé (et le plan qui en part) est refait
        if vieux:
            for cle in [c for c in vieux if c not in DE_LA_LECTURE and c[:1] != "_"] + ["image", "image_fin", "images_ok", "sans_fin", "clef", "clef_pourquoi", "fin_reelle", "fichier", "verdict", "precision", "precision_fin",
                        "consigne", "clef_main", "enchaine_main",
                        # 1.4.26 : la construction pas à pas et les prises suivent le plan
                        "garde", "fin_choisie", "depart_suite", "image_enchainee", "cadrage_depart", "entier", "prises",
                        "_avant_pas", "depart_envoye", "refs", "entres", "trace", "entree_ou", "saut_debut", "debut_coupe"]:
                if cle in vieux:
                    pl[cle] = vieux[cle]
            if vieux.get("enchaine_main"):
                pl["enchainer"] = bool(vieux.get("enchainer"))       # votre choix de lien est gardé
            if int(vieux.get("duree") or 0) != pl["duree"]:
                from .pas_a_pas import ranger
                ranger(pl)
        plans.append(pl)
    seq["personnages"], seq["plans"] = persos, plans
    if MODE_SCENES:
        seq["mode"] = "scenes"                       # 1.3.5 (choix de Philippe, 25/11 22h50) : des scènes, pas des gestes
        seq["montage"] = True                        # 1.3.11 : plans de montage, deux visages au plus, plans de coupe
    uniformiser(seq, image)
    return seq


# 1.4.4 (Philippe, 29/11 : « pourquoi cette correction n'a pas été faite au départ ? ») : relecture des plans sur ce poste,
# gratuite, juste après le découpage : ce que l'on avait dû corriger à la main est relevé, avec la correction proposée
FIGURANTS = (r"\b(agents?|personnels?|employ[ée]s?|passagers?|passants?|foule|gens|badauds?|techniciens?|m[ée]caniciens?|"
             r"bagagistes?|voyageurs?|touristes?|spectateurs?|inconnus?|silhouettes?)\b")


def _phrases(t):
    import re
    return [x.strip() for x in re.split(r"(?<=[.!?])\s+", t or "") if x.strip()]


def relire_plans(seq):
    """[{plan, probleme, correction: {champ: valeur}}] pour les défauts connus : une personne sans fiche dans l'action
    (le moteur l'invente), un plan de coupe à deux actions ou trop court, plus de deux visages de face."""
    import re
    out = []
    for i, pl in enumerate(seq.get("plans") or []):
        action = pl.get("action", "")
        # 1.4.163 (Philippe, 19/12 : « des personnes sans fiche » bloquait le plan des agents de piste ; décision : les
        # figurants sans fiche sont acceptés en arrière-plan, sans bloquer) : ils ne sont plus relevés ; la consigne les
        # garde à l'arrière-plan, jamais à la place d'un personnage
        if pl.get("coupe"):
            corr = {}
            un = re.split(r",?\s+puis\s+|;\s+", action, maxsplit=1)[0].rstrip(" .,") + "."
            if un.rstrip(".") != action.strip().rstrip(".") and len(un) > 15:
                corr["action"] = un
            if float(pl.get("duree") or 0) < 4:
                corr["duree"] = 4
            if corr:
                out.append({"plan": i, "probleme": _("plan de coupe : une seule action, 4 s au moins"), "correction": corr})
        elif len(pl.get("visages") or []) > 2 and not Q.moteur_grok(seq):          # 1.4.57 : Grok garde les quatre
            out.append({"plan": i, "probleme": _("plus de deux visages de face"), "correction": {"visages": pl["visages"][:2]}})
    out += _relire_presences(seq)
    out += _relire_coupes_inventees(seq)
    return out


COUPE_DEMANDEE = r"\b(plans? de coupe|gros plans?|détails?|insert)\b"


def _relire_coupes_inventees(seq):
    """1.4.20 : des plans de coupe que l'idée ne demandait pas (« Les escarpins… avancent… ») sont proposés au retrait
    quand l'idée tient en moins de quatre moments."""
    import re
    idee = seq.get("histoire") or seq.get("idee") or ""
    plans = seq.get("plans") or []
    if not idee or re.search(COUPE_DEMANDEE, idee, re.I) or len(_phrases(idee)) >= 4:
        return []
    return [{"plan": i, "probleme": _("plan de coupe que votre idée ne demandait pas"), "correction": {"_retirer": True}}
            for i, pl in enumerate(plans) if pl.get("coupe")]


# 1.4.22 (Philippe, 01/12 : « entre dans le bureau » pris pour une sortie) : seulement monter dans un véhicule ou à bord
ENTREE = (r"\b(mont(e|ent)|entr(e|ent)|embarqu(e|ent)|s'install(e|ent))\b[^.]*\b(à bord|dans (l'|le |la |un |une )?"
          r"(avion|jet|falcon|voiture|limousine|taxi|bus|car|train|bateau|hélicoptère|véhicule|cabine|ascenseur))")


def _relire_presences(seq):
    """1.4.6 (Philippe, 29/11 : l'hôtesse disparaissait au plan de la poignée de main ; les femmes, entrées dans l'avion,
    serraient la main au pied de l'escalier au plan suivant)."""
    import re
    plans = seq.get("plans") or []
    out = []
    for i in range(1, len(plans) - 1):
        av, pl, ap = plans[i - 1], plans[i], plans[i + 1]
        if pl.get("coupe") or av.get("coupe") or ap.get("coupe"):
            continue
        manque = [n for n in (av.get("personnages") or []) if n in (ap.get("personnages") or [])
                  and n not in (pl.get("personnages") or []) and n.lower() not in (pl.get("hors_champ") or "").lower()]
        if manque:
            out.append({"plan": i, "probleme": _("{p} présent(s) avant et après, absent(s) ici : ils disparaîtraient",
                                                 p=", ".join(manque)),
                        "correction": {"personnages": list(pl.get("personnages") or []) + manque}})
    for i in range(len(plans) - 1):
        pl, ap = plans[i], plans[i + 1]
        if ap.get("coupe"):
            continue
        for ph in _phrases(pl.get("action", "")):
            if not re.search(ENTREE, ph, re.I):
                continue
            entres = [n for n in (pl.get("personnages") or [])
                      if any(len(m) >= 4 and m in ph.lower() for m in n.lower().split())]
            revus = [n for n in entres if n in (ap.get("personnages") or [])
                     and n.lower() not in (ap.get("hors_champ") or "").lower()]
            if revus:
                out.append({"plan": i + 1, "probleme": _("{p} entré(s) au plan {k}, de nouveau dehors ici : ce plan passe avant",
                                                         p=", ".join(revus), k=i + 1),
                            "correction": {"_avant": True}})
                break
    return out


def corriger_plans(seq, releves):
    """Applique les corrections proposées (sur clic) ; les plans restent modifiables."""
    for r in releves:
        pl = seq["plans"][r["plan"]]
        for k, v in r["correction"].items():
            if not k.startswith("_"):
                pl[k] = v
    for r in sorted((r for r in releves if r["correction"].get("_retirer")), key=lambda r: -r["plan"]):
        if 0 <= r["plan"] < len(seq["plans"]):           # 1.4.20 : plan inventé retiré (avant les déplacements)
            seq["plans"].pop(r["plan"])
            if r["plan"] < len(seq["plans"]):
                seq["plans"][r["plan"]]["enchainer"] = seq["plans"][r["plan"]]["enchainer_ia"] = False
    if any(r["correction"].get("_retirer") for r in releves):  # les numéros ont changé : l'ordre sera revu à la relecture
        releves = []
    for r in sorted((r for r in releves if r["correction"].get("_avant") and r["plan"] > 0), key=lambda r: -r["plan"]):
        pl = seq["plans"].pop(r["plan"])            # 1.4.6 : le plan passe avant celui où les personnes sont entrées
        pl["enchainer"] = pl["enchainer_ia"] = False
        seq["plans"].insert(r["plan"] - 1, pl)
        suivant = seq["plans"][r["plan"]]
        suivant["enchainer"] = suivant["enchainer_ia"] = False
    return seq


def uniformiser(seq, image=None):
    """Les règles que l'utilisateur n'a plus à connaître : actions doubles coupées, premier plan parti de l'image du rush,
    plans enchaînés."""
    i = 0
    scenes = seq.get("mode") == "scenes"
    while not scenes and i < len(seq["plans"]) and len(seq["plans"]) < 12:
        if Q.actions_multiples(seq["plans"][i].get("action", "")) and not seq["plans"][i].get("fichier"):
            avant = len(seq["plans"])
            Q.couper_plan(seq, i)
            if len(seq["plans"]) == avant:
                i += 1
        else:
            i += 1
    for k, pl in enumerate(seq["plans"]):
        if not (scenes and pl.get("enchaine_main")):
            # en scènes : le lien proposé par l'IA (même moment, même lieu) ; sinon sa propre image de départ
            pl["enchainer"] = k > 0 and (bool(pl.get("enchainer_ia")) if scenes else True)
        pl["enchainer"] = bool(pl.get("enchainer")) and k > 0
        if scenes and not pl.get("fin_reelle") and not pl.get("clef_main"):
            pl["sans_fin"] = not pl.get("clef")       # l'image clef proposée par l'IA ; celle cochée à la main est gardée
        if pl.get("fin_reelle") and k < len(seq["plans"]) - 1:
            pl.pop("fin_reelle")
            pl["image_fin"], pl["clef"], pl["sans_fin"] = "", False, True
    if image:
        seq["image_rush"] = image                    # 1.4.7 : l'image réelle du rush (sa forme décide celle des images)
    if image and seq["plans"] and not seq["plans"][0].get("image"):
        seq["plans"][0]["image"] = image
    fin = (seq.get("raccord") or {}).get("image_fin")
    if fin and os.path.exists(fin) and seq["plans"]:     # 0.9.87 : relier deux rushes : le dernier plan arrive sur le rush suivant
        der = seq["plans"][-1]
        der.update(image_fin=fin, clef=True, sans_fin=False, fin_reelle=True)
    seq["image_auto"] = seq["image_fin_auto"] = not seq.get("longue")
    if seq.get("longue"):                            # 1.4.245 : les images jointes et le texte suffisent ; rien n'est composé d'avance
        for pl in seq["plans"]:
            pl["clef"], pl["sans_fin"], pl["coupe"] = False, True, False
    seq["voix"] = "aucune"
    seq["assistant"] = True
    from . import pas_a_pas
    pas_a_pas.regler(seq)                            # 1.4.26 : en construction pas à pas, ni image clef ni départ inventé
    return seq


def etat(seq):
    """L'état de la séquence tel qu'il est montré à l'IA pour une correction en clair."""
    return {"personnages": [{"nom": p["nom"], "genre": p.get("genre", "personne"), "sur_image": bool(p.get("sur_image")),
                             "source": p.get("source"), "boite": p.get("boite"),
                             "position": p.get("position", ""), "description": p.get("brut") or p.get("description", ""),
                             "style": p.get("style", "")} for p in seq["personnages"]],
            "lieux": [{"nom": x["nom"], "sur_image": x.get("source") == "image", "description": x.get("description", "")}
                      for x in seq.get("lieux") or []],
            "plans": [{"action": pl["action"], "personnages": pl.get("personnages") or [], "duree": pl.get("duree"),
                       "camera": pl.get("camera", ""), "lieu": pl.get("lieu", ""), "hors_champ": pl.get("hors_champ", ""),
                       "depart": pl.get("etat_depart", ""), "visages": pl.get("visages") or [], "coupe": bool(pl.get("coupe")),
                       "visibles_fixes": bool(pl.get("visibles_fixes"))} for pl in seq["plans"]]}


CONSIGNE_DETAILLEE = (
    "Tu écris la consigne (prompt) d'un plan vidéo pour le modèle « {moteur} ». But : que le modèle vidéo n'invente rien. "
    "D'après l'action écrite par l'utilisateur, les descriptions des personnes, le lieu et l'image de départ (si elle est "
    "jointe), écris EN ANGLAIS une consigne détaillée, dans cet ordre : 1) une phrase de cadre : film réaliste, format ; "
    "2) qui est qui : chaque personne avec EXACTEMENT le nom donné dans « nom_a_employer » (ne le traduis pas, ne le change "
    "pas), où elle se trouve au début (gauche, droite, premier plan, fond ; ou hors champ si elle n'est pas sur l'image de "
    "départ) et sa tenue en quelques mots ; 3) le déroulé seconde par seconde sur toute la durée (« 0-3s: … »), dans l'ordre "
    "de l'action, sans rien ajouter qui n'y est pas : aucun personnage, objet ni événement nouveau ; précise les gestes, les "
    "regards, les déplacements et les entrées dans le champ ; 4) la caméra (celle donnée, sinon fixe, à hauteur d'yeux) ; "
    "5) le décor et la lumière, tels que sur l'image de départ ; 6) le son. Tout est dit à l'affirmative : décris ce qu'on "
    "voit, pas ce qu'on ne veut pas (seuls « no speech » et « no music » sont permis). Une réplique donnée est recopiée mot "
    "pour mot, entre guillemets, dans sa langue. N'écris aucun @Image, @Video ni @Audio : le logiciel les ajoute. Longueur : "
    "ce qu'il faut, 2500 caractères au plus. Réponds seulement en JSON : {{\"consigne\": \"…\"}}")


def consigne_detaillee(params, seq, i, moteur_video, niveau="claude"):
    """1.4.165 (Philippe, 20/12, guide RFIA « film réaliste » : « ne pas laisser l'IA trop inventer ; Claude doit reprendre et
    améliorer les prompts, même hyper longs ») : la consigne du plan i écrite en détail par l'IA, seconde par seconde, avec
    les noms que le moteur connaît (ceux des fiches pour Muse, « Character A » pour les autres). L'utilisateur la relit
    avant qu'elle soit gardée. Renvoie le texte."""
    import json
    from . import generateurs_video as GV
    pl = seq["plans"][i]
    noms = {p["nom"].lower(): f"Character {chr(65 + k)}" for k, p in enumerate(seq["personnages"])}
    absents = {n.lower() for n in pl.get("entrent") or []}
    image = pl.get("image") or Q.depart_prevu(seq, i) or pl.get("photo_ref")
    image = image if image and os.path.exists(image) else None
    li = Q.lieu_du_plan(seq, pl)
    dit = pl.get("dit") or {}
    etat_ = {
        "duree_s": int(pl.get("duree") or Q.DUREE_PLAN), "format": seq.get("format", "16:9"),
        "action": pl.get("action", ""), "precision": pl.get("precision", ""), "camera": pl.get("camera", ""),
        "lieu": (li.get("description") or li["nom"]) if li else "",
        "personnes": [{"nom_dans_l_action": p["nom"], "nom_a_employer": noms[p["nom"].lower()],
                       "genre": p.get("genre", "personne"), "description": p.get("description", ""),
                       "sur_l_image_de_depart": bool(image) and p["nom"].lower() not in absents}
                      for p in seq["personnages"] if p["nom"].lower() in {n.lower() for n in Q.visibles(seq, pl)}],
        "replique": ({"qui": noms.get((dit.get("qui") or "").lower(), dit.get("qui") or ""), "texte": dit["texte"]}
                     if dit.get("texte") else None),
        "son": "les voix et l'ambiance du lieu" if dit.get("texte") else "no speech, seulement l'ambiance du lieu",
        "a_garder_dans_tout_le_film": Q.continuite(seq, pl) or "",
        "image_de_depart": "jointe : la vidéo commence par elle" if image else "aucune",
    }
    nom = (GV.modele(moteur_video, params) or {}).get("nom", moteur_video or "") if moteur_video not in ("locale", "flow") else ""
    d = demander(params, CONSIGNE_DETAILLEE.format(moteur=nom or "vidéo"), json.dumps(etat_, ensure_ascii=False),
                 [image] if image else [], niveau, max_jetons=2500)
    if isinstance(d, str):
        from . import ia
        d = ia.lire_json(d)
    texte = str((d or {}).get("consigne") or "").strip() if isinstance(d, dict) else ""
    if len(texte) < 40:
        raise ErreurAssistant(_("L'IA n'a pas rendu de consigne détaillée : réessayez, ou gardez celle de PhilCut."))
    return texte


def modifier(params, seq, demande, niveau="claude", image=None):
    """« Le chauffeur plus âgé, et un plan de plus où elles saluent » : l'IA rend l'état corrigé ; renvoie (séquence, message)."""
    import json
    d = demander(params, CONSIGNE_MODIFIER.format(langue=_langue(), dmax=Q.duree_max(seq, params)) + (
        CONSIGNE_LONGUE.format(dmax=Q.duree_max(seq, params)) if seq.get("longue") else ""),
                 "Etat :\n" + json.dumps(etat(seq), ensure_ascii=False) + "\n\nDemande : " + demande.strip(), [], niveau)
    r = lire_analyse(d, Q.duree_max(seq, params))
    if not r["lieux"]:
        r.pop("lieux")                               # 1.3.5 : une réponse sans lieux ne les efface pas
    if not r["plans"]:
        raise ErreurAssistant(_("L'IA n'a pas su appliquer cette demande : dites-le autrement, ou corrigez dans le tableau."))
    nouveau = copy.deepcopy(seq)
    r["_corrige"] = True
    appliquer(nouveau, r, image)
    return nouveau, r["remarques"]


# ------------------------------------------------------------------ moteur vidéo, budget
def complexite(seq):
    """1.4.157 (Philippe, 19/12 : « vidéo complexe comme le tarmac : Muse Video ; moyenne, simple : Grok ») : "complexe" quand
    la création a au moins 3 personnes (ou objets suivis), ou un plan avec 3 cartes, ou un plan de plus de 15 s, ou des
    répliques dites par des voix gardées ; sinon "simple". (niveau, raison)"""
    seq = seq or {}
    persos = [p for p in seq.get("personnages") or [] if p.get("nom")]
    plans = seq.get("plans") or []
    gens = max((len(pl.get("personnages") or []) for pl in plans), default=0)
    long_ = max((int(pl.get("duree") or 0) for pl in plans), default=0)
    voix = any(((pl.get("dit") or {}).get("voix") or {}).get("chemin") for pl in plans)
    if len(persos) >= 3:
        return "complexe", _("{n} personnes ou objets à garder fidèles", n=len(persos))
    if gens >= 3:
        return "complexe", _("un plan avec {n} personnes ou objets", n=gens)
    if long_ > 15:
        return "complexe", _("un plan de {d} s", d=long_)
    if voix:
        return "complexe", _("des répliques avec une voix gardée")
    return "simple", _("peu de personnes, plans courts")


def conseil_moteur(idents, seq):
    """1.4.236 (Philippe, 30/12 : « une seule règle partout, celle de nos notes ») : (identifiant, raison), comme dans le semi pro."""
    from . import choix_moteur as CM
    beaucoup = len([p for p in (seq or {}).get("personnages") or [] if p.get("nom")]) >= 3
    return CM.conseil(idents, [CM.intention(pl) for pl in (seq or {}).get("plans") or []] + (["placement"] if beaucoup else []))


def moteur_conseille(params, seq=None):
    """Le moteur qui garde le mieux les personnages parmi ceux dont la clef est là ; sinon l'IA de ce poste.
    1.4.157 : scène complexe : Muse Video 2 d'abord ; scène simple ou moyenne : Grok d'abord."""
    from . import generateurs_video as GV
    dispo = [m["id"] for m in GV.disponibles(params)]
    # 1.4.51 (tarmac du 04/12) : Grok reçoit jusqu'à 14 images (Kling O3 : 3 personnes avec une image de départ) : il passe
    # devant quand sa clef est là
    from . import registre_ia as REG
    muse, grok, kling = (REG.modele("video_reference_muse", params), REG.modele("video_reference_grok", params),
                         REG.modele("video_reference", params))
    ordre = [m for m in (muse, grok, kling, REG.modele("video_reference_seedance", params)) if m in dispo]
    if ordre and not (seq or {}).get("plans"):
        return next((m for m in (grok, muse, kling) if m in ordre), ordre[0])          # rien d'écrit encore : comme avant
    if ordre:
        return conseil_moteur(ordre, seq)[0]
    return dispo[0] if dispo else "locale"


def moteur_de_depart(params):
    """1.4.51 : le moteur choisi d'office pour une nouvelle création : celui de Préférences, sinon le dernier utilisé,
    sinon le conseillé."""
    from . import generateurs_video as GV
    dispo = {m["id"] for m in GV.disponibles(params)} | {"locale"}
    for voulu in (params.get("assistant_moteur"), params.get("assistant_dernier_moteur")):
        if voulu and voulu in dispo:
            return voulu
    return moteur_conseille(params)


def manques(params):
    """Ce qui manque pour un bon résultat, en clair (liste vide = tout est là)."""
    from . import generateurs_video as GV
    out = []
    if not params.get("clef_gemini"):
        out.append(_("Sans clef Gemini, pas de fiches ni d'images de contrôle : les visages tiendront moins bien."))
    if not GV.clef(params, "fal"):
        out.append(_("Sans clef fal.ai, pas de Muse Video 2 (scènes complexes, 20 images, 30 s) ni de Kling O3 Référence."))
    return out


IMAGES_PAR = ("gemini", "locale", "aucune")


def compositeur(seq, params):
    """1.4.52 (Philippe, 05/12 : comparer Gemini et Grok pour composer les images de départ) : "gemini" ou "grok", choisi pour
    la création (étape « 3. Les plans »), sinon dans Préférences ; Grok sans clef xAI : Gemini."""
    from . import generateurs_video as GV
    voulu = (seq or {}).get("compositeur") or params.get("assistant_compositeur") or "gemini"
    if voulu == "grok" and not GV.clef(params, "xai"):
        voulu = "gemini"
    return voulu


def images_par(seq, params):
    """Qui fait les images de préparation (0.9.86) : gemini (fidèle aux visages, 0,04 $ l'image), locale (IA de ce
    poste, gratuite, visages approximatifs, sans fiche) ou aucune (la vidéo part sans images de contrôle)."""
    voulu = seq.get("images_par") or params.get("assistant_images_par") or "gemini"
    if voulu == "gemini" and not params.get("clef_gemini"):
        voulu = "locale" if image_locale_possible(params) else "aucune"
    if voulu == "locale" and not image_locale_possible(params):
        voulu = "aucune"
    return voulu


def image_locale_possible(params):
    from . import packs_ia as P
    try:
        return bool(P.modele_actif("image", params))
    except Exception:          # noqa: BLE001
        return False


def a_preparer(seq, params):
    """(fiches à faire, images de départ à composer, images d'arrivée à composer)."""
    par = images_par(seq, params)
    if par == "aucune":
        return 0, 0, 0
    tous = list(range(len(seq["plans"])))
    fiches = len(Q.sans_planche(seq, tous)) if tous and (par == "gemini" or params.get("clef_fal")) else 0
    depart = sum(1 for i in tous if not Q.depart_prevu(seq, i) and not (i > 0 and seq["plans"][i].get("enchainer", True)))
    # 0.9.87 : un plan enchaîné part de la vraie fin de la vidéo d'avant : pas d'image de départ inventée
    if seq.get("longue"):
        return fiches, 0, 0
    arrivee = sum(1 for pl in seq["plans"] if not (pl.get("image_fin") and os.path.exists(pl["image_fin"])) and not pl.get("sans_fin"))
    return fiches, depart, arrivee


def prix_plan(seq, i, moteur_video, params):
    if moteur_video in ("locale", "flow"):
        return 0.0
    from . import generateurs_video as GV
    m = GV.modele(moteur_video, params)
    if not m:
        return 0.0
    if Q.petite_definition(seq, m):
        m = dict(m, prix_s=m["prix_petit"]["480p"])
    n = 0
    if m.get("prix_image"):                       # 1.4.38 : xAI compte aussi chaque image envoyée (0,01 $)
        n = 1
        if m.get("references"):
            n += min(int(m.get("max_images", 14)), sum(len(im) for _n, im in Q.references_du_plan(seq, seq["plans"][i])))
    return GV.prix(m, int(seq["plans"][i].get("duree") or Q.DUREE_PLAN), images=n)


def estimer(seq, moteur_video, params, niveau="claude"):
    """Budget prévu : {"images", "videos", "lectures", "reserve", "total"} pour ce qui reste à faire."""
    f, d, a = a_preparer(seq, params)
    restants = [i for i, pl in enumerate(seq["plans"]) if not (pl.get("fichier") and os.path.exists(pl["fichier"]))]
    videos = sum(prix_plan(seq, i, moteur_video, params) for i in restants)
    lectures = PRIX_LECTURE * len(restants) if niveau != "locale" else 0.0
    gemini = images_par(seq, params) == "gemini"
    images = PRIX_IMAGE * (f + d + a) if gemini else 0.0
    reserve = PRIX_IMAGE * 3 if (images or videos) and gemini else 0.0     # trois corrections d'images
    return {"images": round(images, 2), "videos": round(videos, 2), "lectures": round(lectures, 2), "reserve": round(reserve, 2),
            "total": round(images + videos + lectures + reserve, 2)}


def budget(seq):
    return seq.setdefault("budget", {"prevu": 0.0, "depense": 0.0, "lignes": []})


def prevoir(seq, montant):
    b = budget(seq)
    b["prevu"] = round(float(b.get("depense", 0.0)) + float(montant), 2)       # ce qui est déjà dépensé + ce qui reste à faire
    return b


def depenser(seq, libelle, montant):
    if montant <= 0:
        return budget(seq)
    b = budget(seq)
    b["depense"] = round(float(b.get("depense", 0.0)) + float(montant), 2)
    b["lignes"] = (b.get("lignes") or [])[-60:] + [[libelle, round(float(montant), 2)]]
    return b


def depasse(seq):
    b = budget(seq)
    if float(b.get("prevu", 0.0)) <= 0:                   # rien de prévu encore (lecture de l'idée) : pas de dépassement
        return False
    return float(b.get("depense", 0.0)) > float(b.get("prevu", 0.0)) + 0.004


def argent(x):
    return f"{float(x):.2f}".replace(".", ",") + " $"


# ------------------------------------------------------------------ préparation (fiches, images) et vérification
def _images_faites(seq):
    return (sum(1 for p in seq["personnages"] if p.get("planche") and os.path.exists(p["planche"])),
            {(i, c): pl.get(c) for i, pl in enumerate(seq["plans"]) for c in ("image", "image_fin")})


def _deux_fois(f):
    """0.9.96 : un délai dépassé (réseau lent, serveur chargé) : on réessaie une fois avant d'abandonner."""
    from . import ia
    try:
        return f()
    except ia.ErreurIA as e:
        if not (getattr(e, "delai", False) or "injoignable" in str(e) or "timed out" in str(e)):
            raise
        from .journal import ecrire
        ecrire("assistant", f"délai dépassé, nouvel essai : {e}")
        return f()


def preparer(seq, params, progression=None, arret=lambda: False):
    """Fiches des personnages et objets, puis image de départ et d'arrivée de chaque plan à fabriquer. Renvoie le nombre
    d'images composées (pour le budget)."""
    av = progression or (lambda f, t="": None)
    n_avant, images_avant = _images_faites(seq)
    tous = list(range(len(seq["plans"])))
    seq["images_par"] = images_par(seq, params)
    # 1.1.23 : Seedream (fal.ai) fait aussi les fiches quand Gemini refuse ou manque
    a_ficher = Q.sans_planche(seq, tous) if seq["images_par"] == "gemini" or params.get("clef_fal") else []
    etapes = len(a_ficher) + len(tous)
    k = 0
    for p in a_ficher:
        if arret():
            raise InterruptedError()
        av(k / max(1, etapes), _("Fiche de « {n} »", n=p["nom"]))
        _deux_fois(lambda: Q.planche_personnage(seq, p, params))
        k += 1
    for i in tous:
        if arret():
            raise InterruptedError()
        pl = seq["plans"][i]
        k += 1
        if pl.get("fichier") and os.path.exists(pl["fichier"]):
            continue
        av((k - 1) / max(1, etapes), _("Images du plan {i}", i=i + 1))
        quoi = []
        if seq.get("longue"):
            continue
        if not Q.depart_prevu(seq, i) and not (i > 0 and pl.get("enchainer", True)):
            quoi.append("depart")
        if not (pl.get("image_fin") and os.path.exists(pl["image_fin"])) and not pl.get("sans_fin") and not pl.get("fin_reelle"):
            quoi.append("arrivee")
        if quoi:
            _deux_fois(lambda: Q.preparer_images(seq, i, params, tuple(quoi)))
    n_apres, images_apres = _images_faites(seq)
    return (n_apres - n_avant) + sum(1 for c, v in images_apres.items() if v and v != images_avant.get(c))


def images_du_film(video, dossier, prefixe):
    """Trois images du plan fabriqué : début, milieu, fin."""
    from . import moteur
    duree = float((moteur.sonder(video) or {}).get("duree") or 0.0)
    out = []
    for k, t in enumerate((0.1, duree / 2, max(0.0, duree - 0.15))):
        f = os.path.join(dossier, f"{prefixe}_v{k}.jpg")
        moteur.lancer(["-y", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-q:v", "3", f])
        if os.path.exists(f):
            out.append(f)
    return out


def verifier(params, seq, i, niveau="claude"):
    """L'IA relit le plan fabriqué (fiches + trois images du plan) : {"visages", "action", "probleme", "ok"} ; None si la
    vérification n'est pas possible (pas de fichier, pas d'IA)."""
    pl = seq["plans"][i]
    if not (pl.get("fichier") and os.path.exists(pl["fichier"])):
        return None
    refs = Q.references_du_plan(seq, pl)
    fiches = [im[0] for _n, im in refs][:3]
    noms = ", ".join(p["nom"] for p in seq["personnages"]
                     if not pl.get("personnages") or p["nom"] in pl["personnages"])[:200]
    vues = images_du_film(pl["fichier"], Q.dossier(seq), f"plan{i + 1:02d}")
    if len(vues) < 2:
        return None
    d = demander(params, CONSIGNE_VERIFIER.format(n=len(fiches), noms=noms or "-", action=pl.get("action", ""), langue=_langue()),
                 "Contrôle ce plan.", fiches + vues, niveau, max_jetons=600)
    d = d if isinstance(d, dict) else {}
    v = {"visages": bool(d.get("visages", True)), "action": bool(d.get("action", True)), "probleme": _texte(d.get("probleme"), 240)}
    v["ok"] = v["visages"] and v["action"]
    return v


def texte_verdict(v):
    if v is None:
        return _("non vérifié")
    if v.get("ok"):
        return _("✓ vérifié par l'IA")
    quoi = [x for x, bon in ((_("visages"), v.get("visages")), (_("action"), v.get("action"))) if not bon]
    return "⚠ " + ", ".join(quoi) + ((" : " + v["probleme"]) if v.get("probleme") else "")


# ------------------------------------------------------------------ 1.4.9 : style visuel d'après une image ou une vidéo
CONSIGNE_STYLE_VISUEL = """Tu décris le STYLE VISUEL de ces images pour qu'un générateur d'images le reproduise « à la manière de » :
lumière, couleurs et étalonnage, contraste, grain, objectif et profondeur de champ, cadrages, mouvements de caméra
suggérés, époque et rendu (film, vidéo, animation…). Jamais qui sont les personnes, jamais leur visage, aucun nom de
personne, de film, de marque ou d'oeuvre : seulement le rendu. Rends un objet JSON : {{"description": "4 à 6 lignes en
{langue}", "en": "la même chose en anglais, en une consigne pour générateur d'images"}}."""


# 1.4.34 (Philippe, 02/12 : la chaise en cuir passée du marron au noir ; « l'humain ne peut y penser, peut-être toi oui »)
CONSIGNE_FEUILLE_CONTINUITE = """Tu es la scripte d'un tournage. Voici l'image validée d'une séquence filmée en plusieurs plans par une IA
vidéo, qui oublie d'un plan à l'autre ce qu'elle ne voit plus (un objet caché puis redécouvert change de couleur, un collier
disparaît, un ordinateur fermé se retrouve ouvert). Ecris la FEUILLE DE CONTINUITE : la liste de ce qui ne doit pas changer.
Regarde l'image et note, pour chaque chose VISIBLE qui compte : les meubles et objets (matière, couleur, état : ouvert, fermé,
allumé, éteint ; leur place exacte et leur côté : « ordinateur portable : ouvert, au centre du bureau, écran vers le fauteuil »), les tenues pièce par pièce (matière, couleur, longueur), les chaussures, les bijoux et
accessoires (lequel, où, de quel côté), la coiffure (longueur, couleur, attachée ou non), la lumière et l'heure, ce qu'on voit
par les fenêtres. Personnes et objets de la scène, à nommer ainsi : {qui}. Lieu : {lieu}.
Règles : seulement ce qu'on VOIT sur l'image, rien d'inventé ; une chose par ligne, courte (« chaise de bureau : cuir marron,
dossier haut ») ; de 8 à 16 lignes, les plus fragiles d'abord (ce qui risque d'être caché puis redécouvert) ; jamais qui
sont les personnes, aucun nom de personne réelle ni de marque ; en {langue}.
Rends un objet JSON : {{"lignes": ["…", "…"]}}."""


def feuille_de_continuite(params, image, seq, niveau="claude"):
    """La feuille de continuité écrite par l'IA d'après une image validée (départ du plan 1, ou dernière image gardée) :
    le texte, une ligne par chose à ne pas changer. L'utilisateur la relit et la corrige avant qu'elle serve."""
    if not (image and os.path.exists(image)):
        raise ErreurAssistant(_("Il faut d'abord une image validée (le départ du plan 1)."))
    qui = ", ".join(p["nom"] + (" (objet)" if p.get("genre") == "objet" else "") for p in seq.get("personnages") or []) or "—"
    lieu = ", ".join(x["nom"] for x in seq.get("lieux") or []) or "—"
    r = demander(params, CONSIGNE_FEUILLE_CONTINUITE.format(qui=qui, lieu=lieu, langue=_langue()),
                 "Ecris la feuille de continuité de cette image.", [image], niveau, max_jetons=900)
    lignes = (r.get("lignes") if isinstance(r, dict) else None) or []
    lignes = [_texte(x, 160).strip(" •-·") for x in lignes if isinstance(x, str)]
    lignes = [x for x in lignes if x][:18]
    if not lignes:
        raise ErreurAssistant(_("L'IA n'a rien relevé sur cette image."))
    return "\n".join("• " + x for x in lignes)


PRIX_CONTINUITE = 0.01


# 1.4.42 (Philippe, 02/12 23h56 : « la négation ne marche pas avec Grok : je disais ne change pas le paysage, il le changeait ;
# je disais conserve ceci, il changeait quand même ») : les défauts relevés par la relecture deviennent des lignes de la feuille
# de continuité, écrites comme un état à montrer (« fauteuil de bureau : cuir brun, dossier haut »), jamais comme un ordre ni
# une négation (« ne change pas », « garde », « pas noir ») ; les gestes ratés (une main) n'y vont pas : c'est une autre prise.
CONSIGNE_DEFAUTS_EN_CONTINUITE = """Tu es la scripte d'un tournage par une IA vidéo. La relecture a trouvé ces défauts dans les plans
déjà tournés :
{defauts}
Pour chacun qui vient d'une chose qui a changé alors qu'elle devait rester la même (couleur, matière, état d'un objet, tenue,
bijou, coiffure, décor, paysage), écris UNE ligne de feuille de continuité qui décrit l'état JUSTE, tel qu'il doit être vu, au
présent, comme une description : « fauteuil de bureau : cuir brun, dossier haut », « ordinateur portable : fermé, logo sur le
capot », « paysage par la baie vitrée : mer et îles au soleil ». Interdit : toute négation (« pas », « ne … plus », « sans »,
« jamais »), tout ordre (« garde », « conserve », « ne change pas », « reste »), toute mention du défaut. Les défauts de geste
ou de corps (une main mal posée, un bras qui disparaît) ne donnent aucune ligne. Personnes et objets à nommer ainsi : {qui}.
Lieu : {lieu}. Aucun nom de personne réelle ni de marque. En {langue}.
Rends un objet JSON : {{"lignes": ["…"]}} (liste vide s'il n'y a rien à écrire)."""


def defauts_ouverts(seq):
    """Les défauts relevés (relecture ou utilisateur) qui ne sont ni corrigés ni déjà passés dans la continuité."""
    return [d for d in seq.get("defauts") or [] if (d.get("texte") or "").strip() and not d.get("fait")
            and not d.get("en_continuite")]


def lignes_depuis_defauts(params, defauts, seq, niveau="claude"):
    """Les défauts choisis → lignes de continuité décrivant l'état juste (sans négation) ; la feuille reste à relire."""
    if not defauts:
        return ""
    qui = ", ".join(p["nom"] + (" (objet)" if p.get("genre") == "objet" else "") for p in seq.get("personnages") or []) or "—"
    lieu = ", ".join(x["nom"] for x in seq.get("lieux") or []) or "—"
    liste = "\n".join(f"- plan {int(d.get('plan', 0)) + 1} : {d['texte']}" for d in defauts)
    r = demander(params, CONSIGNE_DEFAUTS_EN_CONTINUITE.format(defauts=liste, qui=qui, lieu=lieu, langue=_langue()),
                 "Ecris les lignes de continuité.", (), niveau, max_jetons=600)
    lignes = (r.get("lignes") if isinstance(r, dict) else None) or []
    lignes = [_texte(x, 160).strip(" •-·") for x in lignes if isinstance(x, str)]
    return "\n".join("• " + x for x in lignes if x)


def decrire_style_visuel(params, chemin, niveau="claude"):
    """Un style visuel décrit d'après une image ou les images d'une vidéo (début, milieu, fin) : rien n'est copié."""
    import tempfile
    d = tempfile.mkdtemp(prefix="philcut-style-")
    if chemin.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp")):
        images = [chemin]
    else:
        images = images_du_film(chemin, d, "style")
    if not images:
        raise ErreurAssistant(_("Aucune image lisible dans ce fichier."))
    r = demander(params, CONSIGNE_STYLE_VISUEL.format(langue=_langue()), "Décris le style visuel.", images, niveau,
                 max_jetons=700)
    r = r if isinstance(r, dict) else {}
    return {"description": _texte(r.get("description"), 900), "en": _texte(r.get("en"), 900), "source": os.path.basename(chemin)}


# ------------------------------------------------------------------ 1.4.52 : la description dit-elle ce que montre la fiche ?
CONSIGNE_FICHE = (
    "Tu compares la DESCRIPTION écrite d'un personnage avec son IMAGE de référence (une planche de plusieurs vues, parfois un "
    "gros plan). Relève seulement les contradictions franches sur ce qui se voit : couleur et longueur des cheveux, coiffure "
    "(chignon, attachés, détachés), couvre-chef (casquette, calot, chapeau), lunettes, barbe, couleur et genre des vêtements, "
    "âge apparent. Ce que la description ne dit pas n'est pas une contradiction. L'EXPRESSION et l'attitude (sourire, regard, "
    "air sérieux, pose) ne comptent jamais : la fiche montre exprès un visage neutre, l'expression vient du jeu de la scène ; "
    "dans la description corrigée, garde telles quelles les expressions écrites dans le texte. Un détail minime (une ou deux "
    "boucles d'oreilles, un bijou) n'est pas une contradiction. Pour chacune, dis en français ce que dit le "
    "texte et ce que montre l'image, et propose la phrase corrigée d'après l'image. Réponds en JSON : "
    '{"contradictions": [{"quoi": "cheveux", "texte": "blonds en chignon", "image": "châtains ondulés, détachés"}], '
    '"description_corrigee": "la description entière réécrite d\'après l\'image, ou vide s\'il n\'y a rien"}')


def empreinte_fiche(p):
    """Ce qui change quand la fiche ou la description change : une vérification ne se refait pas pour rien."""
    import hashlib
    f = p.get("planche") or ""
    t = os.path.getmtime(f) if f and os.path.exists(f) else 0
    return hashlib.sha1(f"{p.get('description', '')}|{f}|{t}".encode("utf-8")).hexdigest()[:16]


def fiches_a_verifier(seq, plan=None):
    """Les personnes (du plan, sinon de la création) qui ont une fiche et une description pas encore comparées."""
    vus = None
    if plan is not None and 0 <= plan < len(seq.get("plans") or []):
        vus = {n.lower() for n in Q.visibles(seq, seq["plans"][plan])}
    faites = seq.get("fiches_verifiees") or {}
    return [p for p in seq.get("personnages") or [] if p.get("genre") != "objet" and (p.get("description") or "").strip()
            and p.get("planche") and os.path.exists(p["planche"]) and (vus is None or p["nom"].lower() in vus)
            and faites.get(p["nom"]) != empreinte_fiche(p)]


def verifier_fiche(params, p):
    """1.4.52 (Philippe, 05/12 : l'hôtesse brune sur sa fiche, décrite blonde ; le moteur a suivi le texte) : les contradictions
    entre la description et la fiche, d'après l'IA (une lecture, environ 0,01 $). Rend {"contradictions": [...],
    "description_corrigee": "..."}."""
    from . import ia
    images = [p["planche"]] + Q.gros_plans(p)[:1]
    # 1.4.232 (Philippe, 30/12) : la tenue choisie remplace les vêtements du texte : ce n'est pas une contradiction
    tenue = (p.get("tenue") or {}).get("description") or ""
    dit = "DESCRIPTION : " + p.get("description", "") + (
        "\nTENUE CHOISIE, elle remplace tous les vêtements, chaussures et bijoux de la description : " + tenue +
        "\nCompare les vêtements de l'image à cette tenue choisie seulement, jamais à ceux de la description." if tenue else "")
    r = ia.demander(params, CONSIGNE_FICHE, dit, images=images, json_attendu=True,
                    max_jetons=1200)
    r = r if isinstance(r, dict) else {}
    # 1.4.163 (Philippe, 19/12 : « grand sourire » relevé contre une fiche neutre) : l'expression et les petits bijoux ne
    # sont jamais des contradictions, même si l'IA les relève
    cs = [c for c in (r.get("contradictions") or []) if isinstance(c, dict) and not _hors_traits(c)][:6]
    return {"contradictions": cs, "description_corrigee": str(r.get("description_corrigee") or "").strip() if cs else ""}


_EXPRESSION = re.compile(r"(?i)\b(expression|sourir\w*|souriant\w*|smil\w*|rire|rieu\w*|regard\w*|air |mine|pose|attitude|"
                         r"neutre|sérieu\w*|boucles? d'oreilles?|bijou\w*|earring\w*)")


def _hors_traits(c):
    """Une « contradiction » qui ne porte que sur l'expression, l'attitude ou un petit bijou."""
    return bool(_EXPRESSION.search(str(c.get("quoi") or "")))


# ------------------------------------------------------------------ 1.4.57 : la création suit la bibliothèque
def entree_biblio(params, p):
    """L'entrée de la bibliothèque d'où vient la personne (None sinon)."""
    if not p.get("biblio"):
        return None
    from . import bibliotheque_creations as B
    for g in (p.get("biblio_genre"), "personnage", "objet", "lieu", "musicien"):
        if g:
            try:
                x = B.lire(params, g, p["biblio"])
            except Exception:                        # noqa: BLE001
                x = None
            if x:
                return x
    return None


def homonyme(params, p, genres=("personnage", "musicien")):
    """1.4.236 (Philippe, 30/12 : « elle n'a pas repris ma vraie fiche Manager ») : la fiche de la bibliothèque qui porte ce nom, avec une image,
    quand la carte n'y est pas reliée ; None sinon, ou s'il y en a plusieurs."""
    if p.get("biblio"):
        return None
    from . import bibliotheque_creations as B
    from .surbrillance import plat
    try:
        memes = [x for x in B.lister(params, genres) if plat(x["nom"]) == plat(p.get("nom") or "") and any(
            os.path.exists(f) for r, f in (x.get("fichiers") or {}).items() if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")))]
    except OSError:
        return None
    return memes[0] if len(memes) == 1 else None


def relier_lieu(params, li):
    """Un lieu sans image reprend celles du lieu de même nom (ou relié) dans la bibliothèque. True si c'est fait."""
    from . import bibliotheque_creations as B
    if any(x and os.path.exists(x) for x in [li.get("planche")] + list(li.get("images") or [])):
        return False
    x = entree_biblio(params, li) or homonyme(params, li, ("lieu",))
    if not x or x.get("genre") != "lieu":
        return False
    e = {"type": "lieu"}
    B.vers_carte(x, e)
    if not e.get("planche") and not e.get("images"):
        return False
    li.update(biblio=x["id"], source="bibliotheque", planche=e.get("planche") or "", images=e.get("images") or [])
    return True


def change_dans_bibliotheque(params, p):
    """Ce qui a changé dans la bibliothèque depuis que la carte l'a pris : [« description », « fiche », « gros plans »]."""
    x = entree_biblio(params, p)
    if not x:
        return []
    f = x.get("fichiers") or {}
    out = []
    if (x.get("description") or "").strip() and (x.get("description") or "").strip() != (p.get("description") or "").strip():
        out.append(_("description"))
    if f.get("planche") and os.path.exists(f["planche"]) and f["planche"] != p.get("planche"):
        out.append(_("fiche"))
    from . import images_fiche
    gp = sorted(v for v in images_fiche.gros_plans(x) if os.path.exists(v))
    # 1.4.231 : un gros plan retiré ou mis de côté compte aussi ; ceux encadrés dans la création elle-même ne comptent pas
    if gp != sorted(g for g in (p.get("gros_plans") or []) if g and os.path.dirname(g) == x.get("dossier")):
        out.append(_("gros plans"))
    return out


def reprendre_de_bibliotheque(params, p):
    """1.4.57 (Philippe, 06/12 21h36 : Maxime refait dans la bibliothèque, la création gardait l'ancienne description) :
    la carte reprend la description, la fiche, les photos et les gros plans de la bibliothèque. True si quelque chose a
    changé."""
    from . import bibliotheque_creations as B
    x = entree_biblio(params, p)
    if not x:
        return False
    e = {"type": "personne" if p.get("genre") != "objet" else "objet"}
    B.vers_carte(x, e)
    avant = (p.get("description"), p.get("planche"), tuple(p.get("gros_plans") or []))
    p["description"] = e.get("description", p.get("description", ""))
    p["brut"] = p["description"]
    if e.get("planche") and os.path.exists(e["planche"]):
        p["planche"] = e["planche"]
        p.pop("de_cote", None)
    # 1.4.231 : ce qui n'est plus dans la bibliothèque quitte aussi la création ; les gros plans encadrés ici restent
    a_moi = [g for g in p.get("gros_plans") or [] if g and os.path.dirname(g) != x.get("dossier")]
    p["images"], p["gros_plans"], p["mode"] = e.get("images") or [], list(e.get("gros_plans") or []) + a_moi, e.get("mode", "")
    return avant != (p.get("description"), p.get("planche"), tuple(p.get("gros_plans") or []))
