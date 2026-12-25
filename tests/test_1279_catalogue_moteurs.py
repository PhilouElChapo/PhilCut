"""1.4.202 (Philippe, 25/12 : « ce moteur non téléchargeable zonos ») : refabriquer les moteurs images et musique ne doit
plus effacer du catalogue ceux qui sont fabriqués à part ; un moteur absent de la copie locale est cherché en ligne."""
import json, os, sys, tempfile, unittest
from unittest import mock

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [RACINE, os.path.join(RACINE, "outils_dev")]
import moteurs_creatifs as MC      # noqa: E402
from app import packs_ia as P      # noqa: E402


class TestCatalogue(unittest.TestCase):
    def _dossier(self, ancien=True):
        d = tempfile.mkdtemp()
        json.dump({}, open(os.path.join(d, "versions-creatifs.json"), "w"))
        json.dump({"image_rapide": {"moteur": "image"}}, open(os.path.join(d, "modeles-creatifs.json"), "w"))
        for f in ("philcut-sd-windows-x64.zip", "philcut-ace-windows-x64.zip"):
            open(os.path.join(d, f), "wb").write(b"0" * 120_000)
        open(os.path.join(d, "philcut-ace-vulkan-windows-x64.zip"), "wb").write(b"0" * 760)
        if ancien:
            m = {g: {"windows": {"fichier": g}} for g in MC.A_PART}
            m["musique_gpu"] = {"windows": {"fichier": "ancienne"}}
            m["image"] = {"windows": {"fichier": "vieux"}}
            json.dump({"moteurs": m, "modeles": {"voix_zonos3": {"moteur": "voix_zonos"}, "image_rapide": {"moteur": "x"}}},
                      open(os.path.join(d, "catalogue-publie.json"), "w"))
        return d

    def test_moteurs_a_part_gardes(self):
        d = self._dossier()
        MC.assembler(d)
        man = json.load(open(os.path.join(d, "moteurs-creatifs.json"), encoding="utf-8"))
        for g in MC.A_PART:
            self.assertIn(g, man["moteurs"])
        self.assertEqual(man["moteurs"]["image"]["windows"]["fichier"], "philcut-sd-windows-x64.zip")
        self.assertEqual(man["moteurs"]["musique_gpu"]["windows"]["fichier"], "ancienne")
        self.assertEqual(man["modeles"]["image_rapide"]["moteur"], "image")
        self.assertIn("voix_zonos3", man["modeles"])
        self.assertFalse(os.path.exists(os.path.join(d, "philcut-ace-vulkan-windows-x64.zip")))
        self.assertEqual(MC.controler(d), 0)

    def test_catalogue_incomplet_refuse(self):
        d = self._dossier(ancien=False)
        MC.assembler(d)
        self.assertEqual(MC.controler(d), 1)

    def test_publications_controlees(self):
        for f in ("moteurs_creatifs.yml", "veille_ia.yml"):
            s = open(os.path.join(RACINE, ".github", "workflows", f), encoding="utf-8").read()
            self.assertLess(s.index("moteurs_creatifs.py controler dist"), s.index("dist/moteurs-creatifs.json --clobber"))

    def test_catalogue_relu_avant_de_refuser(self):
        relu = []
        with mock.patch.object(P, "moteur_installe", return_value=False), mock.patch.object(P, "moteur_info", return_value=None), \
                mock.patch.object(P, "manifeste", side_effect=lambda rafraichir=False, delai=8: relu.append(rafraichir) or {}):
            with self.assertRaises(P.ErreurIA):
                P.installer_moteur("voix_zonos")
        self.assertIn(True, relu)


if __name__ == "__main__":
    unittest.main()
