"""1.4.152 (Philippe, 16/12 : « prévoir l'enregistrement par caméra ordi ») — se filmer avec la caméra de l'ordinateur pour
les reels (présentateur dans la vieille télévision, reel face caméra) : image en direct, micro avec vumètre, amélioration
de la voix appliquée au son de la vidéo (l'image n'est pas réencodée), revoir la prise avant de la garder."""
import os

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
                               QProgressBar, QPushButton, QVBoxLayout)

from .langue import _


def cameras():
    """Caméras du poste et celle par défaut."""
    try:
        from PySide6.QtMultimedia import QMediaDevices
        return list(QMediaDevices.videoInputs()), QMediaDevices.defaultVideoInput()
    except Exception:       # noqa: BLE001
        return [], None


def meilleur_format(camera_device, maxi=1080):
    """Le format vidéo le plus grand jusqu'à 1080 lignes, à 30 images/s ou plus si possible."""
    try:
        formats = list(camera_device.videoFormats())
    except Exception:       # noqa: BLE001
        return None
    bons = [f for f in formats if f.resolution().height() <= maxi]
    if not bons:
        return None
    return max(bons, key=lambda f: (f.resolution().height(), min(30.0, f.maxFrameRate()), f.resolution().width()))


def ameliorer_video(entree, effets, sortie, lancer=None, progression=None, arret=None):
    """Le son de la vidéo passé par les mêmes filtres de voix qu'à l'export ; l'image est copiée telle quelle."""
    from . import moteur
    from .export import filtres_voix
    chaine = filtres_voix({"effets_audio": list(effets or [])})
    args = ["-y", "-v", "error", "-i", entree, "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy"]
    if chaine:
        args += ["-af", ",".join(chaine)]
    args += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", sortie]
    if lancer is not None:
        lancer(args)
    else:
        duree = float((moteur.sonder(entree) or {}).get("duree") or 0) or None
        moteur.lancer(args, progression=progression, duree=duree, arret=arret or (lambda: False))
    return sortie


def nouveau_nom(params):
    from . import voix as V
    base = os.path.splitext(V.nouveau_nom(params, "camera"))[0]
    return base + ".mp4"


