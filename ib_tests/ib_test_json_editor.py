"""JSON Görüntüleyici & Editör (Faz 1) saf motor, sözdizimi renklendirme, canlı doğrulama, kayıt ve koruma testleri."""

import os
import tempfile
import unittest
from unittest.mock import patch
import customtkinter as ctk

from ib_tests.ib_test_helpers import destroy_tk_root
from ib_ui.viewers.ib_json_engine import (
    build_json_line_map,
    export_table_to_csv_text,
    extract_table_dataset,
    format_json_text,
    format_jsonpath,
    minify_json_text,
    mutate_json_node,
    parse_typed_json_value,
    query_json_nodes,
    repair_json_text,
    validate_json_text,
)
from ib_ui.viewers.ib_json_backup_mixin import format_jsonl_text, is_jsonl_document, validate_jsonl_text
from ib_ui.viewers.ib_json_findbar_mixin import find_json_scoped_matches
from ib_ui.viewers.ib_json_viewer_dialog import JsonViewerDialog


class TestJsonEditorPhase1(unittest.TestCase):
    """JSON Editör Faz 1 motor, renklendirme, canlı hata/mükerrer anahtar denetimi ve atomik kayıt testleri."""

    def test_json_engine_validation_duplicates_stats_and_line_map(self):
        """Motorun istatistik, mükerrer anahtar, satır haritası, pretty/minify/sort ve Türkçe hata çevirisini doğrular."""
        sample = (
            '{\n'
            '  "z_key": 1,\n'
            '  "profiles": [\n'
            '    {\n'
            '      "name": "Foto",\n'
            '      "enabled": true,\n'
            '      "name": "Foto2"\n'
            '    }\n'
            '  ]\n'
            '}\n'
        )
        res = validate_json_text(sample)
        self.assertTrue(res["valid"])
        self.assertEqual(res["stats"]["arrays"], 1)
        self.assertEqual(res["stats"]["objects"], 2)
        self.assertGreaterEqual(res["stats"]["max_depth"], 3)
        self.assertEqual(len(res["duplicates"]), 1)
        self.assertEqual(res["duplicates"][0]["key"], "name")
        self.assertEqual(res["duplicates"][0]["path"], "$.profiles[0].name")
        self.assertEqual(res["duplicates"][0]["line"], 7)

        lmap = build_json_line_map(sample)
        self.assertEqual(lmap["$"], 1)
        self.assertEqual(lmap["$.z_key"], 2)
        self.assertEqual(lmap["$.profiles"], 3)
        self.assertEqual(lmap["$.profiles[0]"], 4)
        self.assertEqual(format_jsonpath(["a b", 0, "c"]), "$['a b'][0].c")

        pretty_sorted, err = format_json_text('{"b": 2, "a": 1}', indent=2, sort_keys=True)
        self.assertIsNone(err)
        self.assertLess(pretty_sorted.index('"a"'), pretty_sorted.index('"b"'))

        minified, m_err = minify_json_text(pretty_sorted)
        self.assertIsNone(m_err)
        self.assertEqual(minified, '{"a":1,"b":2}')

        bad = validate_json_text('{\n  "a": 1,\n}\n')
        self.assertFalse(bad["valid"])
        self.assertIn(bad["error"]["line"], (2, 3))
        self.assertTrue(bad["error"]["msg_tr"])

    def test_json_dialog_syntax_highlight_validation_invalid_save_guard_and_atomic_save(self):
        """Renklendirme, canlı hata/atlama, hatalı JSON kayıt koruması ve CRLF koruyan atomik kaydı doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            jp = os.path.join(tmp_dir, "ayar.json")
            orig = '{\r\n  "ad": "Yedek",\r\n  "sayi": 42,\r\n  "aktif": true,\r\n  "bos": null\r\n}\r\n'
            with open(jp, "wb") as fh:
                fh.write(orig.encode("utf-8"))

            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = JsonViewerDialog(root, jp, read_only=False, source_context="local")
                dlg.update()

                # Sözdizimi renk etiketleri uygulanmış olmalı
                self.assertIn("json_key", dlg.code_text.tag_names("2.4"))
                self.assertIn("json_string", dlg.code_text.tag_names("2.10"))
                self.assertIn("json_number", dlg.code_text.tag_names("3.11"))
                self.assertIn("json_bool", dlg.code_text.tag_names("4.12"))
                self.assertIn("json_null", dlg.code_text.tag_names("5.10"))
                self.assertIn("Geçerli JSON", dlg.validation_badge_lbl.cget("text"))

                # Sözdizimini boz → canlı hata rozeti, gutter işareti ve hatalı kayıt koruması
                dlg.code_text.delete("1.0", "end")
                dlg.code_text.insert("1.0", '{\n  "ad": "Yedek",\n  "bozuk": \n}\n')
                dlg._on_text_modified()
                res = dlg.run_json_validation()
                self.assertFalse(res["valid"])
                self.assertIn("❌", dlg.validation_badge_lbl.cget("text"))
                dlg.jump_to_validation_issue()
                self.assertTrue(dlg.code_text.index("insert").startswith(f"{res['error']['line']}."))

                with patch("ib_ui.viewers.ib_json_file_mixin.messagebox.askyesno", return_value=False) as m_ask:
                    self.assertFalse(dlg.save_file())
                m_ask.assert_called_once()
                with open(jp, "rb") as fh:
                    self.assertEqual(fh.read().decode("utf-8"), orig)

                # Geçerli içeriği sıralı biçimlendir ve atomik kaydet (CRLF korunmalı)
                dlg.code_text.delete("1.0", "end")
                dlg.code_text.insert("1.0", '{"z": 9, "a": 1}')
                self.assertTrue(dlg.format_pretty_json(sort_keys=True))
                self.assertTrue(dlg.save_file())
                self.assertFalse(dlg.is_dirty)
                with open(jp, "rb") as fh:
                    saved_raw = fh.read()
                self.assertIn(b"\r\n", saved_raw)
                self.assertLess(saved_raw.index(b'"a"'), saved_raw.index(b'"z"'))

                dlg._on_close()
            finally:
                destroy_tk_root(root)

    def test_json_dialog_protected_context_minified_banner_and_large_viewport(self):
        """Korumalı MTP bağlamını, uzun tek satır (minified) öneri bandını ve büyük dosya viewport renklendirmesini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            min_path = os.path.join(tmp_dir, "mini.json")
            mini_payload = '{"k1":"deger1","k2":"deger2","k3":"deger3","k4":[1,2,3,4,5,6,7,8,9,10],"k5":{"ic1":"uzun_metin_ornegi_1","ic2":"uzun_metin_ornegi_2","ic3":"uzun_metin_ornegi_3"}}'
            with open(min_path, "w", encoding="utf-8") as fh:
                fh.write(mini_payload)

            root = ctk.CTk()
            root.withdraw()
            try:
                # 1. Korumalı bağlamda otomatik salt-okunur ve kayıt engeli
                prot_dlg = JsonViewerDialog(root, min_path, read_only=False, source_context="mtp_temp")
                prot_dlg.update()
                self.assertTrue(prot_dlg.read_only)
                self.assertTrue(prot_dlg.is_protected_context)
                self.assertFalse(prot_dlg._file_toolbar_group.winfo_ismapped())
                self.assertFalse(prot_dlg.save_file())
                prot_dlg._on_close()

                # 2. Yerel tek satır minified dosyada öneri bandı açılmalı ve biçimlendirince kapanmalı
                dlg = JsonViewerDialog(root, min_path, read_only=False, source_context="local")
                dlg.update()
                self.assertTrue(dlg._minified_banner_visible)
                self.assertTrue(dlg.format_pretty_json())
                dlg.update()
                self.assertFalse(dlg._minified_banner_visible)
                self.assertGreater(dlg.line_count, 5)

                # 3. Büyük dosya (>=1500 satır) viewport renklendirmesi hatasız çalışmalı
                big_lines = ["{"] + [f'  "k_{i}": {i},' for i in range(1520)] + ['  "son": true', "}"]
                dlg.code_text.delete("1.0", "end")
                dlg.code_text.insert("1.0", "\n".join(big_lines))
                dlg.line_count = len(big_lines)
                dlg._run_rehighlight()
                self.assertIn("json_key", dlg.code_text.tag_names("2.4"))

                dlg.is_dirty = False
                dlg._on_close()
            finally:
                destroy_tk_root(root)

    def test_json_scoped_search_keys_values_and_all(self):
        """JSON kapsam filtresinin Tümü, yalnızca Anahtarlar ve yalnızca Değerler eşleşmelerini doğru ayırdığını doğrular."""
        sample = '{\n  "name": "name_val",\n  "other": "name"\n}\n'
        m_all, err1 = find_json_scoped_matches(sample, "name", scope="Tümü")
        m_keys, err2 = find_json_scoped_matches(sample, "name", scope="Anahtarlar")
        m_vals, err3 = find_json_scoped_matches(sample, "name", scope="Değerler")
        self.assertIsNone(err1)
        self.assertIsNone(err2)
        self.assertIsNone(err3)
        self.assertEqual(len(m_all), 3)
        self.assertEqual(len(m_keys), 1)
        self.assertEqual(len(m_vals), 2)

    def test_json_phase2_split_view_lazy_tree_breadcrumb_toolbars_and_find_bar(self):
        """Bölünmüş Mod, Lazy Ağaç, Breadcrumb/JSONPath, 6 gruplu araç çubuğu, salt-okunur filtreleme ve birleşik Bul/Değiştir akışını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            jp = os.path.join(tmp_dir, "nested.json")
            payload = (
                '{\n'
                '  "app": "Backup",\n'
                '  "profiles": [\n'
                '    {\n'
                '      "name": "Fotolar",\n'
                '      "target": "Fotolar_yedek"\n'
                '    }\n'
                '  ]\n'
                '}\n'
            )
            with open(jp, "w", encoding="utf-8") as fh:
                fh.write(payload)

            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = JsonViewerDialog(root, jp, read_only=False, source_context="local")
                dlg.update()

                # 1. Varsayılan görünüm Bölünmüş Mod (split) olmalı; 2 panel birden görünmeli
                self.assertEqual(dlg.view_mode, "split")
                self.assertEqual(len(dlg.split_paned.panes()), 2)

                # 2. Lazy Tree + Breadcrumb + Bölünmüş Mod Ağaç→Kod satır senkronizasyonu
                prof_iid = dlg._jpath_to_iid.get("$.profiles")
                self.assertIsNotNone(prof_iid)
                self.assertFalse(dlg._tree_node_data[prof_iid]["loaded"])  # Tembel: açılmadan yüklenmez
                self.assertTrue(dlg.select_tree_node_by_path(("profiles", 0, "name")))
                self.assertEqual(dlg._selected_jpath, "$.profiles[0].name")
                self.assertTrue(dlg.code_text.index("insert").startswith("5."))
                self.assertEqual(dlg.copy_selected_jsonpath(), "$.profiles[0].name")
                self.assertEqual(dlg.copy_selected_subtree_json(), '"Fotolar"')

                # Tümünü aç/kapat ve görünüm modları arası geçiş
                self.assertGreaterEqual(dlg.expand_all_tree_nodes(), 3)
                dlg.collapse_all_tree_nodes()
                dlg.set_view_mode("tree")
                self.assertEqual(len(dlg.split_paned.panes()), 1)
                dlg.set_view_mode("code")
                self.assertEqual(len(dlg.split_paned.panes()), 1)
                dlg.set_view_mode("table")
                self.assertEqual(dlg.view_mode, "table")
                dlg.set_view_mode("split")
                self.assertEqual(len(dlg.split_paned.panes()), 2)

                # 3. 6 gruplu 2. satır araç çubuğu (5 ayraç + 21 tooltip) ve Kapat düğmesi olmamalı
                self.assertEqual(len(dlg._coding_bar_separators), 5)
                self.assertEqual(len(dlg._coding_bar_tooltips), 21)
                self.assertGreaterEqual(len(dlg._top_bar_tooltips), 10)
                top_texts = [
                    str(w.cget("text")) for w in dlg.top_toolbar.winfo_children()
                    if isinstance(w, ctk.CTkButton)
                ]
                self.assertFalse(any("Kapat" in t for t in top_texts))

                # 4. Açılır-kapanır Bul/Değiştir + JSON kapsam filtresi (Anahtarlar / Değerler)
                self.assertFalse(dlg.find_bar_visible)
                dlg.code_text.tag_add("sel", "5.15", "5.22")  # "Fotolar"
                dlg._focus_search()
                dlg.update()
                self.assertTrue(dlg.find_bar_visible)
                self.assertEqual(dlg.search_var.get(), "Fotolar")
                self.assertEqual(len(dlg._search_matches), 2)

                dlg.search_scope_var.set("Anahtarlar")
                dlg.perform_search()
                self.assertEqual(len(dlg._search_matches), 0)

                dlg.search_scope_var.set("Değerler")
                dlg.perform_search()
                self.assertEqual(len(dlg._search_matches), 2)

                dlg.toggle_replace_bar(show=True)
                self.assertTrue(dlg.replace_bar_visible)
                dlg.replace_var.set("Resimler")
                replaced = dlg.replace_all_matches()
                self.assertEqual(replaced, 2)
                self.assertIn('"Resimler"', dlg.code_text.get("1.0", "end-1c"))

                dlg._on_escape_key()
                self.assertFalse(dlg.find_bar_visible)
                self.assertFalse(dlg.replace_bar_visible)

                # 5. Salt-okunur modda düzenleme grupları gizlenmeli, Değiştir engellenmeli
                dlg.set_read_only(True)
                dlg.update()
                self.assertFalse(dlg._file_toolbar_group.winfo_ismapped())
                dlg.toggle_replace_bar(show=True)
                self.assertFalse(dlg.replace_bar_visible)

                dlg.is_dirty = False
                dlg._on_close()
            finally:
                destroy_tk_root(root)

    def test_json_phase3_repair_mutate_query_table_and_csv_export(self):
        """Faz 3: Hızlı JSON onarım (string içi koruyarak), düğüm ekle/düzenle/sil, JSONPath filtresi, Tablo Görünümü ve CSV/dict dışa aktarmayı doğrular."""
        # 1. Saf motor: repair_json_text string içindeki // ve virgülü bozmamalı
        broken = (
            "{\n"
            "  // tek satir yorum\n"
            "  /* blok yorum */\n"
            "  'url': \"https://example.com/a, }\",\n"
            "  \"items\": [1, 2, ],\n"
            "}\n"
        )
        repaired, summary, err = repair_json_text(broken, indent=2)
        self.assertIsNone(err)
        self.assertEqual(summary["comments_removed"], 2)
        self.assertEqual(summary["trailing_commas_removed"], 2)
        self.assertEqual(summary["single_quotes_fixed"], 1)
        self.assertIn('"url": "https://example.com/a, }"', repaired)

        # 2. Tip ayrıştırma ve düğüm mutasyonu
        ok_n, val_n, _ = parse_typed_json_value("number", "3.5")
        self.assertTrue(ok_n)
        self.assertEqual(val_n, 3.5)
        ok_b, val_b, _ = parse_typed_json_value("boolean", "false")
        self.assertTrue(ok_b)
        self.assertFalse(val_b)

        base_data = {"profiles": [{"name": "A", "enabled": True}, {"name": "B", "enabled": False}]}
        d1, p1, e1 = mutate_json_node(base_data, ("profiles", 0), "add", key="priority", value=10)
        self.assertIsNone(e1)
        self.assertEqual(p1, ("profiles", 0, "priority"))
        self.assertEqual(d1["profiles"][0]["priority"], 10)
        d2, p2, e2 = mutate_json_node(d1, ("profiles", 0, "priority"), "edit", value=20, new_key="rank")
        self.assertIsNone(e2)
        self.assertEqual(d2["profiles"][0]["rank"], 20)
        d3, _, e3 = mutate_json_node(d2, ("profiles", 0, "rank"), "delete")
        self.assertIsNone(e3)
        self.assertNotIn("rank", d3["profiles"][0])

        # 3. JSONPath sorgu & tablo veri seti + CSV
        hits = query_json_nodes(base_data, "..enabled")
        self.assertEqual(len(hits), 2)
        hits_wc = query_json_nodes(base_data, "profiles[*].name")
        self.assertEqual([h["value_preview"] for h in hits_wc], ["A", "B"])

        ds_root = extract_table_dataset(base_data, ())
        self.assertFalse(ds_root["ok"])
        self.assertEqual(ds_root["suggestion_jpath"], "$.profiles")
        ds_prof = extract_table_dataset(base_data, ("profiles",))
        self.assertTrue(ds_prof["ok"])
        self.assertEqual(ds_prof["columns"], ["name", "enabled"])
        csv_txt = export_table_to_csv_text(ds_prof["columns"], ds_prof["rows"])
        self.assertIn("name,enabled", csv_txt)
        self.assertIn("A,True", csv_txt)

        # 4. Canlı UI testi: Onarım, düğüm mutasyonu, JSONPath filtresi, Tablo Görünümü ve CSV dışa aktarma
        with tempfile.TemporaryDirectory() as tmp_dir:
            jp = os.path.join(tmp_dir, "f3.json")
            csv_out = os.path.join(tmp_dir, "f3_out.csv")
            with open(jp, "w", encoding="utf-8") as fh:
                fh.write(broken)

            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = JsonViewerDialog(root, jp, read_only=False, source_context="local")
                dlg.update()

                # Hızlı onarım
                self.assertTrue(dlg.repair_current_json())
                self.assertTrue(dlg._last_validation["valid"])

                # Tablo içeren JSON yükle ve ağaç mutasyonu + filtre + tablo + CSV + Python dict doğrula
                dlg._replace_full_code_atomic(
                    '{\n  "profiles": [\n    {"name": "Foto", "enabled": true},\n    {"name": "Kod", "enabled": false}\n  ]\n}\n'
                )
                ok_add, _ = dlg._apply_tree_mutation(("profiles", 0), "add", key="count", value=7)
                self.assertTrue(ok_add)
                self.assertIn('"count": 7', dlg.code_text.get("1.0", "end-1c"))

                dlg.open_jsonpath_filter_action()
                self.assertTrue(dlg.jsonpath_bar_visible)
                dlg.jsonpath_query_var.set("..enabled")
                found = dlg.run_jsonpath_filter()
                self.assertEqual(len(found), 2)
                dlg._on_escape_key()
                self.assertFalse(dlg.jsonpath_bar_visible)

                dlg.select_tree_node_by_path(("profiles",))
                dlg.set_view_mode("table")
                dlg.update()
                self.assertIsNotNone(dlg._table_tree)
                self.assertEqual(len(dlg._table_tree.get_children()), 2)
                dlg._table_filter_var.set("Kod")
                dlg._render_table_rows()
                self.assertEqual(len(dlg._table_tree.get_children()), 1)

                self.assertTrue(dlg.export_table_to_csv_file(target_path=csv_out))
                with open(csv_out, "rb") as fh:
                    raw_csv = fh.read()
                self.assertTrue(raw_csv.startswith(b"\xef\xbb\xbf"))
                self.assertIn(b"Foto", raw_csv)

                self.assertTrue(dlg.copy_as_python_dict())
                self.assertIn("True", dlg.clipboard_get())

                dlg.is_dirty = False
                dlg._on_close()
            finally:
                destroy_tk_root(root)

    def test_json_phase4_backup_diff_bak_version_compare_jsonl_and_help(self):
        """Faz 4: Canlı Disk Farkı, .bak kaydı, Yedek Sürüm Karşılaştırma, .jsonl satır-bazlı doğrulama/tablo ve F1 yardımını doğrular."""
        # 1. Saf JSONL motor testleri
        valid_jsonl = '{"id": 1, "ad": "Ali"}\n{"id": 2, "ad": "Veli"}\n'
        self.assertTrue(is_jsonl_document("logs.jsonl", valid_jsonl))
        self.assertTrue(is_jsonl_document("no_ext.txt", valid_jsonl))
        j_res = validate_jsonl_text(valid_jsonl)
        self.assertTrue(j_res["valid"])
        self.assertTrue(j_res["is_jsonl"])
        self.assertEqual(len(j_res["data"]), 2)
        self.assertEqual(j_res["line_map"]["$[1]"], 2)

        bad_jsonl = '{"id": 1}\n{"id": 2, bozuk}\n'
        j_bad = validate_jsonl_text(bad_jsonl)
        self.assertFalse(j_bad["valid"])
        self.assertEqual(j_bad["error"]["line"], 2)

        norm_jsonl, j_err = format_jsonl_text('{"b": 2, "a": 1}\n{"d": 4, "c": 3}\n', sort_keys=True)
        self.assertIsNone(j_err)
        self.assertEqual(norm_jsonl, '{"a":1,"b":2}\n{"c":3,"d":4}\n')

        with tempfile.TemporaryDirectory() as tmp_dir:
            jp = os.path.join(tmp_dir, "conf.json")
            jsonl_p = os.path.join(tmp_dir, "events.jsonl")
            csv_out = os.path.join(tmp_dir, "events.csv")
            with open(jp, "w", encoding="utf-8") as fh:
                fh.write('{\n  "ver": 1,\n  "aktif": true\n}\n')
            with open(jsonl_p, "w", encoding="utf-8") as fh:
                fh.write(valid_jsonl)

            root = ctk.CTk()
            root.withdraw()
            try:
                # 2. Canlı Disk Farkı + Kayıt Öncesi .bak + Yedek Sürüm Karşılaştırma + F1 Yardım
                dlg = JsonViewerDialog(root, jp, read_only=False, source_context="local")
                dlg.update()

                dlg.code_text.delete("1.0", "end")
                dlg.code_text.insert("1.0", '{\n  "ver": 2,\n  "aktif": true,\n  "yeni": 99\n}\n')
                counts = dlg.toggle_json_live_diff(show=True)
                self.assertTrue(dlg.live_diff_enabled)
                self.assertGreaterEqual(counts.get("chg", 0) + counts.get("ins", 0), 1)
                dlg.toggle_json_live_diff(show=False)
                self.assertFalse(dlg.live_diff_enabled)

                # .bak anlık yedek
                self.assertTrue(dlg.toggle_json_pre_save_backup())
                self.assertTrue(dlg.save_file())
                bak_path = f"{jp}.bak"
                self.assertTrue(os.path.isfile(bak_path))
                with open(bak_path, "r", encoding="utf-8") as fh:
                    self.assertIn('"ver": 1', fh.read())

                # Yedek Sürüm Karşılaştırma (mocked)
                fake_entry = {"file_name": "conf.json", "source_copy_path": bak_path, "target_file_path": jp}
                with patch("ib_ui.viewers.ib_json_backup_mixin.find_latest_backup_version_entry", return_value=fake_entry), \
                     patch("ib_ui.restore.ib_version_diff_dialog.VersionDiffPreviewDialog", return_value="MOCK_DIFF") as m_diff:
                    res_cmp = dlg.open_json_version_compare()
                self.assertEqual(res_cmp, "MOCK_DIFF")
                m_diff.assert_called_once()

                # F1 Yardım (ib_json_yardim.html tarayıcıda açma)
                with patch("ib_ui.viewers.ib_json_backup_mixin.webbrowser.open") as m_web:
                    dlg.open_json_help()
                m_web.assert_called_once()
                self.assertIn("ib_json_yardim.html", m_web.call_args[0][0])
                dlg._on_close()

                # 3. JSONL dosyasını editörde açıp Ağaç + Tablo + CSV doğrulaması
                j_dlg = JsonViewerDialog(root, jsonl_p, read_only=False, source_context="local")
                j_dlg.update()
                self.assertIn("Geçerli JSONL (2 kayıt)", j_dlg.validation_badge_lbl.cget("text"))
                j_dlg.set_view_mode("table")
                j_dlg.update()
                self.assertIsNotNone(j_dlg._table_tree)
                self.assertEqual(len(j_dlg._table_tree.get_children()), 2)
                self.assertTrue(j_dlg.export_table_to_csv_file(target_path=csv_out))
                with open(csv_out, "r", encoding="utf-8-sig") as fh:
                    self.assertIn("Ali", fh.read())
                j_dlg._on_close()
            finally:
                destroy_tk_root(root)

    def test_explorer_json_row_color_themes_icon_and_sort_preservation(self):
        """Ana ekran sağ tablosunda JSON/JSONL/NDJSON satırlarının tüm temalarda ayrı renk, özel ikon ve sıralama sonrası etiket korumasını doğrular."""
        from tkinter import ttk
        from ib_ui.explorer.ib_explorer_browser import MobileExplorerBrowserMixin
        from ib_ui.explorer.ib_icons import IconProvider
        from ib_ui.explorer.ib_theme import THEMES, apply_theme_to_app, set_active_theme
        from ib_ui.explorer.ib_ui_actions import MobileExplorerActionsMixin

        # 1. Tüm 6 temada row_json_fg tanımlı ve diğer satır renklerinden farklı olmalı
        for tkey, palette in THEMES.items():
            self.assertIn("row_json_fg", palette, f"{tkey} temasında row_json_fg eksik")
            j_fg = palette["row_json_fg"].lower()
            self.assertNotEqual(j_fg, palette["row_python_fg"].lower(), f"{tkey}: JSON ile Python rengi aynı")
            self.assertNotEqual(j_fg, palette["row_markdown_fg"].lower(), f"{tkey}: JSON ile Markdown rengi aynı")
            self.assertNotEqual(j_fg, palette["tree_fg"].lower(), f"{tkey}: JSON ile normal satır rengi aynı")

        # 2. İkon anahtarı (.json, .jsonl, .ndjson)
        for fname in ("config.json", "EVENTS.JSONL", "stream.ndjson"):
            self.assertEqual(IconProvider.get_icon_key_for_filename(fname), "json")

        # 3. Tema uygulaması + tablo satır etiketi + sütun sıralaması koruması
        root = ctk.CTk()
        root.withdraw()
        try:
            class _DummyExplorerApp(MobileExplorerBrowserMixin, MobileExplorerActionsMixin):
                def __init__(self):
                    self.tk = root.tk
                    self._w = root._w
                    self.file_list = ttk.Treeview(root, columns=("type", "size", "date"))
                    self.current_items_data = {}
                    self.sort_col_key = None
                    self.sort_reverse = False

                def update_selected_count_label(self):
                    pass

            app = _DummyExplorerApp()
            for tkey, palette in THEMES.items():
                apply_theme_to_app(app, tkey)
                self.assertEqual(
                    str(app.file_list.tag_configure("row_json", "foreground")).lower(),
                    palette["row_json_fg"].lower(),
                )

            json_img = IconProvider.get_icon(app, "json")
            self.assertEqual(json_img.width(), 18)
            self.assertEqual(json_img.height(), 18)

            sample_items = [
                {"name": "ayar.json", "type": "Dosya", "size": "1 KB", "size_bytes": 1024, "date": "2026-11-29 10:00", "is_folder": False},
                {"name": "kayit.jsonl", "type": "Dosya", "size": "2 KB", "size_bytes": 2048, "date": "2026-11-29 11:00", "is_folder": False},
                {"name": "akis.ndjson", "type": "Dosya", "size": "3 KB", "size_bytes": 3072, "date": "2026-11-29 12:00", "is_folder": False},
                {"name": "main.py", "type": "Dosya", "size": "4 KB", "size_bytes": 4096, "date": "2026-11-29 09:00", "is_folder": False},
                {"name": "readme.md", "type": "Belge", "size": "1 KB", "size_bytes": 512, "date": "2026-11-29 08:00", "is_folder": False},
                {"name": "notlar.txt", "type": "Belge", "size": "1 KB", "size_bytes": 256, "date": "2026-11-29 07:00", "is_folder": False},
                {"name": "json_klasoru.json", "type": "Klasör", "size": "-", "size_bytes": 0, "date": "2026-11-29 06:00", "is_folder": True},
            ]
            for it in sample_items:
                app._insert_file_list_row(it)

            for col in ("name", "size", "date"):
                app.sort_file_list_by_column(col)
                tags_by_name = {
                    app.current_items_data[rid]["name"]: tuple(app.file_list.item(rid, "tags") or ())
                    for rid in app.file_list.get_children()
                }
                self.assertEqual(tags_by_name["ayar.json"], ("row_json",))
                self.assertEqual(tags_by_name["kayit.jsonl"], ("row_json",))
                self.assertEqual(tags_by_name["akis.ndjson"], ("row_json",))
                self.assertEqual(tags_by_name["main.py"], ("row_python",))
                self.assertEqual(tags_by_name["readme.md"], ("row_markdown",))
                self.assertEqual(tags_by_name["notlar.txt"], ())
                self.assertEqual(tags_by_name["json_klasoru.json"], ())
        finally:
            set_active_theme("dark")
            destroy_tk_root(root)

    def test_explorer_double_click_opens_py_md_json_in_viewer_mode(self):
        """Sağ tabloda Python, Markdown ve JSON dosyalarına çift tıklanınca yerleşik editörlerin salt-okunur (viewer) modda açıldığını doğrular."""
        import types
        from tkinter import ttk
        from ib_ui.explorer.ib_explorer_browser import MobileExplorerBrowserMixin

        with tempfile.TemporaryDirectory() as tmp_dir:
            py_p = os.path.join(tmp_dir, "demo.py")
            md_p = os.path.join(tmp_dir, "notes.md")
            json_p = os.path.join(tmp_dir, "config.json")
            jsonl_p = os.path.join(tmp_dir, "events.jsonl")
            txt_p = os.path.join(tmp_dir, "plain.txt")
            with open(py_p, "w", encoding="utf-8") as fh:
                fh.write("x = 1\n")
            with open(md_p, "w", encoding="utf-8") as fh:
                fh.write("# Baslik\n")
            with open(json_p, "w", encoding="utf-8") as fh:
                fh.write('{"a": 1}\n')
            with open(jsonl_p, "w", encoding="utf-8") as fh:
                fh.write('{"id": 1}\n')
            with open(txt_p, "w", encoding="utf-8") as fh:
                fh.write("duz metin\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                opened_default = []

                class _DummyDoubleClickApp(MobileExplorerBrowserMixin):
                    def __init__(self):
                        self.tk = root.tk
                        self._w = root._w
                        self.file_list = ttk.Treeview(root, columns=("type", "size", "date"))
                        self.current_items_data = {}
                        self.current_folder_object = types.SimpleNamespace(Self=types.SimpleNamespace(Path=tmp_dir))
                        self.current_device = {"type": "DISK", "name": "C:", "path": tmp_dir}
                        self.current_folder_parts = ["C:"]
                        self.double_click_own_viewer_enabled = True

                    def open_file_with_default_app(self, file_name):
                        opened_default.append(file_name)

                app = _DummyDoubleClickApp()
                r_py = app._insert_file_list_row({"name": "demo.py", "type": "Dosya", "size": "1 B", "date": "-", "is_folder": False})
                r_md = app._insert_file_list_row({"name": "notes.md", "type": "Belge", "size": "1 B", "date": "-", "is_folder": False})
                r_js = app._insert_file_list_row({"name": "config.json", "type": "Dosya", "size": "1 B", "date": "-", "is_folder": False})
                r_jl = app._insert_file_list_row({"name": "events.jsonl", "type": "Dosya", "size": "1 B", "date": "-", "is_folder": False})
                r_tx = app._insert_file_list_row({"name": "plain.txt", "type": "Belge", "size": "1 B", "date": "-", "is_folder": False})

                with patch("ib_editor.ib_py_editor_dialog.PyEditorDialog") as m_py, \
                     patch("ib_ui.viewers.ib_markdown_viewer_dialog.MarkdownViewerDialog") as m_md, \
                     patch("ib_ui.viewers.ib_json_viewer_dialog.JsonViewerDialog") as m_js:
                    app.file_list.selection_set(r_py)
                    self.assertEqual(app.on_file_double_click(None), "break")
                    self.assertTrue(m_py.call_args.kwargs.get("read_only"))

                    app.file_list.selection_set(r_md)
                    self.assertEqual(app.on_file_double_click(None), "break")
                    self.assertTrue(m_md.call_args.kwargs.get("read_only"))

                    app.file_list.selection_set(r_js)
                    self.assertEqual(app.on_file_double_click(None), "break")
                    self.assertTrue(m_js.call_args.kwargs.get("read_only"))

                    app.file_list.selection_set(r_jl)
                    self.assertEqual(app.on_file_double_click(None), "break")
                    self.assertEqual(m_js.call_count, 2)
                    self.assertTrue(m_js.call_args.kwargs.get("read_only"))

                    app.file_list.selection_set(r_tx)
                    self.assertEqual(app.on_file_double_click(None), "break")

                self.assertEqual(opened_default, ["plain.txt"])
            finally:
                destroy_tk_root(root)

    def test_close_cancels_tree_goto_flash_timer(self):
        """JsonViewerDialog kapanırken aktif _goto_flash_after_id zamanlayıcısının iptal edildiğini doğrular."""
        from ib_tests.ib_test_helpers import create_test_ctk_root

        with tempfile.TemporaryDirectory() as tmp_dir:
            jp = os.path.join(tmp_dir, "timer.json")
            with open(jp, "w", encoding="utf-8") as fh:
                fh.write('{\n  "a": 1,\n  "b": 2\n}\n')

            root = create_test_ctk_root()
            try:
                dlg = JsonViewerDialog(root, jp, read_only=True, source_context="local")
                dlg.update()
                dlg._jump_code_to_line_and_flash(2)
                flash_id = dlg._goto_flash_after_id
                self.assertIsNotNone(flash_id)

                with patch.object(dlg, "after_cancel", wraps=dlg.after_cancel) as spy_cancel:
                    dlg._on_close()
                    cancelled_ids = [c.args[0] for c in spy_cancel.call_args_list if c.args]
                    self.assertIn(flash_id, cancelled_ids)
                self.assertIsNone(dlg._goto_flash_after_id)
                self.assertEqual(getattr(root, "_real_bg_errors", []), [])
            finally:
                destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
