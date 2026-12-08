"""Modèles de titres (1.4.61, Philippe, 07-08/12 : « des modèles déjà prêts et prévisualisation ; le titre garde une certaine
longueur quand on le change ; trop long : retour à la ligne ou réduire, au choix ; toute la largeur, moitié, quart ; centré,
aligné à droite, à gauche »).

Un titre posé d'après un modèle garde, en plus des champs d'un titre ordinaire :
  "modele" (identifiant ci-dessous), "texte2" (deuxième ligne : fonction, auteur, date…),
  "boite": {"largeur": 1 | 0.5 | 0.25, "aligne": "gauche" | "centre" | "droite"},
  "debord": "ligne" (le texte passe à la ligne, la taille reste) | "reduire" (la taille baisse pour tenir dans le nombre de
  lignes du modèle), "y" (hauteur, 0 en haut, 1 en bas), "taille" (1 = celle du modèle), "couleur".
Le style (police, effet, bandeau, animation) reste celui du modèle quand on change le texte.

Le texte est mis en boîte ici, mot par mot, avec la vraie largeur des lettres (Qt) : le rendu par libass ne fait plus que
l'afficher, à l'aperçu comme à l'export.
"""
from .langue import _

LARGEURS = ((1.0, _("Toute la largeur")), (0.5, _("La moitié")), (0.25, _("Le quart")))
ALIGNEMENTS = (("gauche", _("A gauche")), ("centre", _("Au centre")), ("droite", _("A droite")))
DEBORDS = (("ligne", _("Passer à la ligne")), ("reduire", _("Réduire la taille")))

