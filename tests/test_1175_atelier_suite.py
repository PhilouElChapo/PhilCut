"""1.4.66 (Philippe, 08/12 après-midi) : Atelier image (un clic sur l'objet, lasso, LaMa et SAM 2 par Préférences › IA
locale, retouche par une phrase, lumière d'une direction et d'une couleur, SVG sans perte), effet vidéo « Lumière », décor sous
un fond vert, Shorts (plans nets, sous-titres animés, accroche de 2 s), lecture préparée qui démarre vite."""
import os
import tempfile
import unittest
from unittest import mock

import commun
commun.application()
import numpy as np
from app import atelier_image as AI, effets as E, moteur, packs_ia as PK, shorts as SH
from app.projet import Projet


def _scene():
    import cv2
    f = np.zeros((180, 320, 4), np.uint8)
    f[:] = (180, 140, 90, 255)
    cv2.circle(f, (160, 90), 30, (0, 0, 255, 255), -1)
    return f


class TestAtelier(unittest.TestCase):
    def test_clic_sans_modele(self):
        m, meth = AI.masque_clic(_scene(), 160, 90)
        self.assertEqual(meth, "opencv")
        self.assertGreater(m[90, 160], 127, "l'objet sous le clic est choisi")
        self.assertEqual(m[5, 5], 0, "le fond ne l'est pas")

    def test_lama_et_sam2_par_onnx(self):
        """Avec un modèle installé, LaMa et SAM 2 sont appelés (sessions simulées) ; en cas d'échec, OpenCV prend le relais."""
        f = _scene()

        class E_:
            def __init__(self, n, t="tensor(float)"):
                self.name, self.type = n, t

        class Lama:
            def get_inputs(self):
                return [E_("image"), E_("mask")]

            def run(self, _o, ent):
                assert ent["image"].shape == (1, 3, 512, 512) and ent["mask"].shape == (1, 1, 512, 512)
                return [np.full((1, 3, 512, 512), 200.0, np.float32)]
        m = np.zeros((180, 320), np.uint8)
        m[80:100, 150:170] = 255
        with mock.patch.object(AI, "modele_labo", return_value="effacer_lama"), mock.patch.object(AI, "_session", return_value=Lama()):
            r, meth = AI.effacer_local_methode(f, m)
        self.assertEqual(meth, "lama")
        self.assertEqual(tuple(r[90, 160, :3]), (200, 200, 200))
        self.assertTrue((r[5, 5] == f[5, 5]).all(), "hors de la zone, rien ne bouge")

        class Enc:
            def get_inputs(self):
                return [E_("image")]

            def get_outputs(self):
                return [E_("high_res_feats_0"), E_("high_res_feats_1"), E_("image_embed")]

            def run(self, _o, ent):
                assert ent["image"].shape == (1, 3, 1024, 1024)
                return [np.zeros(1), np.zeros(2), np.zeros(3)]

        class Dec:
            def get_inputs(self):
                return [E_("image_embed"), E_("high_res_feats_0"), E_("high_res_feats_1"), E_("point_coords"), E_("point_labels"),
                        E_("mask_input"), E_("has_mask_input"), E_("orig_im_size", "tensor(int32)")]

            def get_outputs(self):
                return [E_("masks"), E_("iou_predictions")]

            def run(self, _o, ent):
                assert ent["orig_im_size"].dtype == np.int32 and ent["point_coords"].shape == (1, 2, 2)
                ms = np.full((1, 3, 256, 256), -1.0, np.float32)
                ms[0, 1, 100:150, 100:150] = 5.0
                return [ms, np.array([[0.1, 0.9, 0.2]], np.float32)]
        ses = {"encodeur": Enc(), "decodeur": Dec()}
        with mock.patch.object(AI, "modele_labo", return_value="objet_sam2"), \
                mock.patch.object(AI, "_session", side_effect=lambda c, r, p=None: ses[r]):
            m2, meth = AI.masque_clic(f, 160, 90)
        self.assertEqual(meth, "sam2")
        self.assertGreater(m2[90, 160], 127, "le masque le mieux noté est gardé, remis à la taille de l'image")
        with mock.patch.object(AI, "modele_labo", return_value="x"), mock.patch.object(AI, "_session", side_effect=RuntimeError):
            self.assertEqual(AI.masque_clic(f, 160, 90)[1], "opencv")

    def test_catalogue_ia_locale(self):
        self.assertIn("masque", PK.GENRES)
        self.assertIn("effacer", PK.GENRES)
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "outils_dev"))
        import moteurs_creatifs as MC
        self.assertEqual(MC.MODELES["objet_sam2"][1], "masque")
        self.assertEqual({r for r, *_x in MC.MODELES["objet_sam2"][2]}, {"encodeur", "decodeur"})
        self.assertEqual(MC.MODELES["effacer_lama"][1], "effacer")

    def test_phrase(self):
        f = _scene()
        rendu = AI.png(f)
        with mock.patch("app.ia.retoucher_image", return_value=rendu) as r:
            AI.retoucher_phrase({}, f, None, "enlève les fils électriques", "gemini")
        self.assertIsNone(r.call_args[0][3], "sans zone : l'image entière")
        self.assertIn("enlève les fils électriques", r.call_args[0][2])
        m = np.zeros((180, 320), np.uint8)
        m[10:20, 10:20] = 255
        with mock.patch("app.ia.retoucher_image", return_value=rendu) as r:
            AI.retoucher_phrase({}, f, m, "ajoute un nuage", "gemini")
        self.assertIsNotNone(r.call_args[0][3])
        self.assertIn("red", r.call_args[0][2])

    def test_lumiere(self):
        f = np.full((120, 200, 4), 128, np.uint8)
        g = AI.eclairer(f, "gauche", "#ffffff", 0.8, relief=False)
        self.assertGreater(int(g[60, 10, :3].mean()), int(g[60, 190, :3].mean()), "le côté de la source est plus clair")
        o = AI.eclairer(f, "haut", "#ff8000", 0.9, relief=False)
        self.assertGreater(int(o[5, 100, 2]), int(o[5, 100, 0]), "une lumière orangée réchauffe (plus de rouge que de bleu)")
        m = np.zeros((120, 200), np.uint8)
        m[40:80, 80:120] = 255
        z = AI.eclairer(f, "gauche", "#ffffff", 0.8, masque=m)
        self.assertTrue((z[5, 5] == f[5, 5]).all(), "hors du masque, rien ne change")

    def test_svg_net(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "o.svg")
        with open(p, "w") as fo:
            fo.write('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"><circle cx="5" cy="5" r="4" fill="red"/></svg>')
        img = AI.lire(p, largeur_svg=400)
        self.assertEqual(img.shape, (400, 400, 4), "calculé à la taille voulue, pas agrandi")
        self.assertEqual(img[0, 0, 3], 0)
        self.assertEqual(tuple(img[200, 200]), (0, 0, 255, 255))

    def test_fenetre(self):
        from app.dialogues_atelier_image import DialogueAtelierImage, Hote
        d = tempfile.mkdtemp()
        src = AI.ecrire(_scene(), os.path.join(d, "s.png"))
        dl = DialogueAtelierImage(None, src, Hote(), {})
        dl.outils["clic"].setChecked(True)
        dl.choisir_objet(160, 90)
        self.assertGreater(dl.toile.masque_np()[90, 160], 127)
        dl.choisir_objet(160, 90, retirer=True)
        self.assertEqual(dl.toile.masque_np()[90, 160], 0)
        from PySide6.QtGui import QPainterPath
        ch = QPainterPath()
        ch.moveTo(10, 10)
        for x, y in ((60, 10), (60, 60), (10, 60)):
            ch.lineTo(x, y)
        dl.toile.fermer_lasso(ch, False)
        self.assertGreater(dl.toile.masque_np()[30, 30], 127, "le lasso remplit la zone entourée")
        dl.l_ou.setCurrentIndex(dl.l_ou.findData("zone"))
        dl.ajouter_projecteur()
        dl.eclairer()
        self.assertEqual(len(dl.historique), 1)
        dl.phrase.setText("")
        dl.retoucher_phrase()
        self.assertIn("Ecrivez", dl.etat.text())
        dl.close()


