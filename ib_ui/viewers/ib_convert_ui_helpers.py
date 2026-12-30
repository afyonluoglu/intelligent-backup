"""Ana ekran ve görüntüleyiciler için DOCX/MD/HTML -> PDF, görsel biçim/PDF/OCR ve çoklu PDF birleştirme UI yardımcıları."""

import os
import threading
from tkinter import filedialog, messagebox
from typing import Any, Callable, Dict, List, Optional, Sequence

from ib_core.ib_doc_pdf_export import (
    export_docx_to_pdf_file,
    export_html_file_to_pdf,
    export_markdown_file_to_pdf,
)
from ib_core.ib_image_converter import (
    SUPPORTED_IMAGE_CONVERT_EXTS,
    convert_image_file,
    convert_images_to_pdf,
    export_image_ocr_to_text,
)
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_pdf_ops import merge_pdf_files
from ib_core.ib_safety_utils import get_session_preview_dir, resolve_app_local_file_path


def _resolve_single_item_then(
    app: Any,
    item_info: Optional[Dict[str, Any]],
    status_msg: str,
    callback: Callable[[str], None],
) -> None:
    """Seçili öğe yerel diskteyse doğrudan, MTP cihazındaysa geçici klasöre çekip callback(path) çağırır."""
    if not app or not item_info or item_info.get("is_folder"):
        return
    name = str(item_info.get("name") or "")
    dev = getattr(app, "current_device", None)
    direct = str(item_info.get("full_path") or "").strip()
    local_path = direct if (direct and os.path.isfile(direct)) else resolve_app_local_file_path(app, name, device=dev)

    if local_path and os.path.isfile(local_path):
        callback(local_path)
        return

    if dev and dev.get("type") == "MTP":
        parts = list(getattr(app, "current_folder_parts", []) or [])
        if hasattr(app, "set_status_text"):
            app.set_status_text(status_msg.format(name=name))

        def _worker() -> None:
            try:
                tmp_path = MTPService.fetch_item_to_temp(
                    dev, parts, name, get_session_preview_dir(),
                    timeout_sec=10.0, poll_interval=0.2,
                )
                app.after(0, lambda p=tmp_path: callback(p))
            except Exception as exc:
                app.after(
                    0,
                    lambda err=exc: messagebox.showerror(
                        "Dosya Açılamadı",
                        f"MTP cihazından dosya okunamadı:\n{err}",
                        parent=app,
                    ),
                )

        threading.Thread(target=_worker, daemon=True).start()
        return

    messagebox.showwarning("Dosya Bulunamadı", f"'{name}' dosyası yerel diskte bulunamadı.", parent=app)


def _collect_local_paths_for_multi(app: Any, items: Sequence[Dict[str, Any]], allowed_exts: Sequence[str]) -> List[str]:
    """Çoklu seçimdeki yerel dosya yollarını verilen uzantılara göre doğrular ve sıralı liste döndürür."""
    allowed = {e.lower() for e in allowed_exts}
    dev = getattr(app, "current_device", None)
    paths: List[str] = []
    for it in items or ():
        if not isinstance(it, dict) or it.get("is_folder"):
            continue
        name = str(it.get("name") or "")
        if os.path.splitext(name)[1].lower() not in allowed:
            continue
        direct = str(it.get("full_path") or "").strip()
        local_path = direct if (direct and os.path.isfile(direct)) else resolve_app_local_file_path(app, name, device=dev)
        if local_path and os.path.isfile(local_path):
            paths.append(local_path)
    return paths


def _ask_open_pdf_after(parent: Any, pdf_path: str, page_count: int, ask_preview: bool) -> None:
    """PDF oluşturulduktan sonra istenirse yerleşik PDF Okuyucu penceresinde açmayı önerir."""
    if not ask_preview:
        return
    if messagebox.askyesno(
        "PDF Oluşturuldu",
        f"PDF dosyası başarıyla oluşturuldu ({page_count} sayfa):\n{pdf_path}\n\n"
        "Oluşturulan PDF'i PDF Okuyucu'da açmak ister misiniz?",
        parent=parent,
    ):
        from ib_ui.viewers.ib_pdf_viewer_dialog import PdfViewerDialog

        PdfViewerDialog(parent, pdf_path, {"name": os.path.basename(pdf_path), "full_path": pdf_path})


