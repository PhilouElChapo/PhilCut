"""1.4.156 — série d'animations explicatives d'après ce qui est dit (Philippe, 18/12 : « on fait A et C »).

Idée reprise, avec nos mots, du montage « Claude + CapCut » de Matt Loui (skill lu pour s'en inspirer ; sans licence, rien de
son code n'est repris) : au lieu d'une animation à la fois, PhilCut planifie toute une série sur la transcription du film
(carte de chapitre pour chaque point annoncé, chiffres dits, comparaisons, listes, citations, liste finale), dans un même
style ; la première est fabriquée et posée pour accord, puis les autres. Tout se fait avec les animations de PhilCut
(motion.py : mêmes genres, même charte, moteur de ce poste, gratuit) ; seule la proposition du plan passe par l'IA en
ligne (prix demandé), avec un repli par règles simples.

Une animation de la série : {"a", "b" (secondes du film), "genre", "titre", "sous_titre", "valeur", "prefixe", "suffixe",
"badge", "donnees", "lignes", "pourquoi", "fichier"}.
"""
import copy
import json
import os
import re

from . import finesse as F
from . import motion as M
from .langue import _

GENRES = ("titre", "compteur", "chiffres_cles", "comparaison", "classement", "barres", "camembert", "jauge", "liste",
          "chronologie", "citation")
DENSITES = {"legere": 45.0, "normale": 25.0, "dense": 15.0}        # une animation toutes les … secondes, environ
DUREE_MINI, DUREE_MAXI = 2.5, 12.0
ECART_MINI = 2.0                                                   # secondes de film entre deux animations

CONSIGNE = """Tu prépares les animations explicatives (motion design) d'une vidéo où quelqu'un parle. On te donne ses mots datés
(secondes du film monté). Propose une série d'animations plein écran qui aident à comprendre : chacune couvre le passage où la
chose est dite (a = un peu avant le premier mot concerné, b = fin du passage), dure {mini} à {maxi} s, sans chevauchement, avec
au moins {ecart} s de film entre deux. Vise environ une animation toutes les {rythme} s, moins si rien ne s'y prête : mieux
vaut en faire peu que d'en forcer une.

Genres (champ "genre") :
- "titre" : carte de chapitre quand un point est annoncé (« premièrement », « deuxième erreur », un changement de partie) :
  titre = le nom du point (6 mots au plus), sous_titre = « 1 / 3 » ou un mot.
- "compteur" : un chiffre important dit (titre, valeur, prefixe, suffixe comme « € », « % », « vues » ; badge facultatif).
- "chiffres_cles" : 2 à 4 chiffres dits de suite (donnees = [["libellé", nombre], ...]).
- "comparaison" : deux valeurs opposées, avant / après (donnees = deux lignes).
- "classement", "barres", "camembert" : plusieurs valeurs comparables dites (donnees) ; "jauge" : un pourcentage (valeur 0-100).
- "liste" : une énumération d'étapes, de conseils, ou le résumé final (titre + lignes, 2 à 5 lignes de 6 mots au plus).
- "chronologie" : des dates dites (lignes « 2020 : fait »).
- "citation" : une phrase forte à retenir (titre = la phrase, sous_titre = qui la dit, facultatif).
Règles : n'invente JAMAIS un chiffre : seulement ceux qui sont dits, arrondis comme ils sont dits. Textes courts, repris des
mots dits, dans la langue des mots. Pas d'animation pendant les 2 premières secondes. "pourquoi" : 4 à 8 mots.
{style}
Réponds en JSON seul : {{"animations": [{{"a", "b", "genre", "titre", "sous_titre", "valeur", "prefixe", "suffixe", "badge",
"donnees", "lignes", "pourquoi"}}]}}"""

NOMBRE = re.compile(r"^\d[\d\s.,]*$")
ANNONCES = ("premièrement", "deuxièmement", "troisièmement", "premier", "première", "deuxième", "troisième", "quatrième",
            "cinquième", "enfin", "first", "second", "third", "finally")


def _net(m):
    return re.sub(r"[^\w']", "", (m or "").lower())


def texte_mots(mots, pas=10):
    lignes = []
    for i in range(0, len(mots), pas):
        g = mots[i:i + pas]
        lignes.append(f"{g[0]['t0']:.1f} " + " ".join(m["mot"] for m in g))
    return "\n".join(lignes)


def demande(mots, duree, densite="normale", style=""):
    c = CONSIGNE.format(mini=DUREE_MINI, maxi=DUREE_MAXI, ecart=ECART_MINI, rythme=int(DENSITES.get(densite, 25.0)),
                        style=(f"Souhait de l'utilisateur : {style}" if style else ""))
    return c, f"Durée du film : {duree:.1f} s.\n\nMots datés :\n" + texte_mots(mots)


