"""1.4.104 (Philippe, 11/12 23h03, animation Phimax) : progression réelle du plan 3D (file d'attente fal), appels IA dans le
journal des échanges, « Améliorer par l'IA » de la description, vignettes des images et des personnages déjà mis, Gemini
Omni proposé pour le plan 3D (d'après les images et le déroulé, sans le brouillon : retouche vidéo fermée en Europe)."""
import copy, os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import generateurs_video as GV, journal as J, motion_pro as MP


def png(d, nom, couleur="gray"):
    from PySide6.QtGui import QImage, QColor
    ch = os.path.join(d, nom)
    q = QImage(80, 120, QImage.Format_RGB32)
    q.fill(QColor(couleur))
    q.save(ch)
    return ch


class FileAttente(unittest.TestCase):
    def test_position_et_temps(self):
        etats = iter([{"request_id": "r1"}, {"status": "IN_QUEUE", "queue_position": 3}, {"status": "IN_PROGRESS"},
                      {"status": "COMPLETED"}, {"video": {"url": "u"}}])
        vu = []
        with mock.patch.object(GV, "_http", lambda *a, **k: next(etats)), mock.patch.object(GV.time, "sleep", lambda s: None):
            r = GV.demande_fal("k", "p", {}, lambda f, t=None: vu.append(t))
        self.assertEqual(r, {"video": {"url": "u"}})
        textes = [t for t in vu if t]
        self.assertTrue(any("position 3" in t for t in textes), textes)
        self.assertTrue(any("abandon à 25 min" in t for t in textes), textes)


class Journal(unittest.TestCase):
    def test_sources(self):
        self.assertEqual(J.source_ia("https://queue.fal.run/fal-ai/x"), "fal.ai")
        self.assertEqual(J.source_ia("https://generativelanguage.googleapis.com/v1beta/interactions"), "Google")
        self.assertEqual(J.source_ia("https://api.x.ai/v1/videos"), "xAI")
        self.assertIsNone(J.source_ia("https://eapi.pcloud.com/listfolder"))

    def test_appels_notes_sans_clef(self):
        import urllib.request
        notes = []
        ancien = urllib.request.urlopen

        class Rep:
            status = 200

        urllib.request.urlopen = lambda *a, **k: Rep()
        try:
            with mock.patch.object(J, "ecrire", lambda src, t: notes.append((src, t))):
                J.installer_suivi_http()
                J.installer_suivi_http()                                 # une seule enveloppe
                urllib.request.urlopen("https://queue.fal.run/fal-ai/x/requests/1/status?key=SECRET")
                urllib.request.urlopen("https://queue.fal.run/fal-ai/x/requests/1/status?key=SECRET")   # < 1 min : pas noté
                urllib.request.urlopen("https://eapi.pcloud.com/listfolder?access_token=t")              # pas une IA
        finally:
            urllib.request.urlopen = ancien
        self.assertEqual(len(notes), 1, notes)
        self.assertEqual(notes[0][0], "fal.ai")
        self.assertNotIn("SECRET", notes[0][1])
        self.assertIn("← 200", notes[0][1])


class OmniGuide(unittest.TestCase):
    def test_dans_la_liste_et_prix(self):
        ids = [m["id"] for m in GV.guides({"clef_gemini": "g", "clef_fal": "f"})]
        self.assertEqual(ids[:3], ["seedance-guide", "muse-guide", "kling-o3-guide"])     # 1.4.187
        self.assertIn("omni-guide", ids)
        m = GV.guide("omni-guide")
        self.assertEqual(GV.prix_guide(m, 7), 0.7)                     # Omni choisit sa durée : compté sur 10 s
        self.assertEqual(GV.prix_guide(GV.guide("kling-o3-guide"), 7), round(0.224 * 7, 2))

    def test_images_et_deroule_sans_video(self):
        d = tempfile.mkdtemp()
        img = png(d, "piper.png", "orange")
        vu = {}

        def omni(cle, texte, sortie, modele, duree, format_, image, res, prog, arret):
            vu.update(texte=texte, image=image, modele=modele)
            return sortie
        with mock.patch("app.fabrique.generer_omni", omni):
            s = GV.generer_guide({"clef_gemini": "g"}, "omni-guide", os.path.join(d, "brouillon.mp4"), [img],
                                 "@Video1 sets the camera; @Image1 is the plane", os.path.join(d, "o.mp4"), 7)
        self.assertEqual(s, os.path.join(d, "o.mp4"))
        self.assertEqual(vu["image"], [img])
        self.assertNotIn("@Video1", vu["texte"])
        self.assertEqual(vu["modele"], "gemini-omni-1.2-flash")


