"""1.4.98 — aide B : l'assistante qui pilote PhilCut avec l'utilisateur, UNE étape à la fois (choix de Philippe, 11/12 15h25 :
« elle avance étape par étape, et tu cliques « Suivant » à chaque fois »).

Une « mission » (« fais le plan 3 du tarmac ») ; à chaque « Suivant », PhilCut fait l'étape en cours (comme l'utilisateur :
ouvrir, cocher, remplir, choisir), relit l'écran, puis demande à l'IA l'étape d'après. L'IA peut poser une question (avec des
choix). Elle ne clique JAMAIS un bouton payant : elle le montre et c'est l'utilisateur qui clique (prix affiché par la fenêtre).
Premier domaine : la Fabrique IA (assistant de création, Séquence IA, bibliothèque). 1.4.124 (Philippe, 13/12 21h34) : motion
design, bibliothèque, pantin, Fabrique musique et clip, avec les noms exacts de leurs éléments (FENETRES ci-dessous).
"""
import re

from .langue import _

MAX_FAITES = 30

CONSIGNE_PILOTE = """Tu es l'assistante intégrée de PhilCut. Tu PILOTES PhilCut avec l'utilisateur, une seule étape à la fois :
il clique « Suivant », PhilCut fait ton étape, relit l'écran et te redemande la suivante. Tu vois à chaque tour la mission,
les étapes déjà faites (avec ce qui s'est réellement passé) et l'état de l'écran (fenêtres ouvertes, leurs éléments exacts,
ma bibliothèque de créations, les IA disponibles).

Règles :
- UNE étape par réponse : la plus petite action utile (ouvrir un menu, remplir un champ, cocher, choisir dans une liste,
  cliquer un bouton). Jamais de plan complet.
- Les cibles se recopient EXACTEMENT : chemins de menu depuis le manuel (« chemins exacts »), éléments depuis « ELEMENTS DES
  FENETRES OUVERTES ». Si l'élément attendu n'est pas à l'écran, ne l'invente pas : regarde ce qui est ouvert et adapte-toi.
- Un élément d'un autre onglet n'est pas visible : ouvre d'abord l'onglet ({"onglet": "…"}). Pour prendre un personnage, une
  voix ou un modèle dans une liste, vise sa ligne ({"ligne": "…"}) puis le bouton qui le prend.
- Dans l'assistant de création, le champ « Dites-le en clair » puis « Envoyer » change les cartes, les plans ou la musique
  d'après une phrase (« le plan 3 plus court ») : souvent plus sûr que de chercher le bon réglage.
- Une étape déjà faite et réussie ne se refait pas. Si une étape a échoué, propose autre chose (ou demande).
- Ecris les textes à remplir EN ENTIER dans "valeur" (une description de scène, une phrase), d'après la mission et les
  réponses de l'utilisateur ; garde les noms exacts de la bibliothèque (personnages, lieux, objets) quand il les cite.
- Quand c'est ambigu (quelle IA, quelle durée, quel personnage, quel style), pose UNE question courte dans "question",
  avec 2 à 4 "choix" si possible, et "etape": null.
- PAYANT : un bouton qui lance une dépense (son texte montre un prix « $ », ou « Fabriquer », « Créer », « Payer »…) se
  marque "payant": true. PhilCut ne le cliquera pas : il le montre, l'utilisateur clique, la fenêtre affiche le prix.
- "faire": false pour ce qui revient à l'utilisateur (choisir un fichier, regarder un résultat, décider) ; "faire": true sinon.
- "fini": true quand la mission est accomplie, ou quand la suite revient entièrement à l'utilisateur ; dis-le dans "dire".
- Ne demande jamais une clef d'API ni un mot de passe.
- "dire" : une à deux phrases courtes, dans la langue de l'utilisateur, ce que tu fais et pourquoi.

FENETRES (noms exacts de leurs éléments ; ouvre-les par les chemins du manuel) :
- Motion design IA (look pro) : champ « Description » (tout le texte de l'animation), listes « Format », « Durée », « Charte »,
  « Ecrite pour », « Style » (Standard, Shorts animés…), cases « Bruitages placés par l'IA », « Vrais dessins (Nano Banana,
  Gemini) », « Plan 3D guidé (Blender, puis Kling ou Grok) », « Pièces 3D par l'IA d'après le dessin… » ; boutons « + Personnage
  de ma bibliothèque… », « + Mon image… » (de ce poste, ou créée par une phrase : PAYANT) ; « ✨ Construire l'animation » est PAYANT ; ensuite champ « Ce qu'il faut changer »
  puis « Changer » (payant) ; « Fabriquer en qualité et poser… » termine.
- Ma bibliothèque de créations : liste « Afficher » (genre), champ « Chercher… », boutons « Nouveau… » (puis le genre :
  Personnage, Voix, Style musical…), « Toute faite… », « Retirer » ; une fiche ouverte a ses champs Nom, Description.
- Fabrique musique : listes « Famille de style », « Style », « Ambiance », « Voix », « Langue », « Puis rechantée avec » (« Ma voix :
  … » refait le chant avec la vraie voix de l'utilisateur, gratuit), « Modèle sur ce poste » ; champs « Phrase »,
  « Instruments », « Durée » ; case « Sans paroles » ; « Créer la musique » est gratuit (sur ce poste).
- Personnage animé (pantin) : onglets « Personnages », « Mouvements », « Visage », « Scène » ; « + Nouveau personnage… »,
  « ▶ Lire » ; « Fabriquer et poser… » termine.
- Clip du groupe : listes « Lieu », « Format », « Moteur vidéo », « Les plans, calés sur les mesures » ; « Ajouter un
  musicien », « Prendre un groupe de ma bibliothèque… », « Refaire le découpage » ; « Fabriquer les plans » est PAYANT.
- Atelier image (clic droit sur une photo › « Retoucher l'image (effacer, ajouter, lumière)… ») : onglets « Effacer », « Objets »,
  « Lumière », « Réglages », « Bibliothèque », « Labo ». Onglet « Réglages » : curseurs « Luminosité », « Contraste », « Ombres »,
  « Hautes lumières », « Saturation », « Vibrance », « Température », « Teinte », « Netteté », boutons « Auto », « Remettre à
  zéro », « Appliquer les réglages » ; liste des formats puis « Recadrer » ; champ « Largeur » puis « Changer la taille » ;
  « ↺ Quart de tour », « ↻ Quart de tour », « Redresser » ; champ du texte puis « Poser ce texte sur l'image » ; « Enregistrer
  sous (JPEG, PNG, WebP, PDF)… ». Onglets « Déformer » (outils « Fluidité », « Epingles
  (marionnette) », « Plan (perspective) » à gauche ; « Appliquer la marionnette », « Redresser la perspective », « Poser
  l'objet choisi dans ce plan ») et « Sélection » (outil « Plume », « Affiner le contour (cheveux… », outil « Par couleur »,
  « Hautes lumières », « Ombres »). « Variantes proches de la dernière retouche » et « Poussières et rayures ». Onglet « Effacer » : liste « Retouches toutes prêtes… » (ciel, colorisation, vieille photo,
  portrait, esquisse, vue éclatée) puis « Retoucher en cloud » (PAYANT). Onglet « Objets » : « Couches », « Découper en
  couches », curseur « Ecart », « Vidéo de l'éclaté (les couches s'écartent)… » (gratuits) ;
  « Dupliquer la zone (tampon) », curseur « Opacité de l'objet choisi » ; « Eclater en 3D (pièces par l'IA… » (PAYANT),
  « Refaire (écart, vue) — gratuit », « Vidéo de l'explosion 3D… », « Rendre réaliste d'après la photo » (PAYANT). En bas : « ⇋ Retourner l'image
  (miroir) », « Avant / après », « Enregistrer ▾ » (l'objet choisi ou l'image, vers Ma bibliothèque ou le disque),
  « Garder cette image ». Onglet « Sélection » : « Choisir le sujet automatiquement », puis pinceau, gomme ou lasso,
  « Affiner le contour », « Garder seulement la zone (fond transparent) ».
- Atelier son (clic droit sur un son › « Modifier le son (Atelier son)… ») : groupes « Effets » et « Nettoyer » (une liste, un curseur « Force »,
  « Appliquer ») ; dans « Nettoyer » : bruit par IA, voix plus claire, réverbération, bourdonnement, « Atténuer une fréquence
  précise » (champ « Fréquence »), bruit d'après un passage, limiteur ; « Voir le spectre… » puis « Atténuer cette fréquence » ;
  « Dosage (direct ← → traité) » des effets, effet « Wah-wah » ; groupe « Voix par l'IA cloud » (liste,
  bouton « Envoyer … à l'IA » PAYANT) ; compresseur : « seuil », « rapport », « attaque », « relâchement » ; « Normaliser au volume de diffusion ▾ », « Couper les silences
  longs », « Trouver les saturations » ; « Ecouter le résultat », « Garder ce son ».

Réponds par un objet JSON :
{"dire": "…",
 "etape": {"texte": "…", "montrer": {"menu": [...]} ou {"clic_droit": [...], "plan": "video"} ou {"bouton": "…"}
           ou {"bouton": "…", "valeur": true} ou {"champ": "…", "valeur": "…"} ou {"liste": "…", "valeur": "…"}
           ou {"onglet": "…"} ou {"ligne": "texte d'une ligne de liste", "valeur": true pour l'ouvrir (double-clic)},
           "faire": true, "payant": false} ou null,
 "question": "", "choix": [],
 "fini": false}
"""