# ------------------------------------------------------------------ plan
def plan_simple(mots, duree, densite="normale"):
    """Sans IA : une carte de chapitre à chaque point annoncé (« premièrement », « deuxième »…), un compteur pour chaque
    nombre dit suivi d'une unité ; espacés selon la densité."""
    out = []
    n_points = 0
    for i, m in enumerate(mots):
        n = _net(m["mot"])
        if n in ANNONCES and m["t0"] > 2.0:
            suite = [x["mot"] for x in mots[i + 1:i + 6]]
            titre = " ".join(suite).strip(" ,.;:!?")
            n_points += 1
            out.append({"a": m["t0"] - 0.1, "b": m["t0"] + 3.5, "genre": "titre", "titre": titre[:60] or m["mot"],
                        "sous_titre": str(n_points), "pourquoi": _("point annoncé")})
        elif NOMBRE.match(m["mot"].strip(" ,.;:!?")) and i + 1 < len(mots) and m["t0"] > 2.0:
            brut = m["mot"].strip(" ,.;:!?").replace(" ", "").replace(",", ".")
            try:
                v = float(brut)
            except ValueError:
                continue
            unite = mots[i + 1]["mot"].strip(" ,.;:!?")
            avant = " ".join(x["mot"] for x in mots[max(0, i - 4):i]).strip(" ,.;:!?")
            if v >= 10 or unite in ("%", "€", "$"):
                out.append({"a": m["t0"] - 0.6, "b": m["t0"] + 3.4, "genre": "compteur", "titre": avant[:50] or unite,
                            "valeur": v, "suffixe": " " + unite[:12], "pourquoi": _("chiffre dit")})
    return normaliser(out, duree, densite)


def normaliser(items, duree, densite="normale", cuts=()):
    """Les animations rangées, aux bons genres, dans le film, d'une durée raisonnable, sans chevauchement, espacées ; puis
    calées sur les coupes (pas d'éclair d'image à côté)."""
    rythme = DENSITES.get(densite, 25.0)
    out = []
    for x in sorted((dict(i) for i in items if isinstance(i, dict)), key=lambda i: float(i.get("a") or 0)):
        try:
            a, b = float(x.get("a") or 0), float(x.get("b") or 0)
        except (TypeError, ValueError):
            continue
        if x.get("genre") not in GENRES:
            continue
        a = max(0.0, a)
        b = min(duree, max(b, a + DUREE_MINI))
        b = min(b, a + DUREE_MAXI)
        if b - a < DUREE_MINI - 0.01:
            continue
        if out and a < out[-1]["b"] + ECART_MINI:
            continue                                     # trop près de la précédente : la première gagne
        if out and a - out[-1]["a"] < rythme * 0.4:
            continue                                     # trop dense pour le rythme demandé
        x["a"], x["b"] = round(a, 2), round(b, 2)
        for k in ("titre", "sous_titre", "prefixe", "suffixe", "badge", "pourquoi"):
            x[k] = str(x.get(k) or "").strip()
        x["lignes"] = [str(l).strip() for l in (x.get("lignes") or []) if str(l).strip()][:6]
        d = []
        for l in x.get("donnees") or []:
            try:
                d.append([str(l[0])[:24], float(l[1])])
            except (TypeError, ValueError, IndexError):
                pass
        x["donnees"] = d
        if not _complet(x):
            continue
        out.append(x)
    caler_sur_coupes(out, cuts, duree)
    return out


def _complet(x):
    g = x["genre"]
    if g in ("titre", "citation"):
        return bool(x["titre"])
    if g in ("compteur", "jauge"):
        return isinstance(x.get("valeur"), (int, float))
    if g in ("liste", "chronologie"):
        return len(x["lignes"]) >= 2
    return len(x["donnees"]) >= 2


def caler_sur_coupes(items, cuts, duree, seuil=F.SEUIL_FLASH):
    """Pas d'éclair d'image : une animation qui commence moins de 0,5 s après une coupe commence sur la coupe ; une qui
    finit moins de 0,5 s avant la suivante s'étire jusqu'à elle (dans la limite de durée)."""
    cuts = sorted(set(round(float(c), 3) for c in cuts))
    for x in items:
        avant = [c for c in cuts if c <= x["a"] + 0.02]
        if avant and 0.02 < x["a"] - avant[-1] < seuil:
            x["a"] = avant[-1]
        apres = [c for c in cuts if c >= x["b"] - 0.02]
        if apres and 0.02 < apres[0] - x["b"] < seuil and apres[0] - x["a"] <= DUREE_MAXI + seuil:
            x["b"] = min(duree, apres[0])
    for p, s in zip(items, items[1:]):
        if s["a"] < p["b"]:
            p["b"] = s["a"]
    return items


