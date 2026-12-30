"""Arama penceresi ile ana gezgin penceresi arasındaki Feed to Listbox, Konuma Git ve Yerleşik Editör köprüsü."""

import os
from tkinter import messagebox
from ib_core.ib_mtp_service import MTPService
from ib_core.ib_safety_utils import confirm_open_executable
from ib_ui.explorer.ib_icons import IconProvider


def _find_matching_local_device(app, target_dir):
    """Hedef yerel klasörün ait olduğu DISK veya USB cihaz kaydını döndürür."""
    norm_target = os.path.normpath(target_dir)
    target_drive = os.path.splitdrive(norm_target)[0].rstrip("\\").upper()
    devices = list(getattr(app, "device_list", []) or [])
    for dev in devices:
        if dev.get("type") not in ("DISK", "USB"):
            continue
        dev_drive = os.path.splitdrive(str(dev.get("path") or ""))[0].rstrip("\\").upper()
        if dev_drive and dev_drive == target_drive:
            return dev
    return None


def _resolve_shell_child_step(shell, cur_ns, seg, child_path):
    """Üst Shell COM klasöründen alt klasörün ağaçta görünen adını ve alt COM klasör nesnesini çözer."""
    if shell is None:
        return seg, None
    norm_child = os.path.normcase(os.path.normpath(child_path))

    def _find_in_items(ns_obj):
        items_fn = getattr(ns_obj, "Items", None)
        if not callable(items_fn):
            return None, None
        try:
            items_iter = items_fn()
        except Exception:
            return None, None
        for idx, it in enumerate(items_iter):
            if idx >= 500:
                break
            try:
                it_path = str(getattr(it, "Path", "") or "")
                if not it_path or os.path.normcase(os.path.normpath(it_path)) != norm_child:
                    continue
                it_name = str(getattr(it, "Name", "") or "").strip()
                try:
                    next_f = getattr(it, "GetFolder", None)
                except Exception:
                    next_f = None
                if it_name:
                    return it_name, next_f
            except Exception:
                continue
        return None, None

    if cur_ns is not None:
        parse_fn = getattr(cur_ns, "ParseName", None)
        if callable(parse_fn):
            try:
                parsed = parse_fn(seg)
            except Exception:
                parsed = None
            if parsed is not None:
                disp = str(getattr(parsed, "Name", "") or "").strip()
                try:
                    next_ns = getattr(parsed, "GetFolder", None)
                except Exception:
                    next_ns = None
                if disp:
                    if disp.lower() == seg.lower():
                        return disp, next_ns
                    item_disp, item_ns = _find_in_items(cur_ns)
                    if item_disp:
                        return item_disp, item_ns or next_ns
                    return disp, next_ns
        else:
            item_disp, item_ns = _find_in_items(cur_ns)
            if item_disp:
                return item_disp, item_ns

    try:
        fallback_ns = shell.Namespace(child_path)
    except Exception:
        fallback_ns = None
    return seg, fallback_ns


def _build_device_path_parts(app, dev, norm_dir):
    """Yerel klasör yolunu ana pencere klasör ağacının beklediği parça dizisine dönüştürür."""
    parts = [dev["name"]]
    dev_root = os.path.normpath(str(dev.get("path") or ""))
    rel = os.path.relpath(norm_dir, dev_root)
    if rel == ".":
        return parts
    shell = getattr(app, "shell", None)
    try:
        cur_ns = shell.Namespace(dev_root) if shell is not None else None
    except Exception:
        cur_ns = None
    acc = dev_root
    for seg in rel.split(os.sep):
        acc = os.path.join(acc, seg)
        disp, next_ns = _resolve_shell_child_step(shell, cur_ns, seg, acc)
        parts.append(disp)
        if next_ns is None and shell is not None:
            try:
                next_ns = shell.Namespace(acc)
            except Exception:
                next_ns = None
        cur_ns = next_ns
    return parts


