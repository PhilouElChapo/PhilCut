"""1.4.25 : contrôle d'une création de l'assistant AVANT de payer la vidéo (Philippe, 01/12 : « il faut livrer un programme
qui marche, pas amateur »).

Les règles qui doivent toujours être vraies sont vérifiées sur la création réelle ; le banc d'essai
(tests/test_banc_assistant.py) les vérifie aussi sur des scénarios types à chaque version. Chaque relevé dit le plan, le
défaut en clair et quoi faire ; « grave » = la vidéo serait fausse, il faut corriger avant de payer."""
import os

from .langue import _


def _r(plan, texte, quoi, grave=True):
    return {"plan": plan, "texte": texte, "quoi": quoi, "grave": grave}


def controler(seq):
    """[{plan (0…n-1 ou None), texte, quoi, grave}] ; vide = rien à redire."""
    from . import assistant_creation as A, sequence_ia as Q
    out = []
    plans = seq.get("plans") or []
    fmt = seq.get("format", "16:9")
    noms = {p["nom"].lower(): p for p in seq.get("personnages") or []}
    if not plans:
        return [_r(None, _("Aucun plan."), _("Revenez à « 3. Les plans »."))]
    rush = Q.format_des_rushes(seq)
    if rush and rush != fmt:
        out.append(_r(None, _("Vos rushes sont en {r}, la création en {f}.", r=rush, f=fmt),
                      _("« Préparer les images » propose de passer au format des rushes.")))
    for i, pl in enumerate(plans):
        n = i + 1
        if i == 0 and pl.get("enchainer") and not (seq.get("raccord") or seq.get("image_rush")):
            out.append(_r(i, _("Le plan 1 doit s'enchaîner sur une scène d'avant qui n'existe pas."),
                          _("Décochez « Enchaîner » au plan 1.")))
        d = float(pl.get("duree") or 0)
        if not 2 <= d <= Q.duree_max(seq):
            out.append(_r(i, _("Durée du plan {n} hors limites ({d} s).", n=n, d=d), _("Mettez entre 3 et {m} s.", m=Q.duree_max(seq))))
        for nom in pl.get("personnages") or []:
            p = noms.get(nom.lower())
            if p is None:
                out.append(_r(i, _("« {p} » est dans le plan {n} mais n'a pas de carte.", p=nom, n=n),
                              _("Ajoutez sa carte à « 2. Qui et quoi », ou retirez-le du plan.")))
                continue
            if not (p.get("images") or (p.get("description") or "").strip() or p.get("planche")):
                out.append(_r(i, _("« {p} » n'a ni image ni description.", p=nom), _("Complétez sa carte.")))
            if p.get("planche") and os.path.exists(p["planche"]) and not Q._tenue_de_la_fiche(p):
                out.append(_r(i, _("La fiche de « {p} » n'a pas la tenue choisie.", p=nom),
                              _("« Préparer les images » la refait avec cette tenue."), grave=False))
        # 1.4.57 (tarmac, 06/12 21h57 : quatre visages demandés, bloqués avant de payer) : la limite de deux vaut pour les
        # moteurs qui mélangent les visages au-delà (Kling) ; Grok reçoit chacun avec ses images
        if len(pl.get("visages") or []) > 2 and not Q.moteur_grok(seq):
            out.append(_r(i, _("Plus de deux visages de face au plan {n}.", n=n), _("Gardez-en deux au plus.")))
        if seq.get("lieux") and not pl.get("coupe") and Q.lieu_du_plan(seq, pl) is None:
            out.append(_r(i, _("Le plan {n} n'a pas de lieu reconnu : son décor serait inventé.", n=n),
                          _("Choisissez son lieu dans le tableau des plans.")))
        for k, lib in (("image", _("de départ")), ("image_fin", _("clef"))):
            ch = pl.get(k)
            if not ch or ch == seq.get("image_rush") or ch in (seq.get("raccord") or {}).values():
                continue
            if not os.path.exists(ch):
                out.append(_r(i, _("L'image {l} du plan {n} a disparu.", l=lib, n=n), _("Refaites-la.")))
            elif Q.forme_image(ch) not in ("", fmt):
                out.append(_r(i, _("L'image {l} du plan {n} n'est pas au format {f}.", l=lib, n=n, f=fmt),
                              _("« Préparer les images » la refait au bon format.")))
        # 1.4.28 : l'image de départ composée a-t-elle bien reçu la fiche de chacun et la photo du lieu ?
        env = pl.get("depart_envoye")
        if isinstance(env, list) and pl.get("image") and os.path.exists(pl["image"]) and not pl.get("depart_suite"):
            recus = {x.lower() for x in env}
            for nom in Q.visibles(seq, pl):
                p = noms.get(nom.lower())
                if p and p.get("genre") != "objet" and (p.get("planche") or p.get("images")) and nom.lower() not in recus:
                    out.append(_r(i, _("L'image de départ du plan {n} a été faite sans la fiche de « {p} ».", n=n, p=nom),
                                  _("« Corriger le départ… » la refait avec elle.")))
            li = Q.lieu_du_plan(seq, pl)
            if li and (li.get("planche") or li.get("images")) and li["nom"].lower() not in recus:
                out.append(_r(i, _("L'image de départ du plan {n} a été faite sans la photo du lieu « {l} ».", n=n, l=li["nom"]),
                              _("« Corriger le départ… » la refait avec elle.")))
        if pl.get("clef") and not pl.get("sans_fin") and pl.get("image_fin") is None and pl.get("images_ok"):
            out.append(_r(i, _("Le plan {n} demande une image clef qui n'est pas faite.", n=n),
                          _("« Préparer les images »."), grave=False))
    for li in seq.get("lieux") or []:                # 1.4.29 : un lieu sans photo est inventé à chaque image
        if not (li.get("planche") and os.path.exists(li["planche"])) and not any(
                os.path.exists(x) for x in li.get("images") or []):
            out.append(_r(None, _("Le lieu « {l} » n'a pas de photo : son décor sera inventé.", l=li["nom"]),
                          _("A « 2. Qui et quoi », choisissez-le dans la bibliothèque ou donnez une photo."), grave=False))
    for r in A.relire_plans(seq):
        out.append(_r(r["plan"], _("Plan {n} : {p}.", n=r["plan"] + 1, p=r["probleme"]), _("« Corriger » sur la relecture.")))
    return out


def graves(seq):
    return [r for r in controler(seq) if r["grave"]]


def texte(releves):
    return "\n".join(("✕ " if r["grave"] else "• ") + r["texte"] + " " + r["quoi"] for r in releves)
