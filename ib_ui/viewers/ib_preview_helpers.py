"""Ortak ön izleme motoru için sabitler, ZIP arşiv inceleme ve metin içi arama vurgulama yardımcıları."""

import io
import os
import tkinter as tk
import zipfile

from ib_core.ib_mtp_service import MTPService

ZIP_PREVIEW_EXTS = frozenset({".zip"})
ZIP_PREVIEW_MAX_ENTRIES = 500
ASYNC_DOCX_PREVIEW_THRESHOLD_BYTES = 2 * 1024 * 1024
PREVIEW_DOCX_MAX_ELEMENTS = 50
PREVIEW_DOCX_MAX_IMAGES = 4
PREVIEW_UDF_MAX_CHARS = 120_000
SEARCH_TEXT_PREVIEW_BYTES = 64 * 1024


def inspect_zip_archive(source, max_entries=ZIP_PREVIEW_MAX_ENTRIES):
    """ZIP arşivinin merkez dizinini içerik açmadan okuyup özet istatistikleri ve sıralı öğe listesini döndürür."""
    empty_res = {
        "error": "",
        "file_count": 0,
        "dir_count": 0,
        "total_uncompressed": 0,
        "total_compressed": 0,
        "compression_pct": 0.0,
        "encrypted_count": 0,
        "entries": [],
        "truncated_count": 0,
    }
    if isinstance(source, str):
        if not source or not os.path.isfile(source):
            empty_res["error"] = "ZIP dosyası disk üzerinde bulunamadı."
            return empty_res
        target = source
    elif isinstance(source, (bytes, bytearray)):
        target = io.BytesIO(source)
    else:
        empty_res["error"] = "Geçersiz ZIP kaynağı."
        return empty_res

    try:
        with zipfile.ZipFile(target, "r") as zf:
            infos = zf.infolist()
    except zipfile.BadZipFile:
        empty_res["error"] = "Bozuk veya geçersiz ZIP arşivi."
        return empty_res
    except (OSError, RuntimeError, ValueError) as exc:
        empty_res["error"] = f"ZIP arşivi okunamadı: {exc}"
        return empty_res

    explicit_dirs = set()
    implicit_dirs = set()
    file_entries = []
    total_uncomp = 0
    total_comp = 0
    encrypted_count = 0

    for zi in infos:
        raw_name = str(zi.filename or "").replace("\\", "/")
        clean_name = raw_name.strip("/")
        if not clean_name:
            continue
        is_dir = zi.is_dir() or raw_name.endswith("/")
        parts = [p for p in clean_name.split("/") if p]
        if not parts:
            continue
        if is_dir:
            explicit_dirs.add("/".join(parts))
            continue
        for idx in range(1, len(parts)):
            implicit_dirs.add("/".join(parts[:idx]))
        uncomp = max(0, int(getattr(zi, "file_size", 0) or 0))
        comp = max(0, int(getattr(zi, "compress_size", 0) or 0))
        is_enc = bool(getattr(zi, "flag_bits", 0) & 0x1)
        total_uncomp += uncomp
        total_comp += comp
        if is_enc:
            encrypted_count += 1
        file_entries.append({
            "name": "/".join(parts),
            "is_dir": False,
            "size": uncomp,
            "compress_size": comp,
            "encrypted": is_enc,
        })

    all_dirs = explicit_dirs | implicit_dirs
    dir_entries = [
        {
            "name": f"{d}/",
            "is_dir": True,
            "size": 0,
            "compress_size": 0,
            "encrypted": False,
        }
        for d in sorted(all_dirs, key=str.casefold)
    ]

    combined = dir_entries + sorted(file_entries, key=lambda e: e["name"].casefold())

    def _tree_sort_key(ent):
        norm = ent["name"].rstrip("/")
        parent, _, base = norm.rpartition("/")
        depth = norm.count("/")
        return (parent.casefold(), depth, 0 if ent["is_dir"] else 1, base.casefold())

    combined.sort(key=_tree_sort_key)

    limit = max(1, int(max_entries or ZIP_PREVIEW_MAX_ENTRIES))
    truncated = max(0, len(combined) - limit)
    compression_pct = 0.0
    if total_uncomp > 0:
        compression_pct = max(0.0, min(100.0, (1.0 - (total_comp / total_uncomp)) * 100.0))

    return {
        "error": "",
        "file_count": len(file_entries),
        "dir_count": len(all_dirs),
        "total_uncompressed": total_uncomp,
        "total_compressed": total_comp,
        "compression_pct": compression_pct,
        "encrypted_count": encrypted_count,
        "entries": combined[:limit],
        "truncated_count": truncated,
    }


def format_zip_summary_note(info):
    """ZIP analiz sözlüğünden özet bilgi satırı üretir."""
    file_cnt = int(info.get("file_count", 0) or 0)
    dir_cnt = int(info.get("dir_count", 0) or 0)
    uncomp_str = MTPService.format_file_size(int(info.get("total_uncompressed", 0) or 0))
    pct = float(info.get("compression_pct", 0.0) or 0.0)
    note = f"🗜️ {file_cnt:,} dosya, {dir_cnt:,} klasör  •  Açık: {uncomp_str}  •  Sıkıştırma: %{pct:.0f}"
    enc_cnt = int(info.get("encrypted_count", 0) or 0)
    if enc_cnt > 0:
        note += f"  •  🔒 {enc_cnt} şifreli"
    return note


def apply_pattern_highlight_to_text_widget(text_widget, pattern, tag_name="search_hit", is_light_bg=False, max_hits=2000):
    """Çizilmiş Text/CTkTextbox içeriğinde aranan deseni vurgular, ilk eşleşmeye kaydırır ve sayısını döndürür."""
    if pattern is None or text_widget is None:
        return 0
    tb = getattr(text_widget, "_textbox", text_widget)
    try:
        if not tb.winfo_exists():
            return 0
    except tk.TclError:
        return 0

    if is_light_bg:
        tb.tag_configure(tag_name, background="#fde047", foreground="#111827")
    else:
        tb.tag_configure(tag_name, background="#92400e", foreground="#fde047")
    try:
        tb.tag_raise(tag_name)
    except tk.TclError:
        pass

    try:
        content = tb.get("1.0", "end-1c")
    except tk.TclError:
        return 0
    if not content:
        return 0

    hits = 0
    first_hit = None
    for line_idx, line in enumerate(content.splitlines(), start=1):
        for match in pattern.finditer(line):
            s_col, e_col = match.span()
            if e_col <= s_col:
                continue
            s_pos = f"{line_idx}.{s_col}"
            e_pos = f"{line_idx}.{e_col}"
            tb.tag_add(tag_name, s_pos, e_pos)
            if first_hit is None:
                first_hit = s_pos
            hits += 1
            if hits >= max_hits:
                break
        if hits >= max_hits:
            break

    if first_hit is not None:
        try:
            tb.see(first_hit)
        except tk.TclError:
            pass
    return hits