def navigate_main_to_local_path(app, target_path, open_new_tab=False, select_file_name=None):
    """Ana pencereyi verilen yerel dosya veya klasörün konumuna götürür ve gerekirse öğeyi seçer."""
    if app is None or not target_path:
        return False
    raw = os.path.normpath(str(target_path))
    if len(raw) == 2 and raw.endswith(":"):
        raw += "\\"
    if not os.path.exists(raw):
        return False

    if os.path.isfile(raw):
        target_dir = os.path.dirname(raw)
        focus_name = select_file_name or os.path.basename(raw)
    else:
        target_dir = raw
        focus_name = select_file_name

    dev = _find_matching_local_device(app, target_dir)
    if dev is None and hasattr(app, "refresh_drives"):
        app.refresh_drives(async_scan=False)
        dev = _find_matching_local_device(app, target_dir)
    if dev is None:
        return False

    dev_label = f"[{dev['type']}] {dev['name']}"
    if open_new_tab and hasattr(app, "tabs_bar"):
        app.tabs_bar.add_tab()

    cur_dev = getattr(app, "current_device", None)
    cur_label = f"[{cur_dev['type']}] {cur_dev['name']}" if cur_dev else ""
    parts = _build_device_path_parts(app, dev, target_dir)

    if cur_label != dev_label or not app.folder_tree.get_children(""):
        app.drive_var.set(dev_label)
        app.on_device_selected(dev_label, skip_root_contents=(len(parts) > 1))

    shell_obj = getattr(app, "shell", None)
    direct_folder_obj = shell_obj.Namespace(target_dir) if shell_obj is not None else None
    app._pending_direct_folder_obj = direct_folder_obj
    try:
        nav_res = app.navigate_to_path_parts(parts)
    finally:
        app._pending_direct_folder_obj = None
    if nav_res is False:
        return False

    if focus_name and hasattr(app, "_select_right_item_by_name"):
        app._select_right_item_by_name(focus_name)

    try:
        app.lift()
        app.focus_force()
    except Exception:
        pass
    return True


def build_explorer_item_from_search_result(res_item):
    """SearchResultItem (veya sözlük) nesnesini ana sağ tablo öğesi sözlüğüne dönüştürür."""
    if isinstance(res_item, dict):
        full_path = str(res_item.get("full_path") or "")
        name = str(res_item.get("name") or os.path.basename(full_path))
        is_folder = bool(res_item.get("is_folder"))
        size_bytes = int(res_item.get("size_bytes", 0) or 0)
        size_disp = str(res_item.get("size_display") or res_item.get("size") or ("-" if is_folder else MTPService.format_file_size(size_bytes)))
        date_disp = str(res_item.get("date_display") or res_item.get("date") or "-")
        file_type = str(res_item.get("file_type") or res_item.get("type") or ("Klasör" if is_folder else "Dosya"))
        rel_dir = str(res_item.get("rel_dir") or "")
    else:
        full_path = str(getattr(res_item, "full_path", "") or "")
        name = str(getattr(res_item, "name", "") or os.path.basename(full_path))
        is_folder = bool(getattr(res_item, "is_folder", False))
        size_bytes = int(getattr(res_item, "size_bytes", 0) or 0)
        size_disp = str(getattr(res_item, "size_display", "-") or "-")
        date_disp = str(getattr(res_item, "date_display", "-") or "-")
        file_type = str(getattr(res_item, "file_type", "Dosya") or "Dosya")
        rel_dir = str(getattr(res_item, "rel_dir", "") or "")

    ext = os.path.splitext(name)[1].lower()
    return {
        "name": name,
        "full_path": full_path,
        "parent_dir": os.path.dirname(full_path) if full_path else "",
        "rel_dir": rel_dir,
        "type": file_type,
        "size": size_disp,
        "date": date_disp,
        "size_bytes": size_bytes,
        "is_folder": is_folder,
        "icon": "📁" if is_folder else MTPService.get_file_icon(ext),
        "icon_key": "folder" if is_folder else IconProvider.get_icon_key_for_filename(name),
        "is_search_feed_item": True,
    }


