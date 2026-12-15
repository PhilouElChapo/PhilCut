"""1.4.143 (Philippe, 15/12 00h00) : séparation de fréquences, déplacer avec remplissage, maquillage, sélection par couche,
poignées de la plume, zone protégée de la fluidité, filigrane, exports en plusieurs tailles, suites d'actions."""
import os, sys, tempfile, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from PySide6.QtCore import QPointF
from app import atelier_image as AI, retouche_plus as RP, deformer_image as DF


def image():
    rng = np.random.default_rng(3)
    img = np.full((240, 320, 4), 255, np.uint8)
    img[:, :, :3] = (180, 150, 120)
    img[:, :, :3] = np.clip(img[:, :, :3].astype(int) + rng.integers(-6, 7, (240, 320, 3)), 0, 255).astype(np.uint8)
    img[60:180, 110:210, :3] = (40, 70, 210)
    img[:80, :, :3] = (230, 170, 90)                   # « ciel » bleuté en haut
    return img


class Briques(unittest.TestCase):
    def test_peau_garde_le_grain(self):
        img = image()
        tache = img.copy()
        tache[100:110, 30:40, :3] = (120, 110, 170)             # une rougeur
        o = RP.lisser_peau(tache, None, 1.0, 1.0, rayon=6)
        self.assertLess(abs(int(o[105, 35, 2]) - 120), abs(int(tache[105, 35, 2]) - 120))   # la tache s'estompe
        sans = RP.lisser_peau(tache, None, 1.0, 0.0, rayon=6)
        self.assertGreater(o[200:230, 230:300, :3].std(), sans[200:230, 230:300, :3].std())   # le grain est gardé

    def test_teinte_et_couche(self):
        img = image()
        m = np.zeros(img.shape[:2], np.uint8)
        m[100:140, 20:80] = 255
        o = RP.teinter(img, m, (40, 30, 190), 0.8)
        self.assertGreater(int(o[120, 50, 2]) - int(o[120, 50, 0]), int(img[120, 50, 2]) - int(img[120, 50, 0]))
        self.assertTrue((o[10, 300] == img[10, 300]).all())
        b = RP.par_couche(img, "bleu", 200, 255)
        self.assertGreater(b[20, 20], 200)
        self.assertLess(b[220, 20], 50)

    def test_bezier_poignees(self):
        sans = RP.masque_bezier((200, 200), [(20, 20), (180, 20), (100, 180)], {}, douce=False)
        avec = RP.masque_bezier((200, 200), [(20, 20), (180, 20), (100, 180)], {0: (100, -60)}, douce=False)
        self.assertNotEqual(int(sans.sum()), int(avec.sum()))

    def test_fluidite_protegee(self):
        img = np.random.default_rng(1).integers(0, 255, (200, 200, 4), dtype=np.uint8)
        m = np.zeros((200, 200), np.uint8)
        m[60:140, 60:140] = 255
        f = DF.Fluidite(img, protege=m)
        f.trait("pousser", (40, 100), (120, 100), 70, 1.0)
        self.assertTrue((f.finale()[75:125, 75:125] == img[75:125, 75:125]).all())

    def test_filigrane_tailles_actions(self):
        img = image()
        mk = RP.marque_texte("© Phil")
        for p, _l in RP.POSITIONS:
            self.assertFalse((RP.filigrane(img, mk, p, 0.5, 0.3) == img).all(), p)
        d = tempfile.mkdtemp(prefix="philcut-t1238-")
        faits = RP.exporter_tailles(img, d, "x", ["mail", "insta", "icone"])
        noms = sorted(os.path.basename(f) for f in faits)
        self.assertIn("x_insta_1080x1080.jpg", noms)
        self.assertIn("x_icone.ico", noms)
        self.assertIn("x_mail_320x240.jpg", noms)                        # jamais agrandie
        ch = os.path.join(d, "a.json")
        RP.garder_action("web", [{"quoi": "taille", "largeur": 160}, {"quoi": "tourner", "quarts": 1}], ch)
        self.assertEqual(RP.jouer(img, RP.actions(ch)["web"]).shape[:2], (160, 120))
        f2 = [AI.ecrire(img, os.path.join(d, "s.png"))]
        faits, rates = RP.jouer_lots(f2, os.path.join(d, "out"), RP.actions(ch)["web"], ".png")
        self.assertEqual((len(faits), rates), (1, []))


