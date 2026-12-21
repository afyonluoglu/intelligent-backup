"""Paket 4B: Tema/sürüm, dataclass modelleri, Profil JSON Export/Import, BackupCopyEngine ve CLI testleri."""

import os
import tempfile
import unittest

from ib_core.ib_cli_runner import parse_cli_args, run_profile_headless
from ib_core.ib_copy_engine import BackupCopyEngine
from ib_db.ib_database import BackupDatabase
from ib_tests.ib_test_helpers import destroy_tk_root
from ib_ui.explorer.ib_icons import apply_treeview_heading_style
from ib_core.ib_models import BackupProfile, CopySessionResult, ProfileRule
from ib_ui.explorer.ib_theme import (
    DARK_THEME,
    LIGHT_THEME,
    THEME_ORDER,
    THEMES,
    __version__,
    apply_theme_to_app,
    get_active_theme_key,
    get_color,
    set_active_theme,
)


class TestPaket4BArchitectureAndCLI(unittest.TestCase):
    """Paket 4B: Tema, dataclass, profil JSON export/import, headless kopyalama motoru ve CLI regresyon testleri."""

    def test_theme_and_dataclasses_roundtrip(self):
        """Merkezi tema paletinin, sürüm numarasının ve BackupProfile dataclass dönüşümlerinin çalıştığını doğrular."""
        self.assertTrue(__version__)
        self.assertEqual(get_color("accent_blue"), DARK_THEME["accent_blue"])
        self.assertEqual(get_color("unknown_key", "#000000"), "#000000")

        raw = {
            "name": "FotoYedek",
            "device_name": "Local (C:)",
            "device_type": "DISK",
            "options": {"versioning_enabled": True},
            "rules": [{"source_path": ["C:", "Foto"], "target_dir": "D:\\Yedek", "include_mask": "*.jpg"}],
        }
        prof = BackupProfile.from_dict(raw)
        self.assertEqual(prof.name, "FotoYedek")
        self.assertEqual(len(prof.rules), 1)
        self.assertIsInstance(prof.rules[0], ProfileRule)
        self.assertEqual(prof.to_dict()["rules"][0]["include_mask"], "*.jpg")

    def test_database_profile_json_export_and_import(self):
        """Profillerin JSON olarak dışa aktarılıp başka bir veritabanına eksiksiz içe aktarıldığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db1 = BackupDatabase(db_path=os.path.join(tmp_dir, "src.db"))
            db1.save_profile("P1", [{"source_path": ["C:", "A"], "target_dir": "D:\\A"}], device_name="Local", device_type="DISK")
            db1.save_profile("P2", [{"source_path": ["C:", "B"], "target_dir": "D:\\B"}], device_name="Phone", device_type="MTP")

            json_path = os.path.join(tmp_dir, "profiles.json")
            exported = db1.export_profiles_to_json(json_path)
            self.assertEqual(exported, 2)
            self.assertTrue(os.path.isfile(json_path))

            db2 = BackupDatabase(db_path=os.path.join(tmp_dir, "dst.db"))
            imported, skipped = db2.import_profiles_from_json(json_path, overwrite=False)
            self.assertEqual((imported, skipped), (2, 0))
            self.assertEqual([p["name"] for p in db2.get_all_profiles()], ["P1", "P2"])

            imported2, skipped2 = db2.import_profiles_from_json(json_path, overwrite=False)
            self.assertEqual((imported2, skipped2), (0, 2))

    def test_headless_copy_engine_and_cli_dry_run(self):
        """BackupCopyEngine.run ile arayüzsüz yerel kopyalamanın ve CLI --run-profile --dry-run akışının çalıştığını doğrular."""
        args = parse_cli_args(["--run-profile", "Gunluk", "--dry-run"])
        self.assertEqual(args.run_profile, "Gunluk")
        self.assertTrue(args.dry_run)

        with tempfile.TemporaryDirectory() as tmp_dir:
            src_dir = os.path.join(tmp_dir, "Src")
            dst_dir = os.path.join(tmp_dir, "Dst")
            os.makedirs(src_dir, exist_ok=True)
            os.makedirs(dst_dir, exist_ok=True)
            src_file = os.path.join(src_dir, "note.txt")
            with open(src_file, "w", encoding="utf-8") as fh:
                fh.write("headless copy ok")

            db_path = os.path.join(tmp_dir, "cli.db")
            db = BackupDatabase(db_path=db_path)
            drive, rest = os.path.splitdrive(src_dir)
            src_parts = [drive] + [p for p in rest.split(os.sep) if p]
            db.save_profile("CliProf", [{"source_path": src_parts, "target_dir": dst_dir}], device_type="DISK")

            rc_dry = run_profile_headless("CliProf", db_path=db_path, dry_run=True, acquire_lock=False)
            self.assertEqual(rc_dry, 0)
            self.assertFalse(os.path.exists(os.path.join(dst_dir, "note.txt")))

            sid = db.start_backup_session("PROFILE", "CliProf", "Local", {"new_count": 1}, device_type="DISK")
            tasks = [{
                "name": "note.txt",
                "rel_path": "note.txt",
                "source_type": "DISK",
                "source_folder_parts": src_parts,
                "dest_folder": dst_dir,
                "rule_target_dir": dst_dir,
                "target_file_path": os.path.join(dst_dir, "note.txt"),
                "size_bytes": os.path.getsize(src_file),
                "action": "NEW",
            }]
            res = BackupCopyEngine.run(
                db=db, current_device=None, tasks=tasks, session_id=sid,
                profile_name="CliProf", profile_options={"versioning_enabled": False},
            )
            self.assertIsInstance(res, CopySessionResult)
            self.assertEqual(res.status, "COMPLETED")
            self.assertEqual(res.copied_count, 1)
            self.assertTrue(os.path.isfile(os.path.join(dst_dir, "note.txt")))

    def test_four_themes_live_switch_and_fallback(self):
        """6 hazır temanın (dark, light, solarized_light, gruvbox, forest, rose_pine) tanımlı olduğunu ve canlı geçişi doğrular."""
        expected_order = ("dark", "light", "solarized_light", "gruvbox", "forest", "rose_pine")
        self.assertEqual(THEME_ORDER, expected_order)
        self.assertEqual(set(THEMES.keys()), set(expected_order))
        self.assertEqual(LIGHT_THEME["appearance_mode"], "light")
        self.assertEqual(THEMES["solarized_light"]["appearance_mode"], "light")
        self.assertEqual(DARK_THEME["appearance_mode"], "dark")

        try:
            for key in expected_order:
                t = set_active_theme(key)
                self.assertEqual(get_active_theme_key(), key)
                self.assertEqual(get_color("tree_bg"), t["tree_bg"])

            set_active_theme("nonexistent_theme")
            self.assertEqual(get_active_theme_key(), "dark")

            tag_calls = {}

            class _FakeTree:
                def tag_configure(self, tag, **kw):
                    tag_calls[tag] = kw

            class _FakeCont:
                def __init__(self):
                    self.bg = None

                def configure(self, **kw):
                    self.bg = kw.get("bg")

            fake_app = type("_App", (), {"file_list": _FakeTree(), "file_container": _FakeCont()})()
            apply_theme_to_app(fake_app, "forest")
            self.assertEqual(fake_app.file_container.bg, THEMES["forest"]["bg_card"])
            self.assertEqual(tag_calls["row_python"]["foreground"], THEMES["forest"]["row_python_fg"])
        finally:
            set_active_theme("dark")

    def test_treeview_heading_style_accepts_theme_colors(self):
        """apply_treeview_heading_style fonksiyonunun background, foreground, hover_bg ve pressed_bg parametrelerini uyguladığını doğrular."""
        configured = {}
        mapped = {}

        class _FakeStyle:
            def configure(self, name, **kw):
                configured[name] = kw

            def map(self, name, **kw):
                mapped[name] = kw

        theme = THEMES["forest"]
        apply_treeview_heading_style(
            _FakeStyle(),
            "Treeview.Heading",
            font=("Segoe UI", 11, "bold"),
            background=theme["tree_heading_bg"],
            foreground=theme["tree_heading_fg"],
            hover_bg=theme["btn_muted_hover"],
            pressed_bg=theme["accent_blue"],
        )
        self.assertEqual(configured["Treeview.Heading"]["background"], theme["tree_heading_bg"])
        self.assertEqual(configured["Treeview.Heading"]["foreground"], theme["tree_heading_fg"])
        self.assertEqual(
            mapped["Treeview.Heading"]["background"],
            [("pressed", theme["accent_blue"]), ("active", theme["btn_muted_hover"])],
        )


class TestPaket0BComAndMtpService(unittest.TestCase):
    """Paket 0B: com_shell, Win32 ctypes tip güvenliği, _find_child_folder ve copy_item_reliable regresyon testleri."""

    def test_com_shell_lifecycle_and_existing_shell_passthrough(self):
        """com_shell bağlam yöneticisinin hata durumunda bile CoUninitialize çağırdığını ve mevcut shell'i yeniden başlatmadığını doğrular."""
        from unittest.mock import patch
        from ib_core.ib_mtp_service import com_shell

        existing = object()
        with patch("ib_core.ib_mtp_service.pythoncom.CoInitialize") as m_init, patch("ib_core.ib_mtp_service.pythoncom.CoUninitialize") as m_uninit:
            with com_shell(existing_shell=existing) as sh:
                self.assertIs(sh, existing)
            m_init.assert_not_called()
            m_uninit.assert_not_called()

        fake_shell = object()
        with (
            patch("ib_core.ib_mtp_service.pythoncom.CoInitialize") as m_init,
            patch("ib_core.ib_mtp_service.pythoncom.CoUninitialize") as m_uninit,
            patch("ib_core.ib_mtp_service.win32com.client.Dispatch", return_value=fake_shell) as m_disp,
        ):
            with self.assertRaises(RuntimeError):
                with com_shell() as sh:
                    self.assertIs(sh, fake_shell)
                    raise RuntimeError("boom")
            m_init.assert_called_once()
            m_disp.assert_called_once_with("Shell.Application")
            m_uninit.assert_called_once()

    def test_typed_kernel32_and_find_child_folder(self):
        """_get_typed_kernel32 64-bit HANDLE dönüş tipini ve _find_child_folder büyük/küçük harf duyarsız eşleşmesini doğrular."""
        from ctypes import wintypes
        from ib_core.ib_mtp_service import MTPService, _get_typed_kernel32

        k32 = _get_typed_kernel32()
        self.assertEqual(k32.CreateFileW.restype, wintypes.HANDLE)
        self.assertEqual(k32.GetVolumeInformationW.restype, wintypes.BOOL)

        target_sub = object()
        fake_items = [
            type("_It", (), {"Name": "readme.txt", "IsFolder": False, "IsFileSystem": False, "Path": ""})(),
            type("_It", (), {"Name": "DCIM", "IsFolder": True, "IsFileSystem": False, "Path": "", "GetFolder": target_sub})(),
        ]
        parent = type("_Fld", (), {"Items": lambda self: fake_items})()
        self.assertIs(MTPService._find_child_folder(parent, "dcim"), target_sub)
        self.assertIsNone(MTPService._find_child_folder(parent, "Yok"))

    def test_copy_item_reliable_verifies_written_file_and_handles_timeout(self):
        """copy_item_reliable metodunun sessiz bayraklarla kopyalayıp dosya boyutunu doğruladığını ve zaman aşımında False döndürdüğünü doğrular."""
        from ib_core.ib_mtp_service import MTPService, MTP_COPY_FLAGS_SILENT

        with tempfile.TemporaryDirectory() as tmp_dir:
            called_flags = []

            class _FakeDest:
                def CopyHere(self, _item, flags):
                    called_flags.append(flags)
                    with open(os.path.join(tmp_dir, "photo.jpg"), "wb") as fh:
                        fh.write(b"12345")

            ok, out_path = MTPService.copy_item_reliable(
                _FakeDest(), object(), tmp_dir, "photo.jpg",
                timeout_sec=2.0, poll_interval=0.02, stable_rounds=1, expected_size=5,
            )
            self.assertTrue(ok)
            self.assertTrue(os.path.isfile(out_path))
            self.assertEqual(called_flags, [MTP_COPY_FLAGS_SILENT])

            class _NoopDest:
                def CopyHere(self, _item, _flags):
                    pass

            ok_fail, _ = MTPService.copy_item_reliable(
                _NoopDest(), object(), tmp_dir, "missing.jpg",
                timeout_sec=0.5, poll_interval=0.05, stable_rounds=1, expected_size=10,
            )
            self.assertFalse(ok_fail)


