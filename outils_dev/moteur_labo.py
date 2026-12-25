"""Moteur « Labo sur ce poste » (1.4.73) : petit complément du moteur « levres » (même Python portable, même PyTorch CUDA).

  python outils_dev/moteur_labo.py assembler DOSSIER_SEEDVC ROUES[,ROUES2] SORTIE  -> dossier du moteur (code + script)
  python outils_dev/moteur_labo.py catalogue dist                                  -> modèles « voixchant_local » et
                                                                                       « lumiere_local » (dist/labo.json)
  python outils_dev/moteur_labo.py fusion dist                                     -> labo.json + zip ajoutés à
                                                                                       dist/moteurs-creatifs.json
  python outils_dev/moteur_labo.py telecharger dist/labo.json CLE DOSSIER         -> fichiers d'un modèle (pour l'essai)

Contenu du moteur : Seed-VC (commit 51383ef, GPL-3.0 : le code est livré tel quel avec sa licence), SAM 2 (Apache 2.0),
diffusers 0.33.1 et hydra-core (Wan pour MiniMax-Remover), torchaudio 2.5.1
CUDA 12.1 pour Windows, munch, deux fichiers de descript-audio-codec (VectorQuantize, MIT), outils_dev/philcut_labo.py.
"""
import json, os, shutil, sys, time, urllib.request, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from moteurs_ia import _hf_fichiers, empreinte   # noqa: E402

SEEDVC = "51383ef"
ICLIGHT = "bcf3f29"
RELEASE = "https://github.com/PhilouElChapo/PhilCut/releases/download/moteurs-ia/"
ZIP = "philcut-labo-windows-x64.zip"
SD = "stablediffusionapi/realistic-vision-v51"
SAM2 = "2b90b9f5ceec907a1c18123530e92e794ad901a4"          # facebookresearch/sam2 (Apache 2.0), code livré dans le moteur
MINIMAX = "28e12b450d8a72a7547b86940a4985e6ad90d75b"       # zibojia/MiniMax-Remover : son fichier de modèle est téléchargé
MM = "zibojia/minimax-remover"
DEFORMER = "https://raw.githubusercontent.com/facebookresearch/DeFormer/479901744958475bca09d0c1e52ae088752fb056/deformer/"

