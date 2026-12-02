# -*- coding: utf-8 -*-
"""
かんたん生成UI (ComfyUI + Anima 用 / Stable Diffusion WebUI 風フロントエンド)

ComfyUI のノード画面の代わりに、AUTOMATIC1111 の Stable Diffusion WebUI に
似た「プロンプト + 設定 + 生成ボタン」の画面をブラウザに表示します。
裏側では ComfyUI の API を呼んで生成します。

使い方:
  かんたん生成.bat をダブルクリック (推奨)
  または: python kantan_ui.py

動作:
  - ComfyUI が起動していなければ、同じフォルダ (または1つ下の階層) にある
    ComfyUI_windows_portable を探して自動で起動します。
  - ブラウザで http://127.0.0.1:8190 が自動で開きます。
  - 終了は、この黒い画面 (コンソール) で Ctrl+C、または画面を閉じてください。
    ComfyUI 本体のコンソールも一緒に閉じてください。
"""

import json
import os
import socket
import subprocess
import threading
import time
import urllib.request
import urllib.error
import urllib.parse
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UI_HOST = "127.0.0.1"
UI_PORT = 8190
COMFY_HOST = "127.0.0.1"
COMFY_PORT = 8188
COMFY = f"http://{COMFY_HOST}:{COMFY_PORT}"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- presets

NEGATIVE = (
    "worst quality, low quality, score_1, score_2, score_3, bad anatomy, "
    "bad hands, extra fingers, missing fingers, extra limbs, duplicate, "
    "twins, text, watermark, signature, simple background"
)

_HANA_BASE = (
    "masterpiece, best quality, score_7, 1girl, solo, adult woman, "
    "25 years old, petite, short stature, coral red hair, pinkish-red hair, "
    "short hair, bob cut, side braid, single braid, hairpin, blue hairpin, "
    "silver hairpin, large blue eyes, round glasses, thin-framed glasses, "
)

_HANA_CLOTHES = (
    "white turtleneck sweater, beige pleated skirt, white tights, "
    "brown short boots, wedding ring, full body, standing"
)

PRESETS = [
    {
        "id": "hana_normal",
        "label": "華・通常",
        "prompt": _HANA_BASE
        + "gentle smile, waving hand, "
        + _HANA_CLOTHES
        + ", looking at viewer. A petite adult woman animal therapist with "
        "coral-red bob hair and round glasses, smiling gently and waving at the viewer.",
    },
    {
        "id": "hana_nocloth",
        "label": "華・通常（衣服なし）",
        "prompt": _HANA_BASE
        + "gentle smile, waving hand, full body, standing, looking at viewer. "
        "A petite adult woman animal therapist with coral-red bob hair and "
        "round glasses, smiling gently and waving at the viewer.",
    },
    {
        "id": "hana_hypno",
        "label": "華・催眠",
        "prompt": _HANA_BASE
        + "empty eyes, dull eyes, unfocused eyes, vacant stare, blank expression, "
        "expressionless, parted lips, head tilt, limp arms, arms hanging down, dazed, "
        + _HANA_CLOTHES
        + ". A petite adult woman standing limply with vacant unfocused eyes and "
        "a blank expression, her mind completely blank under hypnosis.",
    },
    {
        "id": "hana_aroused",
        "label": "華・発情",
        "prompt": _HANA_BASE
        + "blush, heavy blush, teary eyes, tears, embarrassed, flustered, trembling, "
        "clasped hands, hands together, knees together, wavy mouth, "
        + _HANA_CLOTHES
        + ". A petite adult woman with a deeply flushed face and teary eyes, "
        "trembling with her hands clasped together, overwhelmed and embarrassed.",
    },
    {
        "id": "hana_damage",
        "label": "華・衣服損傷",
        "prompt": _HANA_BASE
        + "torn clothes, ripped clothes, torn sweater, tattered skirt, damaged clothes, "
        "dirty clothes, embarrassed, teary eyes, covering body with arms, crossed arms, "
        + _HANA_CLOTHES
        + ". A petite adult woman whose sweater and skirt are torn and tattered from "
        "an attack, hugging herself with her arms in embarrassment; the damaged clothes "
        "still cover her body.",
    },
    {
        "id": "muse_normal",
        "label": "むせ・通常",
        "lora": "muse_lora_comfy.safetensors",
        "lora_strength": 1.2,
        "prompt": (
            "masterpiece, best quality, score_7, muselav, 1girl, solo, adult woman, "
            "long wavy lavender hair, pink gradient hair, high side ponytail, "
            "star hairpins, purple eyes, gentle smile, cream fluffy cardigan, "
            "beige turtleneck, tan pleated skirt, black tights, brown ankle boots, "
            "green crossbody bag with star charms, full body, standing, looking at viewer"
        ),
    },
    {"id": "free", "label": "自由入力", "prompt": "masterpiece, best quality, score_7, "},
]