class DejaPaye(unittest.TestCase):
    """Philippe, 11/12 23h20 : fenêtre fermée après 20 min de fabrication ; la construction suivante reprend sans repayer."""
    def setUp(self):
        from app import motion as M
        import shutil
        self.racine = os.path.join(M.dossier(), "ressources")
        shutil.rmtree(self.racine, ignore_errors=True)
        self.prep = {"images": [{"id": "piper_plane", "en": "plane"}, {"id": "pilote", "en": "pilot"}],
                     "videos": [{"id": "explosion_burst", "duree": 3, "en": "boom"}],
                     "plans3d": [{"id": "plane_exploded", "duree": 7, "en": "exploded", "refs": ["piper_plane"]}],
                     "blocs": [], "complexite": 3}

    def test_dossier_ancien_sans_json(self):
        rep = os.path.join(self.racine, "20261211_225500")
        os.makedirs(rep)
        png(rep, "img_piper_plane.png", "orange")
        commun.video_test(rep, "vid_plane_exploded.mp4", duree=1, son=False)
        t = MP.ressources_payees(self.prep)
        self.assertEqual(list(t["images"]), ["piper_plane"])
        self.assertEqual(t["videos"]["plane_exploded"]["role"], "plan")

    def test_note_et_reprise_et_prix(self):
        rep = os.path.join(self.racine, "20261211_230000")
        os.makedirs(rep)
        v = commun.video_test(rep, "vid_explosion_burst.mp4", duree=1, son=False)
        MP.noter_payee(rep, "videos", "explosion_burst", {"chemin": v, "duree": 3.0}, "avion")
        avant = MP.prix(self.prep, "x", {"clef_higgsfield": "h"}, 0)
        t = MP.ressources_payees(self.prep)
        self.assertIn("explosion_burst", t["videos"])
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        dl = f.nouveau_projet("16:9").animation_libre()
        prep = copy.deepcopy(self.prep)
        dl._proposer_reprise(prep, choix=True)
        self.assertIn("explosion_burst", prep["deja"]["videos"])
        apres = MP.prix(prep, "x", {"clef_higgsfield": "h"}, 0)
        self.assertLess(apres["videos"], avant["videos"] + 1e-9)
        self.assertEqual(apres["videos"], 0.0)


class FenetreMotion(unittest.TestCase):
    def setUp(self):
        from app.fenetre import Fenetre
        self.f = Fenetre()
        self.f.bienvenue = lambda *a, **k: None
        self.ed = self.f.nouveau_projet("16:9")
        self.d = tempfile.mkdtemp()
        from app import bibliotheque_creations as B
        B.garder(self.ed.params, "personnage", "Pilote Maxime", "uniforme", {"planche": png(self.d, "max.png", "blue")})
        self.dl = self.ed.animation_libre()

    def test_vignettes_et_retrait(self):
        dl = self.dl
        dl._test_role = "telle"
        dl._test_fond = False
        dl.ajouter_mon_image(png(self.d, "piper.png", "orange"))
        dl.description.setPlainText("un avion jaune atterrit, puis Pilote Maxime salue")
        dl._montrer_mes_images()
        self.assertEqual(dl.liste_images.count(), 2)
        for i in range(2):
            it = dl.liste_images.item(i)
            self.assertFalse(it.icon().isNull(), it.text())
            from app import grand_apercu as G                                       # 1.4.195 : la bulle, puis la photo en grand
            self.assertTrue(os.path.isfile(it.data(G.ROLE)))
        self.assertIn("Pilote Maxime", dl.liste_images.item(1).text())
        dl.liste_images.setCurrentRow(1)                                 # retirer le personnage : son nom sort du texte
        dl.retirer_mon_image()
        self.assertNotIn("Maxime", dl.description.toPlainText())
        self.assertEqual(dl.liste_images.count(), 1)
        self.assertEqual(len(dl.lire()["mes_images"]), 1)

    def test_ameliorer(self):
        dl = self.dl
        self.assertIn("✨", dl.b_ameliorer.text())
        dl.description.setPlainText("avion qui vient du haut gauche, atterrit puis eclate, Pilote Maxime salue")
        vu = {}

        def ameliorer(params, texte, quoi, ctx="", niveau="claude"):
            vu.update(texte=texte, ctx=ctx)
            return "Un avion arrive en haut à gauche et atterrit ; il éclate puis se remonte ; Pilote Maxime salue.", "plus clair"
        dl._test_choix = "TEXTE CHOISI"
        with mock.patch("app.assistant_idee.ameliorer_texte", ameliorer):
            dl.ameliorer_description()
            dl.tache.wait(10000)
            for _i in range(50):
                app.processEvents()
        self.assertIn("Pilote Maxime", vu["ctx"])                       # les noms sont protégés
        self.assertEqual(dl.description.toPlainText(), "TEXTE CHOISI")


if __name__ == "__main__":
    unittest.main()