def _prompt_pdf_dest(parent: Any, src_path: str, stem_fallback: str = "belge") -> str:
    """Tek bir kaynak dosya için PDF kayıt konumu diyalogu açar."""
    stem = os.path.splitext(os.path.basename(src_path))[0] or stem_fallback
    return filedialog.asksaveasfilename(
        parent=parent,
        title="PDF Olarak Kaydet",
        defaultextension=".pdf",
        initialdir=os.path.dirname(src_path),
        initialfile=f"{stem}.pdf",
        filetypes=[("PDF Belgesi", "*.pdf"), ("Tüm Dosyalar", "*.*")],
    )


def convert_docx_path_to_pdf_ui(parent: Any, docx_path: str, dest_path: str = "", ask_preview: bool = True) -> str:
    """Verilen .docx dosyasını MS Word gerekmeden yüksek sadakatli aranabilir A4 PDF olarak kaydeder."""
    if not docx_path or not os.path.isfile(docx_path):
        messagebox.showwarning("Dosya Bulunamadı", f"Word dosyası bulunamadı:\n{docx_path}", parent=parent)
        return ""
    target = str(dest_path or "").strip() or _prompt_pdf_dest(parent, docx_path, "word_belgesi")
    if not target:
        return ""
    ok, page_count, err = export_docx_to_pdf_file(docx_path, target)
    if not ok:
        messagebox.showerror("PDF Oluşturma Hatası", err or "Word dosyası PDF'e dönüştürülemedi.", parent=parent)
        return ""
    if hasattr(parent, "set_status_text"):
        parent.set_status_text(f"📕 PDF kaydedildi ({page_count} sayfa): {os.path.basename(target)}")
    _ask_open_pdf_after(parent, target, page_count, ask_preview)
    return target


def convert_docx_item_to_pdf_ui(app: Any, item_info: Optional[Dict[str, Any]]) -> None:
    """Ana tabloda seçilen yerel veya MTP cihazındaki .docx dosyasını PDF olarak kaydeder."""
    _resolve_single_item_then(
        app, item_info, "PDF oluşturmak için Word belgesi getiriliyor: {name}",
        lambda p: convert_docx_path_to_pdf_ui(app, p),
    )


def convert_md_path_to_pdf_ui(parent: Any, md_path: str, dest_path: str = "", ask_preview: bool = True) -> str:
    """Verilen Markdown (.md/.markdown) dosyasını açık tema A4 PDF olarak kaydeder."""
    if not md_path or not os.path.isfile(md_path):
        messagebox.showwarning("Dosya Bulunamadı", f"Markdown dosyası bulunamadı:\n{md_path}", parent=parent)
        return ""
    target = str(dest_path or "").strip() or _prompt_pdf_dest(parent, md_path, "markdown")
    if not target:
        return ""
    ok, page_count, err = export_markdown_file_to_pdf(md_path, target)
    if not ok:
        messagebox.showerror("PDF Oluşturma Hatası", err or "Markdown dosyası PDF'e dönüştürülemedi.", parent=parent)
        return ""
    if hasattr(parent, "set_status_text"):
        parent.set_status_text(f"📕 PDF kaydedildi ({page_count} sayfa): {os.path.basename(target)}")
    _ask_open_pdf_after(parent, target, page_count, ask_preview)
    return target


def convert_md_item_to_pdf_ui(app: Any, item_info: Optional[Dict[str, Any]]) -> None:
    """Ana tabloda seçilen yerel veya MTP cihazındaki Markdown dosyasını PDF olarak kaydeder."""
    _resolve_single_item_then(
        app, item_info, "PDF oluşturmak için Markdown belgesi getiriliyor: {name}",
        lambda p: convert_md_path_to_pdf_ui(app, p),
    )


def convert_html_path_to_pdf_ui(parent: Any, html_path: str, dest_path: str = "", ask_preview: bool = True) -> str:
    """Verilen HTML (.html/.htm) dosyasını gömülü/göreli görselleriyle A4 PDF olarak kaydeder."""
    if not html_path or not os.path.isfile(html_path):
        messagebox.showwarning("Dosya Bulunamadı", f"HTML dosyası bulunamadı:\n{html_path}", parent=parent)
        return ""
    target = str(dest_path or "").strip() or _prompt_pdf_dest(parent, html_path, "html_belgesi")
    if not target:
        return ""
    ok, page_count, err = export_html_file_to_pdf(html_path, target)
    if not ok:
        messagebox.showerror("PDF Oluşturma Hatası", err or "HTML dosyası PDF'e dönüştürülemedi.", parent=parent)
        return ""
    if hasattr(parent, "set_status_text"):
        parent.set_status_text(f"📕 PDF kaydedildi ({page_count} sayfa): {os.path.basename(target)}")
    _ask_open_pdf_after(parent, target, page_count, ask_preview)
    return target