# taille : hauteur des lettres en part de 5,5 % de la hauteur de l'image ; ancre : le point (y) est le haut, le milieu ou
# le bas du bloc de texte ; lignes : nombre de lignes visé quand le texte est réduit
MODELES = {
    "grand_titre": dict(nom=_("Grand titre"), aide=_("Un mot ou une phrase courte, en grand, au milieu de l'image."),
                        police="Anton", couleur="#ffffff", effet_texte="contour_ombre", couleur2="#101010", taille=2.2,
                        largeur=1.0, aligne="centre", ancre="milieu", y=0.5, lignes=2, animation="zoom",
                        exemple=_("Le grand départ")),
    "titre_cinema": dict(nom=_("Titre cinéma"), aide=_("Lettres capitales espacées, sous-titre discret : ouverture d'un film."),
                         police="Bebas Neue", couleur="#f4efe6", effet_texte="ombre", taille=2.6, espacement=0.18, majuscules=True,
                         largeur=1.0, aligne="centre", ancre="milieu", y=0.48, lignes=1, animation="fondu_lent",
                         texte2=_("Sous-titre"), police2="Nunito", taille2=0.42, couleur_texte2="#d8d2c6",
                         exemple=_("Un été au bord de la mer"), exemple2=_("Un film de vacances")),
    "nom_fonction": dict(nom=_("Nom et fonction (bas de l'écran)"), aide=_("Présente une personne : son nom, puis sa fonction."),
                         police="Poppins", gras=True, couleur="#ffffff", taille=1.15, largeur=0.5, aligne="gauche", ancre="bas",
                         y=0.88, lignes=1, animation="glisse", bandeau="#141821", texte2=_("Fonction"), police2="Nunito",
                         taille2=0.68, couleur_texte2="#ffd24a", exemple=_("Camille Martin"), exemple2=_("Photographe")),
    "chapitre": dict(nom=_("Chapitre"), aide=_("Le numéro en petit au-dessus, le titre du chapitre en dessous."),
                     police="Poppins", gras=True, couleur="#ffffff", effet_texte="ombre", taille=1.5, largeur=0.5, aligne="centre",
                     ancre="milieu", y=0.5, lignes=2, animation="monte", texte2=_("Numéro"), texte2_dessus=True, police2="Nunito",
                     taille2=0.55, couleur_texte2="#5ad1ff", exemple=_("La traversée"), exemple2=_("Chapitre 2")),
    "citation": dict(nom=_("Citation"), aide=_("Une phrase entre guillemets et son auteur."), police="Nunito", italique=True,
                     couleur="#ffffff", effet_texte="ombre", taille=1.25, largeur=0.5, aligne="centre", ancre="milieu", y=0.5,
                     lignes=4, animation="fondu_lent", guillemets=True, texte2=_("Auteur"), police2="Nunito", taille2=0.75,
                     couleur_texte2="#c9c9c9", exemple=_("Le voyage est la seule chose qu'on achète qui nous rend plus riche."),
                     exemple2=_("Proverbe")),
    "lieu_date": dict(nom=_("Lieu et date (coin du haut)"), aide=_("Situe la scène : le lieu, puis la date ou l'heure."),
                      police="Poppins", gras=True, couleur="#ffffff", taille=0.95, largeur=0.25, aligne="gauche", ancre="haut",
                      y=0.07, lignes=1, animation="glisse", bandeau="#0f6cbd", texte2=_("Date"), police2="Nunito", taille2=0.75,
                      couleur_texte2="#e6f0ff", exemple=_("Marché du port"), exemple2=_("Samedi, 9 h 40")),
    "bandeau_info": dict(nom=_("Bandeau d'information"), aide=_("Un bandeau sur toute la largeur, en bas : annonce, info, rappel."),
                         police="Poppins", gras=True, couleur="#ffffff", taille=1.05, largeur=1.0, aligne="gauche", ancre="bas",
                         y=0.93, lignes=1, animation="glisse", bandeau="#c62f3b", bandeau_plein=True, texte2=_("Détail"), police2="Nunito", taille2=0.7,
                         couleur_texte2="#ffe9ea", exemple=_("En direct du festival"), exemple2=_("Ouverture des portes à 18 h")),
    "pseudo": dict(nom=_("Pseudo des réseaux"), aide=_("Votre pseudo en petit, dans un coin du bas."), police="Poppins", gras=True,
                   couleur="#ffffff", effet_texte="ombre", taille=0.9, largeur=0.25, aligne="droite", ancre="bas", y=0.93, lignes=1,
                   animation="monte", bandeau="#00000099", exemple=_("@ma_chaine")),
    "machine": dict(nom=_("Machine à écrire"), aide=_("Les lettres apparaissent une à une, comme tapées."), police="Nunito",
                    couleur="#ffffff", effet_texte="contour", couleur2="#000000", taille=1.2, largeur=0.5, aligne="gauche",
                    ancre="bas", y=0.85, lignes=3, animation="machine", exemple=_("Trois jours plus tard…")),
    "generique": dict(nom=_("Générique de fin"), aide=_("Les lignes montent du bas vers le haut ; une ligne par rôle."),
                      police="Nunito", couleur="#ffffff", taille=1.1, largeur=0.5, aligne="centre", ancre="haut", y=0.5, lignes=99,
                      animation="defile", exemple=_("Réalisation\nCamille Martin\n\nImages\nLéo Bernard\n\nMusique\nCréée avec PhilCut")),
    "rebours": dict(nom=_("Compte à rebours"), aide=_("Un chiffre (par exemple 5) : le compte défile jusqu'à 1."), police="Anton",
                    couleur="#ffffff", effet_texte="contour_ombre", couleur2="#101010", taille=4.0, largeur=0.25, aligne="centre",
                    ancre="milieu", y=0.5, lignes=1, animation="rebours", exemple="3"),
}


def tries():
    """Les modèles par ordre alphabétique de leur nom (accents ignorés)."""
    import unicodedata
    cle = lambda k: unicodedata.normalize("NFD", MODELES[k]["nom"]).encode("ascii", "ignore").decode().lower()
    return sorted(MODELES, key=cle)


def nouveau(ident, texte=None, texte2=None):
    """Les champs d'un titre posé d'après ce modèle (le texte d'exemple si aucun texte n'est donné)."""
    m = MODELES[ident]
    return {"modele": ident, "texte": m["exemple"] if texte is None else texte,
            "texte2": (m.get("exemple2", "") if texte2 is None else texte2) if m.get("texte2") else "",
            "boite": {"largeur": m["largeur"], "aligne": m["aligne"]}, "debord": "ligne" if m["lignes"] > 1 else "reduire",
            "y": m["y"], "x": 0.5, "taille": 1.0, "couleur": m["couleur"], "police": m["police"], "style": "titre",
            "animation": m["animation"], "effet_texte": m.get("effet_texte", "aucun"), "couleur2": m.get("couleur2", "")}


# ------------------------------------------------------------------ mise en boîte
_POLICES_CHARGEES = False


