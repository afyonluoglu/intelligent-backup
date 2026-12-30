"""Program genelindeki tüm ttk.Treeview tabloları için merkezi font boyutu, satır yüksekliği ve Ayarlar UI yardımcıları."""

from tkinter import ttk
from typing import Any, Optional, Set, Tuple
import customtkinter as ctk

SETTING_TABLE_FONT_SIZE = "table_font_size"
DEFAULT_TABLE_FONT_SIZE = 12
MIN_TABLE_FONT_SIZE = 8
MAX_TABLE_FONT_SIZE = 22
TABLE_FONT_FAMILY = "Segoe UI"

KNOWN_TREEVIEW_STYLES: Tuple[str, ...] = (
    "Treeview",
    "Explorer.Treeview",
    "AdvSearch.Treeview",
    "AnalysisList.Treeview",
    "BatchProf.Treeview",
    "BatchSum.Treeview",
    "BatchCopySum.Treeview",
    "CopyDialog.Treeview",
    "MaskList.Treeview",
    "MenuEditor.Treeview",
    "ProfileRules.Treeview",
    "ShortcutTable.Treeview",
    "UsbManage.Treeview",
    "PropTable.Treeview",
    "ReportTable.Treeview",
    "TreeMapDetail.Treeview",
    "RestorePrev.Treeview",
    "Restore.Treeview",
    "StorageDash.Treeview",
    "DocxFont.Treeview",
    "DocxJump.Treeview",
    "DocxSearch.Treeview",
    "DocxToc.Treeview",
    "PdfInsp.Treeview",
    "PdfLegal.Treeview",
    "PdfSearch.Treeview",
    "PdfScript.Treeview",
    "PdfToc.Treeview",
    "PdfNotes.Treeview",
    "PdfTbl.Treeview",
    "UdfToc.Treeview",
)

_ACTIVE_TABLE_FONT_SIZE: int = DEFAULT_TABLE_FONT_SIZE
_REGISTERED_TREEVIEW_STYLES: Set[str] = set(KNOWN_TREEVIEW_STYLES)


def normalize_table_font_size(value: Any, default: int = DEFAULT_TABLE_FONT_SIZE) -> int:
    """Verilen tablo font boyutunu izin verilen [MIN, MAX] tam sayı aralığına sıkıştırır."""
    try:
        parsed = int(round(float(value)))
    except (TypeError, ValueError):
        parsed = int(default)
    return max(MIN_TABLE_FONT_SIZE, min(MAX_TABLE_FONT_SIZE, parsed))


def compute_table_rowheight(font_size: Optional[int] = None) -> int:
    """Verilen tablo font boyutuna göre dengeli satır yüksekliği (piksel) hesaplar."""
    sz = _ACTIVE_TABLE_FONT_SIZE if font_size is None else normalize_table_font_size(font_size)
    return max(22, int(round(sz * 2.45)))


def get_table_font_size() -> int:
    """Program genelinde etkin olan merkezi tablo font boyutunu (pt) döndürür."""
    return _ACTIVE_TABLE_FONT_SIZE


def get_table_body_font(font_size: Optional[int] = None) -> Tuple[str, int]:
    """Tablo satırları için merkezi font demetini döndürür."""
    sz = _ACTIVE_TABLE_FONT_SIZE if font_size is None else normalize_table_font_size(font_size)
    return (TABLE_FONT_FAMILY, sz)


def get_table_heading_font(font_size: Optional[int] = None) -> Tuple[str, int, str]:
    """Tablo sütun başlıkları için merkezi kalın font demetini döndürür."""
    sz = _ACTIVE_TABLE_FONT_SIZE if font_size is None else normalize_table_font_size(font_size)
    return (TABLE_FONT_FAMILY, sz, "bold")


def register_treeview_style(style_name: str) -> str:
    """Verilen Treeview (veya *.Heading) stil adını merkezi kayıt listesine ekler ve gövde adını döndürür."""
    raw = str(style_name or "Treeview").strip()
    base = raw[:-8] if raw.endswith(".Heading") else raw
    if not base:
        base = "Treeview"
    _REGISTERED_TREEVIEW_STYLES.add(base)
    return base


def apply_table_font_size(size: Any, style: Optional[ttk.Style] = None) -> int:
    """Merkezi tablo font boyutunu günceller ve kayıtlı tüm ttk.Treeview başlık/satır stillerine canlı uygular."""
    global _ACTIVE_TABLE_FONT_SIZE
    norm = normalize_table_font_size(size)
    _ACTIVE_TABLE_FONT_SIZE = norm
    body_font = (TABLE_FONT_FAMILY, norm)
    heading_font = (TABLE_FONT_FAMILY, norm, "bold")
    row_h = compute_table_rowheight(norm)
    try:
        st = style if style is not None else ttk.Style()
        for style_name in sorted(_REGISTERED_TREEVIEW_STYLES):
            st.configure(style_name, font=body_font, rowheight=row_h)
            st.configure(f"{style_name}.Heading", font=heading_font)
    except Exception:
        pass
    return norm