def convert_html_item_to_pdf_ui(app: Any, item_info: Optional[Dict[str, Any]]) -> None:
    """Ana tabloda seçilen yerel veya MTP cihazındaki HTML dosyasını PDF olarak kaydeder."""
    _resolve_single_item_then(
        app, item_info, "PDF oluşturmak için HTML belgesi getiriliyor: {name}",
        lambda p: convert_html_path_to_pdf_ui(app, p),
    )


def convert_image_path_format_ui(parent: Any, image_path: str, dest_path: str = "", ask_preview: bool = True) -> str:
    """Verilen görseli hedef uzantıya göre farklı görsel biçimine veya tek sayfa A4 PDF'e dönüştürür."""
    if not image_path or not os.path.isfile(image_path):
        messagebox.showwarning("Dosya Bulunamadı", f"Görsel dosyası bulunamadı:\n{image_path}", parent=parent)
        return ""
    stem = os.path.splitext(os.path.basename(image_path))[0] or "gorsel"
    target = str(dest_path or "").strip()
    if not target:
        target = filedialog.asksaveasfilename(
            parent=parent,
            title="Görseli Farklı Biçime Dönüştür",
            defaultextension=".png",
            initialdir=os.path.dirname(image_path),
            initialfile=f"{stem}.png",
            filetypes=[
                ("PNG Görseli", "*.png"),
                ("JPEG Görseli", "*.jpg *.jpeg"),
                ("WebP Görseli", "*.webp"),
                ("BMP Görseli", "*.bmp"),
                ("TIFF Görseli", "*.tif *.tiff"),
                ("ICO İkonu", "*.ico"),
                ("PDF Belgesi", "*.pdf"),
                ("Tüm Dosyalar", "*.*"),
            ],
        )
    if not target:
        return ""
    if os.path.splitext(target)[1].lower() == ".pdf":
        ok, page_cnt, err = convert_images_to_pdf([image_path], target)
        if not ok:
            messagebox.showerror("PDF Oluşturma Hatası", err or "Görsel PDF'e dönüştürülemedi.", parent=parent)
            return ""
        if hasattr(parent, "set_status_text"):
            parent.set_status_text(f"📕 PDF kaydedildi: {os.path.basename(target)}")
        _ask_open_pdf_after(parent, target, page_cnt, ask_preview)
        return target

    ok, saved, err = convert_image_file(image_path, target)
    if not ok:
        messagebox.showerror("Dönüştürme Hatası", err or "Görsel dönüştürülemedi.", parent=parent)
        return ""
    if hasattr(parent, "set_status_text"):
        parent.set_status_text(f"🖼️ Dönüştürüldü: {os.path.basename(saved)}")
    return saved


def convert_image_item_format_ui(app: Any, item_info: Optional[Dict[str, Any]]) -> None:
    """Ana tabloda seçilen yerel veya MTP görselini farklı biçime veya PDF'e dönüştürür."""
    _resolve_single_item_then(
        app, item_info, "Dönüştürmek için görsel getiriliyor: {name}",
        lambda p: convert_image_path_format_ui(app, p),
    )


def convert_image_path_to_txt_ocr_ui(parent: Any, image_path: str, dest_path: str = "") -> str:
    """Verilen görsel üzerinde Windows yerleşik Türkçe OCR çalıştırıp UTF-8 .txt dosyasına kaydeder."""
    if not image_path or not os.path.isfile(image_path):
        messagebox.showwarning("Dosya Bulunamadı", f"Görsel dosyası bulunamadı:\n{image_path}", parent=parent)
        return ""
    stem = os.path.splitext(os.path.basename(image_path))[0] or "gorsel"
    target = str(dest_path or "").strip()
    if not target:
        target = filedialog.asksaveasfilename(
            parent=parent,
            title="Görseli Metne Çevir (OCR .txt)",
            defaultextension=".txt",
            initialdir=os.path.dirname(image_path),
            initialfile=f"{stem}.txt",
            filetypes=[("Metin Dosyası", "*.txt"), ("Tüm Dosyalar", "*.*")],
        )
    if not target:
        return ""
    ok, char_cnt, lang_tag, err = export_image_ocr_to_text(image_path, target)
    if not ok:
        messagebox.showerror("OCR Hatası", err or "Görselden metin tanınamadı.", parent=parent)
        return ""
    if hasattr(parent, "set_status_text"):
        extra = f" ({lang_tag})" if lang_tag else ""
        parent.set_status_text(f"📝 OCR kaydedildi: {os.path.basename(target)} ({char_cnt:,} karakter{extra})")
    return os.path.abspath(target)


