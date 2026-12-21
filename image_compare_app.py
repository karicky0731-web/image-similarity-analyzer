"""Desktop image quality comparison tool: MS-SSIM, PSNR, MSE and NMSE."""
from __future__ import annotations

import math
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path

import numpy as np
from PIL import Image, ImageTk
from scipy.ndimage import gaussian_filter
import pydicom


WEIGHTS = np.array([0.0448, 0.2856, 0.3001, 0.2363, 0.1333], dtype=np.float64)


def load_pixels(path: str) -> np.ndarray:
    if Path(path).suffix.lower() in {".dcm", ".dicom"}:
        ds = pydicom.dcmread(path)
        raw = np.asarray(ds.pixel_array)
        if raw.ndim == 3 and getattr(ds, "SamplesPerPixel", 1) == 1:
            raw = raw[0]  # first frame of a multi-frame monochrome DICOM
        if raw.ndim == 2:
            raw = raw.astype(np.float64)
            lo, hi = float(raw.min()), float(raw.max())
            raw = np.zeros_like(raw) if hi <= lo else (raw - lo) / (hi - lo)
            if getattr(ds, "PhotometricInterpretation", "") == "MONOCHROME1":
                raw = 1.0 - raw
            return np.repeat(raw[:, :, None], 3, axis=2)
        if raw.ndim == 3 and raw.shape[-1] >= 3:
            raw = raw[..., :3].astype(np.float64)
            lo, hi = float(raw.min()), float(raw.max())
            return np.zeros_like(raw) if hi <= lo else (raw - lo) / (hi - lo)
        raise ValueError("このDICOM画像の画素形式には対応していません。")
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB"), dtype=np.float64) / 255.0