class DialogueCamera(QDialog):
    """Se filmer : caméra et micro choisis, image en direct, « ● Enregistrer » / « ■ Arrêter », revoir, garder."""

    def __init__(self, parent, params, titre=None):
        super().__init__(parent)
        self.setWindowTitle(titre or _("Se filmer avec la caméra de l'ordinateur"))
        self.params = params
        self.chemin = None            # prise brute
        self.effets = []
        self.session = self.camera = self.entree = self.enregistreur = self.lecteur = None
        self._t0 = 0.0
        lay = QVBoxLayout(self)
        from PySide6.QtMultimediaWidgets import QVideoWidget
        self.image = QVideoWidget()
        self.image.setMinimumSize(480, 270)
        lay.addWidget(self.image, 1)
        f = QFormLayout()
        self.c_camera = QComboBox()
        self._cameras, defaut = cameras()
        for c in self._cameras:
            self.c_camera.addItem(c.description())
            if defaut is not None and c.id() == defaut.id():
                self.c_camera.setCurrentIndex(self.c_camera.count() - 1)
        if not self._cameras:
            self.c_camera.addItem(_("Aucune caméra trouvée"))
            self.c_camera.setEnabled(False)
        f.addRow(_("Caméra"), self.c_camera)
        from .dialogues_voix import micros
        self.c_micro = QComboBox()
        self._micros, dm = micros()
        for a in self._micros:
            self.c_micro.addItem(a.description())
            if dm is not None and a.id() == dm.id():
                self.c_micro.setCurrentIndex(self.c_micro.count() - 1)
        if not self._micros:
            self.c_micro.addItem(_("Aucun micro trouvé"))
            self.c_micro.setEnabled(False)
        f.addRow(_("Micro"), self.c_micro)
        from .export import NARRATION
        self.c_amelioration = QComboBox()
        for eid, lib in NARRATION:
            self.c_amelioration.addItem(_(lib), eid)
        self.c_amelioration.setCurrentIndex(1)
        self.c_amelioration.setToolTip(_("Traitement de la voix appliqué au son de la vidéo (débruitage, « s » adoucis, niveau) ; "
                                         "l'image ne change pas et la prise brute est gardée."))
        f.addRow(_("Amélioration de la voix"), self.c_amelioration)
        lay.addLayout(f)
        h = QHBoxLayout()
        self.b_rec = QPushButton(_("● Enregistrer"))
        self.b_rec.setEnabled(bool(self._cameras))
        self.b_rec.clicked.connect(self.basculer)
        h.addWidget(self.b_rec)
        self.b_revoir = QPushButton(_("▶ Revoir la prise"))
        self.b_revoir.setEnabled(False)
        self.b_revoir.clicked.connect(self.revoir)
        h.addWidget(self.b_revoir)
        self.temps = QLabel("0:00.0")
        h.addWidget(self.temps)
        h.addStretch(1)
        lay.addLayout(h)
        self.info = QLabel(_("Regardez la caméra, à hauteur des yeux ; lumière face à vous (fenêtre ou lampe), pas dans le dos. "
                             "Gardez un peu d'espace au-dessus de la tête."))
        self.info.setWordWrap(True)
        lay.addWidget(self.info)
        self.bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.bb.button(QDialogButtonBox.Ok).setText(_("Utiliser cette prise"))
        self.bb.button(QDialogButtonBox.Ok).setEnabled(False)
        self.bb.accepted.connect(self.accepter)
        self.bb.rejected.connect(self.reject)
        lay.addWidget(self.bb)
        self.minuteur = QTimer(self)
        self.minuteur.timeout.connect(self._tic)
        self.c_camera.currentIndexChanged.connect(lambda i: self.allumer())
        self.c_micro.currentIndexChanged.connect(lambda i: self.allumer())
        self.resize(760, 640)
        QTimer.singleShot(0, self.allumer)

    # ---------------------------------------------------------------- caméra en direct
    def allumer(self):
        """L'image de la caméra en direct (et le micro branché), sans enregistrer."""
        self._eteindre()
        if not self._cameras:
            return
        try:
            from PySide6.QtMultimedia import QAudioInput, QCamera, QMediaCaptureSession
            dev = self._cameras[self.c_camera.currentIndex()]
            self.camera = QCamera(dev, self)
            fmt = meilleur_format(dev)
            if fmt is not None:
                self.camera.setCameraFormat(fmt)
            self.camera.errorOccurred.connect(lambda _e, msg: self.info.setText(_("Caméra : {m}", m=msg)))
            self.session = QMediaCaptureSession(self)
            self.session.setCamera(self.camera)
            if self._micros:
                self.entree = QAudioInput(self._micros[self.c_micro.currentIndex()], self)
                self.session.setAudioInput(self.entree)
            self.session.setVideoOutput(self.image)
            self.camera.start()
        except Exception as e:       # noqa: BLE001
            self.info.setText(_("Caméra : {m}", m=str(e)[:160]))

    def _eteindre(self):
        if self.camera is not None:
            try:
                self.camera.stop()
            except Exception:       # noqa: BLE001
                pass
        self.camera = self.session = self.entree = None

    # ---------------------------------------------------------------- enregistrement
    def basculer(self):
        if self.enregistreur is not None and self.enregistreur.recorderState() != self.enregistreur.RecorderState.StoppedState:
            self.arreter()
        else:
            self.demarrer()

    def demarrer(self):
        import time
        from PySide6.QtMultimedia import QMediaFormat, QMediaRecorder
        if self.lecteur is not None:
            self.lecteur.stop()
            if self.session is not None:
                self.session.setVideoOutput(self.image)
        if self.session is None:
            self.allumer()
        if self.session is None:
            return
        self.chemin = nouveau_nom(self.params)
        self.enregistreur = QMediaRecorder(self)
        self.session.setRecorder(self.enregistreur)
        fmt = QMediaFormat()
        fmt.setFileFormat(QMediaFormat.FileFormat.MPEG4)
        fmt.setVideoCodec(QMediaFormat.VideoCodec.H264)
        fmt.setAudioCodec(QMediaFormat.AudioCodec.AAC)
        self.enregistreur.setMediaFormat(fmt)
        self.enregistreur.setQuality(QMediaRecorder.Quality.VeryHighQuality)
        self.enregistreur.setAudioSampleRate(48000)
        self.enregistreur.setOutputLocation(QUrl.fromLocalFile(self.chemin))
        self.enregistreur.errorOccurred.connect(lambda _e, msg: self.info.setText(_("Enregistrement : {m}", m=msg)))
        self.enregistreur.record()
        self._t0 = time.monotonic()
        self.minuteur.start(100)
        self.b_rec.setText(_("■ Arrêter"))
        self.b_revoir.setEnabled(False)
        self.bb.button(QDialogButtonBox.Ok).setEnabled(False)
        self.c_camera.setEnabled(False)
        self.c_micro.setEnabled(False)

    def arreter(self):
        self.enregistreur.stop()
        self.minuteur.stop()
        self.b_rec.setText(_("● Recommencer"))
        self.c_camera.setEnabled(bool(self._cameras))
        self.c_micro.setEnabled(bool(self._micros))
        self.info.setText(_("Arrêt de l'enregistrement : écriture du fichier…"))
        self._attente = {"n": 0, "taille": -1}
        QTimer.singleShot(300, self._attendre_fichier)       # Qt finit d'écrire le fichier après l'arrêt (1.4.155)

    def _attendre_fichier(self):
        a = self._attente
        a["n"] += 1
        try:
            u = self.enregistreur.actualLocation().toLocalFile()
            if u and os.path.exists(u):
                self.chemin = u
        except Exception:       # noqa: BLE001
            pass
        arrete = self.enregistreur.recorderState() == self.enregistreur.RecorderState.StoppedState
        taille = os.path.getsize(self.chemin) if self.chemin and os.path.exists(self.chemin) else -1
        stable = taille > 20000 and taille == a["taille"]
        a["taille"] = taille
        if (arrete and stable) or a["n"] >= 60:
            self._fichier_pret()
            return
        self.info.setText(_("Arrêt de l'enregistrement : écriture du fichier ({k} Ko)…", k=max(0, taille) // 1024))
        QTimer.singleShot(300, self._attendre_fichier)

    def _fichier_pret(self):
        ok = bool(self.chemin) and os.path.exists(self.chemin) and os.path.getsize(self.chemin) > 20000
        self.bb.button(QDialogButtonBox.Ok).setEnabled(ok)
        self.b_revoir.setEnabled(ok)
        self.info.setText(_("Prise enregistrée : « ▶ Revoir la prise », puis « Utiliser cette prise » ou « ● Recommencer ».") if ok
                          else _("Rien n'a été enregistré : vérifiez la caméra et le micro (et leur autorisation dans Windows : "
                                 "Paramètres › Confidentialité › Caméra / Microphone)."))

    def _tic(self):
        import time
        m, s = divmod(time.monotonic() - self._t0, 60)
        self.temps.setText(f"{int(m)}:{s:04.1f}")

    def revoir(self):
        """La prise rejouée dans la même image (la caméra reprend au prochain enregistrement)."""
        from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        if not (self.chemin and os.path.exists(self.chemin)):
            return
        if self.session is not None:
            self.session.setVideoOutput(None)
        if self.lecteur is None:
            self.lecteur = QMediaPlayer(self)
            self._sortie = QAudioOutput(self)
            self.lecteur.setAudioOutput(self._sortie)
        self.lecteur.setVideoOutput(self.image)
        self.lecteur.setSource(QUrl.fromLocalFile(self.chemin))
        self.lecteur.play()

    def accepter(self):
        eid = self.c_amelioration.currentData()
        self.effets = [eid] if eid else []
        self._fermer()
        self.accept()

    def _fermer(self):
        if self.lecteur is not None:
            self.lecteur.stop()
        if self.enregistreur is not None and self.enregistreur.recorderState() != self.enregistreur.RecorderState.StoppedState:
            self.enregistreur.stop()
        self.minuteur.stop()
        self._eteindre()

    def reject(self):
        self._fermer()
        super().reject()


def prise_pour_reel(parent, chemin, effets, quand_pret, etat=None):
    """La prise de la caméra, avec la voix améliorée si demandé (en arrière-plan) ; quand_pret(chemin) à la fin."""
    if not effets:
        quand_pret(chemin)
        return None
    from .taches import Tache, texte_erreur
    sortie = os.path.splitext(chemin)[0] + "_reel.mp4"
    t = Tache(lambda tache: ameliorer_video(chemin, effets, sortie, progression=tache.avancer, arret=lambda: tache.arret),
              _("Amélioration de la voix"))

    def fini(r, e):
        if e is not None:
            if etat is not None:
                etat(_("Amélioration impossible, prise brute gardée : {e}", e=texte_erreur(e)))
            quand_pret(chemin)
        else:
            quand_pret(r)
    if etat is not None:
        t.progression.connect(lambda f, x="": etat(_("Amélioration de la voix") + f" — {int(f * 100)} %"), Qt.QueuedConnection)
    t.fini.connect(fini, Qt.QueuedConnection)
    t.start()
    parent._tache_camera = t
    return t