def convert_image_item_to_txt_ocr_ui(app: Any, item_info: Optional[Dict[str, Any]]) -> None:
    """Ana tabloda seçilen yerel veya MTP görselini OCR ile .txt dosyasına çevirir."""
    _resolve_single_item_then(
        app, item_info, "OCR için görsel getiriliyor: {name}",
        lambda p: convert_image_path_to_txt_ocr_ui(app, p),
    )


def convert_images_items_to_pdf_ui(
    app: Any,
    items: Sequence[Dict[str, Any]],
    dest_path: str = "",
    ask_preview: bool = True,
) -> str:
    """Ana tabloda seçili birden fazla yerel görseli tek bir A4 PDF dosyasında birleştirir."""
    paths = _collect_local_paths_for_multi(app, items, tuple(SUPPORTED_IMAGE_CONVERT_EXTS))
    if not paths:
        messagebox.showwarning(
            "Yerel Görsel Bulunamadı",
            "PDF oluşturmak için en az bir yerel görsel dosyası seçilmelidir.",
            parent=app,
        )
        return ""
    target = str(dest_path or "").strip()
    if not target:
        target = filedialog.asksaveasfilename(
            parent=app,
            title="Görsellerden PDF Oluştur",
            defaultextension=".pdf",
            initialdir=os.path.dirname(paths[0]),
            initialfile="gorseller.pdf",
            filetypes=[("PDF Belgesi", "*.pdf"), ("Tüm Dosyalar", "*.*")],
        )
    if not target:
        return ""
    ok, page_cnt, err = convert_images_to_pdf(paths, target)
    if not ok:
        messagebox.showerror("PDF Oluşturma Hatası", err or "Görsellerden PDF oluşturulamadı.", parent=app)
        return ""
    if hasattr(app, "set_status_text"):
        parent_name = os.path.basename(target)
        app.set_status_text(f"📕 {page_cnt} görsel PDF olarak birleştirildi: {parent_name}")
    _ask_open_pdf_after(app, target, page_cnt, ask_preview)
    return target


def merge_selected_pdf_items_ui(
    app: Any,
    items: Sequence[Dict[str, Any]],
    dest_path: str = "",
    ask_preview: bool = True,
) -> str:
    """Ana tabloda seçili birden fazla yerel PDF dosyasını tek bir PDF dosyasında birleştirir."""
    paths = _collect_local_paths_for_multi(app, items, (".pdf",))
    if len(paths) < 2:
        messagebox.showwarning(
            "Yetersiz PDF Seçimi",
            "Birleştirme işlemi için en az 2 yerel PDF dosyası seçilmelidir.",
            parent=app,
        )
        return ""
    target = str(dest_path or "").strip()
    if not target:
        target = filedialog.asksaveasfilename(
            parent=app,
            title="PDF Dosyalarını Birleştir",
            defaultextension=".pdf",
            initialdir=os.path.dirname(paths[0]),
            initialfile="birlesik.pdf",
            filetypes=[("PDF Belgesi", "*.pdf"), ("Tüm Dosyalar", "*.*")],
        )
    if not target:
        return ""
    ok, total_pages, err = merge_pdf_files(paths, target)
    if not ok:
        messagebox.showerror("PDF Birleştirme Hatası", err or "PDF dosyaları birleştirilemedi.", parent=app)
        return ""
    if hasattr(app, "set_status_text"):
        app.set_status_text(f"📕 {len(paths)} PDF birleştirildi ({total_pages} sayfa): {os.path.basename(target)}")
    _ask_open_pdf_after(app, target, total_pages, ask_preview)
    return target
