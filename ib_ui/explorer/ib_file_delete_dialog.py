"""Ana ekranda dosya(lar) silinmeden önce gösterilen dikkat çekici onay penceresi."""

import os
import customtkinter as ctk
from ib_core.ib_format_utils import format_file_size


def _resolve_item_size_bytes(item, is_local=True, local_dir=None, resolve_path_fn=None) -> int:
    """Dosya öğesinden sayısal size_bytes, sayısal size veya yerel disk üzerinden bayt boyutunu okur."""
    if isinstance(item, dict):
        raw_bytes = item.get("size_bytes")
        if raw_bytes is not None and not isinstance(raw_bytes, bool):
            try:
                val = int(raw_bytes)
                if val >= 0:
                    return val
            except (TypeError, ValueError):
                pass
        raw_size = item.get("size")
        if raw_size is not None and not isinstance(raw_size, bool):
            try:
                val = int(raw_size)
                if val >= 0:
                    return val
            except (TypeError, ValueError):
                pass
    if is_local and callable(resolve_path_fn):
        try:
            full_p = resolve_path_fn(item, local_dir)
            if full_p and os.path.isfile(full_p):
                return int(os.path.getsize(full_p))
        except (OSError, TypeError, ValueError):
            pass
    return -1


def confirm_delete_files_dialog(parent, selected, is_local=True, local_dir=None, resolve_path_fn=None) -> bool:
    """Silinecek dosya(lar) için kırmızı başlıklı, güvenli varsayılanlı (Vazgeç) dikkat çekici onay penceresi açar."""
    dlg = ctk.CTkToplevel(parent)
    dlg.title("⚠️ DİKKAT — Dosya Silme Onayı")
    dlg.resizable(False, False)
    dlg.transient(parent)

    count = len(selected)
    folder_count = sum(1 for it in selected if isinstance(it, dict) and it.get("is_folder"))
    file_count = count - folder_count
    dlg.title("⚠️ DİKKAT — Klasör/Dosya Silme Onayı" if folder_count > 0 else "⚠️ DİKKAT — Dosya Silme Onayı")
    w = 510 if folder_count > 0 else 490
    h = 275 if count == 1 else min(400, 270 + min(count, 6) * 20)
    try:
        parent.update_idletasks()
        x = parent.winfo_rootx() + max((parent.winfo_width() - w) // 2, 0)
        y = parent.winfo_rooty() + max((parent.winfo_height() - h) // 2, 0)
        dlg.geometry(f"{w}x{h}+{x}+{y}")
    except Exception:
        dlg.geometry(f"{w}x{h}")

    try:
        parent.bell()
    except Exception:
        pass

    result = {"confirmed": False}

    banner = ctk.CTkFrame(dlg, fg_color="#b71c1c", corner_radius=0, height=46)
    banner.pack(fill="x")
    banner.pack_propagate(False)
    if count == 1 and folder_count == 1:
        hdr_text = "⚠️ DİKKAT: KLASÖR VE TÜM İÇERİĞİ SİLİNMEK ÜZERE"
    elif count == 1:
        hdr_text = "⚠️ DİKKAT: DOSYA SİLİNMEK ÜZERE"
    elif file_count == 0:
        hdr_text = f"⚠️ DİKKAT: {count} KLASÖR VE İÇERİKLERİ SİLİNMEK ÜZERE"
    elif folder_count > 0:
        hdr_text = f"⚠️ DİKKAT: {count} ÖĞE ({folder_count} KLASÖR, {file_count} DOSYA) SİLİNMEK ÜZERE"
    else:
        hdr_text = f"⚠️ DİKKAT: {count} DOSYA SİLİNMEK ÜZERE"
    ctk.CTkLabel(
        banner,
        text=hdr_text,
        font=ctk.CTkFont(size=14, weight="bold"),
        text_color="#ffffff",
        anchor="w",
    ).pack(side="left", padx=16, pady=8)

    info_card = ctk.CTkFrame(
        dlg,
        fg_color="#2a1618",
        border_width=1,
        border_color="#ef5350",
        corner_radius=8,
    )
    info_card.pack(fill="both", expand=True, padx=16, pady=(14, 10))

    if count == 1:
        item = selected[0]
        is_single_folder = bool(item.get("is_folder"))
        name_txt = str(item.get("name") or "")
        display_name = f"📁 {name_txt}" if is_single_folder else name_txt
        size_bytes = (
            -1
            if is_single_folder
            else _resolve_item_size_bytes(item, is_local=is_local, local_dir=local_dir, resolve_path_fn=resolve_path_fn)
        )
        ctk.CTkLabel(
            info_card,
            text=display_name,
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#ffffff",
            anchor="w",
            wraplength=440,
            justify="left",
        ).pack(fill="x", padx=14, pady=(12, 4))
        meta_parts = []
        if is_single_folder:
            meta_parts.append("Tür: Klasör (tüm alt klasör ve dosyalarıyla birlikte)")
        elif size_bytes >= 0:
            meta_parts.append(f"Boyut: {format_file_size(size_bytes)}")
        if is_local and callable(resolve_path_fn):
            item_full = resolve_path_fn(item, local_dir)
            parent_dir = os.path.dirname(item_full) if item_full else ""
            if parent_dir:
                meta_parts.append(f"Konum: {parent_dir}")
        if meta_parts:
            ctk.CTkLabel(
                info_card,
                text="\n".join(meta_parts),
                font=ctk.CTkFont(size=12),
                text_color="#e0c2c4",
                anchor="w",
                wraplength=440,
                justify="left",
            ).pack(fill="x", padx=14, pady=(0, 12))
    else:
        if folder_count > 0:
            if file_count == 0:
                summary_txt = f"Seçili {folder_count} klasör (tüm içerikleriyle birlikte)"
            else:
                summary_txt = f"Seçili {count} öğe ({folder_count} klasör, {file_count} dosya)"
        else:
            total_bytes = sum(
                max(0, _resolve_item_size_bytes(it, is_local=is_local, local_dir=local_dir, resolve_path_fn=resolve_path_fn))
                for it in selected
            )
            summary_txt = f"Seçili {count} dosya • Toplam boyut: {format_file_size(total_bytes)}"
        ctk.CTkLabel(
            info_card,
            text=summary_txt,
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="#ffffff",
            anchor="w",
        ).pack(fill="x", padx=14, pady=(12, 6))
        preview_lines = [
            f"• {'📁 ' if it.get('is_folder') else ''}{it.get('name', '')}"
            for it in selected[:6]
        ]
        if count > 6:
            preview_lines.append(f"... ve {count - 6} öğe daha" if folder_count > 0 else f"... ve {count - 6} dosya daha")
        ctk.CTkLabel(
            info_card,
            text="\n".join(preview_lines),
            font=ctk.CTkFont(size=12),
            text_color="#f5d0d2",
            anchor="w",
            wraplength=440,
            justify="left",
        ).pack(fill="x", padx=14, pady=(0, 12))

    if folder_count > 0:
        warn_msg = (
            "♻️ Klasör(ler) ve içindeki tüm dosyalar Windows Geri Dönüşüm Kutusu'na gönderilecektir\n"
            "(desteklenmiyorsa kalıcı olarak silinir)."
            if is_local
            else "🚨 DİKKAT: Cihazdaki (MTP) klasörler ve içindeki tüm dosyalar Geri Dönüşüm Kutusu\n"
                 "olmadan KALICI OLARAK silinebilir!"
        )
    else:
        warn_msg = (
            "♻️ Dosya(lar) Windows Geri Dönüşüm Kutusu'na gönderilecektir\n(desteklenmiyorsa kalıcı olarak silinir)."
            if is_local
            else "🚨 DİKKAT: Cihazdaki (MTP) dosyalar Geri Dönüşüm Kutusu\nolmadan KALICI OLARAK silinebilir!"
        )
    ctk.CTkLabel(
        dlg,
        text=warn_msg,
        font=ctk.CTkFont(size=12, weight="bold"),
        text_color="#ffcc80" if is_local else "#ff8a80",
        anchor="w",
        justify="left",
    ).pack(fill="x", padx=18, pady=(0, 10))

    def _close(confirmed_val):
        result["confirmed"] = bool(confirmed_val)
        try:
            dlg.grab_release()
        except Exception:
            pass
        try:
            dlg.destroy()
        except Exception:
            pass

    btn_row = ctk.CTkFrame(dlg, fg_color="transparent")
    btn_row.pack(fill="x", padx=16, pady=(0, 14))
    del_btn = ctk.CTkButton(
        btn_row,
        text="🗑️ Evet, Sil",
        width=130,
        height=34,
        font=ctk.CTkFont(size=13, weight="bold"),
        fg_color="#c62828",
        hover_color="#8e0000",
        command=lambda: _close(True),
    )
    del_btn.pack(side="right", padx=(8, 0))
    cancel_btn = ctk.CTkButton(
        btn_row,
        text="Vazgeç (Esc)",
        width=120,
        height=34,
        font=ctk.CTkFont(size=13),
        fg_color="#455a64",
        hover_color="#546e7a",
        command=lambda: _close(False),
    )
    cancel_btn.pack(side="right")

    dlg.bind("<Escape>", lambda _e: (_close(False), "break")[1])
    dlg.protocol("WM_DELETE_WINDOW", lambda: _close(False))
    dlg.grab_set()
    dlg.after(50, lambda: cancel_btn.focus_set() if cancel_btn.winfo_exists() else None)
    parent.wait_window(dlg)
    return bool(result["confirmed"])
