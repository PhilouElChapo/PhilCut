"""1.4.196 (Philippe, 25/12 : « un alias dans la colonne des photos et surbrillance dans le script de la correspondance ; indiquer aussi si des
personnages ou autres en images sont manquants ») : les noms d'un texte reliés à leurs images.

Surligneur colore dans le texte chaque nom qui a son image (une couleur par image, reprise en pastille dans la liste) et souligne en orange
les noms propres qui n'en ont pas. Brique commune : Motion design, film plan par plan."""
import re
import unicodedata

from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap, QSyntaxHighlighter, QTextCharFormat

COULEURS = ("#7c5cff", "#0f9d7a", "#c2571a", "#2f7de1", "#b8389a", "#8a7a12", "#d0394b", "#3f8f2f", "#6b6f7a", "#0b8fa8")


def plat(texte):
    """Minuscules sans accents, MEME longueur que le texte (les positions restent justes)."""
    return "".join((unicodedata.normalize("NFKD", c)[:1] or c).lower() if c.isalnum() else c for c in texte or "")


def motif(nom):
    mots = re.findall(r"[a-z0-9]+", plat(nom))
    return r"(?<![a-z0-9])@?" + r"[\W_]+".join(map(re.escape, mots)) + r"(?![a-z0-9])" if mots else None


def reperer(texte, sources):
    """[(debut, fin, rang de la source)] ; sources : [[noms possibles], …]. Le nom le plus long passe d'abord."""
    net, out = plat(texte), []
    cles = sorted(((n, r) for r, noms in enumerate(sources) for n in noms if n), key=lambda c: -len(c[0]))
    for n, r in cles:
        m = motif(n)
        for x in re.finditer(m, net) if m else ():
            if not any(a < x.end() and b > x.start() for a, b, _r in out):
                out.append((x.start(), x.end(), r))
    return sorted(out)


_PROPRE = re.compile(r"(?:\b(?:[Ll]a|[Ll]e|[Ll]es|[Uu]ne?|[Dd]u|[Dd]es|[Aa]u|[Tt]he)\s+|\b[Ll]['’]|@)([A-ZÀ-ÖØ-Ý][\w-]{2,}(?:\s+[A-ZÀ-ÖØ-Ý][\w-]+)?)")


def manquants(texte, trouves):
    """Les noms propres (« la Secrétaire », « @Copilote ») qui n'ont ni image ni fiche : [(debut, fin, nom)], chacun une fois par endroit."""
    out = []
    for m in _PROPRE.finditer(texte or ""):
        a, b = m.span(1)
        if not any(x < b and y > a for x, y, _r in trouves):
            out.append((a, b, m.group(1)))
    return out


def pastille(rang, cote=14):
    px = QPixmap(cote, cote)
    px.fill(QColor(0, 0, 0, 0))
    p = QPainter(px)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QColor(0, 0, 0, 0))
    p.setBrush(QColor(COULEURS[rang % len(COULEURS)]))
    p.drawEllipse(1, 1, cote - 2, cote - 2)
    p.end()
    return px


def icone_avec_pastille(pix, rang, taille=56):
    """La vignette d'une image, avec sa couleur en coin."""
    out = QPixmap(taille, taille)
    out.fill(QColor(0, 0, 0, 0))
    p = QPainter(out)
    if pix is not None and not pix.isNull():
        from PySide6.QtCore import Qt
        v = pix.scaled(taille, taille, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        p.drawPixmap((taille - v.width()) // 2, (taille - v.height()) // 2, v)
    p.drawPixmap(0, 0, pastille(rang, 16))
    p.end()
    return QIcon(out)


class Surligneur(QSyntaxHighlighter):
    def __init__(self, champ):
        super().__init__(champ.document())
        self.champ, self.sources = champ, []

    def regler(self, sources):
        """sources : [[nom, alias…], …] dans l'ordre de la liste ; renvoie (rangs cités, noms sans image)."""
        texte = self.champ.toPlainText()
        if sources != self.sources:
            self.sources = [list(s) for s in sources]
            avant = self.champ.document().blockSignals(True)          # recolorer n'est pas modifier le texte
            try:
                self.rehighlight()
            finally:
                self.champ.document().blockSignals(avant)
            self.champ.viewport().update()
        vus = reperer(texte, self.sources)
        return {r for _a, _b, r in vus}, list(dict.fromkeys(n for _a, _b, n in manquants(texte, vus)))

    def highlightBlock(self, texte):
        vus = reperer(texte, self.sources)
        for a, b, r in vus:
            f = QTextCharFormat()
            f.setBackground(QColor(COULEURS[r % len(COULEURS)]))
            f.setForeground(QColor("#ffffff"))
            self.setFormat(a, b - a, f)
        for a, b, _n in manquants(texte, vus):
            f = QTextCharFormat()
            f.setUnderlineStyle(QTextCharFormat.WaveUnderline)
            f.setUnderlineColor(QColor("#ff9800"))
            self.setFormat(a, b - a, f)


class Suivi:
    """1.4.197 : la même surbrillance pour tout champ de l'IA, avec sa ligne « avec image / sans image », sans écrire ce suivi à chaque fois.
    sources(texte) -> [(nom montré, [noms et alias], image présente ?)]."""

    def __init__(self, champ, etiquette, sources):
        from PySide6.QtCore import QTimer
        self.surligneur, self.etiquette, self.sources = Surligneur(champ), etiquette, sources
        etiquette.setWordWrap(True)
        etiquette.setVisible(False)
        self.minuterie = QTimer(champ)
        self.minuterie.setSingleShot(True)
        self.minuterie.setInterval(350)
        self.minuterie.timeout.connect(self.maj)
        champ.textChanged.connect(self.minuterie.start)
        self.maj()

    def maj(self):
        from html import escape
        from .langue import _
        texte = self.surligneur.champ.toPlainText()
        s = self.sources(texte) if texte.strip() else []
        avec, sans = [x for x in s if x[2]], [x for x in s if not x[2]]
        cites, inconnus = self.surligneur.regler([list(x[1]) for x in avec])
        connus = {plat(n) for x in sans for n in x[1]}
        vus = [x[0] for x in sans if reperer(texte, [x[1]])]
        manque = vus + [n for n in inconnus if plat(n) not in connus]
        bouts = []
        if cites:
            bouts.append(_("Avec leur image : {l}", l=", ".join(
                f"<span style='background:{COULEURS[r % len(COULEURS)]};color:#fff'>&nbsp;{escape(avec[r][0])}&nbsp;</span>" for r in sorted(cites))))
        if manque:
            bouts.append("<span style='color:#ff9800'>⚠ " + _("Sans image, l'IA les inventera : {l}", l=escape(", ".join(manque))) + "</span>")
        self.etiquette.setText("<br>".join(bouts))
        self.etiquette.setVisible(bool(bouts))
        return [avec[r][0] for r in sorted(cites)], manque
