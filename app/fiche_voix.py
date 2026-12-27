"""1.4.203 — la fiche d'une voix en trois étapes (Ma bibliothèque › Voix).

Philippe, 25/12 21h52 : « pas clair du tout ; nous on veut pouvoir garder la voix, écouter les fichiers enregistrés ayant servi,
et après écouter le résultat, et pourquoi pas le résultat avec une phrase ». Il croyait que « Garder son timbre » suffisait.

Une vraie personne : 1. ses sons (chacun s'écoute, se recoupe, se retire) ; 2. apprendre sa voix ; 3. écouter le résultat (une
phrase écrite, ou un morceau chanté). Le timbre de référence est tiré des sons tout seul : plus de bouton pour cela.
Une voix inventée : sa description suffit, écrite ou tirée de morceaux ; rien à entraîner."""
import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QGridLayout, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QRadioButton,
                               QToolButton, QVBoxLayout, QWidget)

from . import bibliotheque_creations as B
from . import voix_entrainement as VE
from .langue import _


def vraie(e):
    """La voix d'une vraie personne (True), ou une voix inventée par l'IA (False)."""
    d = e.get("donnees") or {}
    if "vraie" in d:
        return bool(d["vraie"])
    if d.get("reel") or d.get("accord") or VE.modele(e) or any(r != "ecoute_origine" for r, _c, _i in VE.vrais_sons(e)):
        return True
    # une fiche encore vide : on propose d'abord d'y mettre des sons ; décrite ou réglée, c'est une voix inventée
    return not (e.get("description") or d.get("voix_decrite") or d.get("variantes") or d.get("reglages") or e.get("fichiers"))


class PhraseADire(QPlainTextEdit):
    """1.4.213 (Philippe, 26/12 : « on ne voit pas le texte ») : la phrase entière, à la ligne quand il le faut."""

    def __init__(self, texte):
        super().__init__(texte)
        self.setTabChangesFocus(True)
        self.setFixedHeight(self.fontMetrics().lineSpacing() * 3 + 18)

    def text(self):
        return " ".join(self.toPlainText().split())

    def setText(self, t):
        self.setPlainText(t)


def _duree(ch):
    from . import moteur
    try:
        return float((moteur.sonder(ch) or {}).get("duree") or 0)
    except Exception:      # noqa: BLE001 : fichier illisible, la ligne reste avec son nom
        return 0.0


def _mn(s):
    return f"{int(s) // 60}:{int(s) % 60:02d}"


def nom_du_son(e, role, ch):
    noms = (e.get("donnees") or {}).get("noms_sons") or {}
    if noms.get(role):
        return noms[role]
    return {"voix_seule": _("Passage gardé (voix seule)"), "ecoute_origine": _("Passage d'origine")}.get(role) or os.path.basename(ch)


def _titre(texte):
    lb = QLabel(f"<b>{texte}</b>")
    lb.setStyleSheet("font-size:15px; margin-top:8px")
    lb.setWordWrap(True)
    return lb


def _texte(texte, couleur="#9aa0b4"):
    lb = QLabel(texte)
    lb.setWordWrap(True)
    lb.setStyleSheet(f"color:{couleur}")
    return lb


def _bouton(texte, clic, bulle="", fort=False):
    b = QPushButton(texte)
    if bulle:
        b.setToolTip(bulle)
    if fort:
        b.setStyleSheet("font-weight:600")
    b.clicked.connect(lambda: clic())
    return b


def _petit(texte, clic, bulle):
    b = QToolButton()
    b.setText(texte)
    b.setToolTip(bulle)
    b.clicked.connect(lambda: clic())
    return b


def _rangee(*ws):
    h = QHBoxLayout()
    for w in ws:
        h.addWidget(w)
    h.addStretch(1)
    return h