# プロンプト作成用パーツ (カテゴリ順に組み立てる。成人キャラ専用)
# 各タグは (英語タグ, 日本語ラベル) のペア。画面は日本語、出力は英語タグ。
PROMPT_PARTS = [
    ("人物", [("1girl, solo", "女の子1人"), ("2girls", "女の子2人"),
              ("1girl, 1boy", "男女ペア"), ("adult woman", "大人の女性"),
              ("mature female", "成熟した女性")]),
    ("髪", [("red hair", "赤髪"), ("pink hair", "ピンク髪"), ("lavender hair", "ラベンダー髪"),
           ("blonde hair", "金髪"), ("black hair", "黒髪"), ("brown hair", "茶髪"),
           ("silver hair", "銀髪"), ("white hair", "白髪"), ("blue hair", "青髪"),
           ("green hair", "緑髪"), ("long hair", "ロングヘア"), ("short hair", "ショートヘア"),
           ("bob cut", "ボブカット"), ("twintails", "ツインテール"), ("ponytail", "ポニーテール"),
           ("side ponytail", "サイドポニー"), ("high ponytail", "高いポニーテール"),
           ("braid", "三つ編み"), ("side braid", "サイド三つ編み"), ("ahoge", "アホ毛"),
           ("hairpin", "ヘアピン"), ("star hair ornament", "星の髪飾り"),
           ("cat ears", "猫耳"), ("animal ears", "ケモ耳"), ("fox ears", "狐耳")]),
    ("目・顔", [("blue eyes", "青い目"), ("purple eyes", "紫の目"), ("red eyes", "赤い目"),
              ("green eyes", "緑の目"), ("brown eyes", "茶色い目"), ("pink eyes", "ピンクの目"),
              ("glasses", "メガネ"), ("round glasses", "丸メガネ"), ("blush", "赤面"),
              ("fang", "牙")]),
    ("表情", [("smile", "笑顔"), ("gentle smile", "優しい笑顔"), ("open mouth", "口を開ける"),
             ("closed eyes", "閉じ目"), ("wink", "ウインク"), ("embarrassed", "恥ずかしい"),
             ("shy", "照れる"), ("teary eyes", "涙目"), ("tears", "涙"),
             ("surprised", "驚き"), ("pout", "むくれ顔"), ("empty eyes", "虚ろな目"),
             ("vacant stare", "うつろな視線"), ("heart-shaped pupils", "ハート瞳"),
             ("ahegao", "アヘ顔"), ("torogao", "トロ顔"), ("tongue out", "舌出し")]),
    ("体型", [("petite", "小柄"), ("small breasts", "小さい胸"), ("medium breasts", "普通の胸"),
             ("large breasts", "大きい胸"), ("huge breasts", "巨大な胸"), ("curvy", "むっちり"),
             ("slim", "スリム"), ("thick thighs", "太い太もも"), ("wide hips", "大きいお尻")]),
    ("服装", [("sweater", "セーター"), ("turtleneck sweater", "タートルネック"),
             ("school uniform", "制服"), ("maid outfit", "メイド服"), ("suit", "スーツ"),
             ("dress", "ドレス"), ("summer dress", "夏ドレス"), ("kimono", "着物"),
             ("bunny suit", "バニースーツ"), ("swimsuit", "水着"), ("bikini", "ビキニ"),
             ("micro bikini", "マイクロビキニ"), ("lingerie", "ランジェリー"),
             ("underwear", "下着"), ("stockings", "ストッキング"),
             ("thighhighs", "ニーソックス"), ("garter belt", "ガーターベルト"),
             ("naked apron", "裸エプロン"), ("pajamas", "パジャマ"), ("hoodie", "パーカー")]),
    ("脱衣・露出", [("nude", "裸"), ("completely nude", "全裸"), ("topless", "トップレス"),
                  ("bottomless", "下半身裸"), ("underwear only", "下着のみ"),
                  ("no bra", "ノーブラ"), ("no panties", "ノーパン"), ("undressing", "脱衣中"),
                  ("clothes lift", "服めくり"), ("shirt lift", "シャツめくり"),
                  ("skirt lift", "スカートめくり"), ("torn clothes", "破れた服"),
                  ("wet clothes", "濡れた服"), ("see-through", "透け"), ("nipples", "乳首"),
                  ("cleavage", "谷間")]),
    ("状態", [("aroused", "興奮"), ("in heat", "発情"), ("hypnosis", "催眠"),
             ("mind control", "洗脳・精神支配"), ("drunk", "酔い"), ("sleepy", "眠い"),
             ("bound", "拘束"), ("restrained", "拘束・固定"), ("handcuffs", "手錠"),
             ("collar", "首輪"), ("leash", "リード"), ("blindfold", "目隠し"),
             ("bukkake", "ぶっかけ"), ("excessive cum", "大量の精液"),
             ("cum on body", "全身精液"), ("cum on breasts", "胸に精液"),
             ("cum on hair", "髪に精液"), ("cum on clothes", "服に精液"),
             ("cum on legs", "脚に精液"), ("cum pool", "精液だまり"),
             ("cumdrip", "滴る精液")]),
    ("行為", [("kissing", "キス"), ("deep kissing", "ディープキス"), ("groping", "まさぐり"),
             ("breast grab", "胸掴み"), ("sex", "セックス"), ("vaginal sex", "セックス(膣)"),
             ("oral sex", "オーラルセックス"), ("fellatio", "フェラチオ"),
             ("paizuri", "パイズリ"), ("handjob", "手コキ"), ("fingering", "指入れ"),
             ("masturbation", "オナニー"), ("female masturbation", "女性オナニー"),
             ("cunnilingus", "クンニ"), ("missionary", "正常位"), ("cowgirl position", "騎乗位"),
             ("doggystyle", "バック"), ("standing sex", "立ちセックス"),
             ("mating press", "種付けプレス"), ("spread legs", "開脚"), ("legs up", "脚上げ"),
             ("cum inside", "中出し"), ("creampie", "中出し(結果)"), ("cum in pussy", "膣内に精液"),
             ("spread pussy", "くぱぁ"), ("spreading own pussy", "自分でくぱぁ"),
             ("facial", "顔射"), ("tentacle sex", "触手セックス"),
             ("tentacles", "触手")]),
    ("ポーズ", [("standing", "立ち"), ("sitting", "座り"), ("lying", "寝転び"),
              ("on back", "仰向け"), ("kneeling", "膝立ち"), ("squatting", "しゃがみ"),
              ("all fours", "四つん這い"), ("arms up", "両手上げ"),
              ("arms behind back", "後ろ手"), ("hands on hips", "腰に手"),
              ("leaning forward", "前かがみ"), ("waving hand", "手を振る"),
              ("looking at viewer", "こちらを見る"), ("looking back", "振り返り")]),
    ("場所", [("indoors", "屋内"), ("bedroom", "寝室"), ("on bed", "ベッドの上"),
             ("bathroom", "浴室"), ("shower", "シャワー"), ("cafe", "カフェ"),
             ("classroom", "教室"), ("office", "オフィス"), ("outdoors", "屋外"),
             ("street", "街中"), ("park", "公園"), ("beach", "ビーチ"),
             ("night", "夜"), ("sunset", "夕方"), ("library", "図書館"),
             ("hotel room", "ホテル")]),
    ("構図", [("full body", "全身"), ("upper body", "上半身"), ("cowboy shot", "太ももから上"),
             ("close-up", "アップ"), ("face focus", "顔アップ"), ("from front", "正面"),
             ("from side", "横から"), ("from behind", "後ろから"), ("from below", "下から"),
             ("from above", "上から"), ("pov", "主観視点")]),
]
NSFW_CATS = {"脱衣・露出", "状態", "行為"}

