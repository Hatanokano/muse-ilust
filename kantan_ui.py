# -*- coding: utf-8 -*-
"""
かんたん生成UI (ComfyUI + Anima 用の簡易フロントエンド)

ComfyUI のノード画面の代わりに、プロンプトとボタンだけの簡単な画面を
ブラウザに表示します。裏側では ComfyUI の API を呼んで生成します。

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
import sys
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
        "id": "normal",
        "label": "華・通常",
        "prompt": _HANA_BASE
        + "gentle smile, waving hand, "
        + _HANA_CLOTHES
        + ", looking at viewer. A petite adult woman animal therapist with "
        "coral-red bob hair and round glasses, smiling gently and waving at the viewer.",
    },
    {
        "id": "hypno",
        "label": "華・催眠",
        "prompt": _HANA_BASE
        + "empty eyes, dull eyes, unfocused eyes, vacant stare, blank expression, "
        "expressionless, parted lips, head tilt, limp arms, arms hanging down, dazed, "
        + _HANA_CLOTHES
        + ". A petite adult woman standing limply with vacant unfocused eyes and "
        "a blank expression, her mind completely blank under hypnosis.",
    },
    {
        "id": "aroused",
        "label": "華・発情",
        "prompt": _HANA_BASE
        + "blush, heavy blush, teary eyes, tears, embarrassed, flustered, trembling, "
        "clasped hands, hands together, knees together, wavy mouth, "
        + _HANA_CLOTHES
        + ". A petite adult woman with a deeply flushed face and teary eyes, "
        "trembling with her hands clasped together, overwhelmed and embarrassed.",
    },
    {
        "id": "damage",
        "label": "華・衣服損傷",
        "prompt": _HANA_BASE
        + "torn clothes, ripped clothes, torn sweater, tattered skirt, damaged clothes, "
        "dirty clothes, embarrassed, teary eyes, covering body with arms, crossed arms, "
        + _HANA_CLOTHES
        + ". A petite adult woman whose sweater and skirt are torn and tattered from "
        "an attack, hugging herself with her arms in embarrassment; the damaged clothes "
        "still cover her body.",
    },
    {"id": "free", "label": "自由入力", "prompt": "masterpiece, best quality, score_7, "},
]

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


def build_workflow(positive, negative, seed, width, height):
    """workflow_anima.json と同じ構成の API 形式ワークフロー。"""
    return {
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
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": positive, "clip": ["2", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": negative, "clip": ["2", 0]}},
        "6": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": width, "height": height, "batch_size": 1},
        },
        "7": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["1", 0],
                "seed": seed,
                "steps": 30,
                "cfg": 4.5,
                "sampler_name": "er_sde",
                "scheduler": "simple",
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


def http_json(url, data=None, timeout=30):
    body = None
    headers = {}
    if data is not None:
        body = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


JOBS = {}  # job_id -> {"status": ..., "image": (filename, subfolder, type), "error": str}


def run_job(job_id, positive, negative, seed, width, height):
    try:
        if not comfy_alive():
            if not start_comfyui():
                JOBS[job_id] = {"status": "error", "error": "ComfyUI が起動していません。セットアップを確認してください。"}
                return
        wf = build_workflow(positive, negative, seed, width, height)
        res = http_json(COMFY + "/prompt", {"prompt": wf, "client_id": job_id})
        prompt_id = res.get("prompt_id")
        if not prompt_id:
            JOBS[job_id] = {"status": "error", "error": "ComfyUI が生成を受け付けませんでした。"}
            return
        # 完了までポーリング (RTX 3050 では数分。最大30分待つ)
        for _ in range(360):
            time.sleep(5)
            hist = http_json(COMFY + f"/history/{prompt_id}", timeout=15)
            entry = hist.get(prompt_id)
            if not entry:
                continue
            status = entry.get("status", {})
            if status.get("status_str") == "error":
                msgs = status.get("messages", [])
                JOBS[job_id] = {"status": "error", "error": f"生成エラー: {msgs[-1] if msgs else 'unknown'}"}
                return
            outputs = entry.get("outputs", {})
            for node_out in outputs.values():
                for img in node_out.get("images", []):
                    JOBS[job_id] = {
                        "status": "done",
                        "image": (img["filename"], img.get("subfolder", ""), img.get("type", "output")),
                    }
                    return
        JOBS[job_id] = {"status": "error", "error": "タイムアウトしました (30分)。ComfyUI 本体の画面を確認してください。"}
    except Exception as e:
        JOBS[job_id] = {"status": "error", "error": f"通信エラー: {e}"}


# ---------------------------------------------------------------- web ui

PAGE = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>かんたん生成 (Anima)</title>
<style>
  body { font-family: sans-serif; margin: 0; background: #1c1c22; color: #eee; }
  .wrap { max-width: 760px; margin: 0 auto; padding: 16px; }
  h1 { font-size: 20px; margin: 8px 0 4px; }
  .sub { color: #aaa; font-size: 13px; margin-bottom: 14px; }
  .presets { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
  .presets button { padding: 8px 14px; border-radius: 999px; border: 1px solid #555;
    background: #2a2a33; color: #eee; cursor: pointer; font-size: 14px; }
  .presets button.on { background: #7a5af8; border-color: #7a5af8; color: #fff; }
  textarea { width: 100%; box-sizing: border-box; background: #26262e; color: #eee;
    border: 1px solid #444; border-radius: 8px; padding: 10px; font-size: 14px; }
  label { display: block; font-size: 13px; color: #bbb; margin: 12px 0 6px; }
  .row { display: flex; gap: 12px; flex-wrap: wrap; align-items: end; }
  .row > div { flex: 1; min-width: 140px; }
  input[type=number], select { width: 100%; box-sizing: border-box; background: #26262e;
    color: #eee; border: 1px solid #444; border-radius: 8px; padding: 9px; font-size: 14px; }
  #go { width: 100%; margin-top: 18px; padding: 14px; font-size: 17px; border: 0;
    border-radius: 10px; background: #7a5af8; color: #fff; cursor: pointer; }
  #go:disabled { background: #555; cursor: wait; }
  #status { margin: 14px 0; font-size: 14px; color: #fc9; min-height: 20px; }
  #result img { max-width: 100%; border-radius: 10px; margin-top: 8px; }
  .note { color: #888; font-size: 12px; margin-top: 16px; line-height: 1.6; }
</style>
</head>
<body>
<div class="wrap">
  <h1>かんたん生成 (Anima)</h1>
  <div class="sub">プリセットを選んで「生成する」を押すだけ。RTX 3050 では1枚に数分かかります。</div>
  <div class="presets" id="presets"></div>
  <label>描きたい内容 (Positive)</label>
  <textarea id="pos" rows="6"></textarea>
  <label>避けたい内容 (Negative) ※基本そのままでOK</label>
  <textarea id="neg" rows="3"></textarea>
  <div class="row">
    <div>
      <label>seed (数字を変えると別の絵に)</label>
      <input type="number" id="seed" value="42">
    </div>
    <div>
      <label>　</label>
      <label style="margin:0; font-size:14px; color:#eee;">
        <input type="checkbox" id="rand" checked> 毎回ランダム
      </label>
    </div>
    <div>
      <label>サイズ</label>
      <select id="size">
        <option value="896x1152" selected>896 × 1152 (標準)</option>
        <option value="768x1024">768 × 1024 (軽め)</option>
        <option value="640x896">640 × 896 (最軽量)</option>
      </select>
    </div>
  </div>
  <button id="go">生成する</button>
  <div id="status"></div>
  <div id="result"></div>
  <div class="note">
    生成した画像は ComfyUI の output フォルダにも保存されます。<br>
    終了するときは、起動に使った黒い画面 (コンソール) を閉じてください。ComfyUI 本体の画面も閉じてOKです。
  </div>
</div>
<script>
const PRESETS = __PRESETS__;
const NEG = __NEGATIVE__;
const presetsEl = document.getElementById('presets');
const posEl = document.getElementById('pos');
const negEl = document.getElementById('neg');
negEl.value = NEG;
PRESETS.forEach((p, i) => {
  const b = document.createElement('button');
  b.textContent = p.label;
  b.onclick = () => {
    document.querySelectorAll('.presets button').forEach(x => x.classList.remove('on'));
    b.classList.add('on');
    posEl.value = p.prompt;
  };
  if (i === 0) { b.classList.add('on'); posEl.value = p.prompt; }
  presetsEl.appendChild(b);
});
const statusEl = document.getElementById('status');
const resultEl = document.getElementById('result');
const goBtn = document.getElementById('go');
goBtn.onclick = async () => {
  const [w, h] = document.getElementById('size').value.split('x').map(Number);
  let seed = parseInt(document.getElementById('seed').value || '42', 10);
  if (document.getElementById('rand').checked) {
    seed = Math.floor(Math.random() * 2**31);
    document.getElementById('seed').value = seed;
  }
  goBtn.disabled = true;
  resultEl.innerHTML = '';
  statusEl.textContent = '生成中… (数分かかります。そのまま待ってください)';
  try {
    const r = await fetch('/generate', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({positive: posEl.value, negative: negEl.value, seed, width: w, height: h})
    });
    const j = await r.json();
    if (!j.job) throw new Error(j.error || '開始できませんでした');
    while (true) {
      await new Promise(s => setTimeout(s, 4000));
      const s = await (await fetch('/status/' + j.job)).json();
      if (s.status === 'done') {
        statusEl.textContent = 'できました (seed: ' + seed + ')';
        resultEl.innerHTML = '<img src="/image/' + j.job + '?t=' + Date.now() + '">';
        break;
      }
      if (s.status === 'error') throw new Error(s.error || '生成エラー');
    }
  } catch (e) {
    statusEl.textContent = 'エラー: ' + e.message;
  } finally {
    goBtn.disabled = false;
  }
};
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
        if self.path == "/" or self.path.startswith("/?"):
            page = PAGE.replace("__PRESETS__", json.dumps(PRESETS, ensure_ascii=False))
            page = page.replace("__NEGATIVE__", json.dumps(NEGATIVE, ensure_ascii=False))
            self._send(200, page)
        elif self.path.startswith("/status/"):
            job_id = self.path.split("/")[2].split("?")[0]
            job = JOBS.get(job_id)
            if not job:
                self._send(404, json.dumps({"status": "error", "error": "job not found"}), "application/json")
            else:
                out = {"status": job["status"]}
                if job["status"] == "error":
                    out["error"] = job.get("error", "")
                self._send(200, json.dumps(out), "application/json")
        elif self.path.startswith("/image/"):
            job_id = self.path.split("/")[2].split("?")[0]
            job = JOBS.get(job_id)
            if not job or job.get("status") != "done":
                self._send(404, "not ready")
                return
            filename, subfolder, typ = job["image"]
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
            positive = str(req["positive"]).strip()
            negative = str(req.get("negative", NEGATIVE))
            seed = int(req.get("seed", 42))
            width = int(req.get("width", 896))
            height = int(req.get("height", 1152))
            if not positive:
                raise ValueError("positive is empty")
        except Exception as e:
            self._send(400, json.dumps({"error": f"入力が不正です: {e}"}), "application/json")
            return
        job_id = uuid.uuid4().hex
        JOBS[job_id] = {"status": "running"}
        t = threading.Thread(target=run_job, args=(job_id, positive, negative, seed, width, height), daemon=True)
        t.start()
        self._send(200, json.dumps({"job": job_id}), "application/json")


def main():
    # ポート使用中チェック (二重起動防止)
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
