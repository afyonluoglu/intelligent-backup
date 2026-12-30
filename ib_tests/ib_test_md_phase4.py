import gc
import os
import tempfile
import types
import unittest
from tkinter import BooleanVar, Menu
from unittest.mock import MagicMock, patch
import customtkinter as ctk

from ib_db.ib_database import BackupDatabase
from ib_tests.ib_test_helpers import destroy_tk_root
from ib_ui.dialogs.ib_copy_dialog import CopyProgressDialog
from ib_ui.restore.ib_restore_dialog import RestoreVersionDialog
from ib_ui.viewers.ib_markdown_viewer_dialog import MarkdownViewerDialog
from ib_ui.viewers.ib_md_menu_mixin import open_markdown_item_in_editor, open_session_notes_editor
from ib_ui.viewers.ib_md_productivity import (
    align_markdown_tables,
    compute_markdown_stats,
    convert_markdown_to_html,
    generate_markdown_toc,
    get_markdown_template,
    renumber_ordered_lists,
)


class TestMarkdownEditorPhase4(unittest.TestCase):
    """MD Editör Faz 4: Tablo hizalama, numaralı liste sıralama, otomatik TOC, şablonlar, istatistikler, HTML dışa aktarım ve F1 yardım testleri."""

    def test_table_alignment_list_renumber_and_auto_toc(self):
        """Tablo hizalama, iç içe numaralı liste sıralama ve otomatik TOC üretimini hem yardımcı fonksiyonlarda hem editörde doğrular."""
        messy_table = "|a|uzun_baslik|\n|---|:---:|\n|deger_1|x|\n```text\n|x|y|\n|---|---|\n```"
        aligned, t_cnt = align_markdown_tables(messy_table)
        self.assertEqual(t_cnt, 1)
        self.assertIn("| a       | uzun_baslik |", aligned)
        self.assertIn("| ------- | :---------: |", aligned)
        self.assertIn("| deger_1 | x           |", aligned)
        self.assertIn("|x|y|", aligned)

        messy_list = "5. Bir\n9. Iki\n  4. Alt1\n  8. Alt2\n1. Uc"
        renum, chg = renumber_ordered_lists(messy_list)
        self.assertEqual(chg, 5)
        self.assertEqual(renum, "1. Bir\n2. Iki\n  1. Alt1\n  2. Alt2\n3. Uc")

        toc = generate_markdown_toc("# Giris\n## Detay\n## Detay\n```\n# KodYorum\n```\n")
        self.assertIn("- [Giris](#giris)", toc)
        self.assertIn("  - [Detay](#detay)", toc)
        self.assertIn("  - [Detay](#detay-1)", toc)
        self.assertNotIn("KodYorum", toc)

        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = MarkdownViewerDialog(
                root,
                content="# Ana\n## Alt\n|k|uzun|\n|---|---|\n|1|2|\n\n7. A\n9. B\n",
                read_only=False,
            )
            dlg.update()
            self.assertEqual(dlg.md_align_tables(), 1)
            self.assertIn("| k   | uzun |", dlg.get_content())
            self.assertEqual(dlg.md_renumber_lists(), 2)
            self.assertIn("1. A\n2. B", dlg.get_content())

            dlg.doc_text.mark_set("insert", "1.0")
            self.assertTrue(dlg.md_insert_auto_toc())
            self.assertIn("## İçindekiler", dlg.get_content())
            self.assertIn("- [Ana](#ana)", dlg.get_content())
            dlg.destroy()
        finally:
            destroy_tk_root(root)

    def test_templates_document_stats_and_help_dialogs(self):
        """4 hazır şablonun eklendiğini, belge istatistiklerinin doğru hesaplandığını ve istatistik/F1 pencerelerinin hatasız açıldığını doğrular."""
        for key in ("meeting", "technical", "changelog", "checklist"):
            tpl = get_markdown_template(key)
            self.assertTrue(tpl.startswith("# "), f"Şablon boş/hatalı: {key}")

        sample = (
            "# Baslik\n## Alt\n"
            "- [x] Bitti\n- [ ] Kalan\n"
            "![resim](assets/a.png) ![rozet](https://img.shields.io/badge/A-B-1f538d)\n"
            "| A | B |\n| --- | --- |\n| 1 | 2 |\n"
            "```python\nprint(1)\n```\n"
        )
        st = compute_markdown_stats(sample)
        self.assertEqual(st["headings"], 2)
        self.assertEqual(st["tables"], 1)
        self.assertEqual(st["images"], 1)
        self.assertEqual(st["code_blocks"], 1)
        self.assertEqual(st["tasks_done"], 1)
        self.assertEqual(st["tasks_todo"], 1)
        self.assertEqual(st["tasks_total"], 2)
        self.assertGreaterEqual(st["reading_minutes"], 1)

        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = MarkdownViewerDialog(root, content="", read_only=False)
            dlg.update()
            self.assertTrue(dlg.md_insert_template("meeting"))
            self.assertIn("# Toplantı Notu", dlg.get_content())

            st_dlg = dlg.open_document_stats_dialog()
            st_dlg.update()
            self.assertTrue(st_dlg.winfo_exists())
            st_dlg.destroy()

            help_dlg = dlg.open_md_cheatsheet_dialog()
            help_dlg.update()
            self.assertTrue(help_dlg.winfo_exists())
            help_dlg.destroy()
            dlg.destroy()
        finally:
            destroy_tk_root(root)

    def test_html_export_self_contained_and_safe(self):
        """HTML dışa aktarımının başlık, uyarı kutusu, tablo, görev listesi, dipnot ve XSS kaçışını doğru ürettiğini doğrular."""
        md_src = (
            "# Rapor\n\n"
            "> [!WARNING]\n> Kritik uyarı <script>alert(1)</script>\n\n"
            "- [x] Tamamlandi\n- [ ] Bekliyor\n\n"
            "| Ad | Puan |\n| :--- | ---: |\n| **Ali** | `100` |\n\n"
            "Aciklama[^1]\n\n[^1]: Kaynak metni\n"
        )
        html_out = convert_markdown_to_html(md_src, title="Test Rapor")
        self.assertIn("<!DOCTYPE html>", html_out)
        self.assertIn('<h1 id="rapor">Rapor</h1>', html_out)
        self.assertIn('class="callout"', html_out)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_out)
        self.assertNotIn("<script>alert(1)</script>", html_out)
        self.assertIn('<input type="checkbox" disabled checked>', html_out)
        self.assertIn("<strong>Ali</strong>", html_out)
        self.assertIn("<code>100</code>", html_out)
        self.assertIn('id="fn-1"', html_out)

        with tempfile.TemporaryDirectory() as tmp_dir:
            html_path = os.path.join(tmp_dir, "out.html")
            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = MarkdownViewerDialog(root, content=md_src, document_title="Test Rapor", read_only=False)
                dlg.update()
                self.assertTrue(dlg.export_to_html(target_path=html_path))
                self.assertTrue(os.path.isfile(html_path))
                with open(html_path, "r", encoding="utf-8") as fh:
                    disk_html = fh.read()
                self.assertIn('<h1 id="rapor">Rapor</h1>', disk_html)
                dlg.destroy()
            finally:
                destroy_tk_root(root)

    def test_backup_session_notes_db_copy_dialog_and_restore_context_menu(self):
        """Yedek oturumu MD açıklamasının DB kaydını, kopyalama penceresi düğmesini ve Geri Dön tarih tablosu sağ tık menüsünü doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "notes.db"))
            db.save_profile("NotProf", [{"source_path": [tmp_dir], "target_dir": tmp_dir}])
            sid = db.start_backup_session("PROFILE", "NotProf", "Local", {"new_count": 1}, device_type="DISK")
            db.finish_backup_session(sid, "COMPLETED", 1, 0, 1024)

            self.assertEqual(db.get_session_notes(sid), "")

            root = ctk.CTk()
            root.withdraw()
            try:
                # 1) Boş oturum açıklaması doğrudan düzenleme modunda açılır ve DB'ye kaydedilir
                ed1 = open_session_notes_editor(root, db, sid, profile_name="NotProf", session_dt="2026-11-27T19:00:00")
                ed1.update()
                self.assertEqual(ed1.source_context, "database")
                self.assertFalse(ed1.read_only)
                ed1.doc_text.insert("1.0", "# Yedek Notu\n- **Onemli** degisiklik\n")
                ed1._on_text_modified()
                self.assertTrue(ed1.save_document())
                ed1.destroy()
                self.assertEqual(db.get_session_notes(sid), "# Yedek Notu\n- **Onemli** degisiklik\n")

                # 2) Açıklaması dolu olan oturum tekrar açıldığında Önizleme modunda gelir
                ed2 = open_session_notes_editor(root, db, sid, profile_name="NotProf")
                ed2.update()
                self.assertTrue(ed2.read_only)
                self.assertIn("Onemli", ed2.get_content())
                ed2.destroy()

                # 3) Geri Dön tarih tablosunda sağ tık menüsü 'Yedek için Açıklama Hazırla' sunar ve kaydedince satırı günceller
                rst = RestoreVersionDialog(root, db, initial_profile_name="NotProf")
                rst.update()
                sess_rids = rst.sessions_tree.get_children()
                self.assertEqual(len(sess_rids), 1)
                rid = sess_rids[0]
                self.assertTrue(str(rst.sessions_tree.item(rid, "values")[0]).startswith("📝 "))

                with patch.object(rst.sessions_tree, "identify_row", return_value=rid), \
                     patch("ib_ui.restore.ib_restore_actions.Menu.tk_popup"), \
                     patch("ib_ui.restore.ib_restore_actions.Menu.grab_release"):
                    rst.show_sessions_context_menu(types.SimpleNamespace(y=5, x_root=10, y_root=10))
                self.assertEqual(rst.sessions_context_menu.entrycget(0, "label"), "Yedek için Açıklama Hazırla")

                md_dlg = rst.open_selected_session_notes_dialog(rid)
                md_dlg.update()
                md_dlg.set_read_only(False)
                md_dlg.doc_text.insert("end", "\nEk not")
                md_dlg._on_text_modified()
                self.assertTrue(md_dlg.save_document())
                md_dlg.destroy()
                self.assertIn("Ek not", db.get_session_notes(sid))
                rst.destroy()

                # 4) CopyProgressDialog.open_session_notes_dialog kayıt sonrası düğmeyi günceller
                fake_btn = ctk.CTkButton(root, text="📝 Yedek için Açıklama Hazırla")
                dummy_copy = types.SimpleNamespace(
                    tk=root.tk,
                    _w=root._w,
                    db=db,
                    session_id=sid,
                    profile_name="NotProf",
                    session_dt_str="2026-11-27_19-00-00",
                    session_notes_btn=fake_btn,
                )
                with patch("ib_ui.dialogs.ib_copy_dialog.open_session_notes_editor") as m_open:
                    def _trigger_save(_p, _db, _sid, profile_name="", session_dt="", on_saved_cb=None):
                        if on_saved_cb:
                            on_saved_cb("# Yeni")
                        return "OK"
                    m_open.side_effect = _trigger_save
                    CopyProgressDialog.open_session_notes_dialog(dummy_copy)
                self.assertEqual(fake_btn.cget("text"), "📝 Yedek Açıklaması (Kaydedildi)")
            finally:
                destroy_tk_root(root)
                db = None
                gc.collect()

    def test_main_context_menu_md_show_edit_opens_preview_mode(self):
        """Ana ekranda .md dosyasına sağ tıklanınca 'MD Düzenle' ve (önizleme kapalıysa) 'MD Göster' geldiğini ve açılış modlarını doğrular."""
        from intelligent_backup_main import MobileFileExplorer

        with tempfile.TemporaryDirectory() as tmp_dir:
            md_path = os.path.join(tmp_dir, "notlar.md")
            with open(md_path, "w", encoding="utf-8") as fh:
                fh.write("# Merhaba\n**Dunya**\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                fake_app = types.SimpleNamespace(
                    tk=root.tk,
                    _w=root._w,
                    current_device={"type": "DISK", "name": "Local"},
                    current_folder_parts=[tmp_dir],
                    current_folder_object=types.SimpleNamespace(Self=types.SimpleNamespace(Path=tmp_dir)),
                    set_status_text=lambda _t: None,
                )
                with patch("ib_ui.viewers.ib_markdown_viewer_dialog.MarkdownViewerDialog") as m_dlg:
                    self.assertTrue(open_markdown_item_in_editor(fake_app, {"name": "notlar.md", "is_folder": False}))
                    self.assertIsNone(m_dlg.call_args.kwargs["read_only"])
                    self.assertEqual(os.path.normpath(m_dlg.call_args.args[1]), os.path.normpath(md_path))
                    self.assertTrue(open_markdown_item_in_editor(fake_app, {"name": "notlar.md", "is_folder": False}, read_only=True))
                    self.assertTrue(m_dlg.call_args.kwargs["read_only"])
                    self.assertTrue(open_markdown_item_in_editor(fake_app, {"name": "notlar.md", "is_folder": False}, read_only=False))
                    self.assertFalse(m_dlg.call_args.kwargs["read_only"])
                    self.assertFalse(open_markdown_item_in_editor(fake_app, {"name": "plain.txt", "is_folder": False}))
                    self.assertFalse(open_markdown_item_in_editor(fake_app, {"name": "klasor", "is_folder": True}))

                # Ana pencere show_context_menu çıktısında önizleme kapalıyken 'MD Düzenle' + 'MD Göster' kontrolü
                ctx_menu = Menu(root, tearoff=0)
                ops_menu = Menu(root, tearoff=0)
                fake_list = MagicMock()
                fake_list.identify_region.return_value = "cell"
                fake_list.identify_row.return_value = "row1"
                fake_list.selection.return_value = ("row1",)
                md_item = {"name": "notlar.md", "is_folder": False}
                preview_var = BooleanVar(root, value=False)
                fake_main = types.SimpleNamespace(
                    tk=root.tk,
                    _w=root._w,
                    _last_child_ids=root._last_child_ids if root._last_child_ids is not None else {},
                    children=root.children,
                    file_list=fake_list,
                    current_items_data={"row1": md_item},
                    context_menu=ctx_menu,
                    file_ops_menu=ops_menu,
                    show_preview_var=preview_var,
                    get_selected_right_panel_items=lambda: [md_item],
                    get_active_profile_object=lambda: None,
                    start_analysis=lambda: None,
                    add_selected_folder_to_profile=lambda: None,
                    open_selected_file_versions=lambda: None,
                    _populate_file_ops_menu=lambda _items: ops_menu.add_command(label="Yeniden Adlandır"),
                    show_file_properties=lambda: None,
                )
                with patch("tkinter.Menu.tk_popup"), patch("tkinter.Menu.grab_release"):
                    built_closed = None
                    orig_popup = MobileFileExplorer.show_context_menu
                    captured_menus = []
                    from ib_ui.explorer.ib_menu_builder import MenuBuilder
                    orig_build = MenuBuilder.build_context_menu

                    def _capture_build(self_b, *args, **kwargs):
                        m = orig_build(self_b, *args, **kwargs)
                        captured_menus.append(m)
                        return m

                    with patch.object(MenuBuilder, "build_context_menu", _capture_build):
                        orig_popup(fake_main, types.SimpleNamespace(x=5, y=5, x_root=10, y_root=10))
                        built_closed = captured_menus[-1]
                        labels_closed = [
                            built_closed.entrycget(i, "label")
                            for i in range(built_closed.index("end") + 1)
                            if built_closed.type(i) == "command"
                        ]
                        self.assertIn("MD Düzenle", labels_closed)
                        self.assertIn("MD Göster", labels_closed)

                        # Önizleme paneli açıkken yalnızca 'MD Düzenle' görünür, 'MD Göster' gizlenir
                        preview_var.set(True)
                        orig_popup(fake_main, types.SimpleNamespace(x=5, y=5, x_root=10, y_root=10))
                        built_open = captured_menus[-1]
                        labels_open = [
                            built_open.entrycget(i, "label")
                            for i in range(built_open.index("end") + 1)
                            if built_open.type(i) == "command"
                        ]
                self.assertIn("MD Düzenle", labels_open)
                self.assertNotIn("MD Göster", labels_open)
            finally:
                destroy_tk_root(root)

    def test_v3_database_migrates_notes_md_column_on_init(self):
        """user_version=3 ve notes_md sütunu olmayan eski bir SQLite veritabanının açılışta v4'e yükselip get_profile_backup_sessions çalıştırdığını doğrular."""
        import sqlite3
        from ib_core.ib_version_manager import VersionManager

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_p = os.path.join(tmp_dir, "legacy_v3.db")
            conn = sqlite3.connect(db_p)
            conn.execute("""
                CREATE TABLE backup_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_type TEXT NOT NULL,
                    profile_name TEXT,
                    device_name TEXT,
                    device_type TEXT DEFAULT 'DISK',
                    started_at TEXT NOT NULL,
                    completed_at TEXT,
                    status TEXT NOT NULL,
                    copied_files_count INTEGER DEFAULT 0,
                    new_files_count INTEGER DEFAULT 0,
                    updated_files_count INTEGER DEFAULT 0,
                    total_copied_bytes INTEGER DEFAULT 0
                )
            """)
            conn.execute("""
                INSERT INTO backup_sessions (session_type, profile_name, device_name, started_at, status, copied_files_count, total_copied_bytes)
                VALUES ('PROFILE', 'EskiProf', 'Local', '2026-11-20T10:00:00', 'COMPLETED', 2, 512)
            """)
            conn.execute("PRAGMA user_version = 3")
            conn.commit()
            conn.close()

            db = BackupDatabase(db_path=db_p)
            self.assertTrue(os.path.isfile(f"{db_p}.v3.bak"))
            sessions = VersionManager.get_profile_backup_sessions(db, "EskiProf")
            self.assertEqual(len(sessions), 1)
            self.assertEqual(sessions[0]["notes_md"], "")
            self.assertTrue(db.save_session_notes(sessions[0]["id"], "# Migrasyon Notu"))
            self.assertEqual(db.get_session_notes(sessions[0]["id"]), "# Migrasyon Notu")
            with db.get_connection() as c2:
                self.assertEqual(c2.execute("PRAGMA user_version").fetchone()[0], BackupDatabase.SCHEMA_VERSION)
            db = None
            gc.collect()

    def test_restore_session_note_green_banner_and_double_click_preview(self):
        """Geri Dön tarih tablosunda açıklamalı oturum seçilince parlak yeşil ilk satır şeridini ve çift tıklamayla MD önizleme açılışını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "banner.db"))
            db.save_profile("BannerProf", [{"source_path": [tmp_dir], "target_dir": tmp_dir}])
            sid_with = db.start_backup_session("PROFILE", "BannerProf", "Local", {"new_count": 1}, device_type="DISK")
            db.finish_backup_session(sid_with, "COMPLETED", 1, 0, 500)
            db.save_session_notes(sid_with, "# Ilk Satir Ozeti\nIkinci satir detayi\n")

            sid_empty = db.start_backup_session("PROFILE", "BannerProf", "Local", {"new_count": 1}, device_type="DISK")
            db.finish_backup_session(sid_empty, "COMPLETED", 1, 0, 200)

            root = ctk.CTk()
            root.withdraw()
            try:
                rst = RestoreVersionDialog(root, db, initial_profile_name="BannerProf")
                rst.update()

                rid_by_sid = {s["id"]: r for r, s in rst.session_row_map.items()}
                r_with = rid_by_sid[sid_with]
                r_empty = rid_by_sid[sid_empty]

                # Açıklamalı oturum seçilince yeşil şeritte ilk satır görünür
                rst.sessions_tree.selection_set(r_with)
                rst.on_session_selected(None)
                rst.update()
                self.assertTrue(bool(rst.session_note_banner.winfo_manager()))
                self.assertEqual(rst.session_note_banner_lbl.cget("text"), "📝 Ilk Satir Ozeti")
                self.assertEqual(rst.session_note_banner_lbl.cget("text_color"), "#69f0ae")

                # Oturum satırına çift tıklanınca MD editör önizleme modunda açılır
                with patch.object(rst.sessions_tree, "identify_region", return_value="cell"), \
                     patch.object(rst.sessions_tree, "identify_row", return_value=r_with), \
                     patch("ib_ui.viewers.ib_markdown_viewer_dialog.MarkdownViewerDialog") as m_md:
                    rst.on_session_row_double_click(types.SimpleNamespace(x=10, y=10))
                m_md.assert_called_once()
                self.assertTrue(m_md.call_args.kwargs["read_only"])
                self.assertIn("Ikinci satir detayi", m_md.call_args.kwargs["content"])

                # Açıklamasız oturum seçilince yeşil şerit gizlenir; çift tıkta standart satır detayı açılır
                rst.sessions_tree.selection_set(r_empty)
                rst.on_session_selected(None)
                rst.update()
                self.assertFalse(bool(rst.session_note_banner.winfo_manager()))
                with patch.object(rst.sessions_tree, "identify_region", return_value="cell"), \
                     patch.object(rst.sessions_tree, "identify_row", return_value=r_empty), \
                     patch("ib_ui.restore.ib_restore_actions.show_treeview_row_details") as m_det:
                    rst.on_session_row_double_click(types.SimpleNamespace(x=10, y=10))
                m_det.assert_called_once()
                rst.destroy()
            finally:
                destroy_tk_root(root)
                db = None
                gc.collect()

    def test_renderer_html_blocks_badges_links_alignment_and_nested_code(self):
        """Gömülü HTML blokları (<div align='center'>, <p>, çok satırlı <img>, shields.io rozet, <a> anchor) ve kalın içi kod biçimini doğrular."""
        import tkinter as tk
        from PIL import Image
        from ib_ui.viewers.ib_markdown_renderer import render_markdown_to_text
        from ib_ui.viewers.ib_md_html_helpers import resolve_md_anchor

        sample_md = (
            '<div align="center">\n\n'
            "# 📦 HTML → MHTML Dönüştürücü (`MHTML Studio`)\n\n"
            "**Tek dosya (`.mhtml`/`.mht`) aracı.**\n\n"
            "<p>\n"
            "  <img\n"
            '    src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python" alt="Python 3.10+">\n'
            "  <img\n"
            '    src="https://img.shields.io/badge/Format-RFC%202557%20%26%20HTML5%20Data--URI-16A34A?style=for-the-badge" alt="Format">\n'
            "</p>\n\n"
            "<p>\n"
            '  <a href="#-proje-hakkında">Proje Hakkında</a> •\n'
            '  <a href="#-komut-satırı---cli-otomasyon-rehberi">CLI Rehberi</a>\n'
            "</p>\n\n"
            "<br>\n\n"
            "<img\n"
            '  src="screenshots/missing.png" alt="Eksik Ekran" width="96%">\n\n'
            '<img src="real_local.png" alt="Gerçek Görsel">\n\n'
            "</div>\n\n"
            "---\n\n"
            "## 🎯 Proje Hakkında\n\n"
            "Normal sol hizalı paragraf.\n\n"
            "## ⚡ Komut Satırı (`--cli`) Otomasyon Rehberi\n"
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            real_png = os.path.join(tmp_dir, "real_local.png")
            Image.new("RGB", (40, 20), color=(30, 144, 255)).save(real_png)

            root = ctk.CTk()
            root.withdraw()
            try:
                tb = tk.Text(root)
                render_markdown_to_text(tb, sample_md, base_dir=tmp_dir, img_max_w=420)
                rendered = tb.get("1.0", "end-1c")

                # Ham HTML sızıntısı olmamalı
                for raw_tok in ("<p>", "</p>", "<img", "<a href", "<div", "</div>"):
                    self.assertNotIn(raw_tok, rendered)

                # Eksik görsel yer tutucu olarak gösterilmeli, gerçek yerel PNG tk.Image olarak eklenmeli
                from ib_ui.viewers.ib_md_emoji_renderer import extract_text_with_emojis
                rendered_with_em = extract_text_with_emojis(tb, "1.0", "end-1c")
                self.assertIn("🖼️ [Eksik Ekran]", rendered_with_em)
                self.assertGreaterEqual(len(tb.image_names()), 1)

                # Shields.io rozet widget'ları iki parçalı ve çözülmüş etiketlerle oluşturulmalı
                badge_texts = []
                for w_name in tb.window_names():
                    w = tb.nametowidget(w_name)
                    meta = getattr(w, "_md_export_meta", None)
                    if isinstance(meta, dict) and meta.get("kind") == "badge":
                        badge_texts.append(meta.get("text", ""))
                self.assertIn("PYTHON 3.10+", badge_texts)
                self.assertIn("FORMAT RFC 2557 & HTML5 DATA-URI", badge_texts)

                # Hizalama <div align="center"> içinde uygulanmalı, </div> sonrasında bitmeli
                center_txt = "".join(
                    tb.get(tb.tag_ranges("md_center")[i], tb.tag_ranges("md_center")[i + 1])
                    for i in range(0, len(tb.tag_ranges("md_center")), 2)
                )
                self.assertIn("MHTML Studio", center_txt)
                self.assertIn("Proje Hakkında", center_txt)
                self.assertNotIn("Normal sol hizalı paragraf.", center_txt)

                # Kalın metin içindeki `.mhtml` hem bold hem code_inline etiketi almalı (ters tırnak yok)
                self.assertNotIn("`.mhtml`", rendered)
                code_texts = [
                    tb.get(tb.tag_ranges("md_code_inline")[i], tb.tag_ranges("md_code_inline")[i + 1])
                    for i in range(0, len(tb.tag_ranges("md_code_inline")), 2)
                ]
                self.assertTrue(any(".mhtml" in t for t in code_texts))

                # HTML <a href="#-proje-hakkında"> tıklanabilir bağlantı ve anchor eşleşmesi çalışmalı
                self.assertIn("Proje Hakkında", rendered)
                self.assertIn("#-proje-hakkında", getattr(tb, "_md_link_meta", {}).values())
                self.assertIn("#-komut-satırı---cli-otomasyon-rehberi", getattr(tb, "_md_link_meta", {}).values())
                self.assertIsNotNone(resolve_md_anchor({"🎯-proje-hakkında": "10.0", "proje-hakkında": "12.0"}, "-proje-hakkında"))
                tb.destroy()
            finally:
                destroy_tk_root(root)

    def test_html_export_embedded_html_sanitization_and_browser_preview(self):
        """convert_markdown_to_html gömülü HTML/görsel çözümleme, XSS temizliği ve Tarayıcıda Önizle akışını doğrular."""
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp_dir:
            img_path = os.path.join(tmp_dir, "ekran.png")
            Image.new("RGB", (32, 16), color=(0, 128, 0)).save(img_path)

            md_src = (
                '<div align="center">\n'
                "# 📦 Başlık\n\n"
                "<p>\n"
                '  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB" alt="Python">\n'
                "</p>\n"
                "<p>\n"
                '  <a href="#-proje-hakkında">Proje Hakkında</a>\n'
                "</p>\n"
                '<img src="ekran.png" alt="Yerel" onerror="alert(1)">\n'
                '<a href="javascript:alert(1)">Zararlı</a>\n'
                "</div>\n\n"
                "## 🎯 Proje Hakkında\n"
                "<script>alert(1)</script>\n"
            )
            html_out = convert_markdown_to_html(md_src, title="Örnek", base_dir=tmp_dir)
            self.assertIn('<div align="center">', html_out)
            self.assertIn("https://img.shields.io/badge/Python-3.10%2B-3776AB", html_out)
            self.assertIn('<a href="#-proje-hakkında">Proje Hakkında</a>', html_out)
            self.assertIn('<a id="-proje-hakkında"></a>', html_out)
            self.assertIn("file:///", html_out)
            self.assertIn("ekran.png", html_out)
            self.assertNotIn("onerror=", html_out.lower())
            self.assertNotIn("javascript:", html_out.lower())
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_out)
            self.assertNotIn("<script>alert(1)</script>", html_out)

            # MarkdownViewerDialog.preview_in_browser() izole klasöre HTML yazıp webbrowser.open çağırır
            preview_dir = os.path.join(tmp_dir, "browser_prev")
            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = MarkdownViewerDialog(
                    root,
                    content=md_src,
                    document_title="sample.md",
                    read_only=True,
                    base_dir=tmp_dir,
                )
                dlg.update()
                with patch("ib_ui.viewers.ib_md_tools_mixin.get_session_preview_dir", return_value=preview_dir), \
                     patch("ib_ui.viewers.ib_md_tools_mixin.webbrowser.open", return_value=True) as m_open:
                    out_file = dlg.preview_in_browser()
                self.assertTrue(out_file and os.path.isfile(out_file))
                self.assertEqual(os.path.dirname(os.path.normpath(out_file)), os.path.normpath(preview_dir))
                m_open.assert_called_once()
                self.assertTrue(m_open.call_args.args[0].startswith("file:///"))
                dlg.destroy()
            finally:
                destroy_tk_root(root)

    def test_color_emoji_rendering_in_headings_tables_and_clipboard(self):
        """Renkli emojilerin başlık, uyarı kutusu ve tablo hücrelerinde görsel olarak çizildiğini ve kopyalama/Word aktarımında Unicode olarak korunduğunu doğrular."""
        import tkinter as tk
        from ib_ui.viewers.ib_markdown_renderer import render_markdown_to_text
        from ib_ui.viewers.ib_md_emoji_renderer import extract_text_with_emojis
        from ib_ui.viewers.ib_rich_clipboard import build_markdown_preview_rich_html

        md_doc = (
            "## ⚖️ Çıktı Biçimleri Karşılaştırması\n\n"
            "> [!WARNING]\n"
            "> Dikkat metni\n\n"
            "| Özellik | MHTML | HTML5 |\n"
            "| :--- | :---: | :---: |\n"
            "| Taşınabilirlik | ✅ | ✅ |\n"
            "| Bağlantılar | ⚠️ Kısıtlı | ✅ %100 çalışır |\n"
            "| JavaScript | ❌ Devre dışı | ✅ %100 çalışır |\n"
        )
        root = ctk.CTk()
        root.withdraw()
        try:
            tb = tk.Text(root)
            render_markdown_to_text(tb, md_doc, base_size=12, img_max_w=420)

            emoji_chars = [
                meta.get("char")
                for meta in getattr(tb, "_md_image_meta", {}).values()
                if isinstance(meta, dict) and meta.get("kind") == "emoji"
            ]
            self.assertIn("⚖️", emoji_chars)
            self.assertIn("⚠️", emoji_chars)

            recovered = extract_text_with_emojis(tb, "1.0", "end-1c")
            self.assertIn("⚖️ Çıktı Biçimleri Karşılaştırması", recovered)
            self.assertIn("⚠️ Uyarı", recovered)

            # Tablo hücrelerindeki ✅, ⚠️ ve ❌ renkli görsel (image) olarak eklenmiş olmalı
            tbl_widgets = [tb.nametowidget(w_name) for w_name in tb.window_names()]
            self.assertEqual(len(tbl_widgets), 1)
            img_labels = [
                w for w in tbl_widgets[0].winfo_children()
                if isinstance(w, tk.Label) and str(w.cget("image") or "")
            ]
            self.assertGreaterEqual(len(img_labels), 6)

            # Word/HTML zengin kopyalama akışı başlık içindeki ⚖️ emojisini inline Unicode olarak korumalı
            html_frag, plain_txt, _ = build_markdown_preview_rich_html(tb, base_size=12, use_selection=False)
            self.assertIn("⚖️", plain_txt)
            self.assertIn("⚖️", html_frag)
            self.assertNotIn('<img src="file:///', html_frag)
            tb.destroy()
        finally:
            destroy_tk_root(root)

    def test_table_font_size_matches_body_font_size_and_scales_with_zoom(self):
        """Markdown ve HTML tablo hücre font boyutlarının gövde font boyutuyla eşleştiğini ve zoom ile ölçeklendiğini doğrular."""
        import tkinter as tk
        import tkinter.font as tkfont
        from ib_ui.viewers.ib_markdown_renderer import render_markdown_to_text
        from ib_ui.viewers.ib_rich_clipboard import build_markdown_preview_rich_html

        def _font_pt(root_w, font_spec):
            return abs(int(tkfont.Font(root=root_w, font=font_spec).cget("size")))

        def _collect_text_labels(widget):
            found = []
            for ch in widget.winfo_children():
                if isinstance(ch, tk.Label) and str(ch.cget("text") or "").strip():
                    found.append(ch)
                else:
                    found.extend(_collect_text_labels(ch))
            return found

        md_doc = (
            "Gövde paragraf metni.\n\n"
            "| Özellik | Durum |\n"
            "| :--- | :--- |\n"
            "| Hız | Hızlı |\n"
            "| Çoklu | ✅ Tamam ⚠️ Uyarı |\n\n"
            "<table><tr><td>HTML A</td><td>HTML B</td></tr></table>\n"
        )
        root = ctk.CTk()
        root.withdraw()
        try:
            tb = tk.Text(root)
            for sz in (15, 18):
                tb.delete("1.0", "end")
                render_markdown_to_text(tb, md_doc, base_size=sz, img_max_w=420)
                self.assertEqual(_font_pt(root, tb.tag_cget("md_body", "font")), sz)
                self.assertEqual(_font_pt(root, tb.tag_cget("md_table_hdr", "font")), sz)
                self.assertEqual(_font_pt(root, tb.tag_cget("md_table_row", "font")), sz)
                tbl_widgets = [tb.nametowidget(wn) for wn in tb.window_names()]
                self.assertEqual(len(tbl_widgets), 1)
                labels = _collect_text_labels(tbl_widgets[0])
                self.assertGreaterEqual(len(labels), 6)
                for lbl in labels:
                    self.assertEqual(_font_pt(root, lbl.cget("font")), sz)
                if sz == 15:
                    html_frag, _, _ = build_markdown_preview_rich_html(tb, base_size=sz, use_selection=False)
                    self.assertIn("font-size:15pt", html_frag)
            tb.destroy()

            dlg = MarkdownViewerDialog(root, content=md_doc, document_title="tbl.md", read_only=True)
            dlg.update()
            init_sz = dlg.base_size
            init_tbls = [dlg.doc_text.nametowidget(wn) for wn in dlg.doc_text.window_names()]
            self.assertEqual(len(init_tbls), 1)
            for lbl in _collect_text_labels(init_tbls[0]):
                self.assertEqual(_font_pt(root, lbl.cget("font")), init_sz)
            dlg.change_font_size(3)
            dlg.update()
            new_sz = dlg.base_size
            self.assertEqual(new_sz, min(22, init_sz + 3))
            self.assertEqual(_font_pt(root, dlg.doc_text.tag_cget("md_body", "font")), new_sz)
            new_tbls = [dlg.doc_text.nametowidget(wn) for wn in dlg.doc_text.window_names()]
            self.assertEqual(len(new_tbls), 1)
            for lbl in _collect_text_labels(new_tbls[0]):
                self.assertEqual(_font_pt(root, lbl.cget("font")), new_sz)
            dlg.destroy()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