def ms_ssim(a: np.ndarray, b: np.ndarray, requested_levels: int = 5) -> float:
    """Five-scale MS-SSIM for RGB images in [0, 1], using an 11x11 Gaussian."""
    if a.shape != b.shape:
        raise ValueError("画像の幅と高さが一致していません。")
    # For small images use as many scales as fit, renormalizing standard weights.
    levels = min(max(1, requested_levels), 5, max(1, int(math.floor(math.log2(min(a.shape[:2]) / 11))) + 1))
    weights = WEIGHTS[:levels].copy()
    weights /= weights.sum()
    cs_values: list[float] = []
    luminance = 1.0
    c1, c2 = 0.01**2, 0.03**2
    for level in range(levels):
        mu_a = gaussian_filter(a, sigma=(1.5, 1.5, 0), mode="reflect")
        mu_b = gaussian_filter(b, sigma=(1.5, 1.5, 0), mode="reflect")
        aa = gaussian_filter(a * a, sigma=(1.5, 1.5, 0), mode="reflect") - mu_a * mu_a
        bb = gaussian_filter(b * b, sigma=(1.5, 1.5, 0), mode="reflect") - mu_b * mu_b
        ab = gaussian_filter(a * b, sigma=(1.5, 1.5, 0), mode="reflect") - mu_a * mu_b
        aa, bb = np.maximum(aa, 0), np.maximum(bb, 0)
        cs = (2 * ab + c2) / (aa + bb + c2)
        lum = (2 * mu_a * mu_b + c1) / (mu_a * mu_a + mu_b * mu_b + c1)
        cs_mean = float(np.mean(cs))
        if level == levels - 1:
            luminance = float(np.mean(lum))
        cs_values.append(cs_mean)
        if level < levels - 1:
            h, w = a.shape[:2]
            a = np.asarray(Image.fromarray(np.uint8(np.clip(a, 0, 1) * 255)).resize((max(1, w // 2), max(1, h // 2)), Image.Resampling.BOX), dtype=np.float64) / 255
            b = np.asarray(Image.fromarray(np.uint8(np.clip(b, 0, 1) * 255)).resize((max(1, w // 2), max(1, h // 2)), Image.Resampling.BOX), dtype=np.float64) / 255
    result = max(luminance, 0.0) ** weights[-1]
    for v, weight in zip(cs_values[:-1], weights[:-1]):
        result *= max(v, 0.0) ** weight
    return float(result)


def metrics(reference: np.ndarray, test: np.ndarray, levels: int = 5) -> dict[str, float]:
    if reference.shape != test.shape:
        raise ValueError("画像の幅と高さが一致していません。")
    diff = reference - test
    mse = float(np.mean(diff * diff))
    denom = float(np.sum(reference * reference))
    nmse = float(np.sum(diff * diff) / denom) if denom else (0.0 if not np.any(diff) else math.inf)
    psnr = math.inf if mse == 0 else 10 * math.log10(1.0 / mse)
    return {"MS-SSIM": ms_ssim(reference, test, levels), "PSNR": psnr, "MSE": mse, "NMSE": nmse}


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Image Similarity Analyzer")
        self.geometry("940x680")
        self.minsize(760, 560)
        self.paths: list[str | None] = [None, None]
        self.images: list[np.ndarray | None] = [None, None]
        self.photos: list[ImageTk.PhotoImage | None] = [None, None]
        self._build()

    def _build(self) -> None:
        root = ttk.Frame(self, padding=16)
        root.pack(fill="both", expand=True)
        ttk.Label(root, text="画像類似度比較", font=("Segoe UI", 19, "bold")).pack(anchor="w")
        ttk.Label(root, text="2枚の画像を読み込み、MS-SSIM・PSNR・MSE・NMSEを計算します。", foreground="#555").pack(anchor="w", pady=(2, 14))
        panels = ttk.Frame(root)
        panels.pack(fill="both", expand=True)
        self.preview_labels = []
        self.path_labels = []
        for i, title in enumerate(("参照画像", "比較画像")):
            panel = ttk.LabelFrame(panels, text=title, padding=10)
            panel.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0 if i else 8))
            button = ttk.Button(panel, text="画像を選択…", command=lambda n=i: self.choose(n))
            button.pack(anchor="w")
            path = ttk.Label(panel, text="未選択", wraplength=390, foreground="#666")
            path.pack(anchor="w", pady=6)
            preview = ttk.Label(panel, text="プレビュー", anchor="center")
            preview.pack(fill="both", expand=True, pady=(4, 0))
            self.path_labels.append(path)
            self.preview_labels.append(preview)
        panels.columnconfigure((0, 1), weight=1, uniform="image")
        panels.rowconfigure(0, weight=1)
        actions = ttk.Frame(root)
        actions.pack(fill="x", pady=12)
        ttk.Button(actions, text="比較する", command=self.compare).pack(side="left")
        ttk.Label(actions, text="MS-SSIM段数:").pack(side="left", padx=(18, 4))
        self.levels = tk.StringVar(value="5")
        ttk.Combobox(actions, textvariable=self.levels, values=("1", "2", "3", "4", "5"), width=3, state="readonly").pack(side="left")
        self.status = ttk.Label(actions, text="画像を2枚選択してください。", foreground="#555")
        self.status.pack(side="left", padx=12)
        result = ttk.LabelFrame(root, text="評価結果", padding=10)
        result.pack(fill="x")
        self.results = {}
        for i, name in enumerate(("MS-SSIM", "PSNR", "MSE", "NMSE")):
            cell = ttk.Frame(result, padding=6)
            cell.grid(row=0, column=i, sticky="ew")
            ttk.Label(cell, text=name, font=("Segoe UI", 10, "bold")).pack(anchor="w")
            value = ttk.Label(cell, text="—", font=("Segoe UI", 12))
            value.pack(anchor="w", pady=(3, 0))
            self.results[name] = value
            result.columnconfigure(i, weight=1)
        ttk.Label(root, text="※ NMSE = Σ(参照−比較)² / Σ(参照²)。MS-SSIM段数は画像サイズにより自動で上限調整します。DICOMはpydicomで読み込みます。", foreground="#666").pack(anchor="w", pady=(8, 0))

    def choose(self, index: int) -> None:
        filename = filedialog.askopenfilename(title="画像を選択", filetypes=[("画像・DICOM", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp *.dcm *.dicom"), ("すべてのファイル", "*.*")])
        if not filename:
            return
        try:
            pixels = load_pixels(filename)
            self.paths[index], self.images[index] = filename, pixels
            self.path_labels[index].configure(text=f"{Path(filename).name}  ({pixels.shape[1]} × {pixels.shape[0]})")
            preview = Image.fromarray(np.uint8(np.clip(pixels, 0, 1) * 255), mode="RGB")
            preview.thumbnail((410, 370))
            self.photos[index] = ImageTk.PhotoImage(preview)
            self.preview_labels[index].configure(image=self.photos[index], text="")
            for label in self.results.values():
                label.configure(text="—")
            self.status.configure(text="画像を2枚選択してください。")
        except Exception as exc:
            messagebox.showerror("画像を開けません", str(exc))

    def compare(self) -> None:
        if self.images[0] is None or self.images[1] is None:
            messagebox.showinfo("画像が必要です", "比較する画像を2枚選択してください。")
            return
        try:
            result = metrics(self.images[0], self.images[1], int(self.levels.get()))
            self.results["MS-SSIM"].configure(text=f"{result['MS-SSIM']:.6f}")
            self.results["PSNR"].configure(text="∞ dB" if math.isinf(result["PSNR"]) else f"{result['PSNR']:.4f} dB")
            self.results["MSE"].configure(text=f"{result['MSE']:.10f}")
            self.results["NMSE"].configure(text="∞" if math.isinf(result["NMSE"]) else f"{result['NMSE']:.10f}")
            self.status.configure(text="評価が完了しました。")
        except Exception as exc:
            messagebox.showerror("比較できません", str(exc))


if __name__ == "__main__":
    App().mainloop()