def _charger_polices():
    global _POLICES_CHARGEES
    if _POLICES_CHARGEES:
        return
    import os
    from PySide6.QtGui import QFontDatabase
    from .titres import dossier_polices
    d = dossier_polices()
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else ():
        if f.lower().endswith((".ttf", ".otf")):
            QFontDatabase.addApplicationFont(os.path.join(d, f))
    _POLICES_CHARGEES = True


def _metrique(police, gras=False, italique=False):
    """Mesure de largeur pour une taille ASS de 100 (libass : la taille est la hauteur ascendante + descendante)."""
    from PySide6.QtGui import QFont, QFontMetricsF
    _charger_polices()
    f = QFont(police)
    f.setBold(bool(gras))
    f.setItalic(bool(italique))
    f.setPixelSize(100)
    m = QFontMetricsF(f)
    h = max(1.0, m.ascent() + m.descent())
    f.setPixelSize(max(1, int(round(100 * 100 / h))))
    return QFontMetricsF(f)


def largeur_texte(texte, police, fs, gras=False, italique=False, espacement=0.0):
    m = _metrique(police, gras, italique)
    return (m.horizontalAdvance(texte) + espacement * 100 * len(texte)) * fs / 100.0


def couper(texte, police, fs, largeur, gras=False, italique=False, espacement=0.0):
    """Les lignes du texte coupées mot par mot pour tenir dans `largeur` pixels (les retours à la ligne tapés sont gardés)."""
    lignes = []
    for para in (texte or "").split("\n"):
        mots = para.split()
        if not mots:
            lignes.append("")
            continue
        cour = mots[0]
        for mot in mots[1:]:
            essai = cour + " " + mot
            if largeur_texte(essai, police, fs, gras, italique, espacement) <= largeur:
                cour = essai
            else:
                lignes.append(cour)
                cour = mot
        lignes.append(cour)
    return lignes


def mettre_en_boite(texte, police, fs, largeur, debord="ligne", lignes_max=1, gras=False, italique=False, espacement=0.0):
    """(lignes, taille) : « ligne » garde la taille (sauf un mot seul plus large que la boîte, réduit pour tenir) ;
    « reduire » baisse la taille jusqu'à tenir en `lignes_max` lignes (au plus bas 35 % de la taille du modèle)."""
    def tient(f):
        ls = couper(texte, police, f, largeur, gras, italique, espacement)
        trop_large = any(largeur_texte(l, police, f, gras, italique, espacement) > largeur * 1.001 for l in ls)
        return ls, trop_large
    f = float(fs)
    plancher = fs * 0.35
    ls, large = tient(f)
    if debord == "reduire":
        while (len([l for l in ls if l]) > max(1, lignes_max) or large) and f > plancher:
            f *= 0.94
            ls, large = tient(f)
    else:
        while large and f > plancher:
            f *= 0.94
            ls, large = tient(f)
    return ls, int(round(f))


# ------------------------------------------------------------------ rendu ASS
def boite_px(t, L, H):
    """(x0, x1) de la boîte en pixels, et l'alignement."""
    b = t.get("boite") or {}
    m = MODELES.get(t.get("modele")) or {}
    larg = float(b.get("largeur") or m.get("largeur") or 1.0)
    al = b.get("aligne") or m.get("aligne") or "centre"
    marge = L * 0.05
    utile = L - 2 * marge
    bw = utile * larg
    x0 = {"gauche": marge, "centre": marge + (utile - bw) / 2, "droite": L - marge - bw}.get(al, marge)
    return x0, x0 + bw, al