def construire(dlg, e, v):
    """Pose les étapes de la voix `e` dans la mise en page `v` de la bibliothèque `dlg`."""
    reelle = vraie(e)
    g = QButtonGroup(dlg)
    for oui, lib in ((True, _("Une vraie personne (moi, ou quelqu'un qui est d'accord)")), (False, _("Une voix inventée par l'IA"))):
        r = QRadioButton(lib)
        r.setChecked(oui == reelle)
        r.clicked.connect(lambda _c=False, oui=oui: oui != reelle and QTimer.singleShot(0, lambda: dlg.enregistrer(None, {"vraie": oui})))
        g.addButton(r)
        v.addWidget(r)
    dlg._groupe_voix = g
    (_reelle if reelle else _inventee)(dlg, e, v)
    _plus(dlg, e, v)


def dire_contradiction(dlg, e, v):
    """1.4.216 : une fiche d'avant dit « Chanteur » et décrit une femme (ou l'inverse) : elle le signale, vous décidez ; rien ne change sans clic."""
    from . import voix_familles as VF
    dit = VF.contradiction(e)
    if not dit:
        return
    role = (e.get("donnees") or {}).get("role")
    v.addWidget(_texte(_("⚠ Vous avez choisi « Chanteur », mais la description dit « voix de femme ».") if dit == "femme" else
                       _("⚠ Vous avez choisi « Chanteuse », mais la description dit « voix d'homme »."), "#f0a040"))
    dlg.b_corriger_genre = _bouton(_("Corriger la description"), lambda: dlg.choisir_genre(role), _("La description et les variantes suivent "
                                   "votre choix"), fort=True)
    dlg.b_c_est_un_duo = _bouton(_("C'est un duo"), lambda: dlg.choisir_genre("duo"), _("Un homme et une femme chantent ensemble"))
    v.addLayout(_rangee(dlg.b_corriger_genre, dlg.b_c_est_un_duo))


def _dire_duree_voix(dlg, e, sons, lb):
    """La durée de voix réelle, sans la musique ni les silences : lue en fond, puis retenue."""
    from .taches import Tache

    def ecrire(r):
        s, reste = r
        t = _("Voix réelle, sans la musique : {t}.", t=_mn(s))
        if reste:
            t += " " + _("{n} son(s) pas encore isolé(s), non compté(s).", n=reste)
        elif s < 120:
            t += " " + _("Pour l'apprendre, il en faut au moins 2 minutes ; 5, c'est mieux.")
        lb.setText(t)
    r = VE.duree_voix(e, sons, calculer=False)
    if r is not None:
        return ecrire(r)
    lb.setText(_("Voix réelle, sans la musique : calcul…"))
    t = Tache(lambda _t: VE.duree_voix(e, sons), _("Durée de la voix"))

    def fini(r, err):
        try:
            ecrire(r) if r is not None and not err else lb.setText("")
        except RuntimeError:                              # la fiche a changé entre-temps
            pass
    t.fini.connect(fini, Qt.QueuedConnection)
    if not hasattr(dlg, "_taches_duree"):
        dlg._taches_duree = []
    dlg._taches_duree = [x for x in dlg._taches_duree if x.isRunning()] + [t]
    t.start()


