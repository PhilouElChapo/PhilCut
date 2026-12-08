"""1.4.63 (Philippe, 08/12) : table de mixage : une tranche par piste (volume, gauche / droite, vu-mètre, muet, solo,
effets de piste) et une tranche générale (volume, limiteur, norme YouTube) ; volet sous l'aperçu, détachable."""
import os
import tempfile
import unittest

import commun
commun.application()
from app import mixage as MX, moteur, atelier_son as S
from app.projet import Projet


class TestMixage(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.p = Projet()
        v = commun.video_test(self.d, "a.mp4", duree=3)
        m = self.p.ajouter_media(v, moteur.sonder(v))
        self.p.ajouter_clip(m["id"], "video", 0, 0, 3)
        s = commun.musique_test(self.d, "m.mp3", duree=3)
        ms = self.p.ajouter_media(s, moteur.sonder(s))
        self.p.ajouter_clip(ms["id"], "audio", 0, 0, 3)
        self.p.d["son_tel_quel"] = True          # sans normalisation : on mesure vraiment le volume

    def _export(self, nom):
        from app.export import Exportateur
        f = os.path.join(self.d, nom)
        Exportateur(self.p, f, "whatsapp", qualite="allegee", encodeur="libx264", params={}).lancer()
        return f

    def test_rien_de_regle_rien_ne_change(self):
        self.assertEqual(MX.filtres_piste(self.p, "audio"), "")
        self.assertEqual(MX.filtres_general(self.p), ([], False))

    def test_volume_de_piste(self):
        a = S.mesurer_crete(self._export("sortie_a.mp4"))
        MX.regler(self.p, "audio", volume_db=-20.0)
        MX.regler(self.p, "video", volume_db=-20.0)
        b = S.mesurer_crete(self._export("sortie_b.mp4"))
        self.assertLess(b, a - 10)

    def test_effets_de_piste_et_general(self):
        MX.regler(self.p, "audio", pan=-0.8, egaliseur=[6, 0, -3, 0, 2], compresseur={"seuil": -24, "ratio": 4}, debruiter=8)
        MX.regler(self.p, "general", volume_db=-3.0, limiteur=True, norme_youtube=True)
        self.assertIn("equalizer", MX.filtres_piste(self.p, "audio"))
        f = self._export("sortie_c.mp4")
        self.assertAlmostEqual(float(moteur.sonder(f)["duree"]), 3.0, delta=0.15)

    def test_vu_metre(self):
        m = self.p.media(self.p.clips_piste("audio")[0]["media"])
        self.assertTrue(MX.niveaux_media(m["chemin"]))
        self.assertGreater(MX.niveau_piste(self.p, "audio", 1.0), -40)
        self.p.basculer_piste("audio", "muette")
        self.assertEqual(MX.niveau_piste(self.p, "audio", 1.0), -60.0)
        self.assertGreater(MX.niveau_general([-6.0, -6.0]), -6.0)


class TestTable(unittest.TestCase):
    def test_tranches_et_detacher(self):
        from app.config import Parametres
        pa = Parametres()
        pa.update(bienvenue_vue=True, maj_auto=False, synchro=False)
        pa.enregistrer()
        from app.fenetre import Fenetre
        f = Fenetre()
        f.resize(1400, 860)
        f.show()
        ed = f.nouveau_projet("16:9")
        ed.montrer_mixage(True)
        t = ed.mixage
        self.assertEqual(len(t.tranches), len(ed.projet.toutes_pistes()))
        tr = t.tranches[0]
        tr.vol.setValue(-60)
        self.assertAlmostEqual(MX.reglages(ed.projet, tr.piste)["volume_db"], -6.0)
        tr.b_s.setChecked(True)
        self.assertTrue(ed.projet.piste_solo(tr.piste))
        t.detacher()
        self.assertTrue(t.isWindow())
        t.close()
        self.assertFalse(t.isWindow(), "fermer la fenêtre la remet sous l'aperçu")
        ed.montrer_mixage(False)
        self.assertFalse(t.isVisible())
        ed.projet.modifie = False
        f.close()



class TestAplatir(unittest.TestCase):
    def test_aplatir_un_plan(self):
        from app import transfo as TF
        d = tempfile.mkdtemp()
        p = Projet()
        v = commun.video_test(d, "a.mp4", duree=4)
        m = p.ajouter_media(v, moteur.sonder(v))
        c = p.ajouter_clip(m["id"], "video", 0, 1.0, 3.0)
        c["effets"] = [{"id": "noir_blanc", "params": {}}]
        c["incrust"] = {"rotation": 10}
        sortie, duree = TF.aplatir(p, c, os.path.join(d, "aplati.mp4"))
        self.assertAlmostEqual(float(moteur.sonder(sortie)["duree"]), 2.0, delta=0.1)
        nm = p.ajouter_media(sortie, moteur.sonder(sortie))
        TF.remplacer_par_aplati(p, c, nm)
        self.assertEqual((c["media"], c["src_debut"], c["effets"]), (nm["id"], 0.0, []))
        self.assertNotIn("incrust", c, "la transformation est dans le fichier")


if __name__ == "__main__":
    unittest.main()
