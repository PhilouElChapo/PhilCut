"""Moteurs créatifs de l'IA locale de PhilCut (workflow « Moteurs créatifs ») : images et vidéo (stable-diffusion.cpp),
musique (acestep.cpp), agrandissement (Real-ESRGAN ncnn), ralenti (RIFE ncnn), modèles ONNX (dessin animé, profondeur).

  python outils_dev/moteurs_creatifs.py versions [sortie.json]   -> versions et archives officielles à reprendre
  python outils_dev/moteurs_creatifs.py modeles sortie.json       -> catalogue des modèles (Hugging Face, GitHub)
  python outils_dev/moteurs_creatifs.py assembler dossier         -> moteurs-creatifs.json (fusionné par PhilCut au catalogue principal)

Chaque modèle porte la ligne de commande à lancer (« args », gabarits {modele}, {prompt}…) : on corrige une option en
republiant le catalogue, sans nouvelle version de PhilCut.
"""
import json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from moteurs_ia import UA, _derniere, _hf_fichiers, empreinte, gh, taille_distante   # noqa: E402,F401

NEGATIF = "blurry, low quality, deformed, watermark, text, signature, extra fingers"
ARGS_IMAGE = ["-m", "{modele}", "-p", "{prompt}", "-n", "{negatif}", "-W", "{largeur}", "-H", "{hauteur}", "--steps", "{etapes}",
              "--cfg-scale", "{cfg}", "--sampling-method", "euler_a", "-s", "{graine}", "-t", "{coeurs}", "-o", "{sortie}"]
ARGS_INIT = ["-i", "{image}", "--strength", "{force}"]

