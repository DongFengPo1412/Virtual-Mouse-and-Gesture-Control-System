# Virtual Mouse and Gesture Control — 導入と操作

[简体中文](setup.zh-CN.md) · [English](setup.en.md) · **日本語** · [概要](../README_JA.md)

<a id="structure"></a>

## 構成と環境

```text
.
├── main.py
├── src/
│   ├── gui_app.py
│   ├── hand_detector.py
│   └── mouse_controller.py
├── requirements.txt
├── LICENSE
└── docs/   # 三言語ガイドと既存画像
```

Tkinter を利用できる Python 3.10 の仮想環境を用意し、カメラと OS 入力の権限を確認してください。MediaPipe 0.10.21 は `mp.solutions.hands` に対応します。`cv2` の競合を避けるため、OpenCV は `opencv-contrib-python` だけをインストールします。以下の検出器テストでは、カメラを開かずに黒い画像を 1 枚処理します。

<a id="operation"></a>

## 起動と操作

```powershell
python -m pip install -r requirements.txt
python -m pip check
python -c "import numpy as np; from src.hand_detector import HandDetector; d = HandDetector(); d.findHands(np.zeros((480, 640, 3), np.uint8)); d.hands.close()"
python main.py
```

ルートから起動します。初期操作は有効、カメラ0／640×480固定要求で、選択メニューはありません。スイッチは検出／表示、平滑度を上げると遅く、XY感度は活動域を縮めます。両軸の感度の初期値は 1.50 で、水平方向の余白は 133 ピクセル、垂直方向は 114 ピクセルです。

起動時にカメラ 0 を開けない場合、操作スイッチが無効になり、再起動を促す表示が出ます。接続、カメラの権限、他のアプリによる使用状況を確認してから再起動してください。接続後の一時的なフレーム取得失敗ではボタンを解放し、再試行します。左右の分類が欠けた場合は `N/A` と表示し、有効なランドマークの処理を続けます。

人差し指で移動、親指とのピンチ保持で左・ドラッグ、離して解放します。右は移動条件を外して親指と中指です。3指を伸ばし小指を曲げて上下移動するとスクロールし、中心域で止まります。Escは主窓を閉じ、プレビューでは操作を停止します。表示を消しても検出は止まりません。

<a id="lifecycle"></a>

## 停止と終了

主ウィンドウのEscは終了、OpenCV画面のEscは操作を停止し、プレビューを閉じます。GUIから再開すると、表示設定がオンの場合にプレビューが再び開きます。停止、手なし・無効、読込失敗、終了は共通解放を使います。左ボタンの解放に2回続けて失敗すると、パネルに「左键释放失败」と表示して制御を停止します。検出中の再有効化時とアプリ終了時に解放を再試行します。検出スレッドが異常終了した場合は、スイッチが無効になるためアプリを再起動してください。終了時にも警告が出る場合は、物理マウスの左ボタンを押してから離してください。撮像スレッドのjoinは1秒までで、すべてのブロッキングドライバを即停止できる保証ではありません。

<a id="checks"></a>

## 検査と今後

```powershell
python -B -m unittest discover -s tests -v
```

ドラッグ解放、再試行、終了時の警告、撮像失敗、右ピンチ保持、無効座標・尺度、画面範囲、入力例外、スレッド終了の40件を偽バックエンドで確認し、OSイベントは送っていません。対象環境で物理入力への復帰、角FAILSAFE、Esc、撮像異常を検証してください。旧性能値を今回の実測とはしません。
