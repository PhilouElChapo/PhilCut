"""1.4.78 : courbes de vitesse (Philippe, 09/12 : « Point 2 ok » : courbes de vitesse façon CapCut).

Le plan est découpé en morceaux de même longueur de source ; chaque morceau prend la vitesse de la courbe à cet endroit
(× la vitesse de base choisie). L'export n'a rien de nouveau à apprendre : des plans à vitesse fixe qui se suivent, le
ralenti fluide en option sur les morceaux lents. Un seul Annuler revient en arrière.
"""
from .langue import _

# id : (nom, vitesses relatives le long du plan)
COURBES = {
    "lent_rapide_lent": (_("Lent · rapide · lent"), [0.5, 3.0, 0.5]),
    "heros": (_("Héros : ralenti au milieu"), [1.6, 1.6, 0.35, 0.3, 0.35, 1.6, 1.6]),
    "bullet": (_("Bullet : quasi arrêt au milieu"), [1.0, 1.0, 0.2, 0.15, 0.2, 1.0, 1.0]),
    "montage": (_("Montage : rapide, lent, rapide"), [2.0, 0.6, 2.0, 0.6, 2.0]),
    "saut": (_("Saut : vite, ralenti court, vite"), [2.5, 2.5, 0.4, 2.5, 2.5]),
    "entree_flash": (_("Entrée flash : arrive vite puis ralentit"), [3.0, 2.0, 1.2, 0.8, 0.7]),
    "sortie_flash": (_("Sortie flash : ralenti puis part vite"), [0.7, 0.8, 1.2, 2.0, 3.0]),
}
POINTS_PERSO = 5


def nom(ident):
    return COURBES[ident][0] if ident in COURBES else _("Personnalisée")


def valeurs(ident, perso=None):
    if ident == "perso":
        return [max(0.1, min(16.0, float(v))) for v in (perso or [1.0] * POINTS_PERSO)]
    return list(COURBES[ident][1])


def duree_apres(clip, vitesses, base=1.0):
    """Durée du plan une fois la courbe posée (secondes de film)."""
    src = float(clip["src_fin"]) - float(clip["src_debut"])
    morceau = src / len(vitesses)
    return sum(morceau / max(0.1, min(16.0, v * base)) for v in vitesses)


def appliquer(projet, clip, vitesses, base=1.0, fluide=False):
    """Découpe le plan et donne sa vitesse à chaque morceau ; renvoie les plans obtenus. Le projet doit être marqué avant."""
    from .projet import fin_clip
    n = max(1, len(vitesses))
    fin0 = fin_clip(clip)
    apres = {c["id"]: c["debut"] for c in projet.clips_piste(clip["piste"]) if c["id"] != clip["id"] and c["debut"] >= fin0 - 1e-3}
    src = float(clip["src_fin"]) - float(clip["src_debut"])
    morceau = src / n
    plans = [clip]
    c = clip
    for _k in range(n - 1):                    # coupes à la même longueur de source, vitesse actuelle du plan
        t = c["debut"] + morceau / float(c.get("vitesse", 1.0) or 1.0)
        if not (c["debut"] + 0.01 < t < fin_clip(c) - 0.01):
            break
        c2 = projet.couper(c["id"], t)
        if not c2:
            break
        plans.append(c2)
        c = c2
    for p, v in zip(plans, vitesses):
        vv = max(0.1, min(16.0, float(v) * float(base)))
        projet.vitesse(p["id"], vv)
        p["effets"] = [e for e in p.get("effets") or [] if e["id"] != "ralenti_fluide"]
        if fluide and vv < 1:
            p["effets"].append({"id": "ralenti_fluide", "params": {}})
    t = plans[0]["debut"]                    # les morceaux se suivent ; la suite de la piste suit le nouveau bout
    for p in plans:
        p["debut"] = t
        t = fin_clip(p)
    ecart = t - fin0
    for c in projet.clips_piste(clip["piste"]):
        if c["id"] in apres:                  # (projet.vitesse les a peut-être poussés entre-temps)
            c["debut"] = max(0.0, apres[c["id"]] + ecart)
    return plans
