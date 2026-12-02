# ローカル Anima キット (ComfyUI + Anima)

自分の Windows PC の中だけで AI 画像生成 (ComfyUI + Anima) を動かすための一式です。
セットアップが終われば、**完全ローカル・オフライン**で動きます。生成が外部サーバーに送られることはありません。

## フォルダの中身

| ファイル | 内容 |
|---|---|
| `setup.ps1` | ComfyUI 本体と Anima モデルを自動ダウンロード・配置するスクリプト |
| `かんたん生成.bat` | **簡単UIの起動用**。ダブルクリックで ComfyUI と簡単画面が立ち上がる |
| `kantan_ui.py` | かんたん生成.bat から呼ばれる簡易UI本体 (プロンプトとボタンだけの画面) |
| `workflow_anima.json` | ComfyUI に読み込む Anima 用ワークフロー |
| `prompts_hana.txt` | キャラ「月読 華」のプロンプト集 (通常/催眠/発情/衣服損傷) |
| `README.md` | このファイル |

## 前提

- Windows 10 / 11 (64bit)
- **NVIDIA 製 GPU、VRAM 6GB 以上** ― このキットは **GeForce RTX 3050 Laptop GPU (VRAM 6GB) で動作確認想定**です。6GB は Anima (約 2B パラメータの軽量モデル) の下限ラインですが、動作可能です。その代わり生成はゆっくりで、**1枚あたり数分**かかります。解像度は **896×1152 を上限推奨**とし、それ以上は VRAM 不足になりやすいので避けてください
- NVIDIA ドライバは新しめのもの推奨
- **7-Zip** (ComfyUI の配布ファイル `.7z` の展開に必要です。未導入の場合、セットアップスクリプトが途中で案内を出して止まります → https://www.7-zip.org/)
- ディスク空き容量: **15GB 以上**あると安心です
  - ダウンロード量の内訳: ComfyUI 本体 約 2.0GB + Anima モデル 3 点 約 5.6GB = 約 7.7GB (展開後はさらに増えます)

## セットアップ

1. このフォルダ (`local_anima_kit`) を PC の好きな場所に置きます (パスに日本語や空白が少ない場所が無難です)。
2. フォルダの中で PowerShell を開きます (エクスプローラーのアドレスバーに `powershell` と打つとその場所で開けます)。
3. 次を実行します。

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

4. GPU 名と VRAM が表示され、ComfyUI とモデル 3 点のダウンロード・配置が自動で進みます (合計約 7.7GB あるので、回線によっては時間がかかります)。
5. 各モデルはファイルサイズで検証され、`OK` と出れば正常です。途中で止まっても、もう一度実行すれば続きから再開します (取得済みの物はスキップされます)。

### 実行ポリシーで弾かれた場合

`setup.ps1` をそのまま実行しようとして

> このシステムではスクリプトの実行が無効になっているため…

というエラーが出る場合は、上記のように `-ExecutionPolicy Bypass` を付けて実行してください (その場限りで許可されます)。
毎回付けるのが面倒な場合は、次で現在のユーザーだけ許可を変えられます。

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

また、ダウンロードしたスクリプトがブロック扱いになる場合は次も試してください。

```powershell
Unblock-File .\setup.ps1
```

### モデルの配置場所 (自動で置かれます)

```
ComfyUI_windows_portable\ComfyUI\models\
  diffusion_models\anima-base-v1.0.safetensors   (約 4.2GB)
  text_encoders\qwen_3_06b_base.safetensors      (約 1.2GB)
  vae\qwen_image_vae.safetensors                 (約 0.25GB)
```

## セットアップ (手動・スクリプトを使わない方法)

`setup.ps1` を実行する代わりに、ブラウザのダウンロードだけで揃える方法です。借り物 PC など、スクリプト実行を避けたい場合はこちらをどうぞ。置き場所は USB メモリ / 外付け SSD の中でも構いません。

1. **ComfyUI 本体** を公式 GitHub からダウンロードします。
   - https://github.com/Comfy-Org/ComfyUI/releases/latest を開き、Assets の中にある **`ComfyUI_windows_portable_nvidia.7z`** (約 2GB) をダウンロードします。
   - 7-Zip で展開すると `ComfyUI_windows_portable` フォルダができます。これが本体一式です。
2. **Anima モデル 3 点** を Hugging Face からダウンロードし、本体の中の所定フォルダに置きます (フォルダがなければ作ってください)。
   - `anima-base-v1.0.safetensors` (約 4.2GB)
     https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/diffusion_models/anima-base-v1.0.safetensors
     → `ComfyUI_windows_portable\ComfyUI\models\diffusion_models\` へ
   - `qwen_3_06b_base.safetensors` (約 1.2GB)
     https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/text_encoders/qwen_3_06b_base.safetensors
     → `ComfyUI_windows_portable\ComfyUI\models\text_encoders\` へ
   - `qwen_image_vae.safetensors` (約 0.25GB)
     https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/vae/qwen_image_vae.safetensors
     → `ComfyUI_windows_portable\ComfyUI\models\vae\` へ
3. このリポジトリの `workflow_anima.json` と `prompts_hana.txt` を、使いやすい場所に置いておきます。
4. あとは下の「起動方法」からそのまま進めば生成できます。

## かんたん生成UI (おすすめ)

ComfyUI のノード画面を使わずに、**Stable Diffusion WebUI (AUTOMATIC1111) 風**の「プロンプト + 設定 + 生成ボタン」の画面で生成できます。

1. セットアップ完了後、**`かんたん生成.bat` をダブルクリック**します。
2. ComfyUI が起動していなければ自動で起動し、ブラウザに画面 (http://127.0.0.1:8190) が開きます (初回は ComfyUI の起動に1〜2分かかります)。
3. 画面の構成 (SD WebUI とほぼ同じ並びです):
   - プリセット (華・通常 / 催眠 / 発情 / 衣服損傷 / むせ・通常 / 自由入力) を選ぶとプロンプトが入ります
   - プロンプト / ネガティブプロンプト欄
   - サンプラー / スケジューラ / ステップ数 / CFGスケール のスライダーとプルダウン
   - 幅・高さとサイズプリセット、生成枚数 (1〜4枚、seed連番)、seed (ランダム切替つき)
   - **LoRA 選択**: `models/loras` に置いた LoRA がプルダウンに出ます。強さもスライダーで調整できます (「むせ・通常」プリセットは Muse LoRA があれば自動で選びます)
   - 生成結果は右側に大きく表示され、下にギャラリー (履歴) が並びます。入力内容はブラウザに記憶されます
   - **プロンプト作成機能**: 画面上部の「プロンプト作成」を開くと、カテゴリ別タグ (人物/髪/表情/服装/ポーズ/場所/構図 + エロ系の 脱衣・露出/状態/行為、全180タグ) をクリックで選んでプロンプトを組み立てられます。「このプロンプトを使う」で生成欄へ反映、「ランダム (通常)」「ランダム (エロ)」ボタンで自動組み立てもできます
4. 終了は、bat の黒い画面と ComfyUI の黒い画面を閉じればOKです。

生成画像はこの画面にも表示され、ComfyUI の `output` フォルダにも保存されます (ファイル名は `kantan_...`)。

## 起動方法 (ComfyUI の画面を直接使う場合)

1. `ComfyUI_windows_portable\run_nvidia_gpu.bat` をダブルクリックします。
2. 黒い画面 (コンソール) に `To see the GUI go to: http://127.0.0.1:8188` と出たら起動完了です。
3. ブラウザで **http://127.0.0.1:8188** を開きます。
4. このフォルダの `workflow_anima.json` をブラウザ画面へ **ドラッグ＆ドロップ** するとワークフローが読み込まれます (メニューの Workflow → Open からでも可)。
5. 右上の **Queue** ボタンを押すと生成が始まります。生成結果は `ComfyUI_windows_portable\ComfyUI\output` フォルダに保存されます。RTX 3050 Laptop (6GB) では 896×1152・30ステップで **1枚あたり数分**が目安です。
6. 終わるときはコンソールの画面で `Ctrl + C` を押すか、ウィンドウを閉じます。

### VRAM が足りないとき (6GB 環境向け)

生成中に `CUDA out of memory` が出る、または極端に遅い場合は、次を試してください。

1. **解像度を下げる**: EmptyLatentImage ノードを 768×1024 や 640×896 にします (上限推奨は 896×1152)。
2. **他の GPU アプリを閉じる**: ブラウザの動画再生やゲームなど、VRAM を使うものを終了します。
3. **`--lowvram` で起動する**: ComfyUI を VRAM 節約モードで動かします。モデルを少しずつ GPU に読み込むため遅くなりますが、6GB でも安定します。
   - `ComfyUI_windows_portable\run_nvidia_gpu.bat` をコピーして `run_nvidia_gpu_lowvram.bat` を作ります。
   - メモ帳で開き、`main.py` の後ろに ` --lowvram` を足して保存します。

     変更前: `.\python_embeded\python.exe -s ComfyUI\main.py --windows-standalone-build`
     変更後: `.\python_embeded\python.exe -s ComfyUI\main.py --windows-standalone-build --lowvram`

   - 以後はこの `run_nvidia_gpu_lowvram.bat` から起動します。
4. **モデルのオフロードについて**: ComfyUI は標準でもメモリ管理が自動で、入りきらないモデルは RAM 側へ退避 (オフロード) します。`--lowvram` はその退避をより積極的に行う指定です。まずは通常起動で試し、不足する場合だけ `--lowvram` を使ってください。

## プロンプトの書き換え方

- 画面上の **Positive** ノードのテキストが「描きたい内容」、**Negative** ノードが「避けたい内容」です。
- `prompts_hana.txt` にキャラ「月読 華」のブロックが 4 種 (通常 / 催眠 / 発情 / 衣服損傷) 入っているので、ブロックごと Positive に貼り替えて使ってください。ネガティブは共通のものを Negative に入れます。
- Anima は Danbooru タグと自然な文章の併用が効きます。先頭の `masterpiece, best quality, score_7,` は品質指定なので基本そのままにしてください。
- 解像度は EmptyLatentImage ノードで変更できます (初期値 896×1152)。6GB 環境では 896×1152 が上限推奨で、VRAM が足りないと感じたら 768×1024 などに下げてください。
- KSampler の seed を変えると別の絵になります (`randomize` だと毎回ランダム)。

## LoRA を使う場合

- `.safetensors` の LoRA ファイルを次に置きます。

```
ComfyUI_windows_portable\ComfyUI\models\loras\
```

- ワークフロー上で UNETLoader と KSampler の間に **LoraLoader** ノードを挟み、置いたファイルを選ぶと有効になります。
- 注意: sd-scripts 形式で学習された Anima 用 LoRA は、そのままでは ComfyUI で読み込まれない (無言で無視される) ことがあります。その場合は ComfyUI 形式への変換が必要です。
- **ChatGPT風 (gpt-image-2) LoRA**: Civitai の「Style > gpt-image-2」(Anima版) を ComfyUI 形式に変換した `gpt-image-2_anima-base1_v1-1_comfy.safetensors` を `models/loras` に置き、簡易UIの LoRA 欄で選びます。プロンプトにトリガー **`@gpt-image-2`** を入れるのが必須です。強さはまず 1.0、画が荒れるようなら 0.8 前後に下げてください。

## 補足

- セットアップ (ダウンロード) のときだけインターネット接続が必要です。**セットアップ後は完全ローカル・オフラインで動作します。**
- Anima は CircleStone Labs / Comfy Org のモデルで、ライセンスは非商用系です。生成した画像の扱いはモデル配布ページ (Hugging Face: circlestone-labs/Anima) の条件を確認してください。
- ComfyUI 本体は公式 GitHub Releases (comfyanonymous/ComfyUI、現 Comfy-Org/ComfyUI) の Windows Portable NVIDIA 版を、セットアップ実行時点の最新版で取得します。