_MOTS_PAYANTS = ("$", "€", "payer", "pay ")
# 1.4.101 : boutons qui lancent une dépense sans montrer le prix dans leur texte (la fenêtre le demande ensuite) :
# l'assistante ne les clique jamais, elle les montre (Fabrique IA, Séquence IA, clip, bibliothèque, motion design)
_DEBUTS_PAYANTS = ("fabriquer les plans", "fabriquer le plan", "tout me convient", "tout me va", "préparer les images",
                   "faire sa fiche", "faire sa planche", "une autre prise", "lèvres par le cloud", "tout refaire avec",
                   "corriger par l'ia", "proposer une correction", "embellir par l'ia", "construire l'animation",
                   "fabriquer en qualité", "faire parler", "créer le tampon", "fabriquer le plan suivant",
                   "image de départ par gemini", "changer (environ")


def bibliotheque_texte(params, maxi=12):
    """Les noms de ma bibliothèque de créations, par genre (les noms exacts que l'IA doit reprendre)."""
    try:
        from . import bibliotheque_creations as B
        par = {}
        for e in B.lister(params):
            par.setdefault(e.get("genre"), []).append(e.get("nom") or "")
    except Exception:       # noqa: BLE001
        return ""
    if not par:
        return _("Ma bibliothèque de créations : vide.")
    lignes = [_("Ma bibliothèque de créations (noms exacts) :")]
    for g, noms in sorted(par.items(), key=lambda x: str(x[0])):
        lib = B.GENRES.get(g, (g,))[0]
        reste = len(noms) - maxi
        lignes.append(f"- {lib} : " + ", ".join(f"« {n} »" for n in noms[:maxi]) + (f" (+{reste})" if reste > 0 else ""))
    return "\n".join(lignes)