def planifier(mots, duree, params, densite="normale", style="", cuts=(), demander=None):
    """La série proposée par l'IA en ligne (si `demander` ou une clef), sinon par les règles simples ; (liste, "ia"|"simple")."""
    from . import ia
    if demander is None and not ia.disponible(params):
        return caler_sur_coupes(plan_simple(mots, duree, densite), cuts, duree), "simple"
    c, t = demande(mots, duree, densite, style)
    rep = (demander or (lambda c_, t_: ia.demander(params, c_, t_, json_attendu=True, max_jetons=8000)))(c, t)
    d = ia.lire_json(rep) if isinstance(rep, str) else rep
    items = normaliser((d or {}).get("animations") or [], duree, densite, cuts)
    if not items:
        return caler_sur_coupes(plan_simple(mots, duree, densite), cuts, duree), "simple"
    return items, "ia"


# ------------------------------------------------------------------ fiche et fabrication
def style_defaut(params):
    from . import charte as CH
    return {"charte": copy.deepcopy(CH.active(params)), "variante": 0, "reglages": {}, "moteur": "maison"}


def fiche(item, style, taille, mots=()):
    """La fiche d'animation PhilCut (motion.py) de cet élément : genre, textes, chiffres, durée du créneau, style commun de
    la série, horaire calé sur la voix quand les mots dits s'y retrouvent."""
    a = M.nouvelle(item["genre"], style.get("charte"), tuple(taille))
    M.preparer_genre(a, item["genre"])
    a.update(titre="", sous_titre="", badge="", prefixe="", suffixe="", source="")
    a = M.appliquer_ia(a, {k: item.get(k) for k in ("titre", "sous_titre", "valeur", "prefixe", "suffixe", "badge", "donnees",
                                                    "lignes") if item.get(k) not in (None, "", [])})
    if a.get("suffixe", "").startswith(" "):               # l'espace avant l'unité tient (« 45 heures »)
        a["suffixe"] = "\u00a0" + a["suffixe"].lstrip()
    if item["genre"] in M.A_LIGNES and item.get("lignes"):
        a["lignes"] = list(item["lignes"])
    a["duree"] = round(max(DUREE_MINI, float(item["b"]) - float(item["a"])), 2)
    a["transparent"] = False
    a["variante"] = int(style.get("variante") or 0)
    a.setdefault("reglages", {}).update(style.get("reglages") or {})
    if style.get("variante"):
        a = M.avec_variante(a, int(style["variante"]))
        a["duree"] = round(max(DUREE_MINI, float(item["b"]) - float(item["a"])), 2)
    if mots:
        try:
            h, trouves = M.caler_voix(a, M.mots_dans(mots, float(item["a"]), a["duree"]))
            if trouves:
                a["horaire"] = h
        except Exception:      # noqa: BLE001 : le calage est un plus, jamais un blocage
            pass
    return a


def moteurs_possibles(params):
    """[(ident, nom)] des moteurs gratuits prêts sur ce poste (le moteur maison l'est toujours)."""
    return [(k, M.MOTEURS[k]["nom"]) for k in ("maison", "hyperframes_local", "remotion") if M.etat(k, params)[0]]


def fabriquer(params, item, style, taille, dossier, mots=(), progression=None, arret=lambda: False, fabriquer_=None):
    """Fabrique l'animation de cet élément (fichier vidéo du créneau) ; item["fichier"]."""
    os.makedirs(dossier, exist_ok=True)
    a = fiche(item, style, taille, mots)
    clef = re.sub(r"[^\w-]+", "_", (item.get("titre") or item["genre"]))[:30].strip("_") or item["genre"]
    empreinte = abs(hash(json.dumps([a.get(k) for k in ("genre", "titre", "sous_titre", "valeur", "donnees", "lignes", "duree",
                                                        "reglages", "variante", "charte", "horaire")],
                                    sort_keys=True, default=str))) % 10 ** 8
    sortie = os.path.join(dossier, f"anim_{item['a']:07.2f}_{clef}_{empreinte}.mp4")
    if not os.path.exists(sortie):
        moteur = style.get("moteur") or "maison"
        (fabriquer_ or M.fabriquer)(params, a, sortie, moteur, progression, arret)
    item["fichier"] = sortie
    return sortie


# ------------------------------------------------------------------ pose sur le film
def piste_serie(projet):
    """La piste vidéo du haut réservée à la série (créée s'il le faut)."""
    nom = projet.d.get("piste_serie_anim")
    if nom in projet.pistes_video():
        return nom
    nom = projet.ajouter_piste("video")
    projet.d["piste_serie_anim"] = nom
    return nom