def feed_results_to_main_listbox(app, result_items, root_label="", mask_label=""):
    """Arama sonuçlarını ana penceredeki ExplorerTabsBar + file_list içine sanal sekme olarak aktarır."""
    if app is None or not hasattr(app, "tabs_bar"):
        return False

    explorer_items = []
    seen_zip_paths = set()
    for it in (result_items or []):
        if it is None:
            continue
        is_member = bool(it.get("is_archive_member") if isinstance(it, dict) else getattr(it, "is_archive_member", False))
        if is_member:
            arch_p = str(it.get("archive_path") if isinstance(it, dict) else getattr(it, "archive_path", "") or "")
            if not arch_p or not os.path.isfile(arch_p):
                continue
            key = os.path.normcase(os.path.abspath(arch_p))
            if key in seen_zip_paths:
                continue
            seen_zip_paths.add(key)
            arch_name = os.path.basename(arch_p)
            arch_sz = os.path.getsize(arch_p)
            explorer_items.append(
                build_explorer_item_from_search_result({
                    "name": arch_name,
                    "full_path": arch_p,
                    "size_bytes": arch_sz,
                    "size": MTPService.format_file_size(arch_sz),
                    "date": str(getattr(it, "date_display", "-") if not isinstance(it, dict) else it.get("date", "-")),
                    "file_type": "ZIP Arşivi",
                    "is_folder": False,
                })
            )
            continue
        explorer_items.append(build_explorer_item_from_search_result(it))
    if not explorer_items:
        return False

    tabs_bar = app.tabs_bar
    tabs_bar.sync_active_tab()
    mask_short = str(mask_label or "*.*").strip() or "*.*"
    if len(mask_short) > 14:
        mask_short = mask_short[:11] + "..."
    tab_title = f"Arama ({len(explorer_items)})"

    new_tab = {
        "label": tab_title,
        "device_label": "",
        "folder_parts": [],
        "filter_text": "",
        "nav_history": [],
        "nav_history_idx": -1,
        "is_search_feed": True,
        "feed_root_label": str(root_label or ""),
        "feed_mask_label": mask_short,
        "virtual_items": explorer_items,
    }
    tabs_bar.tabs.append(new_tab)
    tabs_bar.active_tab_idx = len(tabs_bar.tabs) - 1
    render_search_feed_tab(app, new_tab)
    tabs_bar._last_tab_sig = None
    tabs_bar.render_tabs()

    try:
        app.lift()
        app.focus_force()
    except Exception:
        pass
    return True


def render_search_feed_tab(app, tab):
    """Sanal Feed to Listbox sekmesinin içeriğini ana pencere sağ dosya tablosuna basar."""
    if app is None or not isinstance(tab, dict):
        return
    if hasattr(app, "tabs_bar"):
        app.tabs_bar.hide_offline_overlay()

    items = list(tab.get("virtual_items") or [])
    app.current_folder_object = None
    app.current_folder_parts = []
    app.current_folder_all_items = items

    if hasattr(app, "file_filter_var"):
        filter_txt = str(tab.get("filter_text") or "")
        if app.file_filter_var.get() != filter_txt:
            app.file_filter_var.set(filter_txt)

    if hasattr(app, "_render_file_list_items"):
        app._render_file_list_items()

    root_lbl = str(tab.get("feed_root_label") or "").strip()
    summary_text = f"🔎 Arama Sonuçları ({len(items)} öğe)"
    if root_lbl:
        summary_text += f" • {root_lbl}"
    if hasattr(app, "set_content_path_label"):
        app.set_content_path_label(summary_text)
    if hasattr(app, "set_status_text"):
        app.set_status_text(f"📋 Listeye aktarıldı: {len(items)} sonuç")
    if hasattr(app, "preview_pane") and app.preview_pane is not None:
        app.preview_pane.schedule_update(delay_ms=40)