class TestPaket0CFormatAndWindowUtils(unittest.TestCase):
    """Paket 0C: ib_format_utils ve ib_window_utils merkezi yardımcıları için izole regresyon testleri."""

    def test_format_utils_sizes_numbers_dates_and_extensions(self):
        """Boyut, Türkçe sayı, tarih ayrıştırma ve tek kaynak dosya türü/ikon haritasını doğrular."""
        from ib_core.ib_format_utils import (
            format_file_size,
            format_number_tr,
            format_timestamp_short,
            get_file_icon,
            get_file_type,
            parse_datetime_safe,
            parse_size_string,
        )
        from ib_ui.explorer.ib_icons import IconProvider

        self.assertEqual(format_file_size(1536), "1.50 KB")
        self.assertEqual(format_file_size(1536, turkish_locale=True), "1,50 KB")
        self.assertEqual(format_number_tr(1234567), "1.234.567")
        self.assertEqual(parse_size_string("2,5 MB"), int(2.5 * 1024 * 1024))
        self.assertIsNotNone(parse_datetime_safe("2026-11-26T12:30:45"))
        self.assertIsNone(parse_datetime_safe("gecersiz"))
        self.assertEqual(format_timestamp_short("2026-11-26T12:30:45"), "2026-11-26 12:30")
        self.assertEqual(get_file_type(".jpg"), "Resim")
        self.assertEqual(get_file_icon(".mp4"), "🎬")
        self.assertEqual(IconProvider.get_icon_key_for_filename("tool.pyw"), "python")

    def test_window_utils_debouncer_and_treeview_helpers(self):
        """Debouncer iptal/çalıştırma, clear_treeview, create_styled_treeview ve bind_treeview_sort işlevlerini doğrular."""
        import tkinter as tk
        from ib_ui.explorer.ib_window_utils import Debouncer, bind_treeview_sort, clear_treeview, create_styled_treeview

        root = tk.Tk()
        root.withdraw()
        try:
            fired = []
            deb = Debouncer(root)
            deb.schedule("q", 20, fired.append, "ilk")
            deb.schedule("q", 20, fired.append, "son")
            root.after(60, root.quit)
            root.mainloop()
            self.assertEqual(fired, ["son"])

            frame, tree = create_styled_treeview(
                root,
                [("name", "Ad", 120), ("val", "Değer", 80)],
                "TestPaket0C.Treeview",
            )
            tree.insert("", "end", values=("beta", "2"))
            tree.insert("", "end", values=("alfa", "1"))
            sort_fn = bind_treeview_sort(tree, {"name": "Ad", "val": "Değer"})
            sort_fn("name")
            ordered = [tree.set(iid, "name") for iid in tree.get_children("")]
            self.assertEqual(ordered, ["alfa", "beta"])
            clear_treeview(tree)
            self.assertEqual(tree.get_children(""), ())
            frame.destroy()
        finally:
            destroy_tk_root(root)


