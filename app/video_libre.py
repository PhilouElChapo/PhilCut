"""1.4.233 (Philippe, 30/12 : « mon autre bouton, IA libre : on part d'un personnage et on laisse faire tout le hasard de l'IA ; ça, c'est
pour une création ultra rapide ») : une phrase, une vidéo, en une fois, sans découpage ni réglage. Sans interface.

Rien de nouveau n'est fabriqué ici : la bibliothèque donne les images (même règle que partout, images_fiche), et sequence_ia.fabriquer_plan
envoie. La vidéo est une création d'un seul plan : elle se reprend dans l'assistant pour être travaillée."""
import os

PRIX_IMAGE = 0.04


def citees(params, texte, choix=None):
    """Les entrées de la bibliothèque nommées dans la phrase : [(entrée, ses noms dans le texte)] ; personnages, objets, lieux.
    choix : {premier mot: identifiant} quand plusieurs fiches commencent pareil."""
    from . import bibliotheque_creations as B, motion_pro as MP
    from .surbrillance import reperer
    try:
        entrees = B.lister(params, ("personnage", "musicien", "objet", "lieu"))
    except OSError:
        return []
    noms = [[n for n in MP.noms_de(e) if len(n) > 2] for e in entrees]
    partiels = MP.noms_partiels(entrees)
    mots = list(partiels)
    out = {}
    for _a, _b, r in reperer(texte, noms + [[m] for m in mots]):
        if r < len(entrees):
            e, vus = entrees[r], noms[r]
        else:
            mot = mots[r - len(entrees)]
            e = next((x for x in partiels[mot] if x["id"] == (choix or {}).get(mot)), partiels[mot][0])
            vus = [mot]
        out.setdefault(e["id"], (e, []))[1].extend(vus)
    return [(e, list(dict.fromkeys(vus))) for e, vus in out.values()]


def ambigues(params, texte):
    """{premier mot: [entrées]} : les noms de la phrase qui peuvent désigner plusieurs fiches."""
    from . import motion_pro as MP
    ici = {m for _e, vus in citees(params, texte) for m in vus}
    from . import bibliotheque_creations as B
    try:
        return {m: es for m, es in MP.noms_partiels(B.lister(params, ("personnage", "musicien", "objet", "lieu"))).items() if len(es) > 1 and m in ici}
    except OSError:
        return {}


def personnes(cites):
    return [e for e, _n in cites if e["genre"] in ("personnage", "musicien")]


def accord_a_dire(cites, depart=""):
    """Une photo à soi, ou une vraie personne sans accord noté : la case d'accord est à cocher."""
    return bool(depart) or any((e.get("donnees") or {}).get("mode") != "invente" and not (e.get("donnees") or {}).get("accord") for e in personnes(cites))


def moteurs(params):
    """Les moteurs dont la clef est là, du moins cher au plus cher."""
    from . import generateurs_video as GV
    return sorted(GV.disponibles(params), key=lambda m: (float(m.get("prix_s") or 0), m["nom"]))


def conseille(params, cites):
    """Avec quelqu'un à reconnaître : celui qui tient le mieux les visages parmi ceux qui reçoivent des images. Sans personne : le moins cher."""
    from . import choix_moteur as CM
    ms = moteurs(params)
    if not ms:
        return ""
    avec = [m["id"] for m in ms if m.get("ref_images")]
    return CM.meilleur(avec, "visages") if personnes(cites) and avec else ms[0]["id"]


def compose(params, m, cites, depart=""):
    """Faut-il d'abord une image de départ ? Un moteur qui ne reçoit pas les fiches inventerait la personne."""
    return bool(cites and not depart and not m.get("references") and (params or {}).get("clef_gemini"))


def durees(m):
    return list(m.get("durees") or range(3, 11))


def prix(params, m, duree, son=False, cites=(), depart=""):
    from . import generateurs_video as GV
    images = (1 if depart else 0) + min(4 * len(cites), int(m.get("max_images") or 4)) if m.get("prix_image") else 0
    return round(GV.prix(m, GV.duree_reelle(m, duree), son, images) + (PRIX_IMAGE if compose(params, m, cites, depart) else 0), 2)