def is_active_search_feed_tab(app):
    """Ana pencerede şu an aktif olan sekmenin Feed to Listbox sanal sekmesi olup olmadığını döndürür."""
    tabs_bar = getattr(app, "tabs_bar", None)
    if not tabs_bar or not getattr(tabs_bar, "tabs", None):
        return False
    idx = getattr(tabs_bar, "active_tab_idx", -1)
    if not (0 <= idx < len(tabs_bar.tabs)):
        return False
    return bool(tabs_bar.tabs[idx].get("is_search_feed"))


def refresh_search_feed_tab(app, removed_paths=None, renamed_map=None):
    """Sanal sonuç sekmesinde yapılan dosya işlemleri sonrası liste ve sekme durumunu günceller."""
    tabs_bar = getattr(app, "tabs_bar", None)
    if not tabs_bar or not is_active_search_feed_tab(app):
        return
    tab = tabs_bar.tabs[tabs_bar.active_tab_idx]
    removed_norm = {os.path.normcase(os.path.normpath(p)) for p in (removed_paths or []) if p}
    renamed_norm = {
        os.path.normcase(os.path.normpath(k)): os.path.normpath(v)
        for k, v in (renamed_map or {}).items()
    }

    updated = []
    for it in tab.get("virtual_items") or []:
        fp = str(it.get("full_path") or "")
        key = os.path.normcase(os.path.normpath(fp)) if fp else ""
        if key in removed_norm:
            continue
        if key in renamed_norm:
            new_fp = renamed_norm[key]
            new_it = dict(it)
            new_it["full_path"] = new_fp
            new_it["name"] = os.path.basename(new_fp)
            new_it["parent_dir"] = os.path.dirname(new_fp)
            ext = os.path.splitext(new_it["name"])[1].lower()
            if not new_it.get("is_folder"):
                new_it["icon_key"] = IconProvider.get_icon_key_for_filename(new_it["name"])
                new_it["type"] = MTPService.get_file_type(ext)
            updated.append(new_it)
            continue
        if fp and not os.path.exists(fp):
            continue
        updated.append(it)

    tab["virtual_items"] = updated
    tab["label"] = f"Arama ({len(updated)})"
    render_search_feed_tab(app, tab)
    tabs_bar._last_tab_sig = None
    tabs_bar.render_tabs()


def _jump_editor_to_line(editor_dlg, line_no):
    """Açılan editör penceresinde belirtilen satır (veya PDF için sayfa) numarasına kaydırıp vurgu yapar."""
    try:
        ln = max(1, int(line_no))
    except (TypeError, ValueError):
        return
    if hasattr(editor_dlg, "go_to_page") and not hasattr(editor_dlg, "doc_text"):
        try:
            if editor_dlg.winfo_exists():
                editor_dlg.go_to_page(ln)
        except Exception:
            pass
        return
    txt = (
        getattr(editor_dlg, "text", None)
        or getattr(editor_dlg, "code_text", None)
        or getattr(editor_dlg, "doc_text", None)
    )
    if txt is None:
        return
    try:
        if not editor_dlg.winfo_exists():
            return
        pos = f"{ln}.0"
        txt.see(pos)
        txt.mark_set("insert", pos)
        if hasattr(editor_dlg, "_update_cursor_status"):
            editor_dlg._update_cursor_status()
        txt.tag_configure("search_jump_flash", background="#1f4e78")
        txt.tag_add("search_jump_flash", f"{ln}.0", f"{ln}.end")
        editor_dlg.after(1500, lambda: txt.tag_remove("search_jump_flash", "1.0", "end") if editor_dlg.winfo_exists() else None)
    except Exception:
        pass