def evenements(t, L, H):
    """Les lignes « Dialogue » ASS d'un titre posé d'après un modèle."""
    from .titres import _ass_couleur, _echapper, _t, tags_effet
    m = MODELES.get(t.get("modele"))
    if not m:
        return []
    d, f = float(t["debut"]), float(t["fin"])
    dms = max(1, int((f - d) * 1000))
    x0, x1, al = boite_px(t, L, H)
    pad = int(H * 0.018) if m.get("bandeau") else 0
    largeur = (x1 - x0) - 2 * pad
    base = H * 0.055
    fs = base * float(m.get("taille", 1)) * float(t.get("taille") or 1.0)
    police = t.get("police") or m["police"]
    gras, ita = m.get("gras", False), m.get("italique", False)
    esp = float(m.get("espacement", 0))
    debord = t.get("debord") or "ligne"
    texte = t.get("texte", "")
    if m.get("majuscules"):
        texte = texte.upper()
    if m.get("guillemets") and texte and not texte.startswith("«"):
        texte = f"« {texte} »"
    anim = t.get("animation") or m["animation"]
    if anim == "rebours":
        return _rebours(t, m, L, H, fs, police)
    l1, fs1 = mettre_en_boite(texte, police, fs, largeur, debord, m["lignes"], gras, ita, esp)
    l2, fs2 = [], 0
    t2 = (t.get("texte2") or "").strip() if m.get("texte2") else ""
    if t2:
        p2 = m.get("police2", police)
        l2, fs2 = mettre_en_boite(t2, p2, fs * float(m.get("taille2", 0.6)), largeur, debord, max(1, m["lignes"]))
    # le bloc : ses lignes, leur hauteur
    c1 = _ass_couleur(t.get("couleur") or m["couleur"])
    c2 = _ass_couleur(m.get("couleur_texte2", "#ffffff"))
    fx = tags_effet(dict(t, effet_texte=t.get("effet_texte") or m.get("effet_texte", "aucun"),
                         couleur2=t.get("couleur2") or m.get("couleur2", "")), int(fs1), dms)
    sans_bord = "\\bord0\\shad0" if m.get("bandeau") and not m.get("effet_texte") else ""
    style1 = f"{{{sans_bord}\\fn{police}\\fs{fs1}\\c{c1}\\b{1 if gras else 0}\\i{1 if ita else 0}\\fsp{esp * fs1:.1f}}}"
    style2 = f"{{{sans_bord}\\fn{m.get('police2', police)}\\fs{fs2}\\c{c2}\\b0\\i0\\fsp0}}" if l2 else ""
    blocs = [(style1, l1)]
    if l2:
        blocs = [(style2, l2), (style1, l1)] if m.get("texte2_dessus") else [(style1, l1), (style2, l2)]
    corps = "\\N".join(sty + "\\N".join(_echapper(x) for x in ls) for sty, ls in blocs)
    haut = len(l1) * fs1 * 1.12 + len(l2) * fs2 * 1.12
    larg_reelle = max([largeur_texte(x, police, fs1, gras, ita, esp) for x in l1] +
                      [largeur_texte(x, m.get("police2", police), fs2) for x in l2] + [1])
    # ancrage : x selon l'alignement, y selon l'ancre du modèle
    an = {"gauche": 1, "centre": 2, "droite": 3}[al] + {"bas": 0, "milieu": 3, "haut": 6}[m["ancre"]]
    xa = {"gauche": x0 + pad, "centre": (x0 + x1) / 2, "droite": x1 - pad}[al]
    ya = float(t.get("y", m["y"])) * H
    ya = {"bas": ya - pad, "milieu": ya, "haut": ya + pad}[m["ancre"]]
    entree, sortie = _animation(anim, al, L, H, int(xa), int(ya), dms)
    out = []
    if m.get("bandeau"):
        bw, bh = int((x1 - x0) if m.get("bandeau_plein") else larg_reelle + 2 * pad), int(haut + 2 * pad)
        bx = {"gauche": xa - pad, "centre": xa - bw / 2, "droite": xa + pad - bw}[al]
        by = {"bas": ya + pad - bh, "milieu": ya - bh / 2, "haut": ya - pad}[m["ancre"]]
        coul = m["bandeau"]
        alpha = 255 - int(coul[7:9], 16) if len(coul) == 9 else 0x20
        ent_b, _s = _animation(anim, al, L, H, int(bx), int(by), dms)
        out.append(f"Dialogue: 0,{_t(d)},{_t(f)},Titre,,0,0,0,,{{\\an7{ent_b}\\bord0\\shad0\\1c{_ass_couleur(coul[:7])}"
                   f"\\1a&H{alpha:02X}&\\p1}}m 0 0 l {bw} 0 l {bw} {bh} l 0 {bh}{{\\p0}}")
    if anim == "machine":
        brut = "\n".join(l1)
        pas = min(90, dms * 0.5 / max(1, len(brut)))
        morceaux = [f"{{\\alpha&HFF&\\t({int(i * pas)},{int(i * pas + 1)},\\alpha&H00&)}}" + ("\\N" if ch == "\n" else _echapper(ch))
                    for i, ch in enumerate(brut)]
        out.append(f"Dialogue: 1,{_t(d)},{_t(f)},Titre,,0,0,0,,{{\\an{an}\\pos({int(xa)},{int(ya)})\\fad(0,250){fx}}}"
                   + style1 + "".join(morceaux))
        return out
    if anim == "defile":
        y_dep, y_fin = H + 10, -int(haut) - 10
        an8 = {"gauche": 7, "centre": 8, "droite": 9}[al]
        out.append(f"Dialogue: 1,{_t(d)},{_t(f)},Titre,,0,0,0,,{{\\an{an8}\\move({int(xa)},{y_dep},{int(xa)},{y_fin}){fx}}}{corps}")
        return out
    out.append(f"Dialogue: 1,{_t(d)},{_t(f)},Titre,,0,0,0,,{{\\an{an}{entree}{fx}}}{corps}")
    return out