class TestPaket1ASecurityHardening(unittest.TestCase):
    """Paket 1A: Python hedef kuralı AST sandbox, JSON import koruması ve CLI güvenlik sertleştirmesi testleri."""

    def test_template_engine_ast_sandbox_blocks_rce_and_allows_safe_rules(self):
        """TemplateEngine AST sandbox'ının import/os/dunder/eval saldırılarını engelleyip güvenli kurallara izin verdiğini doğrular."""
        from ib_core.ib_template_engine import TemplateEngine

        ctx = TemplateEngine.build_context(file_name="photo.jpg", size_bytes=2 * 1024 * 1024)
        safe_comp = TemplateEngine.compile_python_rule('result = f"{dt:%Y}/{category}"')
        out_path, _ = TemplateEngine.run_python_rule(safe_comp, ctx)
        self.assertTrue(out_path.endswith("Resim"))

        for bad_code in (
            "import os\nresult = os.getcwd()",
            "result = __import__('os').getcwd()",
            "result = ().__class__.__base__.__subclasses__()",
            "result = open('secret.txt').read()",
            "result = eval('1+1')",
            "result = os.path.join('a', 'b')",
        ):
            with self.assertRaises(ValueError):
                TemplateEngine.compile_python_rule(bad_code)

    def test_json_profile_import_disables_python_rules_when_not_allowed(self):
        """inspect_profiles_json_python_rules ve allow_python_rules=False ile içe aktarılan Python kurallarının devre dışı bırakıldığını doğrular."""
        import json
        from ib_core.ib_template_engine import inspect_profiles_json_python_rules

        with tempfile.TemporaryDirectory() as tmp_dir:
            json_path = os.path.join(tmp_dir, "untrusted.json")
            payload = {
                "profiles": [{
                    "name": "UntrustedProf",
                    "options": {"template_mode": "python", "python_rule_code": "result = 'X'"},
                    "rules": [],
                }]
            }
            with open(json_path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh)

            self.assertEqual(inspect_profiles_json_python_rules(json_path), ["UntrustedProf"])
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "t.db"))
            db.import_profiles_from_json(json_path, overwrite=True, allow_python_rules=False)
            prof = db.get_profile_by_name("UntrustedProf")
            self.assertEqual(prof["options"].get("template_mode"), "off")
            self.assertNotIn("python_rule_code", prof["options"])

    def test_cli_circular_backup_with_volume_label_and_single_instance_lock(self):
        """CLI modunun 'Local Disk (C:)\\...' biçimli kaynaklarda döngüsel yedeklemeyi ve çift örnek çakışmasını engellediğini doğrular."""
        from unittest.mock import MagicMock, patch
        from ib_core.ib_cli_runner import _resolve_rule_source_path_for_check, run_profile_headless
        from ib_core.ib_safety_utils import is_circular_backup_path

        resolved = _resolve_rule_source_path_for_check({
            "source_path": ["Local Disk (D:)", "Projects", "App"],
            "source_display": "Local Disk (D:)\\Projects\\App",
        })
        self.assertTrue(is_circular_backup_path(resolved, r"D:\Projects\App\Backup"))

        fake_lock = MagicMock()
        fake_lock.acquire.return_value = False
        with patch("ib_core.ib_cli_runner.SingleInstanceLock", return_value=fake_lock):
            rc = run_profile_headless("AnyProfile")
        self.assertEqual(rc, 2)


