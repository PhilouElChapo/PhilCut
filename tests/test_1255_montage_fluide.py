"""1.4.168 : raccord entre deux plans préparé pour la lecture, export de la sélection, transition « Flou », veille de la
lecture avec effets, découpage en plans précis."""
import os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import assistant_creation as A, effets as E, export, moteur, preparation as PR
from app.projet import Projet, fin_clip


class MontageFluide(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1255-")
        self.v = os.path.join(self.d, "v.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:d=3:r=25", "-f", "lavfi", "-i",
                       "sine=f=440:d=3", "-pix_fmt", "yuv420p", "-shortest", self.v])

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def _projet(self, n=3):
        p = Projet("16:9")
        m = p.ajouter_media(self.v, moteur.sonder(self.v))
        clips = [p.ajouter_clip(m["id"], "video", 3.0 * k) for k in range(n)]
        return p, clips

    def test_raccord_prepare(self):
        p, _c = self._projet(2)
        self.assertTrue(PR.a_preparer(p, 0.0, 4.0))            # le raccord à 3 s est dans la tranche
        self.assertFalse(PR.a_preparer(p, 4.0, 6.0))           # pas de raccord, pas d'effet : lecture directe
        p1, _c = self._projet(1)
        self.assertFalse(PR.a_preparer(p1, 0.0, 3.0))

    def test_export_de_la_selection(self):
        p, clips = self._projet(3)
        p.d["sous_titres"] = [[0.5, 1.0, "a"], [3.5, 4.0, "b"], [7.0, 8.0, "c"]]
        s = export.selection(p, [clips[1]["id"]])
        self.assertEqual(len(s.clips), 1)
        self.assertAlmostEqual(s.clips[0]["debut"], 0.0)
        self.assertAlmostEqual(s.duree(), 3.0, places=1)
        self.assertEqual([x[2] for x in s.d["sous_titres"]], ["b"])
        self.assertAlmostEqual(s.d["sous_titres"][0][0], 0.5)
        self.assertEqual(len(p.clips), 3)                      # le projet n'est pas touché
        self.assertIsNone(export.selection(p, []))
        s2 = export.selection(p, [clips[1]["id"], clips[2]["id"]])
        self.assertAlmostEqual(max(fin_clip(c) for c in s2.clips), 6.0, places=1)
        sortie = os.path.join(self.d, "sel.mp4")
        ex = export.Exportateur(s, sortie, "whatsapp", qualite="allegee", encodeur="libx264", params={})
        try:
            ex.lancer()
        finally:
            ex.nettoyer()
        self.assertAlmostEqual(moteur.sonder(sortie)["duree"], 3.0, delta=0.3)

    def test_transition_flou(self):
        self.assertIn("t_flou", E.CATALOGUE)
        self.assertEqual(E.fusion({"id": "t_flou", "params": {"duree": 0.9}})[0], "fade")
        p, clips = self._projet(2)
        clips[1]["transition"] = {"id": "t_flou", "params": {"duree": 0.9}, "actif": True}
        sortie = os.path.join(self.d, "flou.mp4")
        ex = export.Exportateur(p, sortie, "whatsapp", qualite="allegee", encodeur="libx264", params={})
        try:
            ex.lancer()
            self.assertTrue(any("gblur" in f and "blend" in f for f in ex.filtres))
        finally:
            ex.nettoyer()
        self.assertAlmostEqual(moteur.sonder(sortie)["duree"], 6.0, delta=0.4)

    def test_etat_du_montage_suit_le_contenu(self):
        """1.4.170 : une retouche change la clef des passages rendus même quand la pile d'annulation est pleine (50)."""
        from types import SimpleNamespace
        from app.apercu import Apercu
        p, clips = self._projet(1)
        p._pile = [{}] * 50
        fake = SimpleNamespace(projet=p)
        a = Apercu._etat_projet(fake)
        fake._empreinte_memo = None
        clips[0]["effets"] = [{"id": "noir_blanc", "params": {}}]
        p.clips[0]["effets"] = clips[0]["effets"]
        b = Apercu._etat_projet(fake)
        self.assertNotEqual(a, b)
        fake._empreinte_memo = None
        self.assertEqual(Apercu._etat_projet(fake), b)

    def test_decoupage_precis(self):
        self.assertIn("PLANS PRECIS", A.CONSIGNE_ANALYSE)
        self.assertIn("hors champ", A.CONSIGNE_ANALYSE)


if __name__ == "__main__":
    unittest.main()
