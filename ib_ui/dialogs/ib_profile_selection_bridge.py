"""Gezgin veya Gelişmiş Arama'dan seçilen dosya/klasörleri yedekleme profili kurallarına dönüştüren köprü modülü."""

import os
from tkinter import filedialog, messagebox
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import is_circular_backup_path
from ib_ui.dialogs.ib_mask_list_dialog import join_mask_items
from ib_ui.search.ib_src_feed_bridge import is_active_search_feed_tab


def _read_attr_or_key(item, key, default=""):
    """Sözlük veya SearchResultItem nesnesinden güvenli alan değeri okur."""
    if isinstance(item, dict):
        return item.get(key, default)
    return getattr(item, key, default)


def extract_item_records_for_profile(raw_items, app=None):
    """Ham seçim öğelerini profil kuralı üretimine uygun tekilleştirilmiş yerel/MTP kayıt listesine dönüştürür."""
    records = []
    seen = set()

    local_base_dir = ""
    fallback_parts = []
    if app is not None:
        cur_obj = getattr(app, "current_folder_object", None)
        self_path = getattr(getattr(cur_obj, "Self", None), "Path", "") if cur_obj else ""
        if self_path and os.path.isdir(self_path):
            local_base_dir = os.path.normpath(self_path)
        if hasattr(app, "get_current_selected_folder_parts"):
            fallback_parts = list(app.get_current_selected_folder_parts() or [])

    for raw in (raw_items or []):
        if raw is None:
            continue
        if _read_attr_or_key(raw, "is_parent_nav", False):
            continue

        is_archive_member = bool(_read_attr_or_key(raw, "is_archive_member", False))
        if is_archive_member:
            arch_path = str(_read_attr_or_key(raw, "archive_path", "") or "").strip()
            if not arch_path or not os.path.isfile(arch_path):
                continue
            norm_arch = os.path.normpath(arch_path)
            dedup_key = (True, os.path.normcase(os.path.abspath(norm_arch)), False)
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            records.append({
                "name": os.path.basename(norm_arch),
                "full_path": norm_arch,
                "parent_dir": os.path.dirname(norm_arch),
                "source_parts": [],
                "is_folder": False,
                "is_local": True,
            })
            continue

        full_path = str(_read_attr_or_key(raw, "full_path", "") or "").strip()
        is_folder = bool(_read_attr_or_key(raw, "is_folder", False))
        name = str(_read_attr_or_key(raw, "name", "") or "").strip()

        if full_path:
            norm_fp = os.path.normpath(full_path)
            if not name:
                name = os.path.basename(norm_fp)
            dedup_key = (True, os.path.normcase(os.path.abspath(norm_fp)), is_folder)
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            records.append({
                "name": name,
                "full_path": norm_fp,
                "parent_dir": os.path.dirname(norm_fp),
                "source_parts": [],
                "is_folder": is_folder,
                "is_local": True,
            })
            continue

        if not name:
            continue
        if local_base_dir:
            norm_fp = os.path.normpath(os.path.join(local_base_dir, name))
            dedup_key = (True, os.path.normcase(os.path.abspath(norm_fp)), is_folder)
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            records.append({
                "name": name,
                "full_path": norm_fp,
                "parent_dir": local_base_dir,
                "source_parts": [],
                "is_folder": is_folder,
                "is_local": True,
            })
            continue

        if fallback_parts:
            dedup_key = (False, (tuple(fallback_parts), name.lower()), is_folder)
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            records.append({
                "name": name,
                "full_path": "",
                "parent_dir": "",
                "source_parts": list(fallback_parts),
                "is_folder": is_folder,
                "is_local": False,
            })

    return records


def build_folder_grouped_rules(records, target_dir=""):
    """Seçilen dosya/klasör kayıtlarını klasör bazında ayrı kurallara (Seçenek A) dönüştürür."""
    norm_target = os.path.normpath(str(target_dir).strip()) if str(target_dir or "").strip() else ""
    rules = []
    file_groups = {}
    group_order = []

    for rec in (records or []):
        if rec.get("is_folder"):
            if rec.get("is_local") and rec.get("full_path"):
                src_parts = [rec["full_path"]]
                src_disp = rec["full_path"]
            else:
                src_parts = list(rec.get("source_parts") or []) + [rec["name"]]
                src_disp = "\\".join(src_parts)
            rules.append({
                "source_path": src_parts,
                "source_display": src_disp,
                "target_dir": norm_target,
                "include_mask": "*.*",
                "exclude_mask": "",
                "include_subfolders": True,
                "is_active": True,
            })
            continue

        if rec.get("is_local") and rec.get("parent_dir"):
            key = ("local", os.path.normcase(os.path.abspath(rec["parent_dir"])))
            src_parts = [rec["parent_dir"]]
            src_disp = rec["parent_dir"]
        else:
            parts = list(rec.get("source_parts") or [])
            key = ("mtp", tuple(parts))
            src_parts = parts
            src_disp = "\\".join(parts)

        if key not in file_groups:
            file_groups[key] = {
                "source_path": src_parts,
                "source_display": src_disp,
                "names": [],
            }
            group_order.append(key)
        file_groups[key]["names"].append(rec["name"])

    for key in group_order:
        grp = file_groups[key]
        rules.append({
            "source_path": grp["source_path"],
            "source_display": grp["source_display"],
            "target_dir": norm_target,
            "include_mask": join_mask_items(grp["names"], default_if_empty="*.*"),
            "exclude_mask": "",
            "include_subfolders": False,
            "is_active": True,
        })

    return rules