SAMPLERS = [
    "er_sde",
    "euler",
    "euler_ancestral",
    "dpmpp_2m",
    "dpmpp_sde",
    "dpmpp_2m_sde",
    "heun",
    "lms",
    "ddpm",
]
SCHEDULERS = ["simple", "normal", "karras", "sgm_uniform", "ddim_uniform", "beta"]

# ---------------------------------------------------------------- comfy api


def comfy_alive():
    try:
        with urllib.request.urlopen(COMFY + "/system_stats", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def find_portable_dir():
    """ComfyUI_windows_portable フォルダを探す (このフォルダ内 → 1階層下まで)。"""
    env = os.environ.get("KANTAN_COMFY_DIR")
    if env and os.path.isdir(env):
        return env
    cand = os.path.join(SCRIPT_DIR, "ComfyUI_windows_portable")
    if os.path.isdir(cand):
        return cand
    try:
        for name in os.listdir(SCRIPT_DIR):
            sub = os.path.join(SCRIPT_DIR, name, "ComfyUI_windows_portable")
            if os.path.isdir(sub):
                return sub
    except OSError:
        pass
    return None


def list_loras():
    """models/loras フォルダ直下の .safetensors 一覧 (ファイル名のみ)。"""
    portable = find_portable_dir()
    if not portable:
        return []
    loras_dir = os.path.join(portable, "ComfyUI", "models", "loras")
    out = []
    try:
        for name in sorted(os.listdir(loras_dir)):
            if name.lower().endswith(".safetensors") and os.path.isfile(os.path.join(loras_dir, name)):
                out.append(name)
    except OSError:
        pass
    return out


def start_comfyui():
    """ComfyUI が落ちていたらポータブル版を起動する。起動できたら True。"""
    if comfy_alive():
        return True
    portable = find_portable_dir()
    if not portable:
        print("[kantan] ComfyUI_windows_portable が見つかりません。先にセットアップしてください。")
        return False
    py = os.path.join(portable, "python_embeded", "python.exe")
    main = os.path.join(portable, "ComfyUI", "main.py")
    if not (os.path.isfile(py) and os.path.isfile(main)):
        print("[kantan] ポータブル版の中身が見つかりません:", portable)
        return False
    print("[kantan] ComfyUI を起動します (初回は1〜2分かかります) ...")
    kwargs = {}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_CONSOLE
    try:
        subprocess.Popen(
            [py, "-s", main, "--windows-standalone-build"],
            cwd=portable,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            **kwargs,
        )
    except Exception as e:
        print("[kantan] ComfyUI の起動に失敗:", e)
        return False
    for _ in range(90):
        if comfy_alive():
            print("[kantan] ComfyUI 起動OK")
            return True
        time.sleep(2)
    print("[kantan] ComfyUI の起動を待機中タイムアウト")
    return False


def build_workflow(p):
    """workflow_anima.json と同じ構成の API 形式ワークフロー。

    p: dict with positive, negative, seed, width, height, steps, cfg,
       sampler, scheduler, lora (filename or ""), lora_strength
    """
    wf = {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": "anima-base-v1.0.safetensors", "weight_dtype": "default"},
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {
                "clip_name": "qwen_3_06b_base.safetensors",
                "type": "stable_diffusion",
                "device": "default",
            },
        },
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": p["positive"], "clip": ["2", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": p["negative"], "clip": ["2", 0]}},
        "6": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": p["width"], "height": p["height"], "batch_size": 1},
        },
        "7": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["1", 0],
                "seed": p["seed"],
                "steps": p["steps"],
                "cfg": p["cfg"],
                "sampler_name": p["sampler"],
                "scheduler": p["scheduler"],
                "positive": ["4", 0],
                "negative": ["5", 0],
                "latent_image": ["6", 0],
                "denoise": 1.0,
            },
        },
        "8": {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["3", 0]}},
        "9": {
            "class_type": "SaveImage",
            "inputs": {"images": ["8", 0], "filename_prefix": "kantan"},
        },
    }
    if p.get("lora"):
        wf["10"] = {
            "class_type": "LoraLoader",
            "inputs": {
                "model": ["1", 0],
                "clip": ["2", 0],
                "lora_name": p["lora"],
                "strength_model": float(p.get("lora_strength", 1.0)),
                "strength_clip": float(p.get("lora_strength", 1.0)),
            },
        }
        wf["7"]["inputs"]["model"] = ["10", 0]
        wf["4"]["inputs"]["clip"] = ["10", 1]
        wf["5"]["inputs"]["clip"] = ["10", 1]
    return wf