def creation(texte, m, duree, format_, cites=(), depart="", son=False):
    """La création d'un seul plan : la phrase telle quelle, les fiches citées, rien d'imposé."""
    from . import bibliotheque_creations as B, sequence_ia as Q
    seq = Q.nouvelle(format_)
    titre = " ".join(texte.split())
    seq.update(titre=titre[:60], histoire=texte, moteur=m["id"], libre=True, voix="moteur" if son else "local", image_fin_auto=False,
               image_auto=not m.get("references"), noms_libres={})
    lieu = ""
    for e, vus in cites:
        genre = next(g for g in ("personne", "objet", "lieu") if e["genre"] in B.CARTES_POUR[g])
        c = B.vers_carte(e, {"type": genre})
        if genre == "lieu":
            if not lieu:
                lieu = e["nom"]
                seq["lieux"].append(dict(Q.lieu(e["nom"], e.get("description", "")), source="bibliotheque", biblio=e["id"], planche=c.get("planche", ""),
                                         images=c.get("images") or [], gros_plans=c.get("gros_plans") or []))
            continue
        p = Q.personnage(e["nom"], e.get("description", ""), c.get("style", ""))
        p.update({k: c[k] for k in ("planche", "images", "gros_plans", "mode", "accord", "tenue", "planche_tenue", "biblio", "biblio_genre") if c.get(k)})
        p.update(genre=genre, source="bibliotheque")
        seq["personnages"].append(p)
        seq["noms_libres"][e["nom"]] = vus
    pl = Q.plan(texte, [p["nom"] for p in seq["personnages"]], lieu, duree)
    pl.update(sans_fin=True, image=depart or "")
    seq["plans"] = [pl]
    return seq


def consigne(seq, traduire=True):
    """La phrase, les noms que le moteur connaît, et carte blanche pour tout le reste."""
    import re

    from . import sequence_ia as Q
    from .surbrillance import reperer
    pl = seq["plans"][0]
    texte = pl["action"]
    noms = [[p["nom"]] + list((seq.get("noms_libres") or {}).get(p["nom"]) or []) for p in seq["personnages"]]
    for a, b, k in reversed(reperer(texte, noms)):
        avant = re.sub(r"(?i)(?:\b(?:la|le|les)\s+|\bl['’])$", "", texte[:a])
        texte = avant + f"Character {chr(65 + k)}" + texte[b:]
    lignes = [Q._anglais(texte, traduire).strip().rstrip(".") + "."]
    li = Q.lieu_du_plan(seq, pl)
    if li:
        lignes.append("The place: " + Q._anglais(li.get("description") or li["nom"], traduire).rstrip(".") + ".")
    if seq.get("image_auto"):                           # moteur sans fiches : elles sont dites en mots, en plus de l'image de départ
        lignes += [Q.fiche_personnage(dict(p, _rang=k), None, traduire) + "." for k, p in enumerate(seq["personnages"])]
    lignes.append(("Vertical 9:16 film. " if seq.get("format") == "9:16" else "Film. ") + "You direct: the camera moves, the framing, the light, the rhythm and "
                  "the small gestures are your choice. Make it beautiful, lively and cinematic, with natural movements.")
    lignes.append("Sound: the voices and the natural sound of the scene." if seq.get("voix") == "moteur" else
                  "Sound: no speech, only the ambient sound of the place.")
    return "\n".join(lignes)


def fabriquer(seq, params, progression=None, arret=lambda: False):
    """Une prise de plus ; les autres restent. Renvoie le fichier."""
    from . import sequence_ia as Q
    pl = seq["plans"][0]
    pl["consigne"] = pl.get("consigne") or consigne(seq)
    f = Q.fabriquer_plan(seq, 0, params, seq["moteur"], progression, arret)
    pl["prises"] = [x for x in dict.fromkeys((pl.get("prises") or []) + [f]) if x and os.path.exists(x)]
    pl["fichier"] = f
    Q.enregistrer(seq)
    return f


def vers_assistant(seq):
    """La même création, à travailler dans l'assistant : la vidéo est la prise du plan 1, les consignes habituelles reviennent."""
    import copy
    s = copy.deepcopy(seq)
    for k in ("libre", "noms_libres", "image_auto", "image_fin_auto"):
        s.pop(k, None)
    s["plans"][0]["consigne"] = ""
    return s