# (rôle, dépôt, fichiers possibles, nom sur le disque : unique dans le dossier du modèle)
MODELES = {
    "voixchant_local": {
        "nom": "Chanter avec ma voix (Seed-VC, sur ce poste)", "genre": "voixchant", "qualite": 4, "memoire_go": 6,
        "source": "Plachta/Seed-VC, nvidia/bigvgan, openai/whisper-small, RMVPE, CAM++",
        "note": "Garde la mélodie et les paroles d'un chant et lui donne le timbre d'une voix de référence (la vôtre, ou celle "
                "d'une personne d'accord). Gratuit, sur ce poste ; une carte NVIDIA va bien plus vite. Seed-VC : GPL-3.0.",
        "fichiers": [
            ("dit", "Plachta/Seed-VC", ["DiT_seed_v2_uvit_whisper_base_f0_44k_bigvgan_pruned_ft_ema_v2.pth"], "seedvc_f0_44k.pth"),
            ("dit_config", "Plachta/Seed-VC", ["config_dit_mel_seed_uvit_whisper_base_f0_44k.yml"], "seedvc_f0_44k.yml"),
            ("rmvpe", "lj1995/VoiceConversionWebUI", ["rmvpe.pt"], "rmvpe.pt"),
            ("campplus", "funasr/campplus", ["campplus_cn_common.bin"], "campplus_cn_common.bin"),
            ("bigvgan_config", "nvidia/bigvgan_v2_44khz_128band_512x", ["config.json"], "bigvgan_config.json"),
            ("bigvgan", "nvidia/bigvgan_v2_44khz_128band_512x", ["bigvgan_generator.pt"], "bigvgan_generator.pt"),
            ("whisper_config", "openai/whisper-small", ["config.json"], "whisper_config.json"),
            ("whisper_pre", "openai/whisper-small", ["preprocessor_config.json"], "whisper_preprocessor.json"),
            ("whisper", "openai/whisper-small", ["model.safetensors"], "whisper_small.safetensors"),
        ]},
    "lumiere_local": {
        "nom": "Refaire la lumière d'un objet (IC-Light, sur ce poste)", "genre": "lumiere", "qualite": 4, "memoire_go": 8,
        "source": "lllyasviel/ic-light, " + SD,
        "note": "Refait l'éclairage d'un objet détouré selon une direction et une phrase, ou d'après le décor où on le pose "
                "(« Harmoniser ») (IC-Light, Apache 2.0, sur Stable Diffusion 1.5 Realistic Vision). Gratuit, sur ce poste ; une "
                "carte NVIDIA de 8 Go conseillée.",
        "fichiers": [
            ("iclight", "lllyasviel/ic-light", ["iclight_sd15_fc.safetensors"], "iclight_sd15_fc.safetensors"),
            ("iclight_fbc", "lllyasviel/ic-light", ["iclight_sd15_fbc.safetensors"], "iclight_sd15_fbc.safetensors"),   # 1.4.75
            ("unet", SD, ["unet/diffusion_pytorch_model.safetensors", "unet/diffusion_pytorch_model.bin"], "sd15_unet"),
            ("unet_config", SD, ["unet/config.json"], "sd15_unet_config.json"),
            ("vae", SD, ["vae/diffusion_pytorch_model.safetensors", "vae/diffusion_pytorch_model.bin"], "sd15_vae"),
            ("vae_config", SD, ["vae/config.json"], "sd15_vae_config.json"),
            ("te", SD, ["text_encoder/model.safetensors", "text_encoder/pytorch_model.bin"], "sd15_text_encoder"),
            ("te_config", SD, ["text_encoder/config.json"], "sd15_text_encoder_config.json"),
            ("vocab", SD, ["tokenizer/vocab.json"], "sd15_vocab.json"),
            ("merges", SD, ["tokenizer/merges.txt"], "sd15_merges.txt"),
        ]},
    # 1.4.74 (Philippe, 09/12 : effacer un objet dans une vidéo ; « MiniMax-Remover : oui, à mettre » ; usage privé)
    "suivi_sam2_local": {
        "nom": "Suivre un objet sur tout un plan (SAM 2.1, sur ce poste)", "genre": "masques_video", "qualite": 4, "memoire_go": 4,
        "source": "facebook/sam2.1-hiera-tiny",
        "note": "Suit dans tout un plan l'objet ou la personne désignés d'un clic : un contour par image (Meta, Apache 2.0). "
                "Sert à effacer un objet d'une vidéo.",
        "fichiers": [("sam2", "facebook/sam2.1-hiera-tiny", ["sam2.1_hiera_tiny.pt"], "sam2.1_hiera_tiny.pt")]},
    "effacer_video_local": {
        "nom": "Effacer un objet dans une vidéo (MiniMax-Remover, sur ce poste)", "genre": "effacer_video", "qualite": 4,
        "memoire_go": 8, "source": MM + ", github.com/zibojia/MiniMax-Remover",
        "note": "Remplit la place d'un objet effacé sur tout un plan, même quand la caméra bouge. Poids sous licence CC BY-NC 4.0 : "
                "usage non commercial seulement. Carte NVIDIA conseillée.",
        "fichiers": [("transformer", MM, ["transformer/diffusion_pytorch_model.safetensors"], "mm_transformer.safetensors"),
                     ("transformer_config", MM, ["transformer/config.json"], "mm_transformer_config.json"),
                     ("vae", MM, ["vae/diffusion_pytorch_model.safetensors"], "mm_vae.safetensors"),
                     ("vae_config", MM, ["vae/config.json"], "mm_vae_config.json"),
                     ("scheduler", MM, ["scheduler/scheduler_config.json"], "mm_scheduler_config.json"),
                     ("code", "url", ["https://raw.githubusercontent.com/zibojia/MiniMax-Remover/" + MINIMAX
                                      + "/transformer_minimax_remover.py"], "transformer_minimax_remover.py")]},
    # 1.4.205 (Philippe, 25/12 : « oui il faut l'intégrer » ; « montrer le bon musicien ») : code et poids de Meta téléchargés
    # avec le modèle, comme MiniMax-Remover : usage non commercial, dit partout où on le propose
    "instruments_deformer": {
        "nom": "Séparer 12 instruments (DeFormer, sur ce poste)", "genre": "instruments", "qualite": 4, "memoire_go": 6,
        "source": "facebook/DeFormer, github.com/facebookresearch/DeFormer",
        "note": "Une piste par famille d'instruments : batterie, basse, voix, piano, guitare acoustique, guitare électrique, vents, "
                "percussions mélodiques, claviers, sitar, bruitages, cordes. Le clip sait alors qui joue à chaque instant. Licence "
                "CC BY-NC 4.0 (Meta) : usage non commercial seulement. Carte NVIDIA conseillée.",
        "fichiers": [("deformer", "facebook/DeFormer", ["deformer_s.pt"], "deformer_s.pt"),
                     ("code_couches", "url", [DEFORMER + "model/layers.py"], "deformer_couches.py"),
                     ("code_bandes", "url", [DEFORMER + "model/sparse.py"], "deformer_bandes.py"),
                     ("code_blocs", "url", [DEFORMER + "model/blocks.py"], "deformer_blocs.py"),
                     ("code_modele", "url", [DEFORMER + "model/deformer.py"], "deformer_modele.py"),
                     ("code_calcul", "url", [DEFORMER + "inference.py"], "deformer_calcul.py")]},
}