def http_json(url, data=None, timeout=30):
    body = None
    headers = {}
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


JOBS = {}  # job_id -> {"status","total","images":[(file,sub,type)],"error"}


def generate_one(params):
    """1枚生成して (filename, subfolder, type) を返す。失敗時は例外。"""
    wf = build_workflow(params)
    res = http_json(COMFY + "/prompt", {"prompt": wf, "client_id": uuid.uuid4().hex})
    prompt_id = res.get("prompt_id")
    if not prompt_id:
        raise RuntimeError("ComfyUI が生成を受け付けませんでした")
    for _ in range(360):  # 最大30分
        time.sleep(5)
        hist = http_json(COMFY + f"/history/{prompt_id}", timeout=15)
        entry = hist.get(prompt_id)
        if not entry:
            continue
        status = entry.get("status", {})
        if status.get("status_str") == "error":
            msgs = status.get("messages", [])
            raise RuntimeError(f"生成エラー: {msgs[-1] if msgs else 'unknown'}")
        for node_out in entry.get("outputs", {}).values():
            for img in node_out.get("images", []):
                return (img["filename"], img.get("subfolder", ""), img.get("type", "output"))
    raise RuntimeError("タイムアウトしました (30分)。ComfyUI 本体の画面を確認してください")


def run_job(job_id, base_params, count):
    try:
        if not comfy_alive() and not start_comfyui():
            JOBS[job_id] = {"status": "error", "total": count, "images": [],
                            "error": "ComfyUI が起動していません。セットアップを確認してください。"}
            return
        images = []
        for i in range(count):
            params = dict(base_params)
            params["seed"] = int(base_params["seed"]) + i
            images.append(generate_one(params))
            JOBS[job_id] = {"status": "running" if i < count - 1 else "done",
                            "total": count, "images": list(images), "error": ""}
        JOBS[job_id] = {"status": "done", "total": count, "images": images, "error": ""}
    except Exception as e:
        job = JOBS.get(job_id, {"total": count, "images": []})
        job.update({"status": "error", "error": str(e)})
        JOBS[job_id] = job


# ---------------------------------------------------------------- web ui

