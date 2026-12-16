"""1.4.136 (Philippe, 14/12 22h43-44) : « Arrêter » pendant une écoute dans la bibliothèque ; écouter un style musical (ses
morceaux, et un essai joué par l'IA musique de ce poste) et un modèle de musique ; ce qui distingue modèle et style."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import bibliotheque_creations as B


class Bibliotheque(unittest.TestCase):
    def setUp(self):
        from app.fenetre import Fenetre
        from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
        self.d0 = tempfile.mkdtemp()
        self.params = {}
        self.morceau = commun.musique_test(self.d0, "ballade.mp3", duree=2)
        self.style = B.garder(self.params, "style_musical", "Essai style 1233", "tempo 87",
                              donnees={"inspiration": {"caption_en": "warm rock ballad", "bpm": 87, "tonalite": "A major"},
                                       "morceaux": [{"fichier": "ballade.mp3", "chemin": self.morceau, "bpm": 176}]})
        self.modele = B.garder(self.params, "modele_musique", "Essai modèle 1233", "",
                               donnees={"fiche": {"phrase": "ballade métal", "instrumental": False, "paroles": "la la", "duree": 120}})
        self.addCleanup(lambda: [B.retirer(self.params, x) for x in (self.style, self.modele)])
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        self.d = DialogueBibliothequeCreations(ed)
        self.lu = []
        self.d._lecteur = mock.Mock(stop=lambda: self.lu.append("stop"), setSource=lambda u: self.lu.append(u.toString()),
                                    play=lambda: self.lu.append("play"))

    def test_arreter(self):
        d = self.d
        self.assertTrue(d.b_arreter.isHidden())
        d.ecouter(self.morceau)
        self.assertFalse(d.b_arreter.isHidden())
        d.arreter_ecoute()
        self.assertTrue(d.b_arreter.isHidden())
        self.assertEqual(self.lu[-1], "stop")

    def test_style_ecouter_et_essai(self):
        from PySide6.QtWidgets import QPushButton
        d = self.d
        d.remplir(self.style["id"])
        b = next(x for x in d.findChildren(QPushButton) if x.text() == "▶ Ecouter")
        if b.menu():
            actions = [a.text() for a in b.menu().actions() if a.text()]
            self.assertTrue(any("Morceau du style" in a for a in actions))
        f = d.fiche_essai(d.courante)
        self.assertEqual((f["duree"], f["tempo"], f["instrumental"], f["utiliser_ia"]), (30.0, 87, True, True))
        self.assertIn("warm rock ballad", f["consigne_ia"])
        crees = []

        def creer(fiche, sortie, params=None, progression=None, arret=None):
            crees.append(fiche)
            open(sortie, "wb").write(open(self.morceau, "rb").read())
            return sortie, {}
        with mock.patch("app.musique_ia.creer", creer):
            d.essai_musique()
            t0 = time.time()
            while "play" not in self.lu and time.time() - t0 < 10:
                app.processEvents()
                time.sleep(0.02)
            self.assertEqual(len(crees), 1)
            self.lu.clear()
            d.essai_musique()                                  # gardé : réécouté sans nouveau calcul
            self.assertEqual((len(crees), self.lu[-1]), (1, "play"))

    def test_modele(self):
        from PySide6.QtWidgets import QLabel, QPushButton
        d = self.d
        d.remplir(self.modele["id"])
        textes = " ".join(x.text() for x in d.findChildren(QLabel))
        self.assertIn("un style musical ne garde que le son", textes)
        self.assertIn("chanté", textes)
        self.assertTrue(any("Ecouter un essai" in x.text() for x in d.findChildren(QPushButton)))
        f = d.fiche_essai(d.courante)
        self.assertEqual((f["duree"], f["phrase"], f["instrumental"]), (30.0, "ballade métal", False))



class EssaiVoix(unittest.TestCase):
    def test_avancement_et_arret(self):
        from app.fenetre import Fenetre
        from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
        d0 = tempfile.mkdtemp()
        params = {}
        e = B.garder(params, "voix", "Essai voix 1233", "", {"voix_seule": commun.musique_test(d0, "v.mp3", duree=2)},
                     {"accord": True})
        self.addCleanup(lambda: B.retirer(params, e))
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        d = DialogueBibliothequeCreations(f.nouveau_projet("16:9"))
        d.remplir(e["id"])
        d._lecteur = mock.Mock()
        vu = {}

        def lire(texte, sortie, params, ref, progression=None, arret=None, **k):
            progression(0.5, "Voix : phrase 1 sur 2")
            t0 = time.time()
            while not arret() and time.time() - t0 < 5:
                time.sleep(0.02)
            vu["arret"] = arret()
            raise RuntimeError("arrêté")
        with mock.patch("app.voix.lire_ma_voix", lire):
            t = d.essai_voix()
            t0 = time.time()
            while "50 %" not in d.etat.text() and time.time() - t0 < 5:
                app.processEvents()
                time.sleep(0.02)
            self.assertIn("phrase 1 sur 2 — 50 %", d.etat.text())        # 1.4.154 : étape, temps écoulé, %
            self.assertFalse(d.b_arreter.isHidden())
            d.arreter_ecoute()
            t.wait(6000)
            app.processEvents()
        self.assertTrue(vu["arret"])
        self.assertTrue(d.b_arreter.isHidden())


if __name__ == "__main__":
    unittest.main()
