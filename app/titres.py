"""Titres, étiquettes et sous-titres : écrits en sous-titres ASS, rendus par FFmpeg (libass) à l'export.

ASS sait tout faire sans images intermédiaires : fondu, déplacement, rotation, zoom, machine à écrire, karaoké,
et une position par image pour une étiquette qui suit une personne. Un titre du projet :
  {"texte", "debut", "fin", "style", "x", "y" (0..1 : position du centre), "taille" (1 = normal), "couleur", "police",
   "animation": fondu | zoom | glisse | machine | neon | feu | tournoyant | cinetique | construit | doux | pop | mots | aucune,
   "suivi": {"positions": [(t, x, y), ...]} pour une étiquette accrochée}
"""
import html, os, re, sys

POLICE_DEFAUT = "Nunito"


def dossier_polices():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "fonts")


def _ass_couleur(hexa, alpha=0):
    hexa = (hexa or "#ffffff").lstrip("#")
    if len(hexa) == 3:
        hexa = "".join(c * 2 for c in hexa)
    r, g, b = hexa[0:2], hexa[2:4], hexa[4:6]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def _t(s):
    s = max(0.0, float(s))
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = s % 60
    return f"{h}:{m:02d}:{sec:05.2f}"


def _echapper(texte):
    return texte.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\n", "\\N")


def ass(projet_titres, largeur, hauteur, cadence=30, sous_titres=(), radio=()):
    """Fichier ASS complet (texte) pour tous les titres du projet + sous-titres optionnels [(debut, fin, texte)]."""
    base = int(hauteur * 0.055)
    lignes = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {largeur}", f"PlayResY: {hauteur}", "WrapStyle: 2",
              "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
              "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
              "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
              f"Style: Titre,{POLICE_DEFAUT},{base},&H00FFFFFF,&H000000FF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,{max(2, base // 18)},{max(1, base // 24)},5,20,20,20,1",
              f"Style: SousTitre,{POLICE_DEFAUT},{int(base * 0.8)},&H00FFFFFF,&H0000FFFF,&H00000000,&H90000000,0,0,0,0,100,100,0,0,1,{max(2, base // 20)},0,2,40,40,{int(hauteur * 0.06)},1",
              f"Style: Radio,{POLICE_DEFAUT},{int(base * 0.62)},&H004AD2FF,&H000000FF,&H00000000,&H50101010,1,0,0,0,100,100,0,0,3,{max(3, base // 9)},0,7,{int(largeur * 0.04)},20,{int(hauteur * 0.05)},1",
              f"Style: Etiquette,{POLICE_DEFAUT},{int(base * 0.7)},&H00FFFFFF,&H000000FF,&H00000000,&HA0000000,1,0,0,0,100,100,0,0,3,{max(3, base // 10)},0,5,10,10,10,1",
              "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for t in projet_titres:
        lignes.extend(_avec_lueur(t, int(hauteur * 0.055 * float(t.get("taille") or 1.0)), _evenements(t, largeur, hauteur, cadence)))
    for st in sous_titres:
        d, f, texte = st[0], st[1], st[2]
        mots = st[3] if len(st) > 3 else None
        if mots:            # karaoké : chaque mot se colore quand il est prononcé
            lignes.append(f"Dialogue: 0,{_t(d)},{_t(f)},SousTitre,,0,0,0,,{{\\fad(80,80)\\1c{KARAOKE_CHANTE}\\2c{KARAOKE_A_VENIR}}}{karaoke(d, mots)}")
        else:
            lignes.append(f"Dialogue: 0,{_t(d)},{_t(f)},SousTitre,,0,0,0,,{{\\fad(120,120)}}{_echapper(texte)}")
    for d, f, texte in radio:              # échanges radio : en haut à gauche, jaune sur fond sombre
        lignes.append(f"Dialogue: 2,{_t(d)},{_t(f)},Radio,,0,0,0,,{{\\fad(60,120)}}RADIO › {_echapper(texte)}")
    return "\n".join(lignes) + "\n"


KARAOKE_CHANTE = "&H0000D7FF&"     # jaune doré : mot déjà prononcé
KARAOKE_A_VENIR = "&H00FFFFFF&"    # blanc : mot à venir


def karaoke(debut, mots):
    """Balises ASS \\kf (remplissage progressif) à partir de [(debut_s, fin_s, mot)] ; les silences entre mots sont
    comptés dans le mot suivant pour rester calé sur la voix."""
    out, t = [], debut
    for md, mf, mot in mots:
        if md > t + 0.01:
            out.append(f"{{\\k{int(round((md - t) * 100))}}}")
        out.append(f"{{\\kf{max(1, int(round((mf - max(md, t)) * 100)))}}}{_echapper(mot)} ")
        t = max(t, mf)
    return "".join(out).rstrip()