def _lignes_sons(dlg, e, v, sons, appris):
    grille = QGridLayout()
    sert = os.path.abspath(dlg._reference_voix(e) or "")          # ce son donne le timbre dès maintenant, sans rien apprendre
    grille.setColumnStretch(1, 1)
    total = 0.0
    for k, (role, ch, isolee) in enumerate(sons):
        k *= 2                                            # deux lignes par son : son nom en entier, puis à quoi il sert
        s = _duree(ch)
        total += s
        grille.addWidget(_petit("▶", lambda ch=ch: dlg.ecouter(ch), _("Ecouter ce son")), k, 0)
        lb = QLabel(nom_du_son(e, role, ch))
        lb.setToolTip(nom_du_son(e, role, ch))
        lb.setMinimumWidth(40)
        grille.addWidget(lb, k, 1)
        grille.addWidget(QLabel(_mn(s) if s else ""), k, 2)
        if appris is not None:
            su = VE.marque(ch) in appris
            grille.addWidget(_texte(_("✓ a servi") if su else _("pas encore appris"), "#7fd18b" if su else "#f0a040"), k + 1, 1, 1, 6)
        else:                                             # 1.4.216 (Philippe, 27/12) : à quoi sert chaque son
            ici = os.path.abspath(ch) == sert
            lb = _texte(_("✓ sert maintenant") if ici else _("servira après l'apprentissage"), "#7fd18b" if ici else "#9aa0b4")
            lb.setToolTip(_("PhilCut prend le timbre de ce son pour chanter, parler et faire les variantes") if ici else
                          _("Ce son ne compte que pour « Apprendre sa voix… ». Pour qu'il serve dès maintenant, gardez-en un passage avec ✂"))
            grille.addWidget(lb, k + 1, 1, 1, 6)
        grille.addWidget(_petit("✂", lambda role=role, ch=ch: garder_passage(dlg, role, ch),
                                _("Ne garder qu'un passage : utile si quelqu'un d'autre chante aussi (duo, chœurs)")), k, 5)
        if not isolee:
            garde = VE.voix_seule_gardee(e, ch)
            faite = bool(garde) and os.path.exists(garde)
            grille.addWidget(_petit(_("▶ voix seule") if faite else _("isoler la voix"), lambda ch=ch: ecouter_voix_seule(dlg, ch),
                                    _("Ecouter ce que PhilCut retient : la voix sans la musique (calculée une fois, sur ce poste)")), k, 4)
        grille.addWidget(_petit("✕", lambda role=role: dlg.retirer_fichier(role), _("Retirer ce son de la fiche")), k, 6)
    v.addLayout(grille)
    return total


