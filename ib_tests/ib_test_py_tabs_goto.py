"""Python Editör çoklu sekme (Multi-Tab), Yeni Boş Sekme (Ctrl+N) ve Ctrl+Tık / F12 Tanıma Git izole regresyon testleri."""

import os
import tempfile
import unittest
from unittest.mock import patch
import customtkinter as ctk

from ib_editor.ib_py_ast_analyzer import extract_identifier_at_position
from ib_editor.ib_py_editor_dialog import PyEditorDialog
from ib_editor.ib_py_tabs_mixin import PY_TAB_FONT_FAMILY, PY_TAB_FONT_SIZE
from ib_tests.ib_test_helpers import destroy_tk_root


class TestPythonEditorTabsAndGoto(unittest.TestCase):
    """Çoklu sekme yaşam döngüsü, adsız yeni sekme kaydı ve aynı/farklı dosya Tanıma Git testleri."""

    def test_multi_tab_new_untitled_save_prompts_filename_and_close_tab(self):
        """Dosya -> Yeni (Ctrl+N) boş sekme açar, ilk kayıtta dosya adı sorar, sekmeler arası geçiş ve tek sekme kapatmayı korur."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            first_path = os.path.join(tmp_dir, "first.py")
            new_save_path = os.path.join(tmp_dir, "brand_new.py")
            with open(first_path, "w", encoding="utf-8") as fh:
                fh.write("x = 1\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, first_path, read_only=False, source_context="local")
                ed.update()
                self.assertEqual(len(ed._tabs), 1)
                self.assertEqual(ed.get_active_tab_display_name(), "first.py")
                self.assertFalse(hasattr(ed, "header_info_lbl"))
                tab_pills = ed._tab_buttons_wrap.winfo_children()
                self.assertEqual(len(tab_pills), 1)
                first_tab_lbl = tab_pills[0].winfo_children()[0]
                self.assertIn(str(PY_TAB_FONT_SIZE), str(first_tab_lbl.cget("font")))
                self.assertIn(PY_TAB_FONT_FAMILY, str(first_tab_lbl.cget("font")))

                # Dosya -> Yeni: boş editör sekmesi açılır
                t2_id = ed.new_untitled_tab()
                ed.update()
                self.assertEqual(len(ed._tabs), 2)
                self.assertEqual(ed._active_tab_id, t2_id)
                self.assertEqual(ed.file_path, "")
                self.assertFalse(ed.read_only)
                self.assertTrue(ed.get_active_tab_display_name().startswith("Adsız-"))

                # Yeni sekmeye kod yaz; ilk sekme kirlenmez ve metinler birbirinden bağımsız kalır
                ed.code_text.insert("1.0", "def selam():\n    return 'merhaba'\n")
                ed._on_text_modified()
                self.assertTrue(ed.is_dirty)

                ed.cycle_tab(1)
                self.assertEqual(os.path.normpath(ed.file_path), os.path.normpath(first_path))
                self.assertFalse(ed.is_dirty)
                self.assertIn("x = 1", ed.code_text.get("1.0", "end-1c"))

                # Aynı moddaki sekmeler arası geçişte üst menü gereksiz yeniden kurulmamalı (kırpışma koruması)
                with patch.object(ed, "_build_editor_menubar") as m_menu:
                    ed.switch_to_tab(t2_id)
                m_menu.assert_not_called()
                self.assertEqual(int(ed.save_btn.cget("width")), 92)
                self.assertTrue(ed.is_dirty)
                with patch("ib_editor.ib_py_file_mixin.filedialog.asksaveasfilename", return_value=new_save_path) as m_save:
                    self.assertTrue(ed.save_file())
                m_save.assert_called_once()
                self.assertEqual(
                    os.path.normcase(m_save.call_args.kwargs.get("initialdir", "")),
                    os.path.normcase(tmp_dir),
                )
                self.assertFalse(ed.is_dirty)
                self.assertEqual(os.path.normpath(ed.file_path), os.path.normpath(new_save_path))
                self.assertEqual(ed.get_active_tab_display_name(), "brand_new.py")
                self.assertTrue(os.path.isfile(new_save_path))

                # Sekmeyi kapat: pencere kapanmaz, 1. sekmeye döner
                self.assertTrue(ed.close_tab())
                self.assertTrue(ed.winfo_exists())
                self.assertEqual(len(ed._tabs), 1)
                self.assertEqual(os.path.normpath(ed.file_path), os.path.normpath(first_path))

                ed._on_close()
            finally:
                destroy_tk_root(root)

    def test_goto_definition_same_file_and_cross_file_opens_in_tab_with_nav_history(self):
        """Ctrl+Tık/F12 aynı dosyada sınıf farkındalıklı, farklı proje dosyasında yeni sekmede tanıma atlar ve Alt+Sol/Sağ ile geri döner."""
        ident = extract_identifier_at_position("        self.remote_action()", 15)
        self.assertEqual(ident["word"], "remote_action")
        self.assertEqual(ident["qualifier"], "self")

        with tempfile.TemporaryDirectory() as tmp_dir:
            helper_path = os.path.join(tmp_dir, "helper_mod.py")
            main_path = os.path.join(tmp_dir, "app_main.py")

            with open(helper_path, "w", encoding="utf-8") as fh:
                fh.write(
                    "class HelperMixin:\n"
                    "    def remote_action(self):\n"
                    "        return 10\n\n"
                    "def util_calc(val):\n"
                    "    return val * 2\n"
                )
            with open(main_path, "w", encoding="utf-8") as fh:
                fh.write(
                    "from helper_mod import HelperMixin, util_calc\n\n"
                    "class Beta:\n"
                    "    def local_step(self):\n"
                    "        return 'beta'\n\n"
                    "class Alpha(HelperMixin):\n"
                    "    def run(self):\n"
                    "        self.local_step()\n"
                    "        self.remote_action()\n"
                    "        return util_calc(5)\n\n"
                    "    def local_step(self):\n"
                    "        return 'alpha'\n"
                )

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, main_path, read_only=False, source_context="local")
                ed.update()

                # 1) Aynı dosya içi sınıf farkındalıklı atlama: Alpha.run (satır 9) -> Alpha.local_step (satır 13)
                ed.code_text.mark_set("insert", "9.15")
                self.assertTrue(ed.goto_definition_at_index())
                self.assertEqual(int(ed.code_text.index("insert").split(".")[0]), 13)
                self.assertEqual(len(ed._tabs), 1)

                # Alt+Sol geri (satır 9), Alt+Sağ ileri (satır 13)
                ed.jump_nav_back()
                self.assertEqual(int(ed.code_text.index("insert").split(".")[0]), 9)
                ed.jump_nav_forward()
                self.assertEqual(int(ed.code_text.index("insert").split(".")[0]), 13)

                # 2) Proje içi başka dosyadaki Mixin metoduna atlama -> yeni sekmede açılır
                ed.jump_nav_back()
                ed.code_text.mark_set("insert", "10.16")
                self.assertTrue(ed.goto_definition_at_index())
                self.assertEqual(len(ed._tabs), 2)
                self.assertEqual(os.path.normpath(ed.file_path), os.path.normpath(helper_path))
                self.assertEqual(int(ed.code_text.index("insert").split(".")[0]), 2)

                # 3) Alt+Sol ile 1. sekmeye dön, aynı dış dosyadaki util_calc'a atla -> 3. sekme açmaz, 2. sekmeyi kullanır
                ed.jump_nav_back()
                self.assertEqual(os.path.normpath(ed.file_path), os.path.normpath(main_path))
                ed.code_text.mark_set("insert", "11.18")
                self.assertTrue(ed.goto_definition_at_index())
                self.assertEqual(len(ed._tabs), 2)
                self.assertEqual(os.path.normpath(ed.file_path), os.path.normpath(helper_path))
                self.assertEqual(int(ed.code_text.index("insert").split(".")[0]), 5)

                # 4) Kirli sekme varken pencere kapatma İptal ile engellenir, Hayır ile kapanır
                ed.code_text.insert("end", "\n# degisti\n")
                ed._on_text_modified()
                self.assertTrue(ed.is_dirty)
                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=None):
                    ed._on_close()
                self.assertTrue(ed.winfo_exists())

                with patch("ib_editor.ib_py_file_mixin.messagebox.askyesnocancel", return_value=False):
                    ed._on_close()
                self.assertFalse(ed.winfo_exists())
            finally:
                destroy_tk_root(root)

    def test_readonly_mode_hides_edit_file_menu_items_plus_button_and_keeps_goto_readonly(self):
        """Salt-okunur modda Yeni/Yeni Sekmede Aç/Farklı Kaydet menü öğeleri, + düğmesi ve kısayolların kapalı olduğunu, Ctrl+Tık'ın yeni sekmeyi salt-okunur açtığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            helper_p = os.path.join(tmp_dir, "helper_ro.py")
            main_p = os.path.join(tmp_dir, "main_ro.py")
            with open(helper_p, "w", encoding="utf-8") as fh:
                fh.write("def target_fn():\n    return 1\n")
            with open(main_p, "w", encoding="utf-8") as fh:
                fh.write("from helper_ro import target_fn\ntarget_fn()\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, main_p, read_only=True, source_context="local")
                ed.update()

                # Dosya menüsünde Yeni, Yeni Sekmede Aç, Kaydet ve Farklı Kaydet olmamalı
                file_labels = []
                end_idx = ed.file_menu.index("end")
                for i in range((end_idx or -1) + 1):
                    if ed.file_menu.type(i) == "command":
                        file_labels.append(ed.file_menu.entrycget(i, "label"))
                for forbidden in ("📄 Yeni", "📂 Yeni Sekmede Aç...", "💾 Kaydet", "📄 Farklı Kaydet..."):
                    self.assertNotIn(forbidden, file_labels)

                # Tek sekmede salt-okunurda sekme çubuğu ve + düğmesi gizli
                self.assertFalse(bool(ed._tab_bar_frame.winfo_manager()))
                self.assertFalse(bool(ed._new_tab_btn.winfo_manager()))

                # Salt-okunurda Ctrl+N, Ctrl+O, Ctrl+Shift+S, Ctrl+Shift+D, F7 engellenir
                self.assertEqual(ed._on_new_tab_shortcut(), "break")
                self.assertEqual(len(ed._tabs), 1)
                with patch("ib_editor.ib_py_file_mixin.filedialog.asksaveasfilename") as m_sa:
                    self.assertEqual(ed._on_save_as_shortcut(), "break")
                m_sa.assert_not_called()
                with patch.object(ed, "toggle_live_diff_preview") as m_ld:
                    self.assertEqual(ed._on_live_diff_shortcut(), "break")
                m_ld.assert_not_called()
                with patch.object(ed, "run_syntax_check") as m_sc:
                    self.assertEqual(ed._on_syntax_check_shortcut(), "break")
                m_sc.assert_not_called()

                # Salt-okunurda Ctrl+Tık / F12 ile başka dosyaya atlayınca yeni sekme de salt-okunur açılır
                ed.code_text.mark_set("insert", "2.2")
                self.assertTrue(ed.goto_definition_at_index())
                self.assertEqual(len(ed._tabs), 2)
                self.assertTrue(ed.read_only)
                self.assertTrue(bool(ed._tab_bar_frame.winfo_manager()))
                self.assertFalse(bool(ed._new_tab_btn.winfo_manager()))

                ed._on_close()
            finally:
                destroy_tk_root(root)

    def test_ctrl_click_constant_from_distant_line_returns_to_clicked_line_on_alt_left(self):
        """İmleç dosyanın tepesindeyken (1. veya sabit satırında) aşağıdaki sabite Ctrl+Tık yapıldığında Alt+Sol'un tıklanan satıra döndüğünü doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            py_p = os.path.join(tmp_dir, "const_demo.py")
            lines = ["# Ust yorum", "MY_CONST = 42"] + ["# dolgu satiri" for _ in range(27)] + ["val = MY_CONST + 1"]
            with open(py_p, "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")

            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_p, read_only=False, source_context="local")
                ed.update()

                # Durum A: İmleç 1. satırdayken 30. satırdaki MY_CONST üzerine Ctrl+Tık
                ed.code_text.mark_set("insert", "1.0")
                self.assertTrue(ed.goto_definition_at_index("30.8"))
                self.assertTrue(ed.code_text.index("insert").startswith("2."))
                ed.jump_nav_back()
                self.assertTrue(ed.code_text.index("insert").startswith("30."))

                # Durum B: İmleç bizzat sabitin tanım satırındayken (2. satır) 30. satırdaki MY_CONST üzerine Ctrl+Tık
                ed._nav_back_stack.clear()
                ed.code_text.mark_set("insert", "2.0")
                self.assertTrue(ed.goto_definition_at_index("30.8"))
                self.assertTrue(ed.code_text.index("insert").startswith("2."))
                ed.jump_nav_back()
                self.assertTrue(ed.code_text.index("insert").startswith("30."))

                ed._on_close()
            finally:
                destroy_tk_root(root)

    def test_goto_definition_finds_local_vars_params_class_consts_and_self_attrs(self):
        """Metot içi yerel değişken (CURRENT_DIR), parametre, sınıf sabiti ve self.öznitelik tanımlarının Ctrl+Tık ve Alt+Sol ile çalıştığını doğrular."""
        from ib_editor.ib_py_ast_analyzer import find_definition_in_code

        sample = (
            "class DemoApp:\n"
            "    DEFAULT_THEME = 'dark'\n"
            "\n"
            "    def __init__(self, base_name):\n"
            "        CURRENT_DIR = '/tmp'\n"
            "        # Ayarlar dosyasi\n"
            "        self.settings_file = CURRENT_DIR + '/' + base_name\n"
            "        if True:\n"
            "            flag_val, extra_val = 1, 2\n"
            "            total = flag_val + extra_val\n"
            "        print(self.settings_file, self.DEFAULT_THEME)\n"
            "\n"
            "    def other_method(self):\n"
            "        print(self.settings_file)\n"
            "        return CURRENT_DIR\n"
        )
        # 1. Yerel değişken (CURRENT_DIR satır 5, kullanım satır 7)
        hit_local = find_definition_in_code(sample, "CURRENT_DIR", cursor_line=7, qualifier=None)
        self.assertIsNotNone(hit_local)
        self.assertEqual(hit_local["line"], 5)

        # 2. Fonksiyon parametresi (base_name satır 4, kullanım satır 7)
        hit_param = find_definition_in_code(sample, "base_name", cursor_line=7, qualifier=None)
        self.assertIsNotNone(hit_param)
        self.assertEqual(hit_param["line"], 4)

        # 3. if bloğu içinde tuple unpacking ile tanımlı yerel değişken (extra_val satır 9, kullanım satır 10)
        hit_unpack = find_definition_in_code(sample, "extra_val", cursor_line=10, qualifier=None)
        self.assertIsNotNone(hit_unpack)
        self.assertEqual(hit_unpack["line"], 9)

        # 4. Sınıf sabiti (self.DEFAULT_THEME ve DemoApp.DEFAULT_THEME -> satır 2)
        hit_cls_self = find_definition_in_code(sample, "DEFAULT_THEME", cursor_line=11, qualifier="self")
        hit_cls_direct = find_definition_in_code(sample, "DEFAULT_THEME", cursor_line=11, qualifier="DemoApp")
        self.assertEqual(hit_cls_self["line"], 2)
        self.assertEqual(hit_cls_direct["line"], 2)

        # 5. self.settings_file (__init__ satır 7 -> hem __init__ hem other_method'dan bulunur)
        hit_attr1 = find_definition_in_code(sample, "settings_file", cursor_line=11, qualifier="self")
        hit_attr2 = find_definition_in_code(sample, "settings_file", cursor_line=14, qualifier="self")
        self.assertEqual(hit_attr1["line"], 7)
        self.assertEqual(hit_attr2["line"], 7)

        # 6. Kapsam izolasyonu: other_method içindeki CURRENT_DIR, __init__ yerel değişkenine yanlış atlamamalı
        self.assertIsNone(find_definition_in_code(sample, "CURRENT_DIR", cursor_line=15, qualifier=None))

        # 7. Editör üzerinden gerçek Ctrl+Tık + Alt+Sol geri dönüş doğrulaması
        with tempfile.TemporaryDirectory() as tmp_dir:
            py_p = os.path.join(tmp_dir, "local_goto_demo.py")
            with open(py_p, "w", encoding="utf-8") as fh:
                fh.write(sample)
            root = ctk.CTk()
            root.withdraw()
            try:
                ed = PyEditorDialog(root, py_p, read_only=False, source_context="local")
                ed.update()
                col_cd = sample.splitlines()[6].index("CURRENT_DIR") + 2
                self.assertTrue(ed.goto_definition_at_index(f"7.{col_cd}"))
                self.assertTrue(ed.code_text.index("insert").startswith("5."))
                ed.jump_nav_back()
                self.assertTrue(ed.code_text.index("insert").startswith("7."))
                ed._on_close()
            finally:
                destroy_tk_root(root)

    def test_goto_resolves_multilevel_mixin_inheritance_chain(self):
        """Çok katmanlı Mixin/sınıf kalıtım zincirinde (doğrudan import olmadan) metot tanımını bulduğunu doğrular."""
        from ib_editor.ib_py_ast_analyzer import resolve_symbol_definition

        with tempfile.TemporaryDirectory() as tmp:
            deep_p = os.path.join(tmp, "deep_mixin.py")
            mid_p = os.path.join(tmp, "mid_mixin.py")
            main_p = os.path.join(tmp, "main_app.py")

            with open(deep_p, "w", encoding="utf-8") as fh:
                fh.write(
                    "class DeepMixin:\n"
                    "    def deep_action(self):\n"
                    "        return 42\n"
                )
            with open(mid_p, "w", encoding="utf-8") as fh:
                fh.write(
                    "from deep_mixin import DeepMixin\n\n"
                    "class MidMixin(DeepMixin):\n"
                    "    def mid_only(self):\n"
                    "        return 1\n"
                )
            main_code = (
                "from mid_mixin import MidMixin\n\n"
                "class LocalBase(MidMixin):\n"
                "    pass\n\n"
                "class App(MidMixin):\n"
                "    def run(self):\n"
                "        self.deep_action()\n\n"
                "class LocalChild(LocalBase):\n"
                "    def trigger(self):\n"
                "        self.deep_action()\n"
            )
            with open(main_p, "w", encoding="utf-8") as fh:
                fh.write(main_code)

            hit1 = resolve_symbol_definition(main_code, main_p, "deep_action", cursor_line=8, qualifier="self")
            self.assertIsNotNone(hit1)
            self.assertEqual(os.path.normpath(hit1["file_path"]), os.path.normpath(deep_p))
            self.assertEqual(hit1["line"], 2)
            self.assertFalse(hit1["in_current_file"])

            hit2 = resolve_symbol_definition(main_code, main_p, "deep_action", cursor_line=12, qualifier="self")
            self.assertIsNotNone(hit2)
            self.assertEqual(os.path.normpath(hit2["file_path"]), os.path.normpath(deep_p))
            self.assertEqual(hit2["line"], 2)

    def test_goto_resolves_reexported_symbol_and_handles_cyclic_inheritance(self):
        """Zincirleme re-export takibini ve döngüsel kalıtımda sonsuz döngüye girmeden güvenli dönüşü doğrular."""
        from ib_editor.ib_py_ast_analyzer import resolve_symbol_definition

        with tempfile.TemporaryDirectory() as tmp:
            impl_p = os.path.join(tmp, "impl.py")
            facade_p = os.path.join(tmp, "facade.py")
            entry_p = os.path.join(tmp, "entry.py")
            cyc_a_p = os.path.join(tmp, "cyc_a.py")
            cyc_b_p = os.path.join(tmp, "cyc_b.py")

            with open(impl_p, "w", encoding="utf-8") as fh:
                fh.write(
                    "class TargetHelper:\n"
                    "    def assist(self):\n"
                    "        return 'ok'\n"
                )
            with open(facade_p, "w", encoding="utf-8") as fh:
                fh.write("from impl import TargetHelper\n")
            entry_code = (
                "from facade import TargetHelper\n"
                "h = TargetHelper()\n"
            )
            with open(entry_p, "w", encoding="utf-8") as fh:
                fh.write(entry_code)

            hit_re = resolve_symbol_definition(entry_code, entry_p, "TargetHelper", cursor_line=2, qualifier=None)
            self.assertIsNotNone(hit_re)
            self.assertEqual(os.path.normpath(hit_re["file_path"]), os.path.normpath(impl_p))
            self.assertEqual(hit_re["line"], 1)

            cyc_a_code = (
                "from cyc_b import B\n"
                "class A(B):\n"
                "    def f(self):\n"
                "        return self.missing_method()\n"
            )
            with open(cyc_a_p, "w", encoding="utf-8") as fh:
                fh.write(cyc_a_code)
            with open(cyc_b_p, "w", encoding="utf-8") as fh:
                fh.write("from cyc_a import A\nclass B(A):\n    pass\n")

            self.assertIsNone(
                resolve_symbol_definition(cyc_a_code, cyc_a_p, "missing_method", cursor_line=4, qualifier="self")
            )


if __name__ == "__main__":
    unittest.main()