EFFETS_TEXTE = [("aucun", "Simple"), ("contour", "Contour épais"), ("ombre", "Ombre portée"), ("contour_ombre", "Contour et ombre"),
                ("lueur", "Lueur"), ("relief", "Relief"), ("couleur_animee", "Couleur qui change")]


def tags_effet(t, fs, duree_ms):
    """Effets combinables du texte (cahier 17.2) en balises ASS : contour, ombre, lueur, relief, couleur animée.
    couleur2 = couleur du contour, de la lueur ou de la couleur d'arrivée."""
    e = t.get("effet_texte") or "aucun"
    c2 = _ass_couleur(t.get("couleur2") or ("#000000" if e in ("contour", "contour_ombre", "relief") else "#ffd24a"))
    if e == "contour":
        return f"\\bord{max(2, fs // 9)}\\3c{c2}\\shad0"
    if e == "ombre":
        return f"\\bord{max(1, fs // 40)}\\shad{max(2, fs // 11)}\\4c&H000000&\\4a&H50&"
    if e == "contour_ombre":
        return f"\\bord{max(2, fs // 10)}\\3c{c2}\\shad{max(2, fs // 12)}\\4c&H000000&\\4a&H60&"
    if e == "lueur":
        return f"\\bord{max(3, fs // 7)}\\3c{c2}\\blur{max(4, fs // 5)}\\shad0"
    if e == "relief":
        return f"\\bord{max(1, fs // 30)}\\3c&H202020&\\shad{max(2, fs // 16)}\\4c{c2}\\4a&H00&\\be1"
    if e == "couleur_animee":
        return f"\\t(0,{duree_ms},\\1c{c2})"
    if e == "halo":                         # 1.4.150 : ombre douce sans décalage (reels) : lisible sur tout fond
        return f"\\bord{max(2, fs // 12)}\\3c&H000000&\\3a&H90&\\blur{max(3, fs // 9)}\\shad0"
    if e == "boite":                        # 1.4.151 : étiquette dans une boîte pleine de couleur2 (style Etiquette)
        return f"\\3c{c2}\\bord{max(6, fs // 4)}\\shad0"
    if e == "lueur_douce":                  # le texte net ; la lueur est une copie floue dessous (voir _avec_lueur)
        return "\\bord0\\shad0"
    return ""


def _avec_lueur(t, fs, evenements):
    """1.4.150 : « lueur douce » : chaque événement est doublé dessous (couche 0) par une copie floue de la couleur2,
    large et douce, sans décalage ; le texte net reste au-dessus."""
    if t.get("effet_texte") != "lueur_douce":
        return evenements
    c2 = _ass_couleur(t.get("couleur2") or t.get("couleur") or "#ED3B22")
    out = []
    for ev in evenements:
        i = ev.find("{")
        if ev.startswith("Dialogue: 1,") and i > 0:
            copie = ev[:i + 1].replace("Dialogue: 1,", "Dialogue: 0,", 1) + \
                f"\\1c{c2}\\3c{c2}\\bord{max(4, fs // 8)}\\blur{max(8, fs // 4)}\\alpha&H48&\\shad0" + ev[i + 1:]
            out.append(copie.replace("\\alpha&H00&", "\\alpha&H48&"))
        out.append(ev)
    return out


RTL = re.compile("[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]")


def droite_a_gauche(texte):
    """1.4.78 : texte en arabe, hébreu, persan… (écrit de droite à gauche) ; libass le remet dans le bon ordre."""
    return bool(RTL.search(texte or ""))


def police_pour(texte, police):
    """Nunito n'a pas les lettres arabes ni hébraïques : une police du système qui les a."""
    if droite_a_gauche(texte) and (police or POLICE_DEFAUT) == POLICE_DEFAUT:
        return "Arial"
    return police or POLICE_DEFAUT


def couleur_lettre(t, i):
    """Couleur de la lettre n° i (1.4.78 : couleur par lettre), ou None (couleur du titre)."""
    for a, b, c in t.get("couleurs_lettres") or []:
        if int(a) <= i < int(b):
            return c
    return None