def assembler(seedvc, roues, sortie, sam2=None):
    os.makedirs(sortie, exist_ok=True)
    d = os.path.join(sortie, "seedvc")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    shutil.copy(os.path.join(seedvc, "inference.py"), d)
    shutil.copy(os.path.join(seedvc, "hf_utils.py"), d)
    shutil.copytree(os.path.join(seedvc, "modules"), os.path.join(d, "modules"),
                    ignore=shutil.ignore_patterns("__pycache__", "v2", "astral_quantization", "openvoice"))
    shutil.copytree(os.path.join(seedvc, "configs"), os.path.join(d, "configs"), ignore=shutil.ignore_patterns("v2", "astral*"))
    shutil.copy(os.path.join(seedvc, "LICENSE"), os.path.join(sortie, "LICENSE-Seed-VC.txt"))
    site = os.path.join(sortie, "site")
    os.makedirs(os.path.join(site, "dac_min"), exist_ok=True)
    toutes = [os.path.join(d, f) for d in roues.split(",") if d for f in sorted(os.listdir(d)) if f.endswith(".whl")]
    for chemin in toutes:
        roue = os.path.basename(chemin)
        z = zipfile.ZipFile(chemin)
        if roue.startswith("descript_audio_codec"):
            for n in ("layers.py", "quantize.py"):
                open(os.path.join(site, "dac_min", n), "wb").write(z.read(f"dac/nn/{n}"))
            lic = [n for n in z.namelist() if n.upper().endswith("LICENSE")]
            if lic:
                open(os.path.join(site, "dac_min", "LICENSE"), "wb").write(z.read(lic[0]))
        else:
            z.extractall(site)
    if sam2:                                            # 1.4.74 : code de SAM 2 (Apache 2.0), sans la partie à compiler
        shutil.rmtree(os.path.join(site, "sam2"), ignore_errors=True)
        shutil.copytree(os.path.join(sam2, "sam2"), os.path.join(site, "sam2"), ignore=shutil.ignore_patterns("__pycache__", "csrc"))
        shutil.copy(os.path.join(sam2, "LICENSE"), os.path.join(sortie, "LICENSE-SAM2.txt"))
    here = os.path.dirname(os.path.abspath(__file__))
    shutil.copy(os.path.join(here, "philcut_labo.py"), os.path.join(sortie, "philcut_labo.py"))
    shutil.copy(os.path.join(here, "..", "app", "pkg_resources_secours.py"), os.path.join(sortie, "pkg_resources_secours.py"))
    for f in sorted(os.listdir(site)):
        print("site :", f)
    return 0