def apply_search_highlight_to_editor(editor_dlg, search_opts=None, line_no=None):
    """Editörün kendi Bul şeridini/vurgusunu aranan kelimeyle açarak tüm eşleşmeleri kalıcı boyar ve hedef satıra odaklanır."""
    if editor_dlg is None:
        return False
    try:
        if hasattr(editor_dlg, "winfo_exists") and not editor_dlg.winfo_exists():
            return False
    except Exception:
        return False

    def _opt(name, default=False):
        if search_opts is None:
            return default
        if isinstance(search_opts, dict):
            return search_opts.get(name, default)
        return getattr(search_opts, name, default)

    query = str(_opt("query", "") or "")
    invert_match = bool(_opt("invert_match", False))
    case_sensitive = bool(_opt("case_sensitive", False))
    whole_word = bool(_opt("whole_word", False))
    use_regex = bool(_opt("use_regex", False))

    if not query or invert_match:
        if line_no is not None:
            _jump_editor_to_line(editor_dlg, line_no)
        return False

    if not use_regex:
        try:
            from ib_core.ib_src_content import ContentSearchOptions, compile_content_pattern

            compiled = compile_content_pattern(
                ContentSearchOptions(
                    query=query,
                    use_regex=False,
                    case_sensitive=case_sensitive,
                    whole_word=whole_word,
                )
            )
            if compiled is not None and compiled.is_boolean:
                query, use_regex = compiled.build_editor_search_params()
        except ValueError:
            pass

    if not query:
        if line_no is not None:
            _jump_editor_to_line(editor_dlg, line_no)
        return False

    for attr, btn_attr, val in (
        ("search_case_sensitive", "case_btn", case_sensitive),
        ("search_whole_word", "word_btn", whole_word),
        ("search_use_regex", "regex_btn", use_regex),
    ):
        if hasattr(editor_dlg, attr):
            setattr(editor_dlg, attr, val)
        btn = getattr(editor_dlg, btn_attr, None)
        if btn is not None:
            try:
                btn.configure(fg_color="#1f538d" if val else "#37474f")
            except Exception:
                pass

    if hasattr(editor_dlg, "search_var"):
        editor_dlg.search_var.set(query)

    if hasattr(editor_dlg, "toggle_find_bar"):
        editor_dlg.toggle_find_bar(show=True, prefill_selection=False)
    elif hasattr(editor_dlg, "perform_search"):
        editor_dlg.perform_search()

    matches = getattr(editor_dlg, "_search_matches", None) or []
    is_pdf_matches = bool(matches and isinstance(matches[0], dict) and "page_index" in matches[0])
    if is_pdf_matches:
        best_idx = 0
        if line_no is not None:
            try:
                target_page_0 = max(0, int(line_no) - 1)
            except (TypeError, ValueError):
                target_page_0 = 0
            exact_idx = None
            after_idx = None
            for idx, m in enumerate(matches):
                mp = int(m.get("page_index", -1))
                if mp == target_page_0 and exact_idx is None:
                    exact_idx = idx
                    break
                if mp > target_page_0 and after_idx is None:
                    after_idx = idx
            best_idx = exact_idx if exact_idx is not None else (after_idx if after_idx is not None else 0)
        if hasattr(editor_dlg, "_jump_to_search_match"):
            editor_dlg._jump_to_search_match(best_idx, sync_drawer=True)
        return True

    txt = (
        getattr(editor_dlg, "text", None)
        or getattr(editor_dlg, "code_text", None)
        or getattr(editor_dlg, "doc_text", None)
    )
    if line_no is not None:
        try:
            target_ln = max(1, int(line_no))
        except (TypeError, ValueError):
            target_ln = None
        if target_ln is not None:
            if hasattr(editor_dlg, "_pending_bridge_line_no"):
                editor_dlg._pending_bridge_line_no = target_ln
            if matches:
                if hasattr(editor_dlg, "_pending_bridge_line_no"):
                    editor_dlg._pending_bridge_line_no = None
                exact_idx = None
                after_idx = None
                for idx, (s_pos, _e_pos) in enumerate(matches):
                    try:
                        m_ln = int(str(s_pos).split(".")[0])
                    except (ValueError, IndexError):
                        continue
                    if m_ln == target_ln and exact_idx is None:
                        exact_idx = idx
                        break
                    if m_ln > target_ln and after_idx is None:
                        after_idx = idx
                best_idx = exact_idx if exact_idx is not None else (after_idx if after_idx is not None else 0)
                editor_dlg._search_idx = best_idx
                if hasattr(editor_dlg, "_highlight_current_match"):
                    editor_dlg._highlight_current_match()
                s_pos = matches[best_idx][0]
                if txt is not None:
                    try:
                        txt.mark_set("insert", s_pos)
                        txt.see(s_pos)
                        if hasattr(editor_dlg, "_update_cursor_status"):
                            editor_dlg._update_cursor_status()
                    except Exception:
                        pass
            else:
                _jump_editor_to_line(editor_dlg, target_ln)
    return True


