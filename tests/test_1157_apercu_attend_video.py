"""1.4.40 (Philippe, 02/12 22h12 : « si je lis la séquence en mp4 tout va bien ; dans PhilCut il semble manquer le début »).
Le fichier du plan 1 (Seedance, 121 images, 5,04 s, sans son) et sa copie légère sont identiques image par image : c'est
l'aperçu qui partait sans attendre que la vidéo démarre ; la voix et l'horloge prenaient de l'avance."""
import time
import unittest

import commun  # noqa: F401
from app import apercu as AP


class TestAttendreVideo(unittest.TestCase):
    def test_regle(self):
        self.assertTrue(AP.video_pas_prete("arret", "chargement", 0.1), "le plan charge : on attend")
        self.assertTrue(AP.video_pas_prete("lecture", "tampon", 0.4), "lecture demandée mais pas encore d'image")
        self.assertFalse(AP.video_pas_prete("lecture", "pret", 0.2), "l'image défile : on repart")
        self.assertFalse(AP.video_pas_prete("arret", "chargement", 3.5), "jamais figé plus de 3 s")

    def _fabrique(self):
        from PySide6.QtMultimedia import QMediaPlayer

        class Lecteur:
            def __init__(self):
                self.etat, self.statut, self.pauses = QMediaPlayer.StoppedState, QMediaPlayer.LoadingMedia, 0

            def playbackState(self):
                return self.etat

            def mediaStatus(self):
                return self.statut

            def pause(self):
                self.pauses += 1

        class Faux:
            _attendre_video = AP.Apercu._attendre_video

            def __init__(self):
                self.en_lecture, self.sans_video, self.t = True, False, 0.0
                self.lecteur, self.son_voix = Lecteur(), Lecteur()
                self.sons = {"voix": {"lecteur": self.son_voix}}
                self._attente = time.monotonic()
                self._t_depart = (time.monotonic() - 0.8, 0.0)
                self.places = 0
                self.clip = {"id": "c1", "media": "m1"}

            def _media_de(self, c):
                return {"genre": "video"}

            def _placer_audio(self):
                self.places += 1
        return Faux()

    def test_apercu_retient_horloge_et_sons(self):
        from PySide6.QtMultimedia import QMediaPlayer
        a = self._fabrique()
        self.assertTrue(a._attendre_video())
        self.assertLess(time.monotonic() - a._t_depart[0], 0.05, "l'horloge repart de maintenant : rien n'est sauté")
        self.assertEqual(a._t_depart[1], 0.0)
        self.assertEqual(a.son_voix.pauses, 1, "la voix attend l'image")
        a.lecteur.etat, a.lecteur.statut = QMediaPlayer.PlayingState, QMediaPlayer.BufferedMedia
        self.assertFalse(a._attendre_video())
        self.assertEqual(a.places, 1, "la voix repart avec l'image")
        self.assertIsNone(a._attente)

    def test_le_son_qui_charge_retient_aussi(self):
        """1.4.42 (23h56 : « le son a une latence à la première lecture, si je relance c'est OK »)."""
        from PySide6.QtMultimedia import QMediaPlayer
        a = self._faux()
        a.lecteur.etat, a.lecteur.statut = QMediaPlayer.PlayingState, QMediaPlayer.BufferedMedia
        a.son_voix.statut = QMediaPlayer.LoadingMedia
        a.sons["voix"]["clip"] = {"id": "v"}
        self.assertTrue(a._attendre_video(), "la voix n'est pas chargée : l'image attend la voix")
        a.son_voix.statut = QMediaPlayer.LoadedMedia
        self.assertFalse(a._attendre_video())

    def _faux(self):
        return self._fabrique()


if __name__ == "__main__":
    unittest.main()