def _reelle(dlg, e, v):
    d = e.get("donnees") or {}
    ent = d.get("entrainee") or {}
    apprise = bool(VE.modele(e))
    sons = VE.vrais_sons(e)
    appris = set(ent["sons"]) if apprise and "sons" in ent else None

    v.addWidget(_titre(_("1. Ses sons")))
    v.addWidget(_texte(_("Des morceaux ou des enregistrements où cette personne est seule à chanter ou à parler. La musique est retirée "
                         "toute seule. Visez 5 à 10 minutes de voix, 2 au moins.")))
    v.addWidget(_texte(_("Rien d'autre à cliquer ici : la voix est isolée dès l'ajout, et toujours avant l'apprentissage. « ▶ voix seule » "
                         "sert seulement à vérifier. Une vidéo (mp4) convient : seul son son est pris.")))
    c = QCheckBox(_("Accord de la personne dont c'est la voix (ou c'est ma voix)"))
    c.setToolTip(_("Obligatoire : sans cet accord, sa voix n'est ni apprise ni reprise."))
    c.setChecked(bool(d.get("accord")))
    c.clicked.connect(lambda: QTimer.singleShot(0, dlg.enregistrer))
    dlg.extra["accord"] = c
    v.addWidget(c)
    if sons:
        total = _lignes_sons(dlg, e, v, sons, appris)
        v.addWidget(_texte(_("{n} son(s), {t} en tout, musique comprise.", n=len(sons), t=_mn(total))))
        dlg.l_duree_voix = _texte("")
        v.addWidget(dlg.l_duree_voix)
        _dire_duree_voix(dlg, e, sons, dlg.l_duree_voix)
    else:
        v.addWidget(_texte(_("Le premier son sert tout de suite pour le timbre ; les suivants serviront à l'apprentissage.")))
    dlg.b_ajouter_sons = _bouton(_("+ Ajouter des sons…"), dlg.ajouter_fichier, _("Plusieurs fichiers à la fois si vous voulez"), fort=not sons)
    v.addLayout(_rangee(dlg.b_ajouter_sons, _bouton(_("Chercher en ligne…"), lambda: dlg.chercher_en_ligne("timbre"),
                                                   _("Le morceau téléchargé s'ajoute aux sons de cette personne"))))

    v.addWidget(_titre(_("2. Apprendre sa voix")))
    nouveaux = [1 for _r, ch, _i in sons if appris is not None and VE.marque(ch) not in appris]
    if not sons:
        etat = _texte(_("Ajoutez d'abord des sons."))
    elif not apprise:
        etat = _texte(_("Pas encore apprise : pour l'instant, PhilCut ne fait qu'approcher son timbre."), "#f0a040")
    elif nouveaux:
        etat = _texte(_("⚠ {n} son(s) ajouté(s) depuis : apprenez-la de nouveau pour qu'ils comptent.", n=len(nouveaux)), "#f0a040")
    elif not ent.get("chant_s") and not ent.get("parole_s"):          # 1.4.220 : modèle retrouvé, ses durées ne sont pas connues
        etat = _texte(_("✓ Apprise le {d}.", d=ent.get("date", "?")), "#7fd18b")
    else:
        etat = _texte(_("✓ Apprise le {d}, sur {c} s de chant et {p} s de parole.", d=ent.get("date", "?"), c=int(ent.get("chant_s", 0)),
                        p=int(ent.get("parole_s", 0))), "#7fd18b")
    dlg.l_apprise = etat
    v.addWidget(etat)
    dlg.b_apprendre = _bouton(_("Apprendre de nouveau…") if apprise else _("Apprendre sa voix…"), dlg.entrainer_voix,
                              _("Chez Modal, une fois ; la durée de voix trouvée et le prix sont montrés avant, rien ne part sans votre "
                                "accord. Ensuite, la voix sert sur ce poste, gratuitement"), fort=bool(sons) and (not apprise or bool(nouveaux)))
    dlg.b_apprendre.setEnabled(bool(sons))
    boutons = [dlg.b_apprendre]
    if VE.attend_modal(e):                                # 1.4.215 : apprise, mais son fichier n'est pas revenu
        v.addWidget(_texte(_("⚠ Une voix apprise vous attend chez Modal : récupérez-la, c'est déjà payé."), "#f0a040"))
        boutons.insert(0, _bouton(_("Récupérer la voix"), dlg.recuperer_voix, _("Ramène son fichier (environ 400 Mo) et le vérifie. Gratuit"), fort=True))
    v.addLayout(_rangee(*boutons))

    v.addWidget(_titre(_("3. Ecouter le résultat")))
    h = QHBoxLayout()
    dlg.phrase_voix = PhraseADire(getattr(dlg, "_derniere_phrase", "") or _(dlg.PHRASE_ESSAI))
    dlg.phrase_voix.setToolTip(_("Ecrivez ce que la voix doit dire"))
    h.addWidget(dlg.phrase_voix, 1)
    dire = lambda: dlg.phrase_essai(texte=dlg.phrase_voix.text().strip() or _(dlg.PHRASE_ESSAI))
    dlg.b_dire = _bouton(_("▶ Lui faire dire"), dire, _("Sur ce poste, gratuit"), fort=apprise and not nouveaux)
    h.addWidget(dlg.b_dire, 0, Qt.AlignTop)
    v.addLayout(h)
    dlg.b_faire_chanter = _bouton(_("♪ Lui faire chanter un morceau…"), lambda: faire_chanter(dlg),
                                  _("Choisissez un morceau : sa mélodie et ses paroles restent, la voix devient celle-ci (essai de 20 s "
                                    "possible). Sur ce poste, gratuit"))
    dernier = os.path.join(e.get("dossier") or "", "essai_voix.wav")
    boutons = [dlg.b_faire_chanter]
    if os.path.exists(dernier):
        boutons.append(_bouton(_("▶ Réécouter la dernière phrase"), lambda: dlg.ecouter(dernier)))
    for b in [dlg.b_dire] + boutons:
        b.setEnabled(bool(sons or dlg._reference_voix(e)))
    v.addLayout(_rangee(*boutons))
    v.addWidget(_texte(_("Elle est aussi proposée dans la Fabrique musique (« Puis rechantée avec »), la voix off et le doublage.")))