def _animation(anim, al, L, H, x, y, dms):
    """(balises d'entrée, inutilisé) : position et mouvement d'entrée, fondu de sortie."""
    if anim == "glisse":
        dx = -int(L * 0.12) if al != "droite" else int(L * 0.12)
        return f"\\move({x + dx},{y},{x},{y},0,350)\\fad(200,250)", ""
    if anim == "monte":
        return f"\\move({x},{y + int(H * 0.06)},{x},{y},0,400)\\fad(250,250)", ""
    if anim == "zoom":
        return f"\\pos({x},{y})\\fad(150,250)\\fscx40\\fscy40\\t(0,350,\\fscx100\\fscy100)", ""
    if anim == "fondu_lent":
        return f"\\pos({x},{y})\\fad({min(900, dms // 3)},{min(700, dms // 4)})", ""
    return f"\\pos({x},{y})\\fad(300,300)", ""


def _rebours(t, m, L, H, fs, police):
    from .titres import _ass_couleur, _t, tags_effet
    try:
        n = max(1, min(60, int((t.get("texte") or "3").strip())))
    except ValueError:
        n = 3
    d, f = float(t["debut"]), float(t["fin"])
    pas = (f - d) / n
    x0, x1, al = boite_px(t, L, H)
    x = int({"gauche": x0, "centre": (x0 + x1) / 2, "droite": x1}[al])
    y = int(float(t.get("y", m["y"])) * H)
    an = {"gauche": 4, "centre": 5, "droite": 6}[al]
    fx = tags_effet(dict(t, effet_texte=t.get("effet_texte") or m.get("effet_texte"), couleur2=t.get("couleur2") or m.get("couleur2")),
                    int(fs), int(pas * 1000))
    c = _ass_couleur(t.get("couleur") or m["couleur"])
    out = []
    for k in range(n):
        a = d + k * pas
        ms = int(pas * 1000)
        out.append(f"Dialogue: 1,{_t(a)},{_t(a + pas)},Titre,,0,0,0,,{{\\an{an}\\pos({x},{y})\\fn{police}\\fs{int(fs)}\\c{c}{fx}"
                   f"\\fscx140\\fscy140\\t(0,{min(300, ms)},\\fscx100\\fscy100)\\fad(60,{min(200, ms // 3)})}}{n - k}")
    return out


# ------------------------------------------------------------------ aperçu animé
def rendre_apercu(titre, dossier, L=384, H=216, duree=3.0, cadence=10, fond=None):
    """Les images (PNG) d'un aperçu animé du titre sur `fond` (une image) ou sur un fond neutre ; renvoie leurs chemins."""
    import glob
    import os
    from . import moteur
    from .titres import ass, filtre_ass
    os.makedirs(dossier, exist_ok=True)
    for f in glob.glob(os.path.join(dossier, "i*.png")):
        os.remove(f)
    t = dict(titre, debut=0.0, fin=duree, id=titre.get("id") or "apercu")
    a = os.path.join(dossier, "titre.ass")
    with open(a, "w", encoding="utf-8") as f:
        f.write(ass([t], L, H))
    if fond and os.path.exists(fond):
        entree = ["-loop", "1", "-framerate", str(cadence), "-t", f"{duree:.2f}", "-i", fond]
    else:
        entree = ["-f", "lavfi", "-i", f"gradients=s={L}x{H}:c0=0x2b3a55:c1=0x5a7090:d={duree:.2f}:r={cadence}"]
    moteur.lancer(["-y"] + entree + ["-vf", f"scale={L}:{H},setsar=1,fps={cadence}," + filtre_ass(a),
                                     "-t", f"{duree:.2f}", os.path.join(dossier, "i%03d.png")])
    return sorted(glob.glob(os.path.join(dossier, "i*.png")))
