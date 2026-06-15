# BMS Nexus

BMS Nexus は、beatorajaの `score.db` を読み込み、項目応答理論（IRT）を用いてあなたの地力に合わせた「適正な推奨譜面（リコメンド）」や「逆リコメンド」を提示するツールです。

## 特徴
- **パーソナライズされたリコメンド機能**
  あなたの現在のクリア状況を分析し、最適な練習曲（未クリア曲）を確率順に提示します。
- **逆リコメンド機能**
  すでにクリア済みの楽曲の中から、他のユーザーのクリア状況と比較して「クリア難易度が低い（特攻しやすい）」楽曲を提示します。
- **beatoraja連携（カスタムフォルダ自動生成）**
  算出した推奨譜面を、beatorajaで直接読み込める形式（JSON）で動的出力します。URLをbeatorajaのカスタムフォルダに登録するだけで、常に最新の推奨譜面フォルダがゲーム内でプレイ可能になります。
- **推定難易度一覧**
  各難易度表（発狂BMS、Stella、Satellite）に登録されている全譜面の推定難易度（EASY、NORMAL、HARD、FC基準）をサクッと確認できるダッシュボード機能も備えています。

## 動作要件
- OS: Windows 10 / 11
- Python 3.8 以上
- beatoraja の `score.db`

## 導入手順

1. リポジトリをクローンするか、ZIPでダウンロードして展開します。
2. コマンドプロンプト等でディレクトリを開き、必要なライブラリをインストールします。
   ```bash
   pip install -r requirements.txt
   ```
3. `launcher.py` を実行します。
   ```bash
   py -3 launcher.py
   ```
4. 初回起動時は「Select score.db」ボタンをクリックし、beatorajaの `score.db`（通常は `beatoraja/player/名前/score.db`）を選択します。
5. 「Launch Server & Open UI」をクリックすると、ブラウザが開き BMS Nexus のダッシュボードが表示されます。

## beatorajaへのカスタムフォルダ追加手順

BMS Nexusを起動した状態で、ダッシュボードの上部に表示されている「難易度表URL」をコピーします。

- 例: `http://127.0.0.1:5000/table/normal/table.html`

beatoraja側で以下の設定を行います：
1. beatorajaを起動（または設定画面を開く）
2. `Folder` タブを開く
3. カスタムフォルダURL一覧の欄に、コピーしたURLを貼り付ける
4. 難易度表を更新すると、`BMS Nexus NORMAL` などのフォルダが追加されます。

※ `EASY`, `NORMAL`, `HARD` それぞれの推奨フォルダが利用可能です。

## ライセンス

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