def _inventee(dlg, e, v):
    v.addWidget(_titre(_("1. Sa description")))
    v.addWidget(_texte(_("Ecrivez-la ci-dessus, ou laissez PhilCut l'écrire d'après un ou plusieurs morceaux : la voix est isolée toute "
                         "seule, puis sa manière de chanter est décrite. La voix elle-même n'est pas reprise.")))
    v.addLayout(_rangee(_bouton(_("Décrire d'après mes fichiers…"), lambda: decrire_fichiers(dlg), _("Un ou plusieurs morceaux de cet "
                                "ordinateur ; rien n'est envoyé"), fort=not e.get("description")),
                        _bouton(_("Chercher en ligne…"), lambda: dlg.chercher_en_ligne("voix"),
                                _("Le morceau téléchargé sert seulement à décrire la manière de chanter"))))
    v.addWidget(_titre(_("2. L'écouter chanter")))
    v.addWidget(_texte(_("Rien à entraîner : l'IA chante d'après la description.")))
    v.addLayout(_rangee(_bouton(_("♪ La faire chanter, la régler…"), lambda: dlg.variantes_voix(e),
                                _("Ouvre « Mes voix… » sur cette voix : pré-écoute, réglages, variantes"), fort=bool(e.get("description")))))
    sons = dlg._sons(e)
    if sons:
        v.addWidget(_titre(_("Ses extraits")))
        for lib, ch in sons:
            v.addLayout(_rangee(_petit("▶", lambda ch=ch: dlg.ecouter(ch), _("Ecouter ce son")), QLabel(lib)))


def _plus(dlg, e, v):
    """Ce qui sert rarement, replié."""
    from .dialogues_bibliotheque_creations import texte_fidelite
    b = QToolButton()
    b.setText(_("▸ Plus de réglages"))
    b.setAutoRaise(True)
    b.setCheckable(True)
    zone = QWidget()
    z = QVBoxLayout(zone)
    z.setContentsMargins(12, 0, 0, 0)
    noms = ", ".join(x["nom"] for x in (e.get("donnees") or {}).get("variantes") or [])
    z.addWidget(QLabel(_("Variantes : {v}", v=noms or _("aucune"))))
    z.addLayout(_rangee(_bouton(_("Variantes et réglages…"), lambda: dlg.variantes_voix(e))))
    if vraie(e):
        z.addLayout(_rangee(_bouton(_("Décrire d'après un morceau…"), lambda: dlg.voix_depuis_morceau(False))))
    dlg.lb_fidelite = QLabel(texte_fidelite(e, dlg._reference_voix(e)))
    dlg.lb_fidelite.setWordWrap(True)
    dlg.lb_fidelite.setTextFormat(Qt.RichText)
    z.addWidget(dlg.lb_fidelite)
    dlg.lb_detail_essai = _texte("")
    dlg.lb_detail_essai.hide()
    z.addWidget(dlg.lb_detail_essai)
    fich = e.get("fichiers") or {}
    if fich:
        z.addLayout(_rangee(dlg._menu_retirer(fich)))
    zone.setVisible(False)

    def plier(ouvert):
        zone.setVisible(ouvert)
        b.setText(_("▾ Plus de réglages") if ouvert else _("▸ Plus de réglages"))
    b.toggled.connect(plier)
    dlg.b_plus_voix = b
    v.addWidget(b)
    v.addWidget(zone)