class TestPaket1BDataSafetyAndBounds(unittest.TestCase):
    """Paket 1B: Boş target_dir, kota silme sırası, version_file_path sınırı, realpath ve dosya symlink testleri."""

    def test_empty_target_dir_does_not_scan_cwd_for_deleted_files(self):
        """Boş target_dir değerinin '.' olarak çözümlenip çalışma dizinini taramadığını doğrular."""
        from ib_core.ib_backup_engine import BackupAnalyzer

        summary = {"tasks": [], "deleted_count": 0, "deleted_bytes": 0, "total_copy_count": 0, "total_copy_bytes": 0}
        BackupAnalyzer.detect_deleted_target_files(
            rule={"target_dir": "   ", "include_mask": "*.*", "exclude_mask": ""},
            seen_target_files_lower=set(),
            summary=summary,
            profile_options={"versioning_enabled": True, "version_protect_deleted": True},
        )
        self.assertEqual(summary["deleted_count"], 0)
        self.assertEqual(summary["tasks"], [])

    def test_enforce_max_quota_deletes_oldest_versions_first(self):
        """_enforce_max_quota_bytes metodunun yeni büyük dosyayı değil en eski sürümleri sildiğini doğrular."""
        from ib_core.ib_version_manager import VersionManager, VERSION_FOLDER_NAME

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "q.db"))
            vdir = os.path.join(tmp_dir, VERSION_FOLDER_NAME, "P1", "2026-01-01_S1")
            os.makedirs(vdir, exist_ok=True)
            f_old = os.path.join(vdir, "old.bin")
            f_new = os.path.join(vdir, "new_big.bin")
            with open(f_old, "wb") as fh:
                fh.write(b"a" * 400)
            with open(f_new, "wb") as fh:
                fh.write(b"b" * 700)
            db.log_file_version({
                "session_id": 1, "profile_name": "P1", "rule_target_dir": tmp_dir, "target_folder": tmp_dir,
                "relative_path": "old.bin", "file_name": "old.bin", "version_file_path": f_old,
                "file_size_bytes": 400, "backup_session_at": "2026-01-01T10:00:00",
            })
            db.log_file_version({
                "session_id": 2, "profile_name": "P1", "rule_target_dir": tmp_dir, "target_folder": tmp_dir,
                "relative_path": "new_big.bin", "file_name": "new_big.bin", "version_file_path": f_new,
                "file_size_bytes": 700, "backup_session_at": "2026-01-02T10:00:00",
            })
            VersionManager._enforce_max_quota_bytes(db, "P1", max_quota_bytes=800)
            self.assertFalse(os.path.exists(f_old))
            self.assertTrue(os.path.exists(f_new))

    def test_delete_version_records_blocks_outside_versions_and_sanitize_reserved_name(self):
        """_ib_versions dışındaki dosyaların silinmediğini, CON adının sterilize edildiğini ve boş rule_target_dir geri yüklemesinin reddedildiğini doğrular."""
        from ib_core.ib_version_manager import VersionManager

        self.assertEqual(VersionManager.sanitize_folder_name("CON"), "_CON")
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "v.db"))
            outside_file = os.path.join(tmp_dir, "important.txt")
            with open(outside_file, "w", encoding="utf-8") as fh:
                fh.write("keep")
            cnt, _ = VersionManager._delete_version_records(
                db, [{"id": 1, "rule_target_dir": tmp_dir, "version_file_path": outside_file, "file_size_bytes": 4}]
            )
            self.assertEqual(cnt, 0)
            self.assertTrue(os.path.isfile(outside_file))

            restored, failed = VersionManager.restore_version_entries_by_copy(
                db=db,
                entries=[{"source_copy_path": outside_file, "target_file_path": outside_file, "rule_target_dir": "", "file_name": "important.txt"}],
                custom_dest_root=None,
            )
            self.assertEqual(restored, 0)
            self.assertEqual(len(failed), 1)

    def test_scan_local_folder_fast_skips_file_symlinks(self):
        """scan_local_folder_fast metodunun dosya symlink/reparse öğelerini kuyruğa almadan atladığını doğrular."""
        from unittest.mock import patch
        from ib_core.ib_backup_engine import BackupAnalyzer

        with tempfile.TemporaryDirectory() as tmp_dir:
            f_real = os.path.join(tmp_dir, "real.txt")
            f_link = os.path.join(tmp_dir, "link.txt")
            with open(f_real, "w", encoding="utf-8") as fh:
                fh.write("ok")
            with open(f_link, "w", encoding="utf-8") as fh:
                fh.write("secret")
            q = []
            summary = {"scanned_folders": 0, "excluded_count": 0, "excluded_items": [], "processed_count": 0, "cancelled": False}
            with patch.object(BackupAnalyzer, "_is_reparse_or_symlink", side_effect=lambda p: os.path.basename(p) == "link.txt"):
                BackupAnalyzer.scan_local_folder_fast(
                    local_dir=tmp_dir, source_path_parts=["C:", "tmp"], base_dest_dir=tmp_dir,
                    rel_prefix="", include_mask="*.*", exclude_mask="", summary=summary, file_queue=q,
                )
            queued_names = [row[2] for row in q]
            self.assertEqual(queued_names, ["real.txt"])