def retirer(projet, seulement=None):
    """Retire les animations de la série déjà posées (et leurs bruitages) ; `seulement` : celles de ces créneaux."""
    for c in [c for c in projet.clips if c.get("serie_anim") is not None]:
        if seulement is None or c["serie_anim"] in seulement:
            projet.clips.remove(c)


def poser(projet, items, bruitages=True, volume=0.22):
    """Pose les animations fabriquées sur la piste de la série (muettes, plein cadre), avec un souffle discret à l'entrée
    (et un impact pour une carte de chapitre). Renvoie le nombre posé."""
    from . import bruitages as B, moteur
    piste = piste_serie(projet)
    n = 0
    for x in items:
        f = x.get("fichier")
        if not f or not os.path.exists(f):
            continue
        retirer(projet, {round(float(x["a"]), 2)})
        m = next((y for y in projet.medias if y.get("chemin") == f), None) or projet.ajouter_media(f, moteur.sonder(f))
        d = float(x["b"]) - float(x["a"])
        dm = float((m.get("fiche") or {}).get("duree") or d)
        c = projet.ajouter_clip(m["id"], piste, float(x["a"]), 0.0, min(d, dm))
        c.update(serie_anim=round(float(x["a"]), 2), muet=True, incrust={}, fondu_entree=0.0, fondu_sortie=0.0,
                 nom=_("Animation : {t}", t=(x.get("titre") or M.GENRES[x["genre"]]["nom"])[:40]))
        _degager_textes_reel(projet, float(x["a"]), float(x["a"]) + min(d, dm))
        if bruitages:
            s = B.poser(projet, "whoosh", max(0.0, float(x["a"]) - 0.12), volume=volume)
            s["serie_anim"] = c["serie_anim"]
            if x["genre"] == "titre":
                s2 = B.poser(projet, "impact", float(x["a"]), volume=round(volume * 1.2, 3))
                s2["serie_anim"] = c["serie_anim"]
        n += 1
    projet.ranger(piste)
    projet.modifie = True
    return n


def _degager_textes_reel(projet, a, b):
    """Dans un reel monté par PhilCut, les grands mots et sous-titres du reel ne s'écrivent pas par-dessus l'animation :
    ceux qui tombent surtout dedans sont retirés, les autres raccourcis (Ctrl+Z les remet ; vos propres titres restent)."""
    for t in list(projet.titres):
        if not (t.get("reel") or t.get("reel_voix")):
            continue
        d, f = float(t["debut"]), float(t["fin"])
        dedans = min(f, b) - max(d, a)
        if dedans <= 0.02:
            continue
        if dedans >= 0.5 * (f - d) or t.get("mots_t"):
            projet.titres.remove(t)
        elif d < a:
            t["fin"] = a
        else:
            t["debut"] = b


# ------------------------------------------------------------------ tableau
def contenu(x):
    """Le contenu d'une animation en une ligne modifiable."""
    g = x["genre"]
    if g in ("liste", "chronologie"):
        return " / ".join(x.get("lignes") or [])
    if g in ("compteur", "jauge"):
        return f"{x.get('prefixe', '')}{M.nombre(x.get('valeur') or 0)}{x.get('suffixe', '')}".strip()
    if g in ("titre", "citation"):
        return x.get("sous_titre", "")
    return " / ".join(f"{l} = {M.nombre(v)}" for l, v in x.get("donnees") or [])


def modifier(x, colonne, texte):
    """Une case du tableau modifiée ; le fichier fabriqué ne vaut plus."""
    t = texte.strip()
    if colonne == "titre":
        x["titre"] = t
    elif colonne == "contenu":
        g = x["genre"]
        if g in ("liste", "chronologie"):
            x["lignes"] = [l.strip() for l in t.split("/") if l.strip()][:6]
        elif g in ("compteur", "jauge"):
            m = re.search(r"-?\d[\d\s.,]*", t)
            if m:
                brut = m.group(0).strip().replace(" ", "").replace("\u202f", "")
                brut = brut.replace(".", "").replace(",", ".") if brut.count(",") == 1 and brut.count(".") != 1 else brut.replace(",", ".")
                try:
                    x["valeur"] = float(brut)
                    x["prefixe"], x["suffixe"] = t[:m.start()], t[m.end():].rstrip()
                    x["suffixe"] = (" " + x["suffixe"].strip()) if x["suffixe"].strip() else ""
                except ValueError:
                    pass
        elif g in ("titre", "citation"):
            x["sous_titre"] = t
        else:
            d = []
            for morceau in t.split("/"):
                l, _s, v = morceau.rpartition("=")
                try:
                    d.append([l.strip()[:24], float(v.strip().replace(" ", "").replace(",", "."))])
                except ValueError:
                    pass
            if len(d) >= 2:
                x["donnees"] = d
    x.pop("fichier", None)