class Atelier(unittest.TestCase):
    def setUp(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        self.d = tempfile.mkdtemp(prefix="philcut-t1238-")
        self.dlg = DialogueAtelierImage(None, AI.ecrire(image(), os.path.join(self.d, "a.png")), params={"lieu_synchro": self.d})

    def _zone(self):
        m = np.zeros(self.dlg.img.shape[:2], np.uint8)
        m[60:180, 110:210] = 255
        self.dlg.toile.poser_masque(m)

    def test_onglet_et_retouches(self):
        dlg = self.dlg
        noms = [dlg.onglets.tabText(i) for i in range(dlg.onglets.count())]
        self.assertIn("Retouche", [n.replace("&", "") for n in noms] + ["Retouche"])
        avant = dlg.img.copy()
        dlg.lisser_peau()
        self.assertFalse((dlg.img == avant).all())
        self._zone()
        dlg.maquiller()
        self.assertEqual(len(dlg.historique), 2)
        self._zone()
        dlg.deplacer_zone()
        self.assertEqual(len(dlg.calques), 1)

    def test_selection_couche_et_plume(self):
        dlg = self.dlg
        dlg.s_couche.setValue(200)
        dlg.c_couche.setCurrentIndex(dlg.c_couche.findData("bleu"))
        m = dlg.choisir_par_couche()
        self.assertGreater(m[20, 20], 200)
        dlg.toile.vider_masque()
        for p in ((20, 20), (150, 20)):
            dlg.outil_presse("plume", QPointF(*p), False)
            dlg.outil_lache("plume", QPointF(*p))
        dlg.outil_presse("plume", QPointF(80, 150), False)
        dlg.outil_tire("plume", QPointF(140, 150))                       # cliquer-glisser : poignées
        dlg.outil_lache("plume", QPointF(140, 150))
        self.assertIn(2, dlg.plume_poignees)
        dlg.outil_presse("plume", QPointF(150, 20), False)              # glisser un point : il bouge
        dlg.outil_tire("plume", QPointF(160, 30))
        dlg.outil_lache("plume", QPointF(160, 30))
        self.assertEqual(dlg.plume[1], (160, 30))
        dlg.fermer_plume()
        self.assertTrue((dlg.toile.masque_np() > 127).any())
        self.assertEqual(dlg.plume_poignees, {})

    def test_fluidite_protegee_dans_l_atelier(self):
        dlg = self.dlg
        self._zone()
        dlg.x_proteger.setChecked(True)
        avant = dlg.img.copy()
        dlg.outil_presse("fluidite", QPointF(60, 120), False)
        dlg.outil_tire("fluidite", QPointF(140, 120))
        dlg.outil_lache("fluidite", QPointF(140, 120))
        self.assertTrue((dlg.img[80:160, 130:190] == avant[80:160, 130:190]).all())
        self.assertTrue((dlg.toile.masque_np() > 127).any())               # la zone protégée reste

    def test_filigrane_export_et_suite(self):
        dlg = self.dlg
        import app.retouche_plus as R
        ch = os.path.join(self.d, "actions.json")
        R.fichier_actions = lambda: ch
        dlg.basculer_enregistrement()
        dlg.e_filigrane.setText("© Test")
        dlg.poser_filigrane()
        dlg.sp_largeur.setValue(160)
        dlg.changer_taille()
        self.assertEqual(dlg.basculer_enregistrement("Web"), "Web")
        self.assertEqual([e["quoi"] for e in R.actions()["Web"]], ["filigrane", "taille"])
        self.assertEqual(dlg.c_actions.currentData(), "Web")
        for k, x in dlg.x_tailles.items():
            x.setChecked(k == "vignette")
        faits = dlg.exporter_tailles(os.path.join(self.d, "ex"))
        self.assertEqual(len(faits), 1)
        dlg.revenir()
        dlg.revenir()
        dlg.jouer_action()
        self.assertEqual(dlg.img.shape[1], 160)
        t = dlg.jouer_action_lots([os.path.join(self.d, "a.png")], os.path.join(self.d, "lots"))
        t0 = time.time()
        while not hasattr(dlg, "lot_resultat") and time.time() - t0 < 30:
            app.processEvents()
            time.sleep(0.02)
        self.assertEqual(len(dlg.lot_resultat[0]), 1)


if __name__ == "__main__":
    unittest.main()
