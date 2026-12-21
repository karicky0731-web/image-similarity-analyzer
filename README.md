# 画像類似度比較アプリ

画像2枚を MS-SSIM、PSNR、MSE、NMSE で評価します。ブラウザー版はインストール不要で、Python版はDICOMの読み込みに対応します。

## ブラウザー版

`image_similarity.html` を保存してブラウザーで開きます。画像データは端末内で処理され、外部へ送信されません。MS-SSIMのダウンスケール段数は1〜5から選択できます。

ブラウザー版のDICOM対応は、非圧縮Little Endianの8/16-bitモノクロまたはRGBです。圧縮DICOMはPython版を使用してください。

## Python版

Python 3.10以上を用意し、次を実行します。

```sh
python -m pip install -r requirements.txt
python image_compare_app.py
```

Windowsでは `run_windows.bat` でも起動できます。`build_windows.bat` を実行すると、PyInstallerで `dist/ImageSimilarityAnalyzer.exe` を生成します。

Python版のDICOM画素読み込みにはpydicomを使います。圧縮転送構文を扱うには、形式に合ったデコーダーを別途入れる必要があります。pydicomの[圧縮画素データ対応表](https://pydicom.github.io/pydicom/stable/guides/user/image_data_handlers.html)を参照してください。

## 指標

- 入力をRGB 8-bit相当の `[0, 1]` に正規化します。画像サイズが異なる場合は比較できません。
- MSEはRGB画素誤差の二乗平均です。
- NMSEは `sum((参照 - 比較)^2) / sum(参照^2)` です。参照画像が全黒で比較画像に差がある場合は無限大になります。
- PSNRはピーク値1.0を使い、dBで表示します。
- MS-SSIMは標準5段階重みを使い、選択した段数と画像サイズで計算可能な段数の小さい方を使います。

