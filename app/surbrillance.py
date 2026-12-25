"""1.4.196 (Philippe, 25/12 : « un alias dans la colonne des photos et surbrillance dans le script de la correspondance ; indiquer aussi si des
personnages ou autres en images sont manquants ») : les noms d'un texte reliés à leurs images.

Surligneur colore dans le texte chaque nom qui a son image (une couleur par image, reprise en pastille dans la liste) et souligne en orange
les noms propres qui n'en ont pas. Brique commune : Motion design, film plan par plan."""
import re
import unicodedata

from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap, QSyntaxHighlighter, QTextCharFormat, QTextDocument
from PySide6.QtWidgets import QApplication, QStyle, QStyledItemDelegate, QStyleOptionViewItem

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


def encre(fond):
    """Noir ou blanc, selon ce qui se lit sur la couleur."""
    c = QColor(fond)
    return "#000000" if 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue() > 150 else "#ffffff"


class Surligneur(QSyntaxHighlighter):
    def __init__(self, champ):
        super().__init__(champ.document())
        self.champ, self.sources, self.couleurs = champ, [], COULEURS

    def regler(self, sources, couleurs=None):
        """sources : [[nom, alias…], …] dans l'ordre de la liste ; renvoie (rangs cités, noms sans image)."""
        texte = self.champ.toPlainText()
        couleurs = tuple(couleurs or COULEURS)
        if sources != self.sources or couleurs != self.couleurs:
            self.sources, self.couleurs = [list(s) for s in sources], couleurs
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
            fond = self.couleurs[r % len(self.couleurs)]
            f.setBackground(QColor(fond))
            f.setForeground(QColor(encre(fond)))
            self.setFormat(a, b - a, f)
        for a, b, _n in manquants(texte, vus):
            f = QTextCharFormat()
            f.setUnderlineStyle(QTextCharFormat.WaveUnderline)
            f.setUnderlineColor(QColor("#ff9800"))
            self.setFormat(a, b - a, f)


class Suivi:
    """1.4.197 : la même surbrillance pour tout champ de l'IA, avec sa ligne « avec image / sans image », sans écrire ce suivi à chaque fois.
    sources(texte) -> [(nom montré, [noms et alias], image présente ?[, couleur])] ; dire_sans() -> la phrase des noms sans image ({l})."""

    def __init__(self, champ, etiquette, sources, dire_sans=None):
        from PySide6.QtCore import QTimer
        self.surligneur, self.etiquette, self.sources = Surligneur(champ), etiquette, sources
        self.dire_sans = dire_sans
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
        couleurs = [x[3] if len(x) > 3 else COULEURS[k % len(COULEURS)] for k, x in enumerate(avec)]
        cites, inconnus = self.surligneur.regler([list(x[1]) for x in avec], couleurs)
        connus = {plat(n) for x in sans for n in x[1]}
        vus = [x[0] for x in sans if reperer(texte, [x[1]])]
        manque = vus + [n for n in inconnus if plat(n) not in connus]
        bouts = []
        if cites:
            bouts.append(_("Avec leur image : {l}", l=", ".join(
                f"<span style='background:{couleurs[r]};color:{encre(couleurs[r])}'>&nbsp;{escape(avec[r][0])}&nbsp;</span>" for r in sorted(cites))))
        if manque:
            phrase = self.dire_sans() if self.dire_sans else _("Sans image, l'IA les inventera : {l}")
            bouts.append("<span style='color:#ff9800'>⚠ " + phrase.replace("{l}", escape(", ".join(manque))) + "</span>")
        self.etiquette.setText("<br>".join(bouts))
        self.etiquette.setVisible(bool(bouts))
        return [avec[r][0] for r in sorted(cites)], manque


class NomsColores(QStyledItemDelegate):
    """1.4.198 : la même surbrillance dans les cases d'un tableau (« Ce qu'on voit », « Qui »). sources() comme pour Suivi."""

    def __init__(self, parent, sources):
        super().__init__(parent)
        self.sources = sources

    def html(self, texte):
        from html import escape
        avec = [x for x in self.sources() if x[2]]
        vus = reperer(texte, [list(x[1]) for x in avec])
        marques = [(a, b, "background-color:{0};color:{1}".format(avec[r][3], encre(avec[r][3]))) for a, b, r in vus]
        marques += [(a, b, "color:#ff9800;text-decoration:underline") for a, b, _n in manquants(texte, vus)]
        out, fin = [], 0
        for a, b, style in sorted(marques):
            out.append(escape(texte[fin:a]) + f'<span style="{style}">{escape(texte[a:b])}</span>')
            fin = b
        return "".join(out + [escape(texte[fin:])]).replace("\n", "<br>")

    def _document(self, option, texte, largeur):
        d = QTextDocument()
        d.setDefaultFont(option.font)
        d.setDocumentMargin(3)
        d.setTextWidth(largeur)
        d.setHtml(self.html(texte))
        return d

    def paint(self, p, option, index):
        o = QStyleOptionViewItem(option)
        self.initStyleOption(o, index)
        texte, o.text = o.text, ""
        style = o.widget.style() if o.widget else QApplication.style()
        style.drawControl(QStyle.CE_ItemViewItem, o, p, o.widget)
        from PySide6.QtGui import QAbstractTextDocumentLayout, QPalette
        ctx = QAbstractTextDocumentLayout.PaintContext()
        choisi = bool(o.state & QStyle.State_Selected)
        ctx.palette.setColor(QPalette.Text, o.palette.color(QPalette.HighlightedText if choisi else QPalette.Text))
        p.save()
        p.setClipRect(o.rect)
        p.translate(o.rect.topLeft())
        doc = self._document(o, texte, o.rect.width())           # gardé le temps du dessin
        doc.documentLayout().draw(p, ctx)
        p.restore()

    def sizeHint(self, option, index):
        o = QStyleOptionViewItem(option)
        self.initStyleOption(o, index)
        t = self.parent()
        largeur = t.columnWidth(index.column()) if hasattr(t, "columnWidth") else o.rect.width()
        d = self._document(o, o.text, max(40, largeur))
        from PySide6.QtCore import QSize
        return QSize(int(d.idealWidth()) + 1, int(d.size().height()) + 1)