PAGE = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>txt2img かんたん生成 (Anima)</title>
<style>
  body { font-family: sans-serif; margin: 0; background: #1c1c22; color: #eee; }
  .wrap { max-width: 980px; margin: 0 auto; padding: 16px; }
  h1 { font-size: 20px; margin: 8px 0 2px; }
  .sub { color: #aaa; font-size: 13px; margin-bottom: 12px; }
  .presets { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }
  .presets button { padding: 7px 13px; border-radius: 999px; border: 1px solid #555;
    background: #2a2a33; color: #eee; cursor: pointer; font-size: 13px; }
  .presets button.on { background: #7a5af8; border-color: #7a5af8; color: #fff; }
  details { background: #23232b; border: 1px solid #444; border-radius: 10px;
    padding: 10px 12px; margin-bottom: 12px; }
  summary { cursor: pointer; font-size: 14px; }
  .cat { margin-top: 10px; }
  .catname { font-size: 12px; color: #bbb; margin-bottom: 5px; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .chip { padding: 5px 10px; border-radius: 999px; border: 1px solid #555;
    background: #2a2a33; color: #ddd; cursor: pointer; font-size: 12px; }
  .chip.on { background: #7a5af8; border-color: #7a5af8; color: #fff; }
  .brow { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 10px; }
  .brow button { padding: 8px 12px; border-radius: 8px; border: 1px solid #555;
    background: #2a2a33; color: #eee; cursor: pointer; font-size: 13px; }
  textarea { width: 100%; box-sizing: border-box; background: #26262e; color: #eee;
    border: 1px solid #444; border-radius: 8px; padding: 10px; font-size: 14px; }
  label { display: block; font-size: 12px; color: #bbb; margin: 10px 0 4px; }
  .cols { display: flex; gap: 18px; flex-wrap: wrap; }
  .settings { flex: 1 1 300px; min-width: 280px; }
  .outarea { flex: 1 1 340px; min-width: 300px; }
  input[type=number], select { width: 100%; box-sizing: border-box; background: #26262e;
    color: #eee; border: 1px solid #444; border-radius: 8px; padding: 8px; font-size: 14px; }
  input[type=range] { width: 100%; }
  .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .val { color: #fc9; font-size: 12px; }
  #go { width: 100%; margin-top: 16px; padding: 14px; font-size: 17px; border: 0;
    border-radius: 10px; background: #7a5af8; color: #fff; cursor: pointer; }
  #go:disabled { background: #555; cursor: wait; }
  #status { margin: 12px 0; font-size: 14px; color: #fc9; min-height: 20px; }
  #main img { max-width: 100%; border-radius: 10px; background: #111; }
  #gallery { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
  #gallery img { width: 86px; height: 110px; object-fit: cover; border-radius: 6px;
    cursor: pointer; border: 2px solid transparent; }
  #gallery img.on { border-color: #7a5af8; }
  .note { color: #888; font-size: 12px; margin-top: 16px; line-height: 1.6; }
</style>
</head>
<body>
<div class="wrap">
  <h1>txt2img かんたん生成 (Anima)</h1>
  <div class="sub">Stable Diffusion WebUI 風の画面です。プリセットかプロンプトを入れて「生成する」を押すだけ。RTX 3050 では1枚に数分かかります。</div>
  <div class="presets" id="presets"></div>
  <details id="builder">
    <summary>プロンプト作成 (タグを押して組み立てる / エロタグあり)</summary>
    <div id="partcats"></div>
    <label>組み立て結果</label>
    <textarea id="built" rows="4" readonly></textarea>
    <div class="brow">
      <button id="usebuilt" type="button">このプロンプトを使う</button>
      <button id="copybuilt" type="button">コピー</button>
      <button id="randok" type="button">ランダム (通常)</button>
      <button id="randero" type="button">ランダム (エロ)</button>
      <button id="clearbuilt" type="button">全クリア</button>
    </div>
  </details>
  <label>プロンプト (Positive)</label>
  <textarea id="pos" rows="5"></textarea>
  <label>ネガティブプロンプト (Negative)</label>
  <textarea id="neg" rows="3"></textarea>
  <div class="cols">
    <div class="settings">
      <div class="grid2">
        <div>
          <label>サンプラー</label>
          <select id="sampler"></select>
        </div>
        <div>
          <label>スケジューラ</label>
          <select id="scheduler"></select>
        </div>
      </div>
      <label>ステップ数 <span class="val" id="steps_v"></span></label>
      <input type="range" id="steps" min="1" max="60" value="30">
      <label>CFGスケール <span class="val" id="cfg_v"></span></label>
      <input type="range" id="cfg" min="1" max="15" step="0.5" value="4.5">
      <div class="grid2">
        <div>
          <label>幅 (Width)</label>
          <input type="number" id="width" value="896" step="64" min="256" max="1536">
        </div>
        <div>
          <label>高さ (Height)</label>
          <input type="number" id="height" value="1152" step="64" min="256" max="1536">
        </div>
      </div>
      <label>サイズプリセット</label>
      <select id="sizepreset">
        <option value="">(そのまま)</option>
        <option value="896x1152">縦長 896 × 1152</option>
        <option value="768x1024">縦長・軽め 768 × 1024</option>
        <option value="640x896">縦長・最軽量 640 × 896</option>
        <option value="1024x1024">正方形 1024 × 1024</option>
        <option value="1152x896">横長 1152 × 896</option>
      </select>
      <div class="grid2">
        <div>
          <label>生成枚数</label>
          <select id="count">
            <option value="1" selected>1枚</option>
            <option value="2">2枚</option>
            <option value="3">3枚</option>
            <option value="4">4枚</option>
          </select>
        </div>
        <div>
          <label>seed</label>
          <input type="number" id="seed" value="42">
        </div>
      </div>
      <label style="font-size:13px; color:#eee;">
        <input type="checkbox" id="rand" checked> seedを毎回ランダムにする
      </label>
      <label>LoRA (models/loras 内のファイル)</label>
      <select id="lora"><option value="">なし</option></select>
      <label>LoRAの強さ <span class="val" id="lora_v"></span></label>
      <input type="range" id="lora_strength" min="0" max="2" step="0.05" value="1.0">
      <button id="go">生成する</button>
      <div id="status"></div>
    </div>
    <div class="outarea">
      <div id="main"></div>
      <div id="gallery"></div>
      <div class="note">
        生成した画像は ComfyUI の output フォルダにも保存されます (ファイル名は kantan_...)。<br>
        終了するときは、起動に使った黒い画面 (コンソール) を閉じてください。ComfyUI 本体の画面も閉じてOKです。
      </div>
    </div>
  </div>
</div>
<script>
const PRESETS = __PRESETS__;
const NEG = __NEGATIVE__;
const SAMPLERS = __SAMPLERS__;
const SCHEDULERS = __SCHEDULERS__;
const PARTS = __PARTS__;
const NSFW_CATS = __NSFW_CATS__;
const $ = id => document.getElementById(id);
$('neg').value = NEG;
SAMPLERS.forEach(s => { const o = document.createElement('option'); o.value = s; o.textContent = s; $('sampler').appendChild(o); });
SCHEDULERS.forEach(s => { const o = document.createElement('option'); o.value = s; o.textContent = s; $('scheduler').appendChild(o); });
function bindVal(range, label) {
  const f = () => { $(label).textContent = '(' + $(range).value + ')'; };
  $(range).addEventListener('input', f); f();
}
bindVal('steps', 'steps_v'); bindVal('cfg', 'cfg_v'); bindVal('lora_strength', 'lora_v');
$('sizepreset').onchange = () => {
  const v = $('sizepreset').value;
  if (!v) return;
  const [w, h] = v.split('x');
  $('width').value = w; $('height').value = h;
};
let loraList = [];
fetch('/loras').then(r => r.json()).then(list => {
  loraList = list;
  list.forEach(name => {
    const o = document.createElement('option');
    o.value = name; o.textContent = name;
    $('lora').appendChild(o);
  });
}).catch(() => {});
PRESETS.forEach((p, i) => {
  const b = document.createElement('button');
  b.textContent = p.label;
  b.onclick = () => {
    document.querySelectorAll('.presets button').forEach(x => x.classList.remove('on'));
    b.classList.add('on');
    $('pos').value = p.prompt;
    if (p.lora && loraList.includes(p.lora)) {
      $('lora').value = p.lora;
      $('lora_strength').value = p.lora_strength || 1.0;
      $('lora_strength').dispatchEvent(new Event('input'));
    }
  };
  if (i === 0) { b.classList.add('on'); $('pos').value = p.prompt; }
  $('presets').appendChild(b);
});
// ---- プロンプト作成 (タグ組み立て) ----
const selected = new Map();  // catIndex -> Set of tags
function assemble() {
  const tags = [];
  PARTS.forEach((cat, ci) => {
    const set = selected.get(ci);
    if (!set) return;
    cat[1].forEach(pair => { if (set.has(pair[0])) tags.push(pair[0]); });
  });
  $('built').value = 'masterpiece, best quality, score_7' + (tags.length ? ', ' + tags.join(', ') : '');
}
PARTS.forEach((cat, ci) => {
  const wrap = document.createElement('div');
  wrap.className = 'cat';
  const name = document.createElement('div');
  name.className = 'catname';
  name.textContent = cat[0] + (NSFW_CATS.includes(cat[0]) ? ' (エロ)' : '');
  wrap.appendChild(name);
  const chips = document.createElement('div');
  chips.className = 'chips';
  cat[1].forEach(pair => {
    const tag = pair[0];
    const c = document.createElement('button');
    c.type = 'button';
    c.className = 'chip';
    c.textContent = pair[1];
    c.title = tag;
    c.dataset.cat = ci;
    c.dataset.tag = tag;
    c.onclick = () => {
      if (!selected.has(ci)) selected.set(ci, new Set());
      const set = selected.get(ci);
      if (set.has(tag)) { set.delete(tag); c.classList.remove('on'); }
      else { set.add(tag); c.classList.add('on'); }
      assemble();
    };
    chips.appendChild(c);
  });
  wrap.appendChild(chips);
  $('partcats').appendChild(wrap);
});
assemble();
function clearBuilt() {
  selected.clear();
  document.querySelectorAll('.chip.on').forEach(x => x.classList.remove('on'));
  assemble();
}
$('clearbuilt').onclick = clearBuilt;
$('usebuilt').onclick = () => {
  $('pos').value = $('built').value;
  window.scrollTo({top: 0, behavior: 'smooth'});
};
$('copybuilt').onclick = () => {
  if (navigator.clipboard) navigator.clipboard.writeText($('built').value);
};
function pickN(arr, n) {
  const copy = [...arr];
  const out = [];
  while (copy.length && out.length < n) {
    out.push(copy.splice(Math.floor(Math.random() * copy.length), 1)[0]);
  }
  return out;
}
function randomBuild(ero) {
  clearBuilt();
  const plan = ero
    ? [['人物',1,1],['髪',2,3],['目・顔',1,2],['表情',1,1],['体型',1,1],
       ['脱衣・露出',1,2],['状態',0,1],['行為',1,2],['ポーズ',1,1],['場所',1,1],['構図',1,1]]
    : [['人物',1,1],['髪',2,3],['目・顔',1,2],['表情',1,1],['体型',0,1],
       ['服装',1,1],['ポーズ',1,1],['場所',1,1],['構図',1,1]];
  plan.forEach(([name, mn, mx]) => {
    const ci = PARTS.findIndex(c => c[0] === name);
    if (ci < 0) return;
    const n = mn + Math.floor(Math.random() * (mx - mn + 1));
    if (n <= 0) return;
    if (!selected.has(ci)) selected.set(ci, new Set());
    pickN(PARTS[ci][1], n).forEach(pair => selected.get(ci).add(pair[0]));
  });
  document.querySelectorAll('.chip').forEach(c => {
    const set = selected.get(parseInt(c.dataset.cat, 10));
    if (set && set.has(c.dataset.tag)) c.classList.add('on');
  });
  assemble();
}
$('randok').onclick = () => randomBuild(false);
$('randero').onclick = () => randomBuild(true);
// 前回の入力を復元
try {
  const saved = JSON.parse(localStorage.getItem('kantan') || '{}');
  for (const k of ['pos','neg','sampler','scheduler','width','height','count','seed']) {
    if (saved[k] !== undefined && $(k)) $(k).value = saved[k];
  }
  for (const k of ['steps','cfg','lora_strength']) {
    if (saved[k] !== undefined) { $(k).value = saved[k]; $(k).dispatchEvent(new Event('input')); }
  }
} catch (e) {}
function saveSettings() {
  const data = {};
  for (const k of ['pos','neg','sampler','scheduler','width','height','count','seed','steps','cfg','lora_strength']) {
    data[k] = $(k).value;
  }
  try { localStorage.setItem('kantan', JSON.stringify(data)); } catch (e) {}
}
let timer = null;
$('go').onclick = async () => {
  saveSettings();
  let seed = parseInt($('seed').value || '42', 10);
  if ($('rand').checked) {
    seed = Math.floor(Math.random() * 2**31);
    $('seed').value = seed;
  }
  const payload = {
    positive: $('pos').value, negative: $('neg').value,
    seed: seed,
    width: parseInt($('width').value, 10), height: parseInt($('height').value, 10),
    steps: parseInt($('steps').value, 10), cfg: parseFloat($('cfg').value),
    sampler: $('sampler').value, scheduler: $('scheduler').value,
    count: parseInt($('count').value, 10),
    lora: $('lora').value, lora_strength: parseFloat($('lora_strength').value)
  };
  $('go').disabled = true;
  const t0 = Date.now();
  const tick = () => { $('status').textContent = '生成中… ' + Math.floor((Date.now() - t0) / 1000) + '秒経過 (そのまま待ってください)'; };
  tick(); timer = setInterval(tick, 1000);
  try {
    const r = await fetch('/generate', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)});
    const j = await r.json();
    if (!j.job) throw new Error(j.error || '開始できませんでした');
    let shown = 0;
    while (true) {
      await new Promise(s => setTimeout(s, 4000));
      const s = await (await fetch('/status/' + j.job)).json();
      if (s.images && s.images > shown) {
        for (let i = shown; i < s.images; i++) addToGallery(j.job, i, i === 0 && shown === 0);
        shown = s.images;
      }
      if (s.status === 'done') {
        $('status').textContent = 'できました (' + s.images + '枚, seed: ' + seed + '〜)';
        break;
      }
      if (s.status === 'error') throw new Error(s.error || '生成エラー');
    }
  } catch (e) {
    $('status').textContent = 'エラー: ' + e.message;
  } finally {
    clearInterval(timer);
    $('go').disabled = false;
  }
};
function addToGallery(job, idx, showMain) {
  const img = document.createElement('img');
  img.src = '/image/' + job + '/' + idx + '?t=' + Date.now();
  img.onclick = () => {
    document.querySelectorAll('#gallery img').forEach(x => x.classList.remove('on'));
    img.classList.add('on');
    $('main').innerHTML = '';
    const big = document.createElement('img');
    big.src = img.src;
    $('main').appendChild(big);
  };
  $('gallery').prepend(img);
  if (showMain) img.onclick();
}
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            page = PAGE.replace("__PRESETS__", json.dumps(PRESETS, ensure_ascii=False))
            page = page.replace("__NEGATIVE__", json.dumps(NEGATIVE, ensure_ascii=False))
            page = page.replace("__SAMPLERS__", json.dumps(SAMPLERS))
            page = page.replace("__SCHEDULERS__", json.dumps(SCHEDULERS))
            page = page.replace("__PARTS__", json.dumps(PROMPT_PARTS, ensure_ascii=False))
            page = page.replace("__NSFW_CATS__", json.dumps(sorted(NSFW_CATS), ensure_ascii=False))
            self._send(200, page)
        elif path == "/loras":
            self._send(200, json.dumps(list_loras(), ensure_ascii=False), "application/json")
        elif path.startswith("/status/"):
            job_id = path.split("/")[2]
            job = JOBS.get(job_id)
            if not job:
                self._send(404, json.dumps({"status": "error", "error": "job not found"}), "application/json")
            else:
                out = {"status": job["status"], "images": len(job.get("images", [])), "total": job.get("total", 1)}
                if job["status"] == "error":
                    out["error"] = job.get("error", "")
                self._send(200, json.dumps(out), "application/json")
        elif path.startswith("/image/"):
            parts = path.split("/")
            job_id, idx = parts[2], int(parts[3]) if len(parts) > 3 else 0
            job = JOBS.get(job_id)
            if not job or idx >= len(job.get("images", [])):
                self._send(404, "not ready")
                return
            filename, subfolder, typ = job["images"][idx]
            q = urllib.parse.urlencode({"filename": filename, "subfolder": subfolder, "type": typ})
            try:
                with urllib.request.urlopen(COMFY + "/view?" + q, timeout=30) as r:
                    data = r.read()
                    ctype = r.headers.get("Content-Type", "image/png")
                self._send(200, data, ctype)
            except Exception as e:
                self._send(502, f"image fetch failed: {e}", "text/plain; charset=utf-8")
        else:
            self._send(404, "not found", "text/plain; charset=utf-8")

    def do_POST(self):
        if self.path != "/generate":
            self._send(404, "not found", "text/plain; charset=utf-8")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(length).decode("utf-8"))
            params = {
                "positive": str(req["positive"]).strip(),
                "negative": str(req.get("negative", NEGATIVE)),
                "seed": int(req.get("seed", 42)),
                "width": int(req.get("width", 896)),
                "height": int(req.get("height", 1152)),
                "steps": int(req.get("steps", 30)),
                "cfg": float(req.get("cfg", 4.5)),
                "sampler": str(req.get("sampler", "er_sde")),
                "scheduler": str(req.get("scheduler", "simple")),
                "lora": str(req.get("lora", "") or ""),
                "lora_strength": float(req.get("lora_strength", 1.0)),
            }
            count = max(1, min(4, int(req.get("count", 1))))
            if not params["positive"]:
                raise ValueError("positive is empty")
            if params["sampler"] not in SAMPLERS:
                raise ValueError("unknown sampler")
            if params["scheduler"] not in SCHEDULERS:
                raise ValueError("unknown scheduler")
            if params["lora"] and params["lora"] not in list_loras():
                params["lora"] = ""  # フォルダに無い LoRA は無効化
        except Exception as e:
            self._send(400, json.dumps({"error": f"入力が不正です: {e}"}), "application/json")
            return
        job_id = uuid.uuid4().hex
        JOBS[job_id] = {"status": "running", "total": count, "images": [], "error": ""}
        t = threading.Thread(target=run_job, args=(job_id, params, count), daemon=True)
        t.start()
        self._send(200, json.dumps({"job": job_id}), "application/json")


def main():
    s = socket.socket()
    try:
        s.bind((UI_HOST, UI_PORT))
        s.close()
    except OSError:
        print(f"[kantan] ポート {UI_PORT} は使用中です。既に起動しているかもしれません。")
        webbrowser.open(f"http://{UI_HOST}:{UI_PORT}")
        return
    threading.Thread(target=start_comfyui, daemon=True).start()
    server = ThreadingHTTPServer((UI_HOST, UI_PORT), Handler)
    url = f"http://{UI_HOST}:{UI_PORT}"
    print(f"[kantan] かんたん生成UI: {url}")
    print("[kantan] 終了は Ctrl+C (ComfyUI 本体のコンソールも閉じてください)")
    threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
