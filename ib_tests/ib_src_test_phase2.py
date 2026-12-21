"""Gelişmiş Arama Faz-2 (Grep, ZIP içi arama, Ön İzleme, Şablonlar, Çoklu Klasör, Duplicate) izole test paketi."""

import json
import os
import queue
import tempfile
import tkinter as tk
import unittest
from unittest.mock import MagicMock, patch
import zipfile

import customtkinter as ctk

from ib_core.ib_src_content import (
    ContentSearchOptions,
    find_duplicates_in_paths,
    read_zip_member_bytes,
    search_file_content,
    validate_content_query,
)
from ib_core.ib_src_engine import AdvancedSearchEngine, SearchConfig, SearchStats
from ib_db.ib_database import BackupDatabase
from ib_tests.ib_test_helpers import destroy_tk_root, install_tk_bgerror_filter
from ib_ui.search.ib_src_dialog import AdvancedSearchDialog
from ib_ui.search.ib_src_extra_tabs import BUILTIN_SEARCH_PRESETS
from ib_ui.search.ib_src_feed_bridge import apply_search_highlight_to_editor


class TestContentAndZipSearch(unittest.TestCase):
    """Dosya içi metin (Grep), kodlama, ters eşleşme, ikili atlama ve .zip içi arama testleri."""

    def test_grep_utf8_cp1254_whole_word_invert_and_binary_skip(self):
        """UTF-8, CP1254 Türkçe metin arama, tam kelime, ters eşleşme, boyut sınırı ve ikili dosya atlamayı doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            f_utf8 = os.path.join(tmpdir, "rapor.txt")
            f_cp = os.path.join(tmpdir, "tr_not.txt")
            f_other = os.path.join(tmpdir, "temiz.txt")
            f_bin = os.path.join(tmpdir, "data.bin")
            f_big = os.path.join(tmpdir, "buyuk.log")

            with open(f_utf8, "w", encoding="utf-8") as fh:
                fh.write("Birinci satır\nBackupDatabase sınıfı çalışıyor\nBackupDatabase_extra\n")
            with open(f_cp, "wb") as fh:
                fh.write("Şube müdürü öğle arasıBackup\nŞablon BackupDatabase hazır".encode("cp1254"))
            with open(f_other, "w", encoding="utf-8") as fh:
                fh.write("Bu dosyada aranan terim yok.\n")
            with open(f_bin, "wb") as fh:
                fh.write(b"\x00\x01\x02BackupDatabase\x00\x03")
            with open(f_big, "w", encoding="utf-8") as fh:
                fh.write("BackupDatabase " * 20000)

            ok_rx, err_rx = validate_content_query("[bozuk", use_regex=True)
            self.assertFalse(ok_rx)
            self.assertIn("Regex", err_rx)

            # Tam kelime eşleşmesi: satır 2 eşleşmeli, satır 3 (BackupDatabase_extra) eşleşmemeli
            opts_ww = ContentSearchOptions(query="BackupDatabase", whole_word=True)
            r_utf = search_file_content(f_utf8, opts_ww)
            self.assertTrue(r_utf.matched)
            self.assertEqual(len(r_utf.lines), 1)
            self.assertEqual(r_utf.lines[0].line_no, 2)

            # CP1254 Türkçe dosya okuma
            r_cp = search_file_content(f_cp, ContentSearchOptions(query="Şablon"))
            self.assertTrue(r_cp.matched)
            self.assertEqual(r_cp.encoding, "cp1254")

            # İkili dosya otomatik atlanmalı
            r_bin = search_file_content(f_bin, ContentSearchOptions(query="BackupDatabase"))
            self.assertFalse(r_bin.matched)

            # Maksimum dosya boyutu sınırı
            r_big = search_file_content(f_big, ContentSearchOptions(query="BackupDatabase", max_file_mb=0.05))
            self.assertFalse(r_big.matched)

            # Ters eşleşme (invert_match): terimi içermeyen temiz.txt eşleşmeli
            q_inv = queue.Queue()
            cfg_inv = SearchConfig(
                root_dirs=[tmpdir],
                include_mask="*.txt",
                content_query="BackupDatabase",
                content_invert_match=True,
            )
            AdvancedSearchEngine.run(cfg_inv, result_queue=q_inv)
            self.assertEqual([it.name for it in list(q_inv.queue)], ["temiz.txt"])

    def test_zip_archive_member_and_content_search(self):
        """Stdlib zipfile ile .zip içindeki dosya adı/içerik aramasını ve bozuk zip korumasını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            zip_p = os.path.join(tmpdir, "paket.zip")
            bad_zip = os.path.join(tmpdir, "bozuk.zip")
            with zipfile.ZipFile(zip_p, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("ic/notlar.md", "Merhaba\nArananAnahtar burada\n")
                zf.writestr("ic/bos.py", "x = 1\n")
            with open(bad_zip, "wb") as fh:
                fh.write(b"not a valid zip")

            q_zip = queue.Queue()
            cfg = SearchConfig(
                root_dirs=[tmpdir],
                include_mask="*.md",
                content_query="ArananAnahtar",
                search_in_zip=True,
            )
            AdvancedSearchEngine.run(cfg, result_queue=q_zip)
            hits = list(q_zip.queue)
            self.assertEqual(len(hits), 1)
            self.assertTrue(hits[0].is_archive_member)
            self.assertEqual(hits[0].archive_path, zip_p)
            self.assertEqual(hits[0].member_name, "ic/notlar.md")
            self.assertEqual(hits[0].match_lines[0].line_no, 2)

            raw, err = read_zip_member_bytes(zip_p, "ic/notlar.md")
            self.assertEqual(err, "")
            self.assertIn(b"ArananAnahtar", raw)

    def test_content_boolean_and_or_not_parens_quotes_and_turkish_ci_in_docx_and_txt(self):
        """Word (.docx) ve metin dosyalarında belge geneli AND/OR/NOT, parantez, tırnaklı ifade ve Türkçe İ/i eşleşmesini doğrular."""
        from ib_editor.ib_py_editor_ops import find_text_matches
        from ib_ui.search.ib_src_feed_bridge import apply_search_highlight_to_editor

        w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

        def _make_docx(path, paragraphs):
            body = "".join(f'<w:p><w:r><w:t xml:space="preserve">{p}</w:t></w:r></w:p>' for p in paragraphs)
            doc_xml = (
                f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                f'<w:document xmlns:w="{w_ns}"><w:body>{body}</w:body></w:document>'
            )
            with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("word/document.xml", doc_xml.encode("utf-8"))

        with tempfile.TemporaryDirectory() as tmpdir:
            docx_cross = os.path.join(tmpdir, "uyumlu.docx")
            docx_only_first = os.path.join(tmpdir, "eksik.docx")
            docx_draft = os.path.join(tmpdir, "taslak.docx")
            docx_literal = os.path.join(tmpdir, "aynen.docx")
            txt_phrase = os.path.join(tmpdir, "rapor.txt")

            _make_docx(docx_cross, ["ÖNCEKİ dönem özeti", "Ara paragraf", "Ek detaylar", "HARİÇ tutulan kalemler"])
            _make_docx(docx_only_first, ["Sadece önceki kelimesi var"])
            _make_docx(docx_draft, ["Önceki metin", "Hariç liste", "Bu dosya taslak aşamasındadır"])
            _make_docx(docx_literal, ['Burada tam olarak "önceki and hariç" ifadesi geçiyor'])
            with open(txt_phrase, "w", encoding="utf-8") as fh:
                fh.write("Genel yedekleme raporu tamamlandı.\n")

            # 1) Küçük harf 'and' ile .docx içinde farklı paragraflarda Türkçe İ/i eşleşmesi ve çoklu vurgu
            q1 = queue.Queue()
            AdvancedSearchEngine.run(
                SearchConfig(root_dirs=[tmpdir], include_mask="*.docx", content_query="önceki and hariç"),
                result_queue=q1,
            )
            hits1 = {it.name: it for it in list(q1.queue)}
            self.assertEqual(set(hits1.keys()), {"uyumlu.docx", "taslak.docx", "aynen.docx"})
            self.assertEqual(hits1["uyumlu.docx"].match_summary, "2 paragraf")
            self.assertEqual([ml.line_no for ml in hits1["uyumlu.docx"].match_lines], [1, 4])

            # 2) Parantezli AND NOT ile taslak dosyasını eleme
            q2 = queue.Queue()
            AdvancedSearchEngine.run(
                SearchConfig(root_dirs=[tmpdir], include_mask="*.docx", content_query="(önceki OR sonraki) AND NOT taslak"),
                result_queue=q2,
            )
            names2 = {it.name for it in list(q2.queue)}
            self.assertEqual(names2, {"uyumlu.docx", "eksik.docx", "aynen.docx"})

            # 3) Tırnak içi '"önceki and hariç"' sadece birebir 3 kelimelik cümleyi bulmalı
            q3 = queue.Queue()
            AdvancedSearchEngine.run(
                SearchConfig(root_dirs=[tmpdir], include_mask="*.docx", content_query='"önceki and hariç"'),
                result_queue=q3,
            )
            self.assertEqual([it.name for it in list(q3.queue)], ["aynen.docx"])

            # 4) Operatörsüz çok kelimeli düz ifade eskisi gibi tam ifade aramalı
            q4 = queue.Queue()
            AdvancedSearchEngine.run(
                SearchConfig(root_dirs=[tmpdir], include_mask="*.txt", content_query="yedekleme raporu"),
                result_queue=q4,
            )
            self.assertEqual([it.name for it in list(q4.queue)], ["rapor.txt"])

            # 5) Yalnızca NOT taslak sorgusunda satır vurgusu olmasa bile özeti 'Eşleşti' olmalı
            q5 = queue.Queue()
            AdvancedSearchEngine.run(
                SearchConfig(root_dirs=[tmpdir], include_mask="aynen.docx; taslak.docx", content_query="NOT taslak"),
                result_queue=q5,
            )
            hits5 = list(q5.queue)
            self.assertEqual([it.name for it in hits5], ["aynen.docx"])
            self.assertEqual(hits5[0].match_summary, "Eşleşti")

            # 6) Geçersiz mantıksal sözdizimi Türkçe uyarıyla reddedilmeli
            for bad_q in ("önceki AND", "(önceki OR hariç", '"kapanmamış', "()"):
                ok_v, err_v = validate_content_query(bad_q, use_regex=False)
                self.assertFalse(ok_v, msg=bad_q)
                self.assertIn("Geçersiz", err_v)

            # 7) Editör Bul şeridi aktarımında 'önceki and hariç' iki kelimeyi de vurgulayan OR regex'ine çevrilmeli
            class _Var:
                def __init__(self):
                    self.v = ""
                def set(self, val):
                    self.v = val
                def get(self):
                    return self.v

            ed = type("Ed", (), {
                "winfo_exists": lambda _s: True,
                "search_var": _Var(),
                "search_case_sensitive": False,
                "search_whole_word": False,
                "search_use_regex": False,
                "_search_matches": [],
                "_search_idx": -1,
                "toggle_find_bar": lambda _s, show=True, prefill_selection=False: None,
            })()
            self.assertTrue(apply_search_highlight_to_editor(ed, ContentSearchOptions(query="önceki and hariç")))
            self.assertTrue(ed.search_use_regex)
            ed_matches, err_ed = find_text_matches("ÖNCEKİ bölüm ve HARİÇ liste", ed.search_var.get(), use_regex=ed.search_use_regex)
            self.assertIsNone(err_ed)
            self.assertEqual(len(ed_matches), 2)


class TestPresetsMultiRootPreviewAndDuplicates(unittest.TestCase):
    """Şablonlar, çoklu klasör tarama, sonuç içi duplicate analizi ve ön izleme paneli testleri."""

    def test_multi_root_and_duplicate_grouping(self):
        """Çoklu ';' klasör taramasını ve DuplicateFinder tabanlı kopya dosya gruplamasını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            d1 = os.path.join(tmpdir, "klasor1")
            d2 = os.path.join(tmpdir, "klasor2")
            os.makedirs(d1, exist_ok=True)
            os.makedirs(d2, exist_ok=True)

            payload = b"ayni_icerik_blogu_" * 50
            f1 = os.path.join(d1, "kopya1.txt")
            f2 = os.path.join(d2, "kopya2.txt")
            f3 = os.path.join(d2, "farkli.txt")
            with open(f1, "wb") as fh:
                fh.write(payload)
            with open(f2, "wb") as fh:
                fh.write(payload)
            with open(f3, "wb") as fh:
                fh.write(b"tamamen_farkli_icerik")

            q_multi = queue.Queue()
            cfg = SearchConfig(root_dirs=[d1, d2], include_mask="*.txt")
            AdvancedSearchEngine.run(cfg, result_queue=q_multi)
            items = list(q_multi.queue)
            self.assertEqual(len(items), 3)

            groups, wasted = find_duplicates_in_paths([it.full_path for it in items])
            self.assertEqual(len(groups), 1)
            self.assertEqual(len(groups[0][1]), 2)
            self.assertEqual(wasted, len(payload))

    def test_dialog_presets_multi_root_preview_and_collect(self):
        """Şablon kaydet/yükle/sil, F3 ön izleme bölmesi, eşleşme satırı gösterimi ve klasör yapılı toplamayı doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            src_dir = os.path.join(tmpdir, "kaynak")
            sub_dir = os.path.join(src_dir, "alt")
            out_dir = os.path.join(tmpdir, "toplanan")
            os.makedirs(sub_dir, exist_ok=True)
            os.makedirs(out_dir, exist_ok=True)

            py_file = os.path.join(sub_dir, "ornek.py")
            with open(py_file, "w", encoding="utf-8") as fh:
                fh.write("x = 1\nhedef_sembol = 42\n")

            root = ctk.CTk()
            root.withdraw()
            install_tk_bgerror_filter(root)
            try:
                root.geometry("1020x680+80+60")
                root.db = BackupDatabase(db_path=os.path.join(tmpdir, "phase2.db"))
                root.current_device = {"type": "DISK", "name": "Temp", "path": tmpdir}
                root._get_current_local_dir = lambda: src_dir
                root._ask_text_input = lambda _t, _p: "Benim Özel Şablonum"

                dlg = AdvancedSearchDialog(root)
                dlg.update_idletasks()
                fp = dlg.filters_panel

                # 4 yerleşik şablon listede bulunmalı
                self.assertEqual(len(BUILTIN_SEARCH_PRESETS), 4)
                self.assertGreaterEqual(len(fp._preset_display_map), 4)

                # Kullanıcı şablonu kaydet, değiştirip tekrar yükle ve sil
                fp.mask_var.set("*.py")
                fp.content_query_var.set("hedef_sembol")
                fp.save_current_as_preset()
                fp.mask_var.set("*.txt")
                fp.preset_var.set("Benim Özel Şablonum")
                fp.load_selected_preset()
                self.assertEqual(fp.mask_var.get(), "*.py")
                self.assertEqual(fp.content_query_var.get(), "hedef_sembol")
                fp.delete_selected_preset()

                # Çoklu klasör doğrulama (MTP elenip geçerli yerel klasör kalmalı)
                fp.folder_var.set(f"MTP:\\Phone; {src_dir}")
                cfg, err = fp.build_search_config()
                self.assertEqual(err, "")
                self.assertEqual(cfg.root_dirs, [os.path.normpath(src_dir)])

                # Arama sonucunu manuel yükleyip F3 ön izleme + duplicate + toplu kopyalama dene
                q_res = queue.Queue()
                AdvancedSearchEngine.run(cfg, result_queue=q_res)
                items = list(q_res.queue)
                self.assertEqual(len(items), 1)
                dlg.results_panel.add_results_batch(items)
                first_iid = dlg.results_panel.tree.get_children("")[0]
                dlg.results_panel.tree.selection_set(first_iid)

                dlg.toggle_preview_panel()
                self.assertTrue(dlg._preview_visible)
                dlg.preview_panel._render_item(items[0])
                self.assertEqual(dlg.preview_panel._snippet_line_map.get(1), 2)

                with patch("ib_ui.search.ib_src_actions.filedialog.askdirectory", return_value=out_dir):
                    dlg.action_collect_to_folder(preserve_tree=True)
                self.assertTrue(os.path.isfile(os.path.join(out_dir, "alt", "ornek.py")))
                dlg.on_close()
            finally:
                destroy_tk_root(root)

    def test_toolbar_search_button_packed_before_left_controls_and_visible(self):
        """Araç çubuğunda sağ eylem düğmelerinin (Ara dahil) en önce yerleştiğini ve dar pencerede kesilmediğini doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = ctk.CTk()
            root.withdraw()
            install_tk_bgerror_filter(root)
            try:
                root.geometry("980x620+40+40")
                root.db = BackupDatabase(db_path=os.path.join(tmpdir, "toolbar_test.db"))
                root.current_device = {"type": "DISK", "name": "Temp", "path": tmpdir}
                root._get_current_local_dir = lambda: tmpdir

                dlg = AdvancedSearchDialog(root)
                dlg.geometry("980x620+40+40")
                dlg.update_idletasks()
                dlg.update()
                fp = dlg.filters_panel

                self.assertFalse(hasattr(fp, "scope_badge"))
                row1 = fp.search_btn.master
                slaves = row1.pack_slaves()
                idx_clear = slaves.index(fp.clear_btn)
                idx_stop = slaves.index(fp.stop_btn)
                idx_pause = slaves.index(fp.pause_btn)
                idx_search = slaves.index(fp.search_btn)
                idx_folder = slaves.index(fp.folder_combo)
                self.assertLess(idx_clear, idx_stop)
                self.assertLess(idx_stop, idx_pause)
                self.assertLess(idx_pause, idx_search)
                self.assertLess(idx_search, idx_folder)
                self.assertEqual(fp.search_btn.pack_info().get("side"), "right")
                self.assertGreaterEqual(fp.search_btn.winfo_width(), 70)
                dlg.on_close()
            finally:
                destroy_tk_root(root)

    def test_advanced_filter_tabs_compact_custom_bar(self):
        """Gelişmiş filtre sekme çubuğunun yalnızca aktif sekmeyi gösterdiğini ve kompakt kaldığını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = ctk.CTk()
            root.withdraw()
            install_tk_bgerror_filter(root)
            try:
                root.geometry("1080x680+40+40")
                root.db = BackupDatabase(db_path=os.path.join(tmpdir, "tabs_test.db"))
                root.current_device = {"type": "DISK", "name": "Temp", "path": tmpdir}
                root._get_current_local_dir = lambda: tmpdir

                dlg = AdvancedSearchDialog(root)
                fp = dlg.filters_panel
                fp.toggle_advanced_panel()
                for tab_name in (
                    "İsim & Dışlama",
                    "Boyut, Tarih & Öznitelik",
                    "Dosya İçi Metin & ZIP",
                    "Şablonlar",
                ):
                    fp.select_advanced_tab(tab_name)
                    dlg.update_idletasks()
                    self.assertEqual(fp._active_adv_tab, tab_name)
                    for k, frm in fp._adv_tab_frames.items():
                        self.assertEqual(frm.winfo_manager(), "pack" if k == tab_name else "")
                    scale = ctk.ScalingTracker.get_widget_scaling(fp.adv_card) or 1.0
                    logical_h = fp.adv_card.winfo_reqheight() / scale
                    self.assertLess(logical_h, 150)
                dlg.on_close()
            finally:
                destroy_tk_root(root)

    def test_apply_search_highlight_to_editor_opens_findbar_and_jumps_to_line(self):
        """Arama kelimesinin Find Bar destekli ve araç çubuğu aramalı editörlerde tüm eşleşmeleri vurguladığını doğrular."""
        class _FakeVar:
            def __init__(self):
                self._v = ""

            def set(self, v):
                self._v = v

            def get(self):
                return self._v

        class _FakeBtn:
            def __init__(self):
                self.fg_color = "#37474f"

            def configure(self, **kw):
                if "fg_color" in kw:
                    self.fg_color = kw["fg_color"]

        class _FakeText:
            def __init__(self):
                self.marks = {}
                self.seen = []

            def mark_set(self, m, pos):
                self.marks[m] = pos

            def see(self, pos):
                self.seen.append(pos)

        class _FakeFindBarEditor:
            def __init__(self):
                self.search_var = _FakeVar()
                self.search_case_sensitive = False
                self.search_whole_word = False
                self.search_use_regex = False
                self.case_btn = _FakeBtn()
                self.word_btn = _FakeBtn()
                self.regex_btn = _FakeBtn()
                self.code_text = _FakeText()
                self._search_matches = [("2.4", "2.9"), ("10.8", "10.13"), ("25.1", "25.6")]
                self._search_idx = -1
                self.find_bar_calls = []
                self.highlighted_count = 0
                self.cursor_updates = 0

            def winfo_exists(self):
                return True

            def toggle_find_bar(self, show=None, prefill_selection=True):
                self.find_bar_calls.append((show, prefill_selection))

            def _highlight_current_match(self):
                self.highlighted_count += 1

            def _update_cursor_status(self):
                self.cursor_updates += 1

        ed = _FakeFindBarEditor()
        opts = ContentSearchOptions(query="hedef", case_sensitive=True, whole_word=True, use_regex=False)
        ok = apply_search_highlight_to_editor(ed, search_opts=opts, line_no=10)
        self.assertTrue(ok)
        self.assertEqual(ed.search_var.get(), "hedef")
        self.assertTrue(ed.search_case_sensitive)
        self.assertTrue(ed.search_whole_word)
        self.assertFalse(ed.search_use_regex)
        self.assertEqual(ed.case_btn.fg_color, "#1f538d")
        self.assertEqual(ed.word_btn.fg_color, "#1f538d")
        self.assertEqual(ed.regex_btn.fg_color, "#37474f")
        self.assertEqual(ed.find_bar_calls, [(True, False)])
        self.assertEqual(ed._search_idx, 1)
        self.assertEqual(ed.highlighted_count, 1)
        self.assertEqual(ed.code_text.marks.get("insert"), "10.8")
        self.assertEqual(ed.code_text.seen[-1], "10.8")
        self.assertEqual(ed.cursor_updates, 1)

        # Araç çubuğu aramalı editör (toggle_find_bar olmayan, perform_search olan)
        md_ed = MagicMock()
        del md_ed.toggle_find_bar
        md_ed.text = None
        md_ed.code_text = None
        md_ed.winfo_exists.return_value = True
        md_ed.search_var = _FakeVar()
        md_ed.doc_text = _FakeText()
        md_ed._search_matches = [("4.0", "4.5"), ("18.2", "18.7")]
        md_ed._search_idx = -1
        ok_md = apply_search_highlight_to_editor(md_ed, search_opts={"query": "kelime"}, line_no=18)
        self.assertTrue(ok_md)
        md_ed.perform_search.assert_called_once()
        self.assertEqual(md_ed._search_idx, 1)
        self.assertEqual(md_ed.doc_text.marks.get("insert"), "18.2")

        # Ters eşleşmede (invert_match=True) kelime vurgusu açılmamalı, sadece satıra gitmeli
        inv_opts = ContentSearchOptions(query="yok", invert_match=True)
        with patch("ib_ui.search.ib_src_feed_bridge._jump_editor_to_line") as mock_jump:
            ok_inv = apply_search_highlight_to_editor(ed, search_opts=inv_opts, line_no=7)
            self.assertFalse(ok_inv)
            mock_jump.assert_called_once_with(ed, 7)

    def test_editor_opened_from_search_dialog_remembers_font_size(self):
        """Gelişmiş Arama penceresinden açılan PyEditorDialog'un kayıtlı yazı tipi boyutunu yükleyip koruduğunu doğrular."""
        from ib_editor.ib_py_editor_dialog import PyEditorDialog

        with tempfile.TemporaryDirectory() as tmpdir:
            py_file = os.path.join(tmpdir, "demo.py")
            with open(py_file, "w", encoding="utf-8") as fh:
                fh.write("print('merhaba')\n")

            root = ctk.CTk()
            root.withdraw()
            install_tk_bgerror_filter(root)
            try:
                root.geometry("1020x660+50+50")
                root.db = BackupDatabase(db_path=os.path.join(tmpdir, "font_test.db"))
                root.db.set_setting("code_viewer_font_size", "18")
                root.current_device = {"type": "DISK", "name": "Temp", "path": tmpdir}
                root._get_current_local_dir = lambda: tmpdir

                dlg = AdvancedSearchDialog(root)
                self.assertIs(dlg.db, root.db)
                self.assertIs(dlg.app_ref, root)

                with patch.object(PyEditorDialog, "grab_set"):
                    ed = PyEditorDialog(
                        dlg, py_file, {"name": "demo.py", "full_path": py_file}, read_only=True, source_context="local"
                    )
                    dlg.update_idletasks()
                    self.assertIs(ed.db, root.db)
                    self.assertEqual(ed.font_size, 18)
                    ed.destroy()
                dlg.on_close()
            finally:
                destroy_tk_root(root)

    def test_results_table_persists_and_restores_column_widths(self):
        """Arama sonuç tablosunun kullanıcı tarafından düzenlenen sütun genişliklerini DB'ye kaydedip sonraki açılışta geri yüklediğini doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = ctk.CTk()
            root.withdraw()
            install_tk_bgerror_filter(root)
            try:
                root.geometry("1200x680+40+40")
                root.db = BackupDatabase(db_path=os.path.join(tmpdir, "col_widths.db"))
                root.current_device = {"type": "DISK", "name": "Temp", "path": tmpdir}
                root._get_current_local_dir = lambda: tmpdir

                expected_widths = {
                    "#0": 330,
                    "location": 410,
                    "type": 95,
                    "size": 110,
                    "date": 165,
                    "match": 120,
                }

                dlg1 = AdvancedSearchDialog(root)
                dlg1.update_idletasks()
                tree1 = dlg1.results_panel.tree
                for cid, w in expected_widths.items():
                    tree1.column(cid, width=w)
                tree1.event_generate("<ButtonRelease-1>")
                dlg1.update()

                raw_saved = root.db.get_setting("adv_search_results_col_widths", "")
                self.assertTrue(raw_saved)
                self.assertEqual(json.loads(raw_saved), expected_widths)
                dlg1.on_close()

                # İkinci açılışta kayıtlı genişlikler geri yüklenmeli
                dlg2 = AdvancedSearchDialog(root)
                dlg2.update_idletasks()
                tree2 = dlg2.results_panel.tree
                restored = {cid: int(tree2.column(cid, "width")) for cid in expected_widths}
                self.assertEqual(restored, expected_widths)
                dlg2.on_close()

                # Uyumsuz/eski sütun kümesi kaydı hata vermeden yoksayılmalı
                root.db.set_setting("adv_search_results_col_widths", json.dumps({"#0": 400, "old_col": 100}))
                dlg3 = AdvancedSearchDialog(root)
                dlg3.update_idletasks()
                self.assertEqual(int(dlg3.results_panel.tree.column("#0", "width")), 250)
                dlg3.on_close()
            finally:
                destroy_tk_root(root)

    def test_preview_panel_stays_visible_with_wide_saved_columns(self):
        """Geniş sütun genişlikleri kayıtlıyken bile F3 ön izleme bölmesinin sıkışmadan görünür kaldığını doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            root = ctk.CTk()
            root.withdraw()
            install_tk_bgerror_filter(root)
            try:
                root.geometry("1100x680+40+40")
                root.db = BackupDatabase(db_path=os.path.join(tmpdir, "wide_preview.db"))
                root.db.set_setting(
                    "adv_search_results_col_widths",
                    json.dumps({"#0": 450, "location": 550, "type": 80, "size": 90, "date": 150, "match": 100}),
                )
                root.current_device = {"type": "DISK", "name": "Temp", "path": tmpdir}
                root._get_current_local_dir = lambda: tmpdir

                dlg = AdvancedSearchDialog(root)
                dlg.geometry("1100x680+40+40")
                dlg.update()
                dlg.toggle_preview_panel()
                dlg.update()

                self.assertTrue(dlg._preview_visible)
                self.assertIs(dlg.workspace_frame.pack_slaves()[0], dlg.preview_panel)
                self.assertGreaterEqual(dlg.preview_panel.winfo_width(), 300)
                dlg.on_close()
            finally:
                destroy_tk_root(root)

    def test_skipped_large_files_stats_and_dialog_warning(self):
        """Boyut sınırını aşan dosyalarda motorun sayaç tuttuğunu ve arayüzde uyarı gösterildiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmpdir:
            small_txt = os.path.join(tmpdir, "kucuk.txt")
            big_txt = os.path.join(tmpdir, "buyuk.txt")
            big_docx = os.path.join(tmpdir, "buyuk.docx")
            zip_path = os.path.join(tmpdir, "arsiv.zip")

            with open(small_txt, "w", encoding="utf-8") as fh:
                fh.write("HedefKelime burada\n")
            with open(big_txt, "w", encoding="utf-8") as fh:
                fh.write("HedefKelime " * 10000)
            with zipfile.ZipFile(big_docx, "w", compression=zipfile.ZIP_STORED) as zf:
                zf.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>" + ("HedefKelime " * 10000) + "</w:t></w:r></w:p></w:body></w:document>")
            with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_STORED) as zf:
                zf.writestr("ic_buyuk.txt", "HedefKelime " * 10000)

            r_big = search_file_content(big_txt, ContentSearchOptions(query="HedefKelime", max_file_mb=0.1))
            self.assertFalse(r_big.matched)
            self.assertTrue(r_big.skipped_too_large)

            r_docx_off = search_file_content(
                big_docx, ContentSearchOptions(query="HedefKelime", max_file_mb=0.1, search_in_docx=False)
            )
            self.assertFalse(r_docx_off.matched)
            self.assertFalse(r_docx_off.skipped_too_large)

            q = queue.Queue()
            cfg = SearchConfig(
                root_dirs=[tmpdir],
                include_mask="*.*",
                content_query="HedefKelime",
                content_max_mb=0.1,
                search_in_zip=True,
                search_in_docx=False,
            )
            stats = AdvancedSearchEngine.run(cfg, result_queue=q)
            self.assertEqual([it.name for it in list(q.queue)], ["kucuk.txt"])
            self.assertEqual(stats.skipped_large_count, 2)
            self.assertEqual(len(stats.skipped_large_files), 2)
            self.assertTrue(any("buyuk.txt" in p for p in stats.skipped_large_files))
            self.assertTrue(any("ic_buyuk.txt" in p for p in stats.skipped_large_files))

            root = ctk.CTk()
            root.withdraw()
            install_tk_bgerror_filter(root)
            dlg = None
            try:
                root.geometry("1020x660+50+50")
                root.db = BackupDatabase(db_path=os.path.join(tmpdir, "warn_ui.db"))
                root.current_device = {"type": "DISK", "name": "Temp", "path": tmpdir}
                root._get_current_local_dir = lambda: tmpdir

                dlg = AdvancedSearchDialog(root)
                dlg._active_content_opts = ContentSearchOptions(query="HedefKelime", max_file_mb=20.0)
                dlg._final_stats = SearchStats(
                    scanned_files=5,
                    scanned_dirs=1,
                    matched_count=1,
                    skipped_large_count=2,
                    skipped_large_files=list(stats.skipped_large_files),
                )
                dlg._worker_done = True

                with patch("ib_ui.search.ib_src_dialog.messagebox.showwarning") as mock_warn:
                    dlg._drain_queue()
                mock_warn.assert_called_once()
                warn_msg = mock_warn.call_args[0][1]
                self.assertIn("Boyut sınırını (20 MB) aşan 2 dosyada arama yapılmadı.", warn_msg)
                self.assertIn("2 dosyada arama yapılmadı", dlg.size_limit_banner_lbl.cget("text"))
                self.assertIn("2 büyük dosya atlandı", dlg.badge_status.cget("text"))

                dlg.update_idletasks()
                self.assertEqual(dlg.size_limit_banner.winfo_manager(), "pack")
                dlg.clear_results()
                dlg.update_idletasks()
                self.assertEqual(dlg.size_limit_banner.winfo_manager(), "")
                dlg.on_close()
                dlg = None
            finally:
                if dlg is not None:
                    dlg.on_close()
                destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