class TestEffetLumiere(unittest.TestCase):
    def test_filtre(self):
        self.assertIn("lumiere", E.CATALOGUE)
        f = E.filtre({"id": "lumiere", "params": {"direction": "droite", "couleur": "#4080ff", "force": 0.7}})
        self.assertIn("x0=w", f)
        self.assertIn("bh=", f)
        import subprocess
        r = subprocess.run([moteur.ffmpeg() if hasattr(moteur, "ffmpeg") else "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "color=gray:s=64x36:d=0.1", "-vf", f, "-frames:v", "1", "-f", "null", "-"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


_FEN = []


def _editeur():
    from app.config import Parametres
    pa = Parametres()
    pa.update(bienvenue_vue=True, maj_auto=False, synchro=False)
    pa.enregistrer()
    from app.fenetre import Fenetre
    if not _FEN:
        _FEN.append(Fenetre())
    return _FEN[0].nouveau_projet("16:9")


class TestDecorEtShorts(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()

    def test_decor_sous_fond_vert(self):
        import cv2
        vert = np.zeros((90, 160, 3), np.uint8)
        vert[:] = (0, 255, 0)
        cv2.rectangle(vert, (60, 20), (100, 90), (40, 40, 160), -1)
        fv = os.path.join(self.d, "vert.png")
        cv2.imwrite(fv, vert)
        dec = os.path.join(self.d, "paysage.png")
        cv2.imwrite(dec, np.full((90, 160, 3), 200, np.uint8))
        ed = _editeur()
        m = ed.projet.ajouter_media(fv, moteur.sonder(fv))
        c = ed.projet.ajouter_clip(m["id"], "video", 0, 0, 4)
        d = ed.poser_decor(c["id"], dec)
        self.assertEqual(d["piste"], "video", "le décor prend la piste 1")
        self.assertEqual(c["piste"], "video2", "le plan vert monte d'une piste")
        self.assertAlmostEqual(d["src_fin"] - d["src_debut"], 4.0, places=2)
        tr = c["incrust"]["transparence"]
        self.assertEqual(tr["mode"], "couleur")
        self.assertEqual(tr["couleur"], "#00ff00", "la couleur du fond est repérée sur les bords")
        ed.projet.modifie = False

    def test_film_dans_un_ecran_vert(self):
        """Un écran vert au milieu de l'image : le film se cale dans son cadre ; plus court que le plan, il s'arrête sur sa
        dernière image."""
        import cv2
        img = np.full((360, 640, 3), 90, np.uint8)
        cv2.rectangle(img, (320, 90), (480, 270), (0, 255, 0), -1)              # l'écran vert : x 0,5-0,75, y 0,25-0,75
        fv = os.path.join(self.d, "ecran.png")
        cv2.imwrite(fv, img)
        film = commun.video_test(self.d, "film.mp4", duree=2)
        ed = _editeur()
        m = ed.projet.ajouter_media(fv, moteur.sonder(fv))
        c = ed.projet.ajouter_clip(m["id"], "video", 0, 0, 5)
        d = ed.poser_decor(c["id"], film, debut_film=0.0)
        self.assertEqual(c["incrust"]["transparence"]["couleur"], "#00ff00")
        inc = d["incrust"]
        e = inc["echelle"]
        self.assertAlmostEqual(e, 0.51, delta=0.02, msg="le film couvre le cadre de l'écran")
        cx = inc["x"] * (1 - e) + e / 2
        cy = inc["y"] * (1 - e) + e / 2
        self.assertAlmostEqual(cx, 0.625, delta=0.01)
        self.assertAlmostEqual(cy, 0.5, delta=0.01)
        dec = [x for x in ed.projet.clips_piste(d["piste"])]
        self.assertEqual(len(dec), 2, "film puis sa dernière image")
        from app.projet import fin_clip
        self.assertAlmostEqual(fin_clip(dec[-1]), 5.0, places=2)
        self.assertEqual(dec[-1]["incrust"], inc)
        ed.projet.modifie = False

    def test_shorts_net_anime_accroche(self):
        p = Projet("Balade")
        v = commun.video_test(self.d, "a.mp4", duree=12)
        m = p.ajouter_media(v, moteur.sonder(v))
        p.ajouter_clip(m["id"], "video", 0, 0, 12)
        self.assertIsNotNone(SH.nettete(p, 0, 10))
        cands = [{"debut": 0.0, "fin": 5.0, "score": 0.5, "raison": "paroles"}, {"debut": 5.0, "fin": 10.0, "score": 0.5, "raison": "paroles"}]
        SH.avec_nettete(p, cands, 4)
        self.assertTrue(any(c["score"] > 0.5 for c in cands), "les plans nets reçoivent un bonus")
        ph = [(0.5, 4.0, "Bonjour à tous, aujourd'hui on part en balade.")]
        st = SH._sous_titres(ph, 0.0, 5.0, animes=True)
        self.assertEqual(len(st[0]), 4, "chaque ligne porte le temps de ses mots (karaoké)")
        self.assertAlmostEqual(st[0][3][-1][1], st[0][1], places=2)
        s = SH.projet_short(p, {"debut": 0.0, "fin": 5.0, "titre": "On part en balade"}, ph, "S", recadrer=False)
        self.assertAlmostEqual(s.titres[0]["fin"] - s.titres[0]["debut"], 2.0, places=2, msg="accroche des 2 premières secondes")
        from app import titres
        self.assertIn("\\kf", titres.ass([], 1080, 1920, sous_titres=s.d["sous_titres"]))


class TestLectureRapide(unittest.TestCase):
    def test_premier_passage_court(self):
        ed = _editeur()
        d = tempfile.mkdtemp()
        v = commun.video_test(d, "a.mp4", duree=30)
        m = ed.projet.ajouter_media(v, moteur.sonder(v))
        ed.projet.ajouter_clip(m["id"], "video", 0, 0, 30)
        appels = []
        with mock.patch.object(ed, "_preparer_segment", side_effect=lambda *a, **k: appels.append((a, k))):
            ed.lire_rendu()
        self.assertEqual(appels[0][0][1], 3.0, "la lecture démarre après 3 s préparées")
        self.assertEqual(appels[0][1]["suite"], 15.0, "la suite se prépare par 15 s")
        ed.projet.modifie = False


if __name__ == "__main__":
    try:
        unittest.main()
    finally:
        for f in _FEN:
            for ed in getattr(f, "editeurs", lambda: [])() if callable(getattr(f, "editeurs", None)) else []:
                ed.projet.modifie = False