# emplacement : (nom, genre, [(rôle, dépôt, [fichiers préférés…] ou motif)], options)
MODELES = {
    "image_rapide": ("Images rapides (SD-Turbo)", "image", [("modele", "stabilityai/sd-turbo", ["sd_turbo.safetensors"])],
                     {"qualite": 3, "memoire_go": 4, "note": "Une image en quelques secondes avec une carte graphique, une minute sans.",
                      "args": ARGS_IMAGE, "args_init": ARGS_INIT, "etapes": 4, "cfg": 1.0, "taille_px": 512}),
    "image_qualite": ("Images de qualité (SDXL-Turbo)", "image", [("modele", "stabilityai/sdxl-turbo", ["sd_xl_turbo_1.0_fp16.safetensors"]),
                                                                    ("vae", "madebyollin/sdxl-vae-fp16-fix", ["sdxl_vae.safetensors"])],
                      {"qualite": 5, "memoire_go": 8, "note": "Plus fin et plus fidèle à la phrase ; carte graphique de 8 Go conseillée.",
                       "args": ARGS_IMAGE[:2] + ["--vae", "{vae}"] + ARGS_IMAGE[2:], "args_init": ARGS_INIT, "etapes": 4, "cfg": 1.0, "taille_px": 768}),
    "video_wan": ("Vidéo IA (Wan 2.2 TI2V 5B, expérimental)", "video",
                  [("modele", "QuantStack/Wan2.2-TI2V-5B-GGUF", "gguf:Q4_K_M,Q4_K_S,Q5_K_M,Q8_0"),
                   ("vae", "Comfy-Org/Wan_2.2_ComfyUI_Repackaged", ["split_files/vae/wan2.2_vae.safetensors"]),
                   ("t5xxl", "city96/umt5-xxl-encoder-gguf", "gguf:Q4_K_M,Q5_K_M,Q8_0")],
                  {"qualite": 4, "memoire_go": 8, "note": "Anime 2 à 3 secondes à partir d'une image ; plusieurs minutes même avec une carte graphique.",
                   "args": ["-M", "vid_gen", "--diffusion-model", "{modele}", "--vae", "{vae}", "--t5xxl", "{t5xxl}", "-p", "{prompt}",
                            "-n", "{negatif}", "--cfg-scale", "5.0", "--sampling-method", "euler", "--flow-shift", "3.0", "-W", "{largeur}",
                            "-H", "{hauteur}", "--video-frames", "{images}", "--steps", "{etapes}", "--offload-to-cpu", "--vae-tiling",
                            "-s", "{graine}", "-t", "{coeurs}", "-o", "{sortie}"],
                   "args_init": ["-i", "{image}"], "etapes": 20, "taille_px": 480}),
    "musique_rapide": ("Musique rapide (ACE-Step 1.5, LM 0.6B)", "musique",
                       [("vae", "Serveurperso/ACE-Step-1.5-GGUF", ["vae-BF16.gguf"]),
                        ("texte", "Serveurperso/ACE-Step-1.5-GGUF", ["Qwen3-Embedding-0.6B-Q8_0.gguf"]),
                        ("lm", "Serveurperso/ACE-Step-1.5-GGUF", ["acestep-5Hz-lm-0.6B-Q8_0.gguf"]),
                        ("dit", "Serveurperso/ACE-Step-1.5-GGUF", ["acestep-v15-turbo-Q4_K_M.gguf", "acestep-v15-turbo-Q8_0.gguf"])],
                       {"qualite": 3, "memoire_go": 4, "note": "Un morceau d'une minute en une à deux minutes avec une carte graphique (licence MIT)."}),
    "musique_qualite": ("Musique de qualité (ACE-Step 1.5, LM 1.7B)", "musique",
                        [("vae", "Serveurperso/ACE-Step-1.5-GGUF", ["vae-BF16.gguf"]),
                         ("texte", "Serveurperso/ACE-Step-1.5-GGUF", ["Qwen3-Embedding-0.6B-Q8_0.gguf"]),
                         ("lm", "Serveurperso/ACE-Step-1.5-GGUF", ["acestep-5Hz-lm-1.7B-Q8_0.gguf"]),
                         ("dit", "Serveurperso/ACE-Step-1.5-GGUF", ["acestep-v15-turbo-Q8_0.gguf"])],
                        {"qualite": 5, "memoire_go": 8, "note": "Meilleure musique et meilleures paroles ; carte graphique de 8 Go conseillée."}),
    # 0.9.44 : voix seule d'un morceau (tâche « extract » d'acestep.cpp, modèle de base exigé, pas « turbo »)
    "voix_seule": ("Voix seule d'un morceau (ACE-Step 1.5 base, expérimental)", "separation",
                   [("vae", "Serveurperso/ACE-Step-1.5-GGUF", ["vae-BF16.gguf"]),
                    ("texte", "Serveurperso/ACE-Step-1.5-GGUF", ["Qwen3-Embedding-0.6B-Q8_0.gguf"]),
                    ("dit", "Serveurperso/ACE-Step-1.5-GGUF", ["acestep-v15-base-Q4_K_M.gguf", "acestep-v15-base-Q6_K.gguf",
                                                               "acestep-v15-base-Q8_0.gguf", "acestep-v15-sft-Q4_K_M.gguf",
                                                               "acestep-v15-sft-Q8_0.gguf", "gguf:base-Q4,base-Q8,sft-Q4,sft-Q8"])],
                   {"qualite": 3, "memoire_go": 6, "note": "Garde seulement la voix d'un morceau, pour la voix de référence de la "
                                                           "Fabrique musique (licence MIT). Expérimental."}),
    # 0.9.53 : séparer voix, musique et bruits (HT-Demucs de Meta, licence MIT, export ONNX une seule entrée « mix »)
    "separation_sons": ("Séparer voix, musique et bruits (HT-Demucs)", "stems",
                        [("modele", "adowu/htdemucs-onnx", ["htdemucs_fp16weights.onnx", "htdemucs.onnx"])],
                        {"qualite": 4, "memoire_go": 2, "note": "Voix, musique et bruits d'un plan ou d'une chanson, sur le processeur "
                                                                "(licence MIT). Environ 170 Mo."}),
    # 0.9.57 : continuer avec ma voix (Chatterbox Multilingual de Resemble AI, licence MIT, export ONNX de onnx-community)
    "voix_clone": ("Continuer avec ma voix (Chatterbox multilingue)", "voix_clone",
                   [(r, "onnx-community/chatterbox-multilingual-ONNX", [f]) for r, f in (
                       ("encodeur", "onnx/speech_encoder.onnx"), ("encodeur_donnees", "onnx/speech_encoder.onnx_data"),
                       ("jetons", "onnx/embed_tokens.onnx"), ("jetons_donnees", "onnx/embed_tokens.onnx_data"),
                       ("langage", "onnx/language_model_q4.onnx"), ("langage_donnees", "onnx/language_model_q4.onnx_data"),
                       ("decodeur", "onnx/conditional_decoder.onnx"), ("decodeur_donnees", "onnx/conditional_decoder.onnx_data"),
                       ("tokenizer", "tokenizer.json"))],
                   {"qualite": 4, "memoire_go": 4, "note": "Une phrase dite avec votre voix (ou celle d'une personne d'accord) à partir "
                                                           "d'un extrait de 5 à 15 s, 23 langues, sur le processeur (licence MIT). "
                                                           "Environ 1,6 Go."}),
    "profondeur": ("Profondeur (Depth Anything V2 small)", "profondeur",
                   [("modele", "onnx-community/depth-anything-v2-small", ["onnx/model.onnx", "onnx/model_fp16.onnx"])],
                   {"qualite": 4, "memoire_go": 2, "note": "Photo 3D, flou d'arrière-plan, brume : sur le processeur, rapide (Apache 2.0)."}),
    # 1.4.66 : Atelier image (Philippe, 08/12 : « dans Préférences et les télécharger, c'est commun à tous nos logiciels »)
    "objet_sam2": ("Choisir un objet d'un clic (SAM 2 tiny)", "masque",
                   [("encodeur", "vietanhdev/segment-anything-2-onnx-models", ["sam2_hiera_tiny.encoder.onnx"]),
                    ("decodeur", "vietanhdev/segment-anything-2-onnx-models", ["sam2_hiera_tiny.decoder.onnx"])],
                   {"qualite": 4, "memoire_go": 2, "note": "Un clic sur un objet ou une personne donne son contour précis (Meta, "
                                                           "Apache 2.0) ; sur le processeur ou la carte graphique. Environ 150 Mo."}),
    "effacer_lama": ("Effacer et remplir (LaMa)", "effacer",
                     [("modele", "Carve/LaMa-ONNX", ["lama_fp32.onnx"])],
                     {"qualite": 4, "memoire_go": 2, "note": "Remplit naturellement une zone effacée, même grande (Apache 2.0). "
                                                             "Environ 210 Mo."}),
    # 1.4.75 (Philippe, 09/12 : « débruiter oui »)
    "debruiter_scunet": ("Débruiter une photo (SCUNet)", "debruiter",
                         [("modele", "Heliosoph/scunet-onnx", ["scunet_color_real_psnr.onnx"]),
                          ("donnees", "Heliosoph/scunet-onnx", ["scunet_color_real_psnr.onnx.data"])],
                         {"qualite": 4, "memoire_go": 2, "note": "Réduit le bruit et le grain d'une photo (nuit, JPEG compressé) sans "
                                                                 "la rendre floue (Kai Zhang et al., Apache 2.0). Environ 70 Mo."}),
    # 1.4.82 : déflouer une photo (NAFNet de Megvii, licence MIT ; export ONNX du zoo d'OpenCV)
    "deflouter_nafnet": ("Déflouter une photo (NAFNet)", "deflouter",
                         [("modele", "opencv/deblurring_nafnet", ["deblurring_nafnet_2025may.onnx"])],
                         {"qualite": 4, "memoire_go": 2, "note": "Défait le flou de bougé ou de mise au point d'une photo "
                                                                 "(Megvii, licence MIT). Environ 90 Mo."}),
    # 1.4.82 (Philippe, 09/12 : « améliorer les personnages », « les 4 sont à faire ») : visages plus nets (GFPGAN 1.4, Apache 2.0),
    # repérage (YuNet d'OpenCV, MIT) et 68 repères (2DFAN4, BSD-3) ; exports ONNX de facefusion-assets et d'opencv_zoo
    "visages": ("Visages : plus nets, retouche beauté (GFPGAN, 2DFAN4, YuNet)", "visages",
                [("detection", "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/"
                               "face_detection_yunet_2023mar.onnx",
                  {"taille": 232589, "sha256": "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"}),
                 ("reperes", "https://github.com/facefusion/facefusion-assets/releases/download/models-3.0.0/2dfan4.onnx",
                  {"taille": 97904803, "sha256": "678c6fa539d52335a31c980feefdf4a6e02d781d83dce00af8a894f114557285"}),
                 ("restauration", "https://github.com/facefusion/facefusion-assets/releases/download/models-3.0.0/gfpgan_1.4.onnx",
                  {"taille": 340299087, "sha256": "accc4757b26bdb89b32b4d3500d4f79c9dff97c1dd7c7104bf9dcb95e3311385"})],
                {"qualite": 4, "memoire_go": 2, "note": "Visages flous refaits nets, yeux, dents, maquillage léger ; sur le processeur "
                                                        "ou la carte graphique (licences Apache 2.0, BSD, MIT). Environ 440 Mo."}),
    # 1.4.82 (Philippe, 09/12 : « 3D rotate, on fait les deux, choix C ») : TripoSR (Tripo AI et Stability AI, licence MIT),
    # export ONNX de QtMeshEditor : encodeur int8 (image → triplan) et décodeur (densité et couleur en chaque point)
    "objet3d_triposr": ("Objet 3D à partir d'une image (TripoSR)", "objet3d",
                        [("encodeur", "fernandotonon/QtMeshEditor-triposr-onnx", ["triposr_encoder_int8.onnx"]),
                         ("decodeur", "fernandotonon/QtMeshEditor-triposr-onnx", ["triposr_decoder.onnx"])],
                        {"qualite": 3, "memoire_go": 3, "note": "Atelier image : l'objet détaché devient un objet 3D qu'on tourne, "
                                                                "sur ce poste, gratuitement ; le dos est deviné (licence MIT). "
                                                                "Environ 440 Mo."}),
    # 1.4.99 (Philippe, 11/12 : « voix locales ZONOS3-Mini ») : ZONOS3-Mini de Zyphra (poids Apache 2.0), fichiers GGUF du
    # dépôt officiel ; le programme zonos3-cli est compilé par « Construire ZONOS3 » (moteur « voix_zonos »)
    "voix_zonos3": ("Voix ZONOS3-Mini (dire un texte avec ma voix)", "voix_zonos",
                    [("backbone", "Zyphra/ZONOS3-Mini", ["gguf/backbone-ptq.gguf"]),
                     ("decodeur", "Zyphra/ZONOS3-Mini", ["gguf/zac-keep2.gguf"]),
                     ("encodeur", "Zyphra/ZONOS3-Mini", ["gguf/spk-encoder.gguf"])],
                    {"qualite": 5, "memoire_go": 3, "moteur": "voix_zonos",
                     "note": "Une phrase ou un texte entier dit avec votre voix (ou celle d'une personne d'accord) à partir d'un "
                             "extrait, 43 langues, son à 44,1 kHz, sur le processeur (Zyphra, Apache 2.0). Environ 0,9 Go."}),
    # 1.4.242 (Philippe, 01/01/2027 : « ACE Music à mettre ») : ACE Music V1 Flash par acemusic.cpp (ServeurpersoCom, code MIT), GGUF
    # convertis par l'auteur d'acemusic.cpp (poids : licence communautaire ACE Music v1 Flash, de TimeDomain). Genre à part (« chanson »)
    # pour que les versions de PhilCut d'avant la 1.4.242 ne le proposent pas.
    "chanson_ace_music": ("Chansons complètes ACE Music V1 Flash", "chanson",
                          [("lm", "Serveurperso/ACE-Music-V1-Flash-GGUF", ["ACE-Music-V1-Flash-lm-Q8_0.gguf"]),
                           ("dit", "Serveurperso/ACE-Music-V1-Flash-GGUF", ["ACE-Music-V1-Flash-dit-Q8_0.gguf"]),
                           ("decoder", "Serveurperso/ACE-Music-V1-Flash-GGUF", ["ACE-Music-V1-Flash-decoder-F32.gguf"])],
                          {"qualite": 5, "memoire_go": 8, "moteur": "acemusic", "moteur_gpu": "acemusic_gpu",
                           "note": "Chansons entières (paroles chantées dans une trentaine de langues, ou instrumental), jusqu'à 10 minutes, "
                                   "sur ce poste. ACE Music (https://acemusic.ai), licence communautaire ACE Music v1 Flash : usage commercial "
                                   "permis, la musique produite est à vous ; interdit d'imiter la voix d'un chanteur réel sans son accord. "
                                   "Environ 6 Go ; carte graphique de 8 Go conseillée."}),
}
ANIMEGAN = {"anime_hayao": ("Dessin animé, style Hayao", "Hayao"), "anime_shinkai": ("Dessin animé, style Shinkai (ciels lumineux)", "Shinkai"),
            "anime_portrait": ("Dessin animé, modèle H40 (visages)", "H40")}
