"""Ayarlar penceresi 'Ön Değerler' sekmesi ve UDF kenar boşluğu ayar yardımcıları."""

import tkinter as tk
from typing import Any
import customtkinter as ctk

SETTING_UDF_MIN_LEFT_MARGIN_CM = "udf_min_left_margin_cm"
DEFAULT_UDF_MIN_LEFT_MARGIN_CM = 2.5
MIN_UDF_LEFT_MARGIN_CM = 0.0
MAX_UDF_LEFT_MARGIN_CM = 6.0
CM_TO_PT = 72.0 / 2.54


def parse_udf_min_left_margin_cm(raw_val: Any, default: float = DEFAULT_UDF_MIN_LEFT_MARGIN_CM) -> float:
    """Virgül veya nokta içeren cm değerini güvenli [0.0, 6.0] aralığına dönüştürür."""
    text = str(raw_val if raw_val is not None else "").strip().replace(",", ".")
    if not text:
        return default
    try:
        val = float(text)
    except (TypeError, ValueError):
        return default
    clamped = max(MIN_UDF_LEFT_MARGIN_CM, min(MAX_UDF_LEFT_MARGIN_CM, val))
    return round(clamped, 2)


def format_cm_value(val: float) -> str:
    """Santimetre değerini gereksiz sıfırlar olmadan kısa biçimde döndürür."""
    rounded = round(float(val or 0.0), 2)
    text = f"{rounded:.2f}".rstrip("0").rstrip(".")
    return text or "0"


def load_udf_min_left_margin_cm(db: Any, fallback_obj: Any = None) -> float:
    """UDF minimum sol kenar boşluğu eşiğini veritabanından veya ana pencereden okur."""
    if db is not None and hasattr(db, "get_setting"):
        try:
            raw = str(db.get_setting(SETTING_UDF_MIN_LEFT_MARGIN_CM, "") or "").strip()
            if raw != "":
                return parse_udf_min_left_margin_cm(raw, DEFAULT_UDF_MIN_LEFT_MARGIN_CM)
        except Exception:
            pass
    if fallback_obj is not None and hasattr(fallback_obj, "udf_min_left_margin_cm"):
        return parse_udf_min_left_margin_cm(
            getattr(fallback_obj, "udf_min_left_margin_cm"), DEFAULT_UDF_MIN_LEFT_MARGIN_CM
        )
    return DEFAULT_UDF_MIN_LEFT_MARGIN_CM


def save_udf_min_left_margin_cm(db: Any, value_cm: float) -> float:
    """UDF minimum sol kenar boşluğu eşiğini güvenli aralığa sıkıştırıp veritabanına kaydeder."""
    safe_val = parse_udf_min_left_margin_cm(value_cm, DEFAULT_UDF_MIN_LEFT_MARGIN_CM)
    if db is not None and hasattr(db, "set_setting"):
        try:
            db.set_setting(SETTING_UDF_MIN_LEFT_MARGIN_CM, f"{safe_val:.2f}")
        except Exception:
            pass
    return safe_val


def build_defaults_tab(dialog: Any, parent: Any) -> None:
    """Ayarlar penceresinin 'Ön Değerler' sekmesindeki UDF kenar boşluğu ayarlarını oluşturur."""
    card = ctk.CTkFrame(parent, corner_radius=8)
    card.pack(fill="x", padx=8, pady=(8, 10))

    ctk.CTkLabel(
        card,
        text="UDF Belge Okuyucu Kenar Boşluğu",
        font=ctk.CTkFont(size=13, weight="bold"),
        anchor="w",
    ).pack(fill="x", padx=14, pady=(12, 8))

    row = ctk.CTkFrame(card, fg_color="transparent")
    row.pack(fill="x", padx=14, pady=(2, 8))

    ctk.CTkLabel(
        row,
        text="Minimum Sol Kenar Boşluğu (cm):",
        font=ctk.CTkFont(size=13),
        anchor="w",
    ).pack(side="left", padx=(0, 10))

    ctk.CTkButton(
        row,
        text="−",
        width=30,
        height=28,
        command=lambda: dialog._step_udf_min_left_margin(-0.1),
    ).pack(side="left", padx=(0, 6))

    dialog.udf_min_left_margin_var = tk.StringVar(
        value=format_cm_value(dialog._working_udf_min_left_margin_cm)
    )
    dialog.udf_min_left_margin_entry = ctk.CTkEntry(
        row,
        textvariable=dialog.udf_min_left_margin_var,
        width=84,
        height=28,
        justify="center",
    )
    dialog.udf_min_left_margin_entry.pack(side="left", padx=(0, 6))
    dialog.udf_min_left_margin_entry.bind(
        "<FocusOut>", lambda _e: dialog._sync_udf_min_left_margin_from_entry()
    )
    dialog.udf_min_left_margin_entry.bind(
        "<Return>", lambda _e: dialog._sync_udf_min_left_margin_from_entry()
    )

    ctk.CTkButton(
        row,
        text="+",
        width=30,
        height=28,
        command=lambda: dialog._step_udf_min_left_margin(0.1),
    ).pack(side="left", padx=(0, 10))

    ctk.CTkButton(
        row,
        text=f"Varsayılan ({format_cm_value(DEFAULT_UDF_MIN_LEFT_MARGIN_CM)} cm)",
        width=136,
        height=28,
        fg_color="#455a64",
        hover_color="#546e7a",
        command=dialog._reset_udf_min_left_margin,
    ).pack(side="left")

    ctk.CTkLabel(
        card,
        text=(
            "Bir UDF (.udf) belgesi açıldığında sol kenar boşluğu bu değerden küçükse "
            "size onay sorulur; onaylarsanız yalnızca okuyucu görünümünde (ve o pencereden "
            "alınan PDF çıktısında) bu değere ayarlanır.\n"
            "Diskteki orijinal .udf dosyası hiçbir durumda değiştirilmez. "
            "Kontrolü kapatmak için 0 girin (geçerli aralık: 0–6 cm)."
        ),
        font=ctk.CTkFont(size=12),
        text_color="#90a4ae",
        anchor="w",
        justify="left",
        wraplength=760,
    ).pack(fill="x", padx=14, pady=(2, 14))