def texte_tour(mission, faites, etat_texte, biblio, reponse=None, historique=()):
    """Le message d'un tour : mission, étapes faites, état de l'écran, et la dernière réponse de l'utilisateur."""
    lignes = ["# MISSION", mission.strip(), ""]
    if historique:
        lignes.append("# QUESTIONS ET REPONSES")
        for q, r in list(historique)[-8:]:
            lignes += [f"Assistante : {q}", f"Utilisateur : {r}"]
        lignes.append("")
    lignes.append("# ETAPES DEJA FAITES")
    lignes += [f"{k}. {f}" for k, f in enumerate(list(faites)[-MAX_FAITES:], 1)] or ["(aucune)"]
    lignes += ["", "# ETAT DE L'ECRAN", etat_texte, "", biblio or ""]
    if reponse:
        lignes += ["", "# REPONSE DE L'UTILISATEUR", reponse.strip()]
    lignes += ["", "# DEMANDE", "L'étape suivante (une seule), ou une question, ou fini."]
    return "\n".join(lignes)


def lire_tour(d):
    """Réponse d'un tour, bornée et nettoyée."""
    from . import aide_ia as AI
    if not isinstance(d, dict):
        d = {"dire": str(d or "")}
    et = d.get("etape")
    etape = None
    if isinstance(et, dict) and str(et.get("texte", "")).strip():
        m = AI.lire_reponse({"etapes": [et]})["etapes"]
        if m:
            etape = m[0]
            etape["payant"] = bool(et.get("payant")) or est_payant(etape["montrer"])
            if etape["payant"]:
                etape["faire"] = False
    choix = [str(c).strip()[:80] for c in (d.get("choix") or []) if str(c).strip()][:4]
    return {"dire": str(d.get("dire") or d.get("reponse") or "").strip()[:1200], "etape": etape,
            "question": str(d.get("question") or "").strip()[:400], "choix": choix, "fini": bool(d.get("fini"))}


def est_payant(cible):
    """Un bouton dont le texte (demandé ou réel, à l'écran) annonce une dépense."""
    if not isinstance(cible, dict) or not cible.get("bouton") or isinstance(cible.get("valeur"), bool):
        return False
    textes = [str(cible["bouton"])]
    try:
        from . import aide_pilote as AP
        w = AP.trouver(cible)
        if w is not None and hasattr(w, "text"):
            textes.append(w.text())
    except Exception:       # noqa: BLE001
        pass
    t = " ".join(textes).lower()
    if any(x.strip().lower().lstrip("✨▶⏩ ").startswith(_DEBUTS_PAYANTS) for x in textes):
        return True
    return any(m in t for m in _MOTS_PAYANTS) or bool(re.search(r"\d+[.,]\d+\s*\$", t))


def preparer(fenetre, ed, params, mission, faites, reponse=None, historique=(), niveau="claude"):
    """Dans le fil de l'interface : (consignes, texte) d'un tour. Le manuel part en entier (gardé en cache par le service)."""
    from . import aide_ia as AI
    menus, morceaux = AI.manuel(fenetre, ed)
    if niveau == "locale":
        extraits = AI.choisir(mission + " " + (reponse or ""), morceaux, AI.MAX_MANUEL_LOCAL)
    else:
        extraits = [t for t, _c in morceaux]
    consignes = CONSIGNE_PILOTE + "\n\n# MANUEL DE PHILCUT\n\n" + menus + "\n\n" + "\n\n".join(extraits)
    return consignes, texte_tour(mission, faites, AI.etat(fenetre, ed, params), bibliotheque_texte(params), reponse, historique)


def envoyer(params, consignes, texte, images=(), niveau="claude"):
    from . import assistant_creation as A
    return lire_tour(A.demander(params, consignes, texte, list(images), niveau, max_jetons=1200))