MOTEURS_SEULS = {"upscale_video": ("Agrandissement IA (Real-ESRGAN)", "upscale", "upscale"),
                 "ralenti_ia": ("Ralenti fluide IA (RIFE)", "interpolation", "interpolation")}


def versions():
    out = {}
    tag, n = _derniere("leejet/stable-diffusion.cpp", {"sd_win": lambda x: "bin-win-cpu-x64" in x or ("win" in x and "avx2" in x and x.endswith(".zip")),
                                                        "sd_win_vulkan": lambda x: "bin-win-vulkan-x64" in x})
    out["sd_tag"], out["sd_win"], out["sd_win_vulkan"] = tag, n["sd_win"], n["sd_win_vulkan"]
    # 0.9.10 : les archives de xinntao/Real-ESRGAN-ncnn-vulkan n'ont PAS les modèles (dossier models/ absent : « _wfopen
    # models/realesrgan-x4plus.param failed ») ; celles de xinntao/Real-ESRGAN (realesrgan-ncnn-vulkan-AAAAMMJJ-*.zip) les ont
    tag, n = _derniere("xinntao/Real-ESRGAN", {"esrgan_win": lambda x: x.startswith("realesrgan-ncnn-vulkan") and x.endswith("windows.zip"),
                                               "esrgan_linux": lambda x: x.startswith("realesrgan-ncnn-vulkan") and x.endswith("ubuntu.zip")})
    out["esrgan_tag"], out["esrgan_win"], out["esrgan_linux"] = tag, n["esrgan_win"], n["esrgan_linux"]
    tag, n = _derniere("nihui/rife-ncnn-vulkan", {"rife_win": lambda x: x.endswith("windows.zip"), "rife_linux": lambda x: x.endswith("ubuntu.zip")})
    out["rife_tag"], out["rife_win"], out["rife_linux"] = tag, n["rife_win"], n["rife_linux"]
    try:
        out["ace_ref"] = gh("repos/ServeurpersoCom/acestep.cpp/commits?per_page=1")[0]["sha"][:12]
    except Exception as e:      # noqa: BLE001
        print(f"::warning::acestep.cpp : {e}")
        out["ace_ref"] = "master"
    for k, v in out.items():
        print(f"{k}={v}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            for k, v in out.items():
                f.write(f"{k}={v}\n")
    return out


def _choisir(fichiers, voeu):
    if isinstance(voeu, list):
        trouve = next((f for f in voeu if not f.startswith("gguf:") and f in fichiers), None)
        if trouve:
            return trouve
        motif = next((f for f in voeu if f.startswith("gguf:")), None)
        if not motif:
            return None
        ggufs = [f for f in fichiers if f.endswith(".gguf")]      # dans une liste : jamais « le premier venu » (turbo…)
        return next((f for q in motif[5:].split(",") for f in ggufs if q in f), None)
    if voeu.startswith("gguf:"):
        ggufs = [f for f in fichiers if f.endswith(".gguf")]
        for q in voeu[5:].split(","):
            for f in ggufs:
                if q in f:
                    return f
        return ggufs[0] if ggufs else None
    return None


def modeles(sortie):
    cat = {}
    caches = {}
    for cle, (nom, genre, parts, opts) in MODELES.items():
        liste, ok = [], True
        for role, depot, voeu in parts:
            if depot.startswith("https://"):            # 1.4.82 : fichier publié ailleurs que sur Hugging Face, taille et
                liste.append({"nom": os.path.basename(depot), "role": role, "url": depot,     # empreinte relevées à l'essai
                              "taille": voeu["taille"], "sha256": voeu["sha256"]})
                continue
            try:
                fichiers = caches.get(depot) or _hf_fichiers(depot)
                caches[depot] = fichiers
            except Exception as e:      # noqa: BLE001
                print(f"::warning title={cle}::{depot} indisponible ({e})")
                ok = False
                break
            f = _choisir(fichiers, voeu)
            if not f:
                print(f"::warning title={cle}::{depot} : aucun fichier parmi {voeu} ; vus : {', '.join(list(fichiers)[:15])}")
                ok = False
                break
            liste.append({"nom": os.path.basename(f), "role": role, "url": f"https://huggingface.co/{depot}/resolve/main/{f}",
                          "taille": fichiers[f]["taille"], "sha256": fichiers[f]["sha256"]})
        if not ok:
            continue
        e = {"genre": genre, "nom": nom, "source": ", ".join(sorted({d.split("/")[2] if d.startswith("https://") else d
                                                                    for _r, d, _v in parts})), "fichiers": liste,
             "taille": sum(x["taille"] for x in liste), "essai": False}
        e.update({k: v for k, v in opts.items()})
        if genre in ("image", "video"):
            e["moteur"], e["moteur_gpu"] = "image", "image_gpu"
        elif genre in ("musique", "separation"):
            e["moteur"], e["moteur_gpu"] = "musique", "musique_gpu"
        cat[cle] = e
        print(f"::notice title={cle}::{', '.join(x['nom'] for x in liste)} ({e['taille'] / 1e9:.2f} Go)")
    # dessin animé : modèles ONNX publiés par l'auteur d'AnimeGANv3 (usage non commercial, voir sa licence)
    try:
        assets = []
        for r in gh("repos/TachibanaYoshino/AnimeGANv3/releases?per_page=30"):
            assets += [(a["name"], a["browser_download_url"], a["size"]) for a in r.get("assets", []) if a["name"].lower().endswith(".onnx")]
        for cle, (nom, motif) in ANIMEGAN.items():
            a = next((x for x in assets if motif.lower() in x[0].lower()), None)
            if not a:
                print(f"::warning title={cle}::aucun ONNX « {motif} » ; vus : {', '.join(x[0] for x in assets[:12])}")
                continue
            cat[cle] = {"genre": "anime", "nom": nom, "source": "AnimeGANv3 (usage non commercial)", "qualite": 4, "essai": False,
                        "note": "Image par image, sur la carte graphique ou le processeur ; réservé à un usage non commercial.",
                        "fichiers": [{"nom": a[0], "role": "modele", "url": a[1], "taille": a[2], "sha256": ""}], "taille": a[2]}
            print(f"::notice title={cle}::{a[0]} ({a[2] / 1e6:.0f} Mo)")
    except Exception as e:      # noqa: BLE001
        print(f"::warning title=AnimeGANv3::{e}")
    for cle, (nom, genre, moteur) in MOTEURS_SEULS.items():
        cat[cle] = {"genre": genre, "nom": nom, "source": "ncnn (MIT)", "qualite": 4, "essai": False, "moteur": moteur,
                    "note": "Le programme contient ses modèles ; utilise la carte graphique (Vulkan), y compris une carte intégrée.",
                    "fichiers": [], "taille": 0}
    with open(sortie, "w", encoding="utf-8") as fo:
        json.dump(cat, fo, ensure_ascii=False, indent=1)
    return 0


def repaquer_esrgan(archive, sortie):
    """Archive Real-ESRGAN officielle → archive PhilCut : programme, bibliothèques et dossier models/ (obligatoire),
    sans les images et la vidéo de démonstration."""
    import zipfile
    with zipfile.ZipFile(archive) as z, zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED) as o:
        noms = [n for n in z.namelist() if not n.endswith("/")]
        tetes = {n.split("/", 1)[0] for n in noms}
        prefixe = tetes.pop() + "/" if len(tetes) == 1 and all("/" in n for n in noms) else ""
        garde = 0
        for n in noms:
            rel = n[len(prefixe):]
            if rel.lower().endswith((".jpg", ".png", ".mp4")):
                continue
            info = z.getinfo(n)
            info.filename = rel
            o.writestr(info, z.read(n))
            garde += rel.startswith("models/") and rel.endswith(".param")
    if not garde:
        raise SystemExit(f"{archive} : pas de models/*.param, archive refusée")
    print(f"::notice title=Real-ESRGAN::{sortie} : {garde} modèle(s)")
    return 0


