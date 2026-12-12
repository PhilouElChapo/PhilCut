"""1.4.109 (Philippe, 13/12 00h25 : « si des modèles vidéo évoluent, il faut que tous les modèles impactés dans PhilCut
évoluent ; un paramètre pour les modèles, et si changement ça diffuse pour tout ce qui est en lien ») : un seul registre
(app/registre_ia.py). Garde-fou G11 : aucun nom de modèle écrit en dur ailleurs."""
import json, os, re, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import registre_ia as REG

RACINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app")
# fichiers qui SONT des registres : celui des modèles, le catalogue des services cloud, le tableau des plans vidéo
PERMIS = {"registre_ia.py", "catalogue_ia.py", "generateurs_video.py"}
MOTIF = re.compile(r'''["'](gemini-\d[\w.\-]*|gemini-(?:omni|nano|flash|pro)[\w.\-]*|claude-(?:opus|sonnet|haiku)[\w.\-]*|'''
                   r'''grok-imagine[\w.\-]*|grok-\d(?:\.\d+)?(?:-[a-z]+)*|fal-ai/[\w./\-]+|google/[\w./\-]+|bytedance/[\w./\-]+|'''
                   r'''bria/[\w./\-]+|kling/v[\w./\-]+|minimax/[\w./\-]+)["']''')


class G11(unittest.TestCase):
    def test_aucun_modele_en_dur(self):
        fautes = []
        for f in sorted(os.listdir(RACINE)):
            if not f.endswith(".py") or f in PERMIS:
                continue
            for n, ligne in enumerate(open(os.path.join(RACINE, f), encoding="utf-8"), 1):
                code = ligne.split("#", 1)[0]
                for m in MOTIF.finditer(code):
                    fautes.append(f"{f}:{n} {m.group(1)}")
        self.assertEqual(fautes, [], "Nom de modèle écrit en dur : passez par registre_ia.modele(rôle)\n" + "\n".join(fautes))

    def test_tableau_video_renvoie_au_registre(self):
        from app import generateurs_video as GV
        omni = [m for m in GV.MODELES if m["fournisseur"] == "google"]
        self.assertTrue(omni)
        self.assertTrue(all(m["modele"] == REG.modele("video_omni") for m in omni))
        self.assertEqual(GV.guide("kling-o3-guide")["modele"], REG.modele("video_guide_kling"))


class Registre(unittest.TestCase):
    def test_ordre_de_priorite(self):
        self.assertEqual(REG.modele("image_objet"), "gemini-nano-banana-3")
        with mock.patch.object(REG, "_en_ligne", return_value={"image_objet": "gemini-nano-banana-4"}):
            self.assertEqual(REG.modele("image_objet"), "gemini-nano-banana-4")              # catalogue en ligne
            self.assertEqual(REG.modele("image_objet", {"modeles_ia": {"image_objet": "x"}}), "x")   # choix de l'utilisateur
        self.assertEqual(REG.modeles("video_omni"), ["gemini-omni-1.2-flash", "gemini-omni-1.1-flash"])
        with self.assertRaises(KeyError):
            REG.modele("inconnu")

    def test_le_plus_recent_chez_google(self):
        ids = ["gemini-2.5-pro", "gemini-3.1-pro-preview", "gemini-3.5-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite",
               "gemini-3.1-flash-image", "gemini-nano-banana-3", "gemini-omni-1.2-flash", "gemini-2.5-flash-preview-tts"]
        self.assertEqual(REG.choisir(ids, "flash")[0], "gemini-3.6-flash")
        self.assertEqual(REG.choisir(ids, "pro")[0], "gemini-2.5-pro")                     # stable avant aperçu
        self.assertEqual(REG.choisir(ids, "image")[0], "gemini-nano-banana-3")
        with mock.patch("app.ia._http", return_value={"models": [{"name": "models/" + i, "supportedGenerationMethods":
                                                                   ["generateContent"]} for i in ids]}):
            REG._trouves.clear()
            self.assertEqual(REG.modele("texte_gemini_fort", {}, clef="k"), "gemini-2.5-pro")
            self.assertEqual(REG.modele("texte_gemini", {}, clef="k"), "gemini-3.6-flash")

    def test_motion_suit_le_registre(self):
        from app import motion_pro as MP
        with mock.patch.object(REG, "_en_ligne", return_value={"texte_claude_fort": "claude-opus-6"}):
            fam, m = MP.modele({"clef_claude": "sk-ant-x"}, 3)
        self.assertEqual((fam, m), ("claude", "claude-opus-6"))
        self.assertEqual(MP.nom_modele("claude-opus-5-5"), "Claude Opus 5.5")
        self.assertIn("Gemini 3.1 Pro", MP.nom_modele("gemini-3.1-pro-preview"))
        self.assertEqual(MP.prix_ecrire("claude-opus-6"), 0.24)


if __name__ == "__main__":
    unittest.main()
