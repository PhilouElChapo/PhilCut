"""1.4.114 (Philippe, 13/12 01h25) : « Sonoriser le film d'après les images » (musique, ambiance, bruitages) ; mes styles « à la
manière de » créés, modifiés, retirés ; le modèle de musique de ce poste choisi dans la Fabrique ; la musique de fond mêlée dans
le fichier d'une animation gardée."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import ambiance as A, bruitages as BR, moteur, styles_ia as S


class Sonoriser(unittest.TestCase):
    def test_ambiance_musicale_d_apres_les_fonds(self):
        self.assertEqual(A.musique_pour([]), "cinema")
        sc = [{"fond": "mer", "debut": 0, "fin": 10}, {"fond": "ville", "debut": 10, "fin": 14}]
        self.assertEqual(A.musique_pour(sc), "calme")

    def test_fenetre_pose_aussi_la_musique(self):
        from app.fenetre import Fenetre
        from app.dialogues_ambiance import DialogueAmbiance
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        d = DialogueAmbiance(ed, sonoriser=True)
        self.assertTrue(d.avec_musique.isChecked())
        self.assertIn("Sonoriser", d.windowTitle())
        vu = []
        with mock.patch.object(type(ed), "musique_auto", lambda s, amb=None: vu.append(amb)):
            d.poser()                                      # pas de plan : seulement la musique
        self.assertEqual(vu, [d.ambiance_musique.currentData()])
        self.assertFalse(DialogueAmbiance(ed).avec_musique.isChecked())

    def test_menu(self):
        src = open(os.path.join(os.path.dirname(__file__), "..", "app", "fenetre.py"), encoding="utf-8").read()
        self.assertIn("ed.ambiance(sonoriser=True)", src)


class MesStyles(unittest.TestCase):
    def test_creer_modifier_retirer(self):
        params = {}
        from app.dialogues_creatif import editer_style
        from PySide6.QtWidgets import QWidget
        w = QWidget()
        w._test_mon_style = ("Valse de Vienne", "Viennese waltz, lush strings, 3/4, elegant")
        self.assertEqual(editer_style(w, params), ("Valse de Vienne", "Viennese waltz, lush strings, 3/4, elegant"))
        e = S.trouver(params, "Valse de Vienne")              # 1.4.115 : rangé dans la bibliothèque
        self.assertEqual(e["genre"], "style_musical")
        r = S.transposer("une musique à la manière de Valse de Vienne", "musique", params)
        self.assertIn("Viennese waltz", r["ajout"])
        S.oublier(params, "Valse de Vienne")
        self.assertIsNone(S.trouver(params, "Valse de Vienne"))

    def test_dans_la_fenetre_des_styles(self):
        from app.dialogues_creatif import choisir_style
        from PySide6.QtWidgets import QWidget
        w = QWidget()
        params = {}
        w._test_mon_style = ("Mon groupe", "garage rock, fuzzy guitars")

        def essai(d):
            d._mon_style()
            items = [d._arbre.topLevelItem(i) for i in range(d._arbre.topLevelItemCount())]
            self.assertTrue(any(it.text(0) == "Mon groupe" for it in items))
        w._test_style = essai
        choisir_style(w, params, "musique")
        self.assertEqual(S.description_biblio(S.trouver(params, "Mon groupe")), "garage rock, fuzzy guitars")
        S.oublier(params, "Mon groupe")


class ModeleMusique(unittest.TestCase):
    def test_choix_garde(self):
        from app import packs_ia as P
        from app.dialogues_musique_ia import DialogueFabriqueMusique
        with mock.patch.object(P, "installes", lambda g=None: ["musique_rapide", "musique_qualite"] if g == "musique" else []), \
                mock.patch.object(P, "installe", lambda c: True):
            d = DialogueFabriqueMusique(None, {})
            self.assertEqual(d.modele_local.count(), 2)
            self.assertEqual(d.modele_local.itemData(0), "musique_qualite")       # la qualité en tête
            d.modele_local.setCurrentIndex(d.modele_local.findData("musique_rapide"))
            self.assertEqual(d.params["ia_locale_modeles"]["musique"], "musique_rapide")
            self.assertEqual(P.modele_actif("musique", d.params), "musique_rapide")
            d.close()


class MusiqueDansLeFichier(unittest.TestCase):
    def test_melange(self):
        d = tempfile.mkdtemp()
        v = commun.video_test(d, "a.mp4", duree=3, son=False)
        m = commun.musique_test(d, "m.mp3", duree=10)
        s = BR.melanger(v, [], os.path.join(d, "a_son.mp4"), musique=m)
        f = moteur.sonder(s)
        self.assertTrue(f["audio"])
        self.assertAlmostEqual(float(f["duree"]), 3.0, delta=0.2)

    def test_resultat(self):
        from app.fenetre import Fenetre
        from app.dialogues_motion import ResultatAnimation
        from app import motion_libre as ML
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        d = tempfile.mkdtemp()
        v = commun.video_test(d, "b.mp4", duree=2, son=False)
        r = ResultatAnimation(ed, v, ML.fiche("x"))
        r.choisir_musique(commun.musique_test(d, "m.mp3", duree=5))
        self.assertTrue(r.avec_musique.isChecked())
        m = r.garder()
        self.assertTrue(m["chemin"].endswith("b_son.mp4"))
        self.assertTrue(moteur.sonder(m["chemin"])["audio"])


if __name__ == "__main__":
    unittest.main()