# ------------------------------------------------------------------------------------------------ gestes
def isoler_les_sons(dlg, roles):
    """La voix de chaque son ajouté, isolée à la suite sur ce poste ; la fiche sans description est décrite dans la foulée."""
    if dlg._en_calcul():                          # un son ajouté pendant qu'un autre est isolé : il passe juste après
        ident, avant = getattr(dlg, "_a_isoler", None) or (dlg.courante["id"], [])
        dlg._a_isoler = (dlg.courante["id"], (avant if ident == dlg.courante["id"] else []) + list(roles))
        return
    from . import musique_ia as MI
    e, params = dlg.courante, dlg.params
    sons = [(r, ch) for r, ch, isolee in VE.vrais_sons(e) if r in roles and not isolee]
    if not sons:
        return
    a_decrire = not ((e.get("donnees") or {}).get("voix_decrite") or {}).get("fr")

    def travail(t):
        faits, rates = [], []
        for k, (r, ch) in enumerate(sons):
            nom = nom_du_son(e, r, ch)
            try:
                faits.append(VE.isoler_son(e, params, ch, lambda f, x="", k=k, nom=nom: t.avancer(0.9 * (k + f) / len(sons), nom), t.arret_demande))
            except InterruptedError:
                raise
            except Exception:      # noqa: BLE001 : un fichier illisible n'empêche pas les autres
                rates.append(nom)
        r = MI.decrire_voix(faits[0], None, t.arret_demande) if faits and a_decrire else {}
        return len(faits), rates, {k: r[k] for k in ("en", "fr") if k in r}

    def suite():
        ident, restants = getattr(dlg, "_a_isoler", None) or ("", [])
        dlg._a_isoler = None
        if restants and (dlg.courante or {}).get("id") == ident:
            isoler_les_sons(dlg, restants)

    def fin(r):
        n, rates, decrite = r
        QTimer.singleShot(300, dlg, suite)
        if (dlg.courante or {}).get("id") != e["id"]:
            if decrite:                            # une autre fiche est ouverte : la description va quand même à la bonne
                B.garder(params, "voix", e["nom"], e.get("description") or decrite.get("fr", ""), None, {"voix_decrite": decrite}, e["id"])
            return
        if decrite:
            if decrite.get("fr") and not dlg.desc.texte().strip():
                dlg.desc.mettre(decrite["fr"])
            dlg.enregistrer(None, {"voix_decrite": decrite})
        texte = _("✓ Voix isolée pour {n} son(s) : « ▶ voix seule » la fait entendre.", n=n)
        dlg.etat.setText(texte + (" " + _("✕ Illisible : {l}.", l=", ".join(rates)) if rates else ""))
    dlg._lancer(travail, _("La voix est isolée de la musique (sur ce poste)"), fin)


def decrire_fichiers(dlg, chemins=None):
    """Une voix inventée décrite d'après un ou plusieurs morceaux : voix isolées, mises bout à bout, décrites. Rien n'est gardé."""
    import shutil
    import tempfile
    from . import creatif, musique_ia as MI, separation as SEP
    from .widgets import ouvrir_fichiers
    if dlg._en_calcul():
        return
    manque = creatif.separation_manquante(dlg.params) or SEP.manquant(dlg.params)
    if manque:
        dlg.etat.setText(manque)
        return
    from .dialogues_bibliotheque_creations import SONS
    chemins = chemins or ouvrir_fichiers(dlg, _("Morceaux dont décrire la manière de chanter"), SONS, "musique", dlg.params)
    if not chemins:
        return
    params, avant, ident = dlg.params, dlg.desc.texte().strip(), dlg.courante["id"]
    if avant and getattr(dlg, "_test_oui", None) is None:
        from PySide6.QtWidgets import QMessageBox
        if QMessageBox.question(dlg, _("Description"), _("Remplacer la description actuelle par celle des morceaux choisis ?")) != QMessageBox.Yes:
            return

    def travail(t):
        d = tempfile.mkdtemp(prefix="philcut-manieres-")
        try:
            bouts = []
            for k, ch in enumerate(chemins):
                voix = VE.isoler_son({"id": "manieres"}, params, ch, lambda f, x="", k=k: t.avancer(
                    0.9 * (k + f) / len(chemins), os.path.basename(chemins[k])), t.arret_demande)
                b = os.path.join(d, f"{k}.wav")
                bouts += [b] if VE.echantillon(voix, b) else []
            if not bouts:
                raise ValueError(_("Aucune voix trouvée dans ces morceaux."))
            tout = os.path.join(d, "tout.wav")
            VE.bout_a_bout(bouts, tout)
            r = MI.decrire_voix(tout, None, t.arret_demande)
            return {k: r[k] for k in ("en", "fr") if k in r}
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def fin(r):
        if (dlg.courante or {}).get("id") != ident:
            return
        dlg.desc.mettre(r.get("fr", ""))
        dlg.enregistrer(None, {"voix_decrite": r, "vraie": False})
        dlg.etat.setText(_("✓ Manière de chanter décrite d'après {n} morceau(x).", n=len(chemins)))
    dlg._lancer(travail, _("Description de la voix (sur ce poste)"), fin)