def corriger_catalogue(dossier):
    """Met à jour les entrées « upscale » de moteurs-creatifs.json (taille, empreinte) d'après les archives du dossier."""
    p = os.path.join(dossier, "moteurs-creatifs.json")
    man = json.load(open(p, encoding="utf-8"))
    for systeme in ("windows", "linux"):
        f = f"philcut-esrgan-{systeme}-x64.zip"
        a = os.path.join(dossier, f)
        if os.path.exists(a):
            man["moteurs"]["upscale"][systeme] = {"fichier": f, "taille": os.path.getsize(a), "sha256": empreinte(a),
                                                  "url": f"https://github.com/PhilouElChapo/PhilCut/releases/download/moteurs-ia/{f}"}
    man["moteurs"]["upscale"]["version"] = "v0.2.5.0"
    man["date"] = time.strftime("%Y-%m-%d")
    json.dump(man, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0


def corriger_moteur(dossier, genre, prefixe, version=""):
    """Remplace dans moteurs-creatifs.json l'archive Windows d'un moteur (taille, empreinte) par celle du dossier."""
    p = os.path.join(dossier, "moteurs-creatifs.json")
    man = json.load(open(p, encoding="utf-8"))
    f = f"{prefixe}-windows-x64.zip"
    a = os.path.join(dossier, f)
    if not os.path.exists(a) or os.path.getsize(a) < 100_000:
        print(f"::warning::{f} absent ou vide : {genre} inchangé")
        return 0
    m = man["moteurs"].setdefault(genre, {"nom": genre, "licence": "MIT"})
    m["windows"] = {"fichier": f, "taille": os.path.getsize(a), "sha256": empreinte(a),
                    "url": f"https://github.com/PhilouElChapo/PhilCut/releases/download/moteurs-ia/{f}"}
    if version:
        m["version"] = version
    man["date"] = time.strftime("%Y-%m-%d")
    json.dump(man, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"::notice title={genre}::{f} ({os.path.getsize(a) / 1e6:.1f} Mo)")
    return 0


def ajouter_moteur(dossier, genre, prefixe, nom, licence, version=""):
    """1.4.99 : ajoute (ou remplace) dans moteurs-creatifs.json un moteur compilé à part, Windows et Linux, d'après les
    archives « <prefixe>-windows-x64.zip » et « <prefixe>-linux-x64.zip » du dossier (déjà déposées dans « moteurs-ia »)."""
    p = os.path.join(dossier, "moteurs-creatifs.json")
    man = json.load(open(p, encoding="utf-8"))
    m = man.setdefault("moteurs", {}).setdefault(genre, {})
    m.update({"nom": nom, "licence": licence, "version": version})
    vus = 0
    for systeme in ("windows", "linux"):
        f = f"{prefixe}-{systeme}-x64.zip"
        a = os.path.join(dossier, f)
        if not os.path.exists(a) or os.path.getsize(a) < 100_000:
            print(f"::warning::{f} absent ou vide")
            continue
        m[systeme] = {"fichier": f, "taille": os.path.getsize(a), "sha256": empreinte(a),
                      "url": f"https://github.com/PhilouElChapo/PhilCut/releases/download/moteurs-ia/{f}"}
        vus += 1
        print(f"::notice title={genre} {systeme}::{f} ({os.path.getsize(a) / 1e6:.1f} Mo)")
    man["date"] = time.strftime("%Y-%m-%d")
    json.dump(man, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0 if vus else 1


# 25/12 : moteurs fabriqués par leur propre workflow ; « assembler » repartait d'un catalogue vide et les effaçait à chaque
# refabrication (Philippe : « moteur non téléchargeable zonos »). Ils sont repris du catalogue publié, et leur absence bloque.
A_PART = ("levres", "labo", "motion", "bouches", "voix_zonos")


def reprendre(man, ancien):
    """Garde du catalogue publié tout ce que cette fabrication n'a pas refait : moteurs à part, système raté, modèles."""
    for genre, m in (ancien.get("moteurs") or {}).items():
        if genre not in man["moteurs"]:
            man["moteurs"][genre] = m
            continue
        for systeme in ("windows", "linux"):
            if systeme in m and systeme not in man["moteurs"][genre]:
                man["moteurs"][genre][systeme] = m[systeme]
                print(f"::warning::{genre} {systeme} non refabriqué : l'archive déjà publiée est gardée")
    for cle, m in (ancien.get("modeles") or {}).items():
        man["modeles"].setdefault(cle, m)
    return man


def manques(man):
    """Ce qui manque au catalogue : moteurs à part, et moteurs demandés par un modèle ou par un autre moteur."""
    presents = {g for g, m in man.get("moteurs", {}).items() if "windows" in m or "linux" in m}
    voulus = set(A_PART) | {m["moteur"] for m in man.get("modeles", {}).values() if m.get("moteur")}
    voulus |= {m["requiert"] for m in man.get("moteurs", {}).values() if m.get("requiert")}
    return sorted(voulus - presents)


def controler(dossier):
    """À lancer avant toute publication du catalogue : non nul si un moteur attendu n'y est pas."""
    man = json.load(open(os.path.join(dossier, "moteurs-creatifs.json"), encoding="utf-8"))
    perdus = manques(man)
    if perdus:
        print(f"::error::catalogue incomplet, non publié : {', '.join(perdus)}")
        return 1
    print(f"::notice title=Catalogue::{len(man['moteurs'])} moteurs, {len(man['modeles'])} modèles, rien ne manque")
    return 0


def assembler(dossier):
    v = json.load(open(os.path.join(dossier, "versions-creatifs.json")))
    man = {"format": 1, "date": time.strftime("%Y-%m-%d"), "depot": "PhilouElChapo/PhilCut", "tag": "moteurs-ia",
           "moteurs": {"image": {"nom": "stable-diffusion.cpp (processeur)", "version": v.get("sd_tag", ""), "licence": "MIT"},
                       "image_gpu": {"nom": "stable-diffusion.cpp Vulkan (carte graphique)", "version": v.get("sd_tag", ""), "licence": "MIT"},
                       "musique": {"nom": "acestep.cpp (processeur)", "version": v.get("ace_ref", ""), "licence": "MIT"},
                       "musique_gpu": {"nom": "acestep.cpp Vulkan (carte graphique)", "version": v.get("ace_ref", ""), "licence": "MIT"},
                       "upscale": {"nom": "Real-ESRGAN ncnn Vulkan", "version": v.get("esrgan_tag", ""), "licence": "MIT"},
                       "interpolation": {"nom": "RIFE ncnn Vulkan", "version": v.get("rife_tag", ""), "licence": "MIT"}},
           "modeles": json.load(open(os.path.join(dossier, "modeles-creatifs.json"), encoding="utf-8"))}
    prefixes = (("image_gpu", "philcut-sd-vulkan"), ("image", "philcut-sd"), ("musique_gpu", "philcut-ace-vulkan"), ("musique", "philcut-ace"),
                ("upscale", "philcut-esrgan"), ("interpolation", "philcut-rife"))
    vus = set()
    for genre, prefixe in prefixes:
        for systeme in ("windows", "linux"):
            for f in sorted(os.listdir(dossier)):
                if f.startswith(f"{prefixe}-{systeme}") and f not in vus:
                    vus.add(f)
                    p = os.path.join(dossier, f)
                    if os.path.getsize(p) < 100_000:          # archive vide (fabrication ratée) : non publiée
                        print(f"::warning::{f} vide, ignorée")
                        os.remove(p)                          # sinon elle remplaçait la bonne archive dans la release
                        continue
                    man["moteurs"][genre][systeme] = {"fichier": f, "taille": os.path.getsize(p), "sha256": empreinte(p),
                                                      "url": f"https://github.com/PhilouElChapo/PhilCut/releases/download/moteurs-ia/{f}"}
    ancien = os.path.join(dossier, "catalogue-publie.json")
    if os.path.exists(ancien):
        reprendre(man, json.load(open(ancien, encoding="utf-8")))
    with open(os.path.join(dossier, "moteurs-creatifs.json"), "w", encoding="utf-8") as fo:
        json.dump(man, fo, ensure_ascii=False, indent=1)
    for g, m in man["moteurs"].items():
        for s in ("windows", "linux"):
            print(f"::notice title={g} {s}::{m[s]['fichier']} ({m[s].get('taille', 0) / 1e6:.0f} Mo)" if s in m else f"::warning::{g} {s} absent")
    return 0


def maj_modeles(dossier, *cles):
    """Ajoute ou met à jour dans moteurs-creatifs.json les modèles demandés, sans refaire les moteurs (0.9.44)."""
    import tempfile
    p = os.path.join(dossier, "moteurs-creatifs.json")
    man = json.load(open(p, encoding="utf-8"))
    tmp = os.path.join(tempfile.mkdtemp(), "m.json")
    garde = dict(MODELES)
    try:
        if cles:
            MODELES.clear()
            MODELES.update({k: v for k, v in garde.items() if k in cles})
        modeles(tmp)
    finally:
        MODELES.clear()
        MODELES.update(garde)
    nouveaux = json.load(open(tmp, encoding="utf-8"))
    nouveaux = {k: v for k, v in nouveaux.items() if not cles or k in cles}
    if not nouveaux:
        print("::error::aucun modèle trouvé")
        return 1
    man.setdefault("modeles", {}).update(nouveaux)
    man["date"] = time.strftime("%Y-%m-%d")
    json.dump(man, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(nouveaux, ensure_ascii=False, indent=1)[:3000])
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "versions":
        r = versions()
        if len(sys.argv) > 2:
            json.dump(r, open(sys.argv[2], "w"))
        sys.exit(0)
    if cmd == "modeles":
        sys.exit(modeles(sys.argv[2]))
    if cmd == "assembler":
        sys.exit(assembler(sys.argv[2]))
    if cmd == "repaquer_esrgan":
        sys.exit(repaquer_esrgan(sys.argv[2], sys.argv[3]))
    if cmd == "corriger_moteur":
        sys.exit(corriger_moteur(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5] if len(sys.argv) > 5 else ""))
    if cmd == "ajouter_moteur":
        sys.exit(ajouter_moteur(*sys.argv[2:8]))
    if cmd == "maj_modeles":
        sys.exit(maj_modeles(sys.argv[2], *sys.argv[3:]))
    if cmd == "controler":
        sys.exit(controler(sys.argv[2]))
    if cmd == "corriger_catalogue":
        sys.exit(corriger_catalogue(sys.argv[2]))
    print(__doc__)
    sys.exit(2)