def texte_colore(t, brut=None):
    """Le texte échappé pour ASS, avec un changement de couleur là où des lettres ont la leur."""
    brut = t.get("texte", "") if brut is None else brut
    if not t.get("couleurs_lettres"):
        return _echapper(brut)
    base = _ass_couleur(t.get("couleur"))
    out, courante, morceau = [], None, ""
    for i, ch in enumerate(brut):
        c = couleur_lettre(t, i)
        if c != courante:
            if morceau:
                out.append(_echapper(morceau))
                morceau = ""
            out.append("{\\c" + (_ass_couleur(c) if c else base) + "}")
            courante = c
        morceau += ch
    if morceau:
        out.append(_echapper(morceau))
    return "".join(out)


def _evenements(t, L, H, cadence):
    if t.get("modele") and not t.get("cles") and not t.get("suivi"):      # 1.4.61 : titre posé d'après un modèle
        from . import modeles_titres as MT
        return MT.evenements(t, L, H)
    x, y = int(float(t.get("x", 0.5)) * L), int(float(t.get("y", 0.85)) * H)
    taille = float(t.get("taille") or 1.0)
    coul = _ass_couleur(t.get("couleur"))
    police = police_pour(t.get("texte", ""), t.get("police"))
    fs = int(H * 0.055 * taille)
    anim = t.get("animation") or "fondu"
    style_nom = "Etiquette" if t.get("style") == "etiquette" else "Titre"
    texte = texte_colore(t)
    d, f = float(t["debut"]), float(t["fin"])
    duree_ms = max(1, int((f - d) * 1000))
    fx = tags_effet(t, fs, duree_ms)
    base = (f"\\fn{police}\\fs{fs}\\c{coul}\\pos({x},{y})" + fx + ("\\b0" if t.get("gras") is False else "")
            + ("\\i1" if t.get("italique") else ""))
    out = []
    if t.get("cles"):
        # images clefs : un événement par intervalle entre deux clefs, déplacement (\move), taille (\t\fscx) et
        # opacité (\t\alpha) interpolés ; fondu à l'entrée et à la sortie
        from . import cles as K
        ts = sorted({0.0, f - d} | {min(f - d, max(0.0, c["t"])) for c in K.liste(t)})
        for i, (a, b) in enumerate(zip(ts, ts[1:])):
            if b - a < 0.02:
                continue
            va, vb = K.valeurs(t, a), K.valeurs(t, b)
            xa, ya, xb, yb = int(va["x"] * L), int(va["y"] * H), int(vb["x"] * L), int(vb["y"] * H)
            sa, sb = int(100 * va["taille"] / max(0.05, taille)), int(100 * vb["taille"] / max(0.05, taille))
            aa = f"&H{int(255 * (1 - max(0.0, min(1.0, va['opacite'])))):02X}&"
            ab = f"&H{int(255 * (1 - max(0.0, min(1.0, vb['opacite'])))):02X}&"
            ms = int((b - a) * 1000)
            fad = ("\\fad(250,0)" if i == 0 else "") + ("\\fad(0,250)" if b >= f - d - 0.02 else "")
            if i == 0 and b >= f - d - 0.02:
                fad = "\\fad(250,250)"
            out.append(f"Dialogue: 1,{_t(d + a)},{_t(d + b)},{style_nom},,0,0,0,,{{\\fn{police}\\fs{fs}\\c{coul}"
                       f"\\move({xa},{ya},{xb},{yb},0,{ms})\\fscx{sa}\\fscy{sa}\\alpha{aa}\\t(0,{ms},\\fscx{sb}\\fscy{sb}\\alpha{ab}){fx}{fad}}}{texte}")
        return out
    if t.get("suivi") and t["suivi"].get("positions"):
        # une position par pas de temps : plusieurs petits evenements consecutifs
        pos = t["suivi"]["positions"]
        for i, (ti, px, py) in enumerate(pos):
            tf = pos[i + 1][0] if i + 1 < len(pos) else f
            if tf <= ti or ti >= f or tf <= d:
                continue
            dx, dy = int(float(px) * L), int(float(py) * H) - int(fs * 1.4)
            out.append(f"Dialogue: 1,{_t(max(ti, d))},{_t(min(tf, f))},{style_nom},,0,0,0,,{{\\fn{police}\\fs{fs}\\c{coul}\\pos({dx},{dy}){fx}}}{texte}")
        return out
    # 1.4.150 : animations des reels (assistant « Reel face caméra », Philippe 15/12) ; les règles du style viennent du
    # skill « talking-head-reels » qu'il a envoyé (lu pour s'en inspirer, rien n'en est recopié)
    if anim == "construit":                 # lettres dans le désordre, étirées et en contour, puis pleines et en place
        import random
        brut = t.get("texte", "")
        rnd = random.Random(f"{brut}{d}")
        ordre = list(range(len(brut)))
        rnd.shuffle(ordre)
        rang = {k: i for i, k in enumerate(ordre)}
        pas = min(45, max(12, 260 / max(1, len(brut))))
        lueur = t.get("effet_texte") in ("lueur", "lueur_douce", "halo")
        trait = max(2, fs // 28)
        morceaux = []
        for i, ch in enumerate(brut):
            if ch == "\n":
                morceaux.append("\\N")
                continue
            ti = int(rang[i] * pas)
            if lueur:
                tg = f"\\alpha&HFF&\\fscy175\\t({ti},{ti + 1},\\alpha&H00&)\\t({ti},{ti + 140},\\fscy100)"
            else:
                tg = (f"\\1a&HFF&\\3a&HFF&\\bord{trait}\\3c{coul}\\fscy175\\t({ti},{ti + 1},\\3a&H00&)"
                      f"\\t({ti + 70},{ti + 150},\\1a&H00&\\fscy100)\\t({ti + 150},{ti + 151},\\bord0)")
            morceaux.append(f"{{{tg}}}{_echapper(ch)}")
        tete = f"{base}\\fscx106\\t(0,{duree_ms},\\fscx100)\\fad(0,220)"
        return [f"Dialogue: 1,{_t(d)},{_t(f)},{style_nom},,0,0,0,,{{{tete}}}" + "".join(morceaux)]
    if anim == "doux":                      # arrive d'un flou en grandissant un peu
        tags = base + "\\alpha&HFF&\\blur10\\fscx94\\fscy94\\t(0,320,\\alpha&H00&\\blur0\\fscx100\\fscy100)\\fad(0,180)"
        out.append(f"Dialogue: 1,{_t(d)},{_t(f)},{style_nom},,0,0,0,,{{{tags}}}{texte}")
        return out
    if anim == "pop":
        tags = base + "\\fscx118\\fscy118\\t(0,120,\\fscx100\\fscy100)\\fad(60,160)"
        out.append(f"Dialogue: 1,{_t(d)},{_t(f)},{style_nom},,0,0,0,,{{{tags}}}{texte}")
        return out
    if anim == "mots":                      # chaque mot apparaît quand il est dit ([[instant, mot], ...] en temps du montage)
        liste = [(float(a), str(m)) for a, m in (t.get("mots_t") or [])] or [(d, w) for w in t.get("texte", "").split()]
        morceaux = []
        for a, m in liste:
            ms = max(0, int((a - d) * 1000))
            morceaux.append(f"{{\\alpha&HFF&\\t({ms},{ms + 1},\\alpha&H00&)}}{_echapper(m)} ")
        tags = base + "\\fscx108\\fscy108\\t(0,110,\\fscx100\\fscy100)\\fad(0,160)"
        return [f"Dialogue: 1,{_t(d)},{_t(f)},{style_nom},,0,0,0,,{{{tags}}}" + "".join(morceaux).rstrip()]
    if anim == "voix":                      # 1.4.151 : sous-titre du « Reel d'après ma voix » (voir _voix)
        return [_voix(t, d, base, fs)]
    if anim == "fondu":
        tags = base + "\\fad(300,300)"
    elif anim == "zoom":
        tags = base + "\\fad(150,250)\\fscx40\\fscy40\\t(0,350,\\fscx100\\fscy100)"
    elif anim == "glisse":
        tags = f"\\fn{police}\\fs{fs}\\c{coul}\\fad(150,250)\\move({x - int(L * 0.15)},{y},{x},{y},0,400)" + fx
    elif anim == "neon":
        tags = (base + f"\\bord{max(2, fs // 10)}\\3c{coul}\\blur{max(4, fs // 6)}\\fad(200,400)"
                f"\\t(0,120,\\alpha&H60&)\\t(120,220,\\alpha&H00&)\\t(300,380,\\alpha&H50&)\\t(380,480,\\alpha&H00&)")
    elif anim == "feu":
        tags = (base + f"\\c&H00A7FF&\\3c&H0028FF&\\bord{max(2, fs // 12)}\\blur{max(2, fs // 10)}\\fad(200,300)"
                f"\\t(0,{duree_ms},\\3c&H00D7FF&\\blur{max(3, fs // 8)})")
    elif anim == "tournoyant":
        tags = base + f"\\fad(100,300)\\frz-540\\fscx10\\fscy10\\t(0,700,\\frz0\\fscx100\\fscy100)"
    elif anim == "machine":
        brut = t.get("texte", "")
        n = max(1, len(brut))
        pas = min(90, duree_ms * 0.5 / n)
        morceaux = []
        for i, ch in enumerate(brut):
            cl = couleur_lettre(t, i)
            cc = f"\\c{_ass_couleur(cl)}" if cl else (f"\\c{coul}" if t.get("couleurs_lettres") else "")
            morceaux.append(f"{{{cc}\\alpha&HFF&\\t({int(i * pas)},{int(i * pas + 1)},\\alpha&H00&)}}{_echapper(ch)}")
        return [f"Dialogue: 1,{_t(d)},{_t(f)},{style_nom},,0,0,0,,{{{base}\\fad(0,250)}}" + "".join(morceaux)]
    elif anim == "cinetique":
        mots = t.get("texte", "").split()
        if not mots:
            return []
        pas = (f - d) / (len(mots) + 1)
        for i, mot in enumerate(mots):
            ti = d + i * pas
            tf = f if i == len(mots) - 1 else min(f, ti + pas * 1.6)
            dec = (-1) ** i * int(L * 0.04)
            out.append(f"Dialogue: 1,{_t(ti)},{_t(tf)},{style_nom},,0,0,0,,{{\\fn{police}\\fs{int(fs * 1.25)}\\c{coul}"
                       f"\\pos({x + dec},{y})\\fad(80,160)\\fscx60\\fscy60\\t(0,160,\\fscx100\\fscy100)}}{_echapper(mot)}")
        return out
    else:
        tags = base
    out.append(f"Dialogue: 1,{_t(d)},{_t(f)},{style_nom},,0,0,0,,{{{tags}}}{texte}")
    return out


def _voix(t, d, base, fs):
    """Chaque mot apparaît quand il est dit (mots_t = [[instant, mot, genre]]) ; genre "cle" : plus grand, gras, entre
    en clignant (35 / 100 %) ; genre "bascule" : le mot s'aplatit puis revient dans la couleur2 (énumérations)."""
    c2 = _ass_couleur(t.get("couleur2") or "#FFD23F")
    morceaux = []
    for x in t.get("mots_t") or []:
        a, m = float(x[0]), str(x[1])
        genre = x[2] if len(x) > 2 else ""
        ms = max(0, int((a - d) * 1000))
        tg = f"\\alpha&HFF&\\t({ms},{ms + 1},\\alpha&H00&)"
        if genre == "cle":
            tg = (f"\\fs{int(fs * 1.42)}\\b1\\alpha&HFF&" + "".join(
                f"\\t({ms + 33 * i},{ms + 33 * i + 1},\\alpha&H{'A6' if i % 2 == 0 else '00'}&)" for i in range(6)))
        elif genre == "bascule":
            tg += (f"\\t({ms},{ms + 66},\\fscy0)\\t({ms + 66},{ms + 67},\\1c{c2})\\t({ms + 67},{ms + 133},\\fscy100)")
        fin = "\\fs{fs}\\b0".replace("{fs}", str(fs)) if genre == "cle" else ""
        morceaux.append(f"{{{tg}}}{_echapper(m)}{{\\fscy100{fin}}} ")
    tags = base + "\\fad(0,120)"
    return f"Dialogue: 1,{_t(d)},{_t(float(t['fin']))},Titre,,0,0,0,,{{{tags}}}" + "".join(morceaux).rstrip()


def filtre_ass(chemin_ass):
    """Filtre FFmpeg : le chemin doit etre echappe (Windows : C\\:/dossier/fichier.ass)."""
    p = chemin_ass.replace("\\", "/")
    p = p.replace(":", "\\:").replace("'", "\\'")
    polices = dossier_polices().replace("\\", "/").replace(":", "\\:")
    return f"subtitles='{p}':fontsdir='{polices}'"


def srt(sous_titres):
    """Fichier SRT a partir de [(debut, fin, texte)] : pour YouTube ou pour relecture."""
    out = []
    for i, st in enumerate(sous_titres, 1):
        d, f, texte = st[0], st[1], st[2]
        out.append(f"{i}\n{_srt_t(d)} --> {_srt_t(f)}\n{texte}\n")
    return "\n".join(out)


def _srt_t(s):
    s = max(0.0, float(s))
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = int(s % 60)
    ms = int(round((s - int(s)) * 1000))
    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"


def lire_srt(texte):
    out = []
    for bloc in re.split(r"\n\s*\n", texte.strip()):
        lignes = [l_ for l_ in bloc.splitlines() if l_.strip()]
        if len(lignes) < 2:
            continue
        m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", lignes[1] if "-->" in lignes[1] else lignes[0])
        if not m:
            continue
        g = [int(x) for x in m.groups()]
        d = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        f = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        txt = "\n".join(lignes[2:] if "-->" in lignes[1] else lignes[1:])
        out.append((d, f, html.unescape(txt)))
    return out