def resolve_selected_folder_for_profile(app, override_parts=None):
    """'Klasörü Profile Ekle' için sanal arama sekmesi dahil gerçek kaynak klasör parçalarını çözer."""
    if override_parts:
        return list(override_parts)
    if app is None:
        return []

    if is_active_search_feed_tab(app):
        selected = app.get_selected_right_panel_items() if hasattr(app, "get_selected_right_panel_items") else []
        for it in selected:
            fp = str(it.get("full_path") or "").strip()
            if it.get("is_folder") and fp and os.path.isdir(fp):
                return [os.path.normpath(fp)]
            pdir = str(it.get("parent_dir") or (os.path.dirname(fp) if fp else "")).strip()
            if pdir and os.path.isdir(pdir):
                return [os.path.normpath(pdir)]
        return []

    src_parts = app.get_selected_or_current_folder_parts() if hasattr(app, "get_selected_or_current_folder_parts") else []
    if not src_parts:
        return []

    dev = getattr(app, "current_device", None)
    if dev and dev.get("type") in ("DISK", "USB") and getattr(app, "shell", None):
        folder_obj = MTPService.resolve_folder_object(app.shell, dev, src_parts)
        real_path = getattr(getattr(folder_obj, "Self", None), "Path", "") if folder_obj else ""
        if real_path and os.path.isdir(real_path):
            return [os.path.normpath(real_path)]
    return list(src_parts)


def open_profile_dialog_for_selected_items(app, raw_items, dialog_parent=None):
    """Seçili arama/gezgin öğelerini klasör bazında gruplayıp Profil Penceresini hazır kurallarla açar."""
    parent_win = dialog_parent or app
    records = extract_item_records_for_profile(raw_items, app=app)
    draft_rules = build_folder_grouped_rules(records, target_dir="")
    if not draft_rules:
        messagebox.showwarning(
            "Seçim Bulunamadı",
            "Profile eklenecek geçerli bir dosya veya klasör seçilmedi.",
            parent=parent_win,
        )
        return False

    existing_prof = app.get_active_profile_object() if hasattr(app, "get_active_profile_object") else None
    default_target = ""
    if existing_prof and existing_prof.get("rules"):
        for r in reversed(existing_prof["rules"]):
            td = str(r.get("target_dir") or "").strip()
            if td:
                default_target = td
                break
    if not default_target and getattr(app, "db", None):
        default_target = app.db.get_setting("last_target_dir", "")

    from ib_ui.dialogs.ib_profile_dialog import ProfileDialog

    on_saved = (
        (lambda saved_name: app.refresh_profiles_combo(select_profile_name=saved_name))
        if hasattr(app, "refresh_profiles_combo")
        else None
    )

    if len(draft_rules) == 1:
        draft = draft_rules[0]
        dlg = ProfileDialog(
            parent=app,
            db=app.db,
            existing_profile=existing_prof,
            initial_source_parts=draft["source_path"],
            initial_target_dir=default_target,
            initial_include_mask=draft["include_mask"],
            initial_include_subfolders=draft["include_subfolders"],
            on_saved_callback=on_saved,
        )
        try:
            dlg.lift()
            dlg.focus_force()
        except Exception:
            pass
        return True

    chosen_target = filedialog.askdirectory(
        title=f"{len(draft_rules)} Farklı Klasör İçin Hedef Klasörü Seçin",
        initialdir=default_target if (default_target and os.path.isdir(default_target)) else None,
        parent=parent_win,
    )
    if not chosen_target:
        return False

    norm_target = os.path.normpath(chosen_target)
    valid_drafts = []
    skipped_circular = []
    for d in draft_rules:
        if is_circular_backup_path(d.get("source_display", ""), norm_target):
            skipped_circular.append(d.get("source_display", ""))
            continue
        item = dict(d)
        item["target_dir"] = norm_target
        valid_drafts.append(item)

    if not valid_drafts:
        messagebox.showwarning(
            "Döngüsel Yedekleme Engellendi",
            "Seçilen hedef klasör, kaynak klasör(ler)le aynı veya alt klasörü olamaz.",
            parent=parent_win,
        )
        return False

    if skipped_circular:
        messagebox.showwarning(
            "Bazı Klasörler Atlandı",
            "Hedef klasörle döngüsel çakışma yaratan kaynak klasörler atlandı:\n\n• "
            + "\n• ".join(skipped_circular[:8]),
            parent=parent_win,
        )

    dlg = ProfileDialog(
        parent=app,
        db=app.db,
        existing_profile=existing_prof,
        initial_target_dir=norm_target,
        initial_rules=valid_drafts,
        on_saved_callback=on_saved,
    )
    try:
        dlg.lift()
        dlg.focus_force()
    except Exception:
        pass
    return True