def ecouter_voix_seule(dlg, ch):
    """La voix isolée d'un son : tout de suite si elle est déjà faite, sinon calculée sur ce poste puis lue."""
    e = dlg.courante
    garde = VE.voix_seule_gardee(e, ch)
    if garde and os.path.exists(garde):
        dlg.ecouter(garde)
        return
    if dlg._en_calcul():
        return
    from . import creatif
    manque = creatif.separation_manquante(dlg.params)
    if manque:
        dlg.etat.setText(manque)
        return
    params = dlg.params
    dlg._lancer(lambda t: VE.isoler_son(e, params, ch, lambda f, x="": t.avancer(f, x), t.arret_demande),
                _("La voix est isolée de la musique (sur ce poste)"), dlg.ecouter)


def garder_passage(dlg, role, ch):
    """Remplace un son de la fiche par un de ses passages (duo, chœurs, introduction)."""
    from . import musique_ia as MI
    from .dialogues_musique_ia import choisir_passage
    dlg._lacher_son()
    p = choisir_passage(dlg, ch, _("Garder un passage de ce son"), _("Le passage où cette personne est seule."))
    if not p:
        return
    neuf = MI.extraire_passage(ch, *p)
    if neuf == ch:
        return
    nom = nom_du_son(dlg.courante, role, ch).split(" ✂")[0] + f" ✂ {_mn(p[0])}-{_mn(p[1])}"
    dlg.courante = B.retirer_fichier(dlg.params, dlg.courante, role)
    noms = dict((dlg.courante.get("donnees") or {}).get("noms_sons") or {}, **{role: nom})
    dlg.enregistrer({role: neuf}, {"noms_sons": noms})


def faire_chanter(dlg, morceau=None):
    """1.4.213 (Philippe, 26/12 : « aucun son ne sort ») : le morceau est demandé d'abord, l'accord déjà donné suit, il ne reste qu'à essayer."""
    from .dialogues_chant import DialogueChanter, SONS
    from .widgets import ouvrir_fichier
    if not dlg.extra["accord"].isChecked():
        dlg.etat.setText(_("Cochez d'abord l'accord de la personne (ou c'est vous)."))
        return None
    dlg._lacher_son()
    if morceau is None and not getattr(dlg, "_test_chanter", None):
        morceau = ouvrir_fichier(dlg, _("Le morceau que cette voix doit chanter"), _("Sons") + SONS, "musique", dlg.params)
        if not morceau:
            return None
    e = dlg.courante
    d = DialogueChanter(dlg, dlg.params, morceau)
    d.choisir_voix_biblio(e)
    if getattr(dlg, "_test_chanter", None):
        return dlg._test_chanter(d)
    d.exec()
    return d