def catalogue(dist):
    caches = {}
    cat = {}
    for cle, m in MODELES.items():
        liste = []
        for role, depot, voeux, nom in m["fichiers"]:
            if depot == "url":                          # fichier hors Hugging Face : téléchargé ici pour sa taille et son empreinte
                import tempfile
                tmp = os.path.join(tempfile.mkdtemp(), nom)
                urllib.request.urlretrieve(voeux[0], tmp)
                liste.append({"nom": nom, "role": role, "url": voeux[0], "taille": os.path.getsize(tmp), "sha256": empreinte(tmp)})
                continue
            fichiers = caches.get(depot) or _hf_fichiers(depot)
            caches[depot] = fichiers
            f = next((v for v in voeux if v in fichiers), None)
            if not f:
                print(f"::error title={cle}::{depot} : aucun de {voeux} ; vus : {', '.join(list(fichiers)[:20])}")
                return 1
            if "." not in os.path.basename(nom):
                nom += os.path.splitext(f)[1]           # .safetensors ou .bin, selon ce que le dépôt offre
            liste.append({"nom": nom, "role": role, "url": f"https://huggingface.co/{depot}/resolve/main/{f}",
                          "taille": fichiers[f]["taille"], "sha256": fichiers[f]["sha256"]})
        e = {k: v for k, v in m.items() if k != "fichiers"}
        e.update({"moteur": "labo", "carte": "nvidia", "essai": False, "fichiers": liste,
                  "taille": sum(x["taille"] for x in liste)})
        cat[cle] = e
        print(f"::notice title={cle}::{len(liste)} fichiers, {e['taille'] / 1e9:.2f} Go")
    os.makedirs(dist, exist_ok=True)
    json.dump(cat, open(os.path.join(dist, "labo.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


def telecharger(labo, cle, dossier):
    m = json.load(open(labo, encoding="utf-8"))[cle]
    os.makedirs(dossier, exist_ok=True)
    for f in m["fichiers"]:
        cible = os.path.join(dossier, f["nom"])
        if not os.path.exists(cible):
            print("télécharge", f["url"], f"{f['taille'] / 1e6:.0f} Mo", flush=True)
            urllib.request.urlretrieve(f["url"], cible + ".part")
            os.replace(cible + ".part", cible)
        if f.get("sha256") and len(f["sha256"]) == 64 and empreinte(cible) != f["sha256"]:
            print(f"::error::{f['nom']} : empreinte différente")
            return 1
        print(f"--modele {f['role']}={cible}")
    return 0


def fusion(dist):
    p = os.path.join(dist, "moteurs-creatifs.json")
    man = json.load(open(p, encoding="utf-8"))
    z = os.path.join(dist, ZIP)
    man["moteurs"]["labo"] = {"nom": "Labo sur ce poste (Seed-VC, IC-Light, SAM 2, MiniMax-Remover, DeFormer ; Python du moteur « levres »)",
                              "version": f"Seed-VC {SEEDVC}, IC-Light {ICLIGHT}, SAM 2 {SAM2[:7]}, diffusers 0.33.1, DeFormer",
                              "licence": "GPL-3.0 (Seed-VC), Apache 2.0",
                              "requiert": "levres",
                              "windows": {"fichier": ZIP, "url": RELEASE + ZIP, "taille": os.path.getsize(z), "sha256": empreinte(z)}}
    man.setdefault("modeles", {}).update(json.load(open(os.path.join(dist, "labo.json"), encoding="utf-8")))
    man["date"] = time.strftime("%Y-%m-%d")
    json.dump(man, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(man["moteurs"]["labo"], ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "assembler":
        sys.exit(assembler(*sys.argv[2:6]))
    if cmd == "catalogue":
        sys.exit(catalogue(sys.argv[2]))
    if cmd == "telecharger":
        sys.exit(telecharger(*sys.argv[2:5]))
    if cmd == "fusion":
        sys.exit(fusion(sys.argv[2]))
    print(__doc__)
    sys.exit(2)