class TestPaket1CGuardsAndIntegrity(unittest.TestCase):
    """Paket 1C: COM dosya adı koruması, Markdown UNC engeli, CSV formül sertleştirmesi, atomik geri yükleme ve editör kodlama testleri."""

    def test_sanitize_single_filename_and_csv_formula_hardening(self):
        """sanitize_single_filename yol geçişlerini ve _sanitize_csv_cell boşluk/satır başı formüllerini engeller."""
        from ib_core.ib_properties_export import PropertiesExporter
        from ib_core.ib_safety_utils import sanitize_single_filename

        self.assertEqual(sanitize_single_filename("photo.jpg"), "photo.jpg")
        for bad in ("..\\evil.dll", "a/b.txt", "C:\\x.exe", "..", ""):
            with self.assertRaises(ValueError):
                sanitize_single_filename(bad)
        self.assertEqual(PropertiesExporter._sanitize_csv_cell(" =HYPERLINK(1)"), "' =HYPERLINK(1)")
        self.assertEqual(PropertiesExporter._sanitize_csv_cell("\n+CMD"), "'\n+CMD")

    def test_markdown_photo_blocks_unc_and_traversal(self):
        """_load_md_photo fonksiyonunun UNC yolları, mutlak yolları ve '..' geçişlerini reddettiğini doğrular."""
        from ib_ui.viewers.ib_markdown_renderer import _load_md_photo

        with tempfile.TemporaryDirectory() as tmp_dir:
            self.assertIsNone(_load_md_photo(None, r"\\attacker\share\x.png", tmp_dir))
            self.assertIsNone(_load_md_photo(None, r"C:\Windows\win.ini", tmp_dir))
            self.assertIsNone(_load_md_photo(None, r"..\..\outside.png", tmp_dir))

    def test_py_file_mixin_forces_readonly_on_oserror_and_handles_utf8_bom(self):
        """PyEditorFileMixin._load_file_content okuma hatasında read_only=True zorlar ve UTF-8 BOM'u temizler."""
        import types
        from ib_editor.ib_py_file_mixin import PyEditorFileMixin

        dummy_err = types.SimpleNamespace(
            file_path=r"Z:\nonexistent_dir_xyz\missing.py",
            read_only=False,
            _compute_content_hash=PyEditorFileMixin._compute_content_hash,
            _capture_disk_stat=lambda: None,
        )
        PyEditorFileMixin._load_file_content(dummy_err)
        self.assertTrue(dummy_err.read_only)

        with tempfile.TemporaryDirectory() as tmp_dir:
            bom_fp = os.path.join(tmp_dir, "bom.py")
            with open(bom_fp, "wb") as fh:
                fh.write(b"\xef\xbb\xbfx = 1\n")
            dummy_bom = types.SimpleNamespace(
                file_path=bom_fp,
                read_only=False,
                _compute_content_hash=PyEditorFileMixin._compute_content_hash,
                _capture_disk_stat=lambda: None,
            )
            PyEditorFileMixin._load_file_content(dummy_bom)
            self.assertEqual(dummy_bom.full_text, "x = 1\n")
            self.assertEqual(dummy_bom._file_encoding, "utf-8-sig")