def load_table_font_size(db: Any = None, default: int = DEFAULT_TABLE_FONT_SIZE) -> int:
    """Kayıtlı tablo font boyutunu veritabanından okur ve normalize ederek döndürür."""
    raw = None
    if db is not None and hasattr(db, "get_setting"):
        raw = db.get_setting(SETTING_TABLE_FONT_SIZE, "")
    if raw is None or str(raw).strip() == "":
        return normalize_table_font_size(default)
    return normalize_table_font_size(raw, default=default)


def load_and_apply_table_font_size(db: Any = None, style: Optional[ttk.Style] = None) -> int:
    """Veritabanındaki tablo font boyutunu okuyup tüm kayıtlı Treeview stillerine uygular."""
    return apply_table_font_size(load_table_font_size(db), style=style)


def save_table_font_size(db: Any, size: Any) -> int:
    """Tablo font boyutunu veritabanına kalıcı olarak kaydeder."""
    norm = normalize_table_font_size(size)
    if db is not None and hasattr(db, "set_setting"):
        db.set_setting(SETTING_TABLE_FONT_SIZE, str(norm))
    return norm


def init_table_font_state(dialog: Any) -> int:
    """Ayarlar penceresi için başlangıç ve çalışma kopyası tablo font boyutlarını hazırlar."""
    init_sz = load_table_font_size(getattr(dialog, "db", None), default=get_table_font_size())
    dialog._initial_table_font_size = init_sz
    dialog._working_table_font_size = init_sz
    return init_sz


def build_table_font_row(dialog: Any, parent: Any) -> None:
    """Ayarlar penceresindeki Arayüz sekmesine 'Tablo Font Boyutu' kaydırıcısını ekler."""
    row = ctk.CTkFrame(parent, fg_color="transparent")
    row.pack(fill="x", pady=(0, 8))
    ctk.CTkLabel(row, text="Tablo Font Boyutu:", width=140, anchor="w").pack(side="left")

    def _update(new_val: Any) -> None:
        """Kaydırıcı veya +/- düğmeleriyle değişen değeri çalışma kopyasına ve etikete yansıtır."""
        norm = normalize_table_font_size(new_val)
        dialog._working_table_font_size = norm
        dialog.table_font_slider.set(norm)
        dialog.table_font_size_lbl.configure(text=f"{norm} pt")

    ctk.CTkButton(
        row, text="−", width=30, height=28,
        command=lambda: _update(dialog._working_table_font_size - 1),
    ).pack(side="left", padx=(0, 6))
    dialog.table_font_slider = ctk.CTkSlider(
        row,
        from_=MIN_TABLE_FONT_SIZE,
        to=MAX_TABLE_FONT_SIZE,
        number_of_steps=MAX_TABLE_FONT_SIZE - MIN_TABLE_FONT_SIZE,
        width=180,
        command=lambda v: _update(v),
    )
    dialog.table_font_slider.pack(side="left", padx=(0, 6))
    ctk.CTkButton(
        row, text="+", width=30, height=28,
        command=lambda: _update(dialog._working_table_font_size + 1),
    ).pack(side="left", padx=(0, 8))
    dialog.table_font_size_lbl = ctk.CTkLabel(
        row, text=f"{dialog._working_table_font_size} pt", width=48, font=ctk.CTkFont(size=12, weight="bold")
    )
    dialog.table_font_size_lbl.pack(side="left")
    dialog.table_font_slider.set(dialog._working_table_font_size)


def apply_table_font_from_dialog(dialog: Any, persist: bool) -> int:
    """Ayarlar penceresindeki çalışma tablo font boyutunu canlı uygular ve istenirse kaydeder."""
    sz = normalize_table_font_size(getattr(dialog, "_working_table_font_size", DEFAULT_TABLE_FONT_SIZE))
    apply_table_font_size(sz)
    if persist:
        save_table_font_size(getattr(dialog, "db", None), sz)
    return sz


def restore_table_font_from_dialog(dialog: Any) -> int:
    """Ayarlar penceresi iptal edildiğinde ilk tablo font boyutunu geri yükler."""
    return apply_table_font_size(getattr(dialog, "_initial_table_font_size", DEFAULT_TABLE_FONT_SIZE))