def open_local_item_in_builtin_editor(parent_win, full_path, item_data=None, read_only=None, line_no=None, search_opts=None):
    """Yerel dosyayı uzantısına uygun yerleşik editörde (.py/.md/.json) açar; aranan kelimeyi vurgular ve hedef satıra atlar."""
    if not full_path or not os.path.isfile(full_path):
        return False
    low = full_path.lower()
    info = dict(item_data or {})
    info.setdefault("name", os.path.basename(full_path))
    info.setdefault("full_path", full_path)

    dlg = None
    if low.endswith((".py", ".pyw")):
        from ib_editor.ib_py_editor_dialog import PyEditorDialog, detect_source_context
        dlg = PyEditorDialog(parent_win, full_path, info, read_only=read_only, source_context=detect_source_context(full_path))
    elif low.endswith((".md", ".markdown")):
        from ib_ui.viewers.ib_markdown_editor_mixin import detect_md_source_context
        from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog
        dlg = MarkdownViewerDialog(
            parent_win,
            full_path,
            info,
            read_only=(False if read_only is None else read_only),
            source_context=detect_md_source_context(full_path),
        )
    elif low.endswith((".json", ".jsonl", ".ndjson")):
        from ib_ui.viewers.ib_json_engine import detect_json_source_context
        from ib_ui.viewers.ib_json_viewer_dialog import JsonViewerDialog
        dlg = JsonViewerDialog(
            parent_win,
            full_path,
            info,
            read_only=read_only,
            source_context=detect_json_source_context(full_path),
        )
    elif low.endswith(".docx"):
        from ib_ui.viewers.ib_docx_viewer_dialog import DocxViewerDialog
        dlg = DocxViewerDialog(parent_win, full_path, info)
    elif low.endswith(".udf"):
        from ib_ui.viewers.ib_udf_viewer_dialog import UdfViewerDialog
        dlg = UdfViewerDialog(parent_win, full_path, info)
    elif low.endswith(".pdf"):
        from ib_ui.viewers.ib_pdf_viewer_dialog import PdfViewerDialog
        dlg = PdfViewerDialog(parent_win, full_path, info)
    if dlg is None:
        return False

    has_query = False
    if search_opts is not None:
        q = search_opts.get("query", "") if isinstance(search_opts, dict) else getattr(search_opts, "query", "")
        inv = search_opts.get("invert_match", False) if isinstance(search_opts, dict) else getattr(search_opts, "invert_match", False)
        has_query = bool(str(q or "") and not inv)

    if has_query or line_no is not None:
        parent_win.after(140, lambda d=dlg, so=search_opts, ln=line_no: apply_search_highlight_to_editor(d, so, ln))
    return True


def open_local_file_with_os(parent_win, full_path):
    """Yerel dosyayı çalıştırılabilir dosya güvenlik onayı sonrasında Windows varsayılan uygulamasıyla açar."""
    if not full_path or not os.path.isfile(full_path):
        return False
    if not confirm_open_executable(full_path, parent=parent_win):
        return False
    try:
        os.startfile(full_path)
        return True
    except Exception as exc:
        messagebox.showerror("Açma Hatası", f"Dosya varsayılan programla açılamadı:\n{exc}", parent=parent_win)
        return False