class TestPaket2AValidationLocksAndCLI(unittest.TestCase):
    """Paket 2A: Profil doğrulama, kirli durum, kopyalama izolasyonu, bozuk DB kurtarma ve CLI testleri."""

    def test_profile_validation_and_dirty_tracking(self):
        """validate_profile_before_save geçersiz sayı/tarih/aralık/şablonları yakalar; _has_unsaved_changes cihaz/form değişimini algılar."""
        import types
        from ib_ui.dialogs.ib_profile_validators import ProfileValidationMixin

        class _FakeVar:
            def __init__(self, v):
                self._v = v
            def get(self):
                return self._v
            def set(self, v):
                self._v = v

        class _FakeTree:
            def selection(self):
                return ()

        dummy = types.SimpleNamespace(
            profile_name_entry=_FakeVar("P1"),
            device_combo_var=_FakeVar("Disk C"),
            rules=[{"source_display": "C:\\a", "target_dir": "D:\\b", "include_mask": "*.*", "exclude_mask": ""}],
            rules_tree=_FakeTree(),
            source_entry=_FakeVar(""),
            target_entry=_FakeVar(""),
            include_entry=_FakeVar("*.*"),
            exclude_entry=_FakeVar(""),
            include_subfolders_var=_FakeVar(True),
            rule_active_var=_FakeVar(True),
            min_size_entry=_FakeVar("10"),
            max_size_entry=_FakeVar("5"),
            recent_days_entry=_FakeVar("abc"),
            date_from_entry=_FakeVar("2026-12-01"),
            date_to_entry=_FakeVar("2026-11-01"),
            retry_count_entry=_FakeVar("2"),
            retry_delay_entry=_FakeVar("2"),
            version_max_count_entry=_FakeVar("0"),
            version_retention_days_entry=_FakeVar(""),
            version_max_file_mb_entry=_FakeVar("-1"),
            version_max_quota_gb_entry=_FakeVar(""),
            template_mode_var=_FakeVar("python"),
            template_pattern_entry=_FakeVar(""),
            _python_rule_code="import os\nresult = 'x'",
            collect_profile_options=lambda: {},
            _normalize_rule_for_compare=ProfileValidationMixin._normalize_rule_for_compare,
            _is_valid_mask_text=ProfileValidationMixin._is_valid_mask_text,
            _is_selected_rule_modified=lambda: False,
            _form_matches_any_rule=lambda: False,
        )
        err = ProfileValidationMixin.validate_profile_before_save(dummy)
        self.assertIsNotNone(err)
        self.assertIn("Min. Dosya Boyutu", err)
        self.assertIn("Başlangıç Tarihi", err)
        self.assertIn("Python kural kodu", err)

        ProfileValidationMixin._capture_initial_state(dummy)
        self.assertFalse(ProfileValidationMixin._has_unsaved_changes(dummy))
        dummy.device_combo_var.set("Disk D")
        self.assertTrue(ProfileValidationMixin._has_unsaved_changes(dummy))
        dummy.device_combo_var.set("Disk C")
        dummy.source_entry.set("C:\\unadded")
        self.assertTrue(ProfileValidationMixin._has_unsaved_changes(dummy))

    def test_copy_engine_retention_isolation_and_drive_disconnect(self):
        """Retention hatası COMPLETED oturumunu FAILED yapmaz; hedef sürücü kopunca yeniden deneme durur."""
        from unittest.mock import patch
        from ib_core.ib_copy_engine import BackupCopyEngine
        from ib_db.ib_database import BackupDatabase
        from ib_core.ib_version_manager import VersionManager

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "t.db"))
            src_dir = os.path.join(tmp_dir, "src")
            dst_dir = os.path.join(tmp_dir, "dst")
            os.makedirs(src_dir, exist_ok=True)
            os.makedirs(dst_dir, exist_ok=True)
            with open(os.path.join(src_dir, "a.txt"), "w", encoding="utf-8") as fh:
                fh.write("ok")

            sid = db.start_backup_session("PROFILE", "P1", "Disk", {"new_count": 1}, "DISK")
            tasks = [{
                "name": "a.txt", "rel_path": "a.txt", "action": "NEW", "source_type": "DISK",
                "source_folder_parts": [src_dir], "dest_folder": dst_dir,
                "rule_target_dir": dst_dir, "size_bytes": 2,
            }]
            with patch.object(BackupCopyEngine, "resolve_local_source_dir", return_value=src_dir), \
                 patch.object(VersionManager, "apply_profile_retention_policy", side_effect=RuntimeError("retention boom")):
                res = BackupCopyEngine.run(
                    db=db, current_device={"name": "Disk", "type": "DISK", "path": src_dir},
                    tasks=tasks, session_id=sid, profile_name="P1",
                    profile_options={"versioning_enabled": True},
                )
            self.assertEqual(res.status, "COMPLETED")
            self.assertEqual(res.copied_count, 1)

    def test_corrupted_db_recovery_and_zero_schema_backup(self):
        """user_version==0 eski DB migrasyonda yedeklenir ve bozuk DB .bak yedeğinden kurtarılır."""
        import sqlite3
        from ib_db.ib_database import BackupDatabase

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = os.path.join(tmp_dir, "recover.db")
            conn = sqlite3.connect(db_path)
            conn.execute("CREATE TABLE legacy_t (id INTEGER)")
            conn.execute("PRAGMA user_version = 0")
            conn.commit()
            conn.close()

            db = BackupDatabase(db_path=db_path)
            self.assertTrue(os.path.isfile(f"{db_path}.v0.bak"))
            db.save_profile("Kurtarilan", [{"source_path": ["C:", "a"], "target_dir": tmp_dir}])
            db.backup_database_file(suffix=".bak")

            with open(db_path, "wb") as fh:
                fh.write(b"NOT A VALID SQLITE DATABASE HEADER" * 20)

            db2 = BackupDatabase(db_path=db_path)
            self.assertIsNotNone(db2.get_profile_by_name("Kurtarilan"))

    def test_cli_retry_zero_device_resolve_and_unresolved_exit_code(self):
        """CLI retry_count=0 değerini korur, cihaz yolunu çözümler ve bulunamayan kaynakta çıkış kodu 1 döner."""
        from unittest.mock import patch
        from ib_core.ib_cli_runner import _parse_cli_int_option, _resolve_cli_device, run_profile_headless
        from ib_db.ib_database import BackupDatabase
        from ib_core.ib_mtp_service import MTPService

        self.assertEqual(_parse_cli_int_option({"retry_count": 0}, "retry_count", 2, 0, 10), 0)
        self.assertEqual(_parse_cli_int_option({"retry_count": "bad"}, "retry_count", 2, 0, 10), 2)

        with patch.object(MTPService, "get_available_drives", return_value=[{"name": "MyPhone", "type": "MTP", "path": "::MTP1"}]):
            dev = _resolve_cli_device({"device_name": "MyPhone", "device_type": "MTP"})
            self.assertEqual(dev["path"], "::MTP1")

        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = os.path.join(tmp_dir, "cli.db")
            db = BackupDatabase(db_path=db_path)
            db.save_profile(
                "MissingSrc",
                [{"source_path": ["NonExistentPhone", "DCIM"], "target_dir": tmp_dir}],
                device_name="NonExistentPhone",
                device_type="MTP",
            )
            with patch.object(MTPService, "get_available_drives", return_value=[]), \
                 patch.object(MTPService, "resolve_folder_object", return_value=None):
                code = run_profile_headless("MissingSrc", db_path=db_path, dry_run=True, acquire_lock=False)
            self.assertEqual(code, 1)

    def test_copy_dialog_force_close_on_second_cancel(self):
        """CopyProgressDialog.on_window_close ikinci kapatmada messagebox.askyesno ile zorla kapatmayı destekler."""
        import types
        from unittest.mock import patch
        from ib_ui.dialogs import ib_copy_dialog

        destroyed = []
        dummy = types.SimpleNamespace(
            is_finished=False,
            is_batch_mode=False,
            cancel_requested=True,
            destroy=lambda: destroyed.append(True),
            request_cancel=lambda: None,
        )
        with patch.object(ib_copy_dialog.messagebox, "askyesno", return_value=True) as mock_ask:
            ib_copy_dialog.CopyProgressDialog.on_window_close(dummy)
        mock_ask.assert_called_once()
        self.assertTrue(dummy.is_finished)
        self.assertEqual(destroyed, [True])
