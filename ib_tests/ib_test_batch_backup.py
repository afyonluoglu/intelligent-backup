"""Toplu Analiz ve Toplu Yedekleme (Batch Backup) izole regresyon test paketi."""

import os
import tempfile
import unittest

from ib_core.ib_backup_engine import BackupAnalyzer
from ib_core.ib_batch_engine import (
    STATUS_ANALYZED,
    STATUS_CANCELLED,
    STATUS_FAILED,
    STATUS_READY,
    STATUS_SKIPPED,
    STATUS_UP_TO_DATE,
    evaluate_profile_readiness,
    load_batch_preferences,
    prepare_batch_copy_queue,
    run_batch_analysis,
    save_batch_preferences,
)
from ib_db.ib_database import BackupDatabase
from ib_tests.ib_test_helpers import destroy_tk_root
from ib_ui.dialogs.ib_analysis_list_dialog import AnalysisCategoryDialog
from ib_ui.dialogs.ib_batch_backup_dialog import (
    NOT_READY_ROW_FG,
    BatchAnalysisSummaryDialog,
    BatchBackupDialog,
)
from ib_ui.dialogs.ib_copy_batch_mixin import BATCH_DONE_BTN_FG, BATCH_NEXT_BTN_FG
from ib_ui.dialogs.ib_copy_dialog import CopyProgressDialog
from ib_ui.explorer.ib_batch_actions_mixin import MobileExplorerBatchMixin
import customtkinter as ctk
from unittest.mock import patch


class TestBatchBackupPhase1Engine(unittest.TestCase):
    """Faz 1: Kalıcı tercihler, profil ön doğrulama, sıralı toplu analiz ve 0-dosyalı kuyruk ayrıştırma testleri."""

    def test_load_and_save_batch_preferences_cleans_deleted_and_keeps_order(self):
        """app_settings üzerinden profil sırası, seçimler ve bekleme bayrağının kaydedilip silinenlerin temizlendiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "batch_prefs.db"))
            profs_v1 = [{"name": "Foto"}, {"name": "Belgeler"}, {"name": "Kodlar"}]

            # İlk açılışta tüm profiller varsayılan sırada, seçimsiz ve wait=False
            init_prefs = load_batch_preferences(db, profs_v1)
            self.assertEqual(init_prefs["ordered_names"], ["Foto", "Belgeler", "Kodlar"])
            self.assertEqual(init_prefs["selected_names"], [])
            self.assertFalse(init_prefs["wait_after_each"])

            # Sıra değiştirip 2 profil seç + bekleme aktif et
            save_batch_preferences(db, ["Kodlar", "Foto", "Belgeler"], ["Kodlar", "Foto"], wait_after_each=True)

            # 'Foto' silinip 'Muzik' eklendiğinde: silinen temizlenir, yeni sona işaretsiz eklenir
            profs_v2 = [{"name": "Belgeler"}, {"name": "Kodlar"}, {"name": "Muzik"}]
            reloaded = load_batch_preferences(db, profs_v2)
            self.assertEqual(reloaded["ordered_names"], ["Kodlar", "Belgeler", "Muzik"])
            self.assertEqual(reloaded["selected_names"], ["Kodlar"])
            self.assertTrue(reloaded["wait_after_each"])

    def test_evaluate_profile_readiness_checks_rules_device_drive_and_circular(self):
        """evaluate_profile_readiness kural, cihaz, çevrimdışı disk, döngüsel yol ve hazır durumlarını doğru tespit eder."""
        devices = [
            {"type": "DISK", "name": "Yerel Disk (C:)", "path": "C:\\"},
            {"type": "MTP", "name": "Galaxy S24", "path": "::MTP"},
        ]

        # 1. Aktif kural yok
        r_no_rules = evaluate_profile_readiness(
            {"name": "Bos", "device_type": "DISK", "device_name": "Yerel Disk (C:)", "rules": [{"is_active": False}]},
            devices,
            drive_check_fn=lambda _p: True,
        )
        self.assertFalse(r_no_rules.ready)
        self.assertEqual(r_no_rules.status_code, "NO_RULES")

        # 2. Kaynak cihaz bağlı değil
        r_dev_off = evaluate_profile_readiness(
            {
                "name": "Telefon",
                "device_type": "MTP",
                "device_name": "Pixel 9",
                "rules": [{"is_active": True, "source_path": ["Internal", "DCIM"], "target_dir": "D:\\Yedek"}],
            },
            devices,
            drive_check_fn=lambda _p: True,
        )
        self.assertFalse(r_dev_off.ready)
        self.assertEqual(r_dev_off.status_code, "DEVICE_OFFLINE")

        # 3. Hedef disk çevrimdışı
        r_drv_off = evaluate_profile_readiness(
            {
                "name": "USB_Yedek",
                "device_type": "MTP",
                "device_name": "Galaxy S24",
                "rules": [{"is_active": True, "source_path": ["Internal", "DCIM"], "target_dir": "Z:\\Yedek"}],
            },
            devices,
            drive_check_fn=lambda p: not p.upper().startswith("Z:"),
        )
        self.assertFalse(r_drv_off.ready)
        self.assertEqual(r_drv_off.status_code, "TARGET_OFFLINE")
        self.assertEqual(r_drv_off.offline_drives, ["Z:"])

        # 4. Döngüsel yol (hedef kaynağın alt klasörü)
        r_circ = evaluate_profile_readiness(
            {
                "name": "Dongusel",
                "device_type": "DISK",
                "device_name": "Yerel Disk (C:)",
                "rules": [{"is_active": True, "source_display": "C:\\Projeler", "target_dir": "C:\\Projeler\\Yedek"}],
            },
            devices,
            drive_check_fn=lambda _p: True,
        )
        self.assertFalse(r_circ.ready)
        self.assertEqual(r_circ.status_code, "CIRCULAR_PATH")

        # 5. Tamamen hazır profil
        r_ok = evaluate_profile_readiness(
            {
                "name": "HazirProf",
                "device_type": "MTP",
                "device_name": "Galaxy S24",
                "rules": [{"is_active": True, "source_path": ["Internal", "DCIM"], "target_dir": "D:\\Yedek"}],
            },
            devices,
            drive_check_fn=lambda _p: True,
        )
        self.assertTrue(r_ok.ready)
        self.assertEqual(r_ok.status_code, STATUS_READY)
        self.assertEqual(r_ok.matched_device["name"], "Galaxy S24")

    def test_run_batch_analysis_and_prepare_copy_queue_with_uncheck_and_fault_isolation(self):
        """Toplu analizde birleşik toplamlar, profile_name damgası, hata izolasyonu, dosya çıkarma ve 0-dosyalı atlamayı doğrular."""
        devices = [{"type": "DISK", "name": "C:", "path": "C:\\"}]
        profiles = [
            {"name": "Prof_Degisik", "device_type": "DISK", "device_name": "C:", "options": {"versioning_enabled": True},
             "rules": [{"is_active": True, "source_display": "C:\\A", "target_dir": "D:\\OutA"}]},
            {"name": "Prof_Guncel", "device_type": "DISK", "device_name": "C:", "options": {},
             "rules": [{"is_active": True, "source_display": "C:\\B", "target_dir": "D:\\OutB"}]},
            {"name": "Prof_Hatali", "device_type": "DISK", "device_name": "C:", "options": {},
             "rules": [{"is_active": True, "source_display": "C:\\C", "target_dir": "D:\\OutC"}]},
            {"name": "Prof_CihazYok", "device_type": "MTP", "device_name": "YokTelefon", "options": {},
             "rules": [{"is_active": True, "source_path": ["Internal"], "target_dir": "D:\\OutD"}]},
            {"name": "Prof_Cikarilan", "device_type": "DISK", "device_name": "C:", "options": {},
             "rules": [{"is_active": True, "source_display": "C:\\E", "target_dir": "D:\\OutE"}]},
        ]

        class _FakeAnalyzer:
            @classmethod
            def analyze_profile_rules(cls, shell, current_device, rules, progress_cb=None, cancel_check=None, profile_options=None, profile_name=""):
                if progress_cb:
                    progress_cb("taraniyor", 1, 1)
                if profile_name == "Prof_Hatali":
                    raise RuntimeError("Disk okuma hatasi")
                s = BackupAnalyzer.create_empty_summary()
                if profile_name == "Prof_Degisik":
                    s["new_count"] = 2
                    s["new_bytes"] = 300
                    s["total_copy_count"] = 2
                    s["total_copy_bytes"] = 300
                    s["target_dirs"] = ["D:\\OutA"]
                    s["tasks"] = [
                        {"name": "a1.txt", "action": "NEW", "size_bytes": 100, "dest_folder": "D:\\OutA", "rule_target_dir": "D:\\OutA"},
                        {"name": "a2.txt", "action": "NEW", "size_bytes": 200, "dest_folder": "D:\\OutA", "rule_target_dir": "D:\\OutA"},
                    ]
                elif profile_name == "Prof_Guncel":
                    s["skipped_count"] = 5
                    s["skipped_bytes"] = 500
                    s["skipped_items"] = [{"name": "same.txt", "size_bytes": 500}]
                elif profile_name == "Prof_Cikarilan":
                    s["updated_count"] = 1
                    s["updated_bytes"] = 400
                    s["total_copy_count"] = 1
                    s["total_copy_bytes"] = 400
                    s["target_dirs"] = ["D:\\OutE"]
                    s["tasks"] = [
                        {"name": "e1.txt", "action": "UPDATED", "size_bytes": 400, "dest_folder": "D:\\OutE", "rule_target_dir": "D:\\OutE"},
                    ]
                return s

        progress_msgs = []
        batch_sum = run_batch_analysis(
            shell=None,
            profiles=profiles,
            device_list=devices,
            wait_after_each=True,
            progress_cb=lambda m, _p, _e: progress_msgs.append(m),
            analyzer_cls=_FakeAnalyzer,
            drive_check_fn=lambda _p: True,
        )

        self.assertTrue(batch_sum["is_batch"])
        self.assertTrue(batch_sum["batch_wait_after_each"])
        self.assertEqual(batch_sum["new_count"], 2)
        self.assertEqual(batch_sum["updated_count"], 1)
        self.assertEqual(batch_sum["skipped_count"], 5)
        self.assertEqual(batch_sum["total_copy_count"], 3)
        self.assertEqual(batch_sum["batch_failed_profiles"], 1)
        self.assertEqual(batch_sum["batch_skipped_profiles"], 1)
        self.assertTrue(any("Prof_Degisik" in m for m in progress_msgs))

        # Tüm görevler ve atlananlar profile_name damgası taşımalı
        self.assertEqual([t["profile_name"] for t in batch_sum["tasks"]], ["Prof_Degisik", "Prof_Degisik", "Prof_Cikarilan"])
        self.assertEqual(batch_sum["skipped_items"][0]["profile_name"], "Prof_Guncel")

        # Kullanıcı a2.txt ve e1.txt dosyalarının işaretini kaldırıyor
        batch_sum["tasks"][1]["selected"] = False
        batch_sum["tasks"][2]["selected"] = False

        queue_pkg = prepare_batch_copy_queue(batch_sum)
        self.assertTrue(queue_pkg["wait_after_each"])
        # Sadece Prof_Degisik (1 seçili görev, 100 B) kopyalama kuyruğuna girmeli!
        self.assertEqual(len(queue_pkg["jobs"]), 1)
        self.assertEqual(queue_pkg["jobs"][0].profile_name, "Prof_Degisik")
        self.assertEqual(queue_pkg["jobs"][0].total_copy_count, 1)
        self.assertEqual(queue_pkg["jobs"][0].total_copy_bytes, 100)
        self.assertEqual(queue_pkg["total_selected_files"], 1)
        self.assertEqual(queue_pkg["total_selected_bytes"], 100)

        # Diğer 4 profil pre_results altında doğru durumlarla listelenmeli
        pre_by_name = {r.profile_name: r for r in queue_pkg["pre_results"]}
        self.assertEqual(pre_by_name["Prof_Guncel"].status, STATUS_UP_TO_DATE)
        self.assertEqual(pre_by_name["Prof_Cikarilan"].status, STATUS_UP_TO_DATE)
        self.assertEqual(pre_by_name["Prof_Hatali"].status, STATUS_FAILED)
        self.assertEqual(pre_by_name["Prof_CihazYok"].status, STATUS_SKIPPED)

    def test_run_batch_analysis_respects_cancel_check(self):
        """Toplu analiz sırasında cancel_check True olduğunda kalan profiller işlenmeden durdurulur."""
        devices = [{"type": "DISK", "name": "C:", "path": "C:\\"}]
        profiles = [
            {"name": "P1", "device_type": "DISK", "device_name": "C:", "rules": [{"is_active": True, "source_display": "C:\\1", "target_dir": "D:\\1"}]},
            {"name": "P2", "device_type": "DISK", "device_name": "C:", "rules": [{"is_active": True, "source_display": "C:\\2", "target_dir": "D:\\2"}]},
        ]
        calls = []

        class _CancelAnalyzer:
            @classmethod
            def analyze_profile_rules(cls, **kw):
                calls.append(kw["profile_name"])
                s = BackupAnalyzer.create_empty_summary()
                s["cancelled"] = True
                return s

        res = run_batch_analysis(
            shell=None,
            profiles=profiles,
            device_list=devices,
            analyzer_cls=_CancelAnalyzer,
            drive_check_fn=lambda _p: True,
        )
        self.assertTrue(res["cancelled"])
        self.assertEqual(calls, ["P1"])
        self.assertEqual(res["batch_profiles"][0]["status"], STATUS_CANCELLED)


class TestBatchBackupPhase2UI(unittest.TestCase):
    """Faz 2: BatchBackupDialog (parlak turuncu kilitli satırlar, sıralama, kalıcılık), BatchAnalysisSummaryDialog, [Profil Adı] ve Toplu Yedek başlığı testleri."""

    def test_batch_dialog_locks_not_ready_orange_and_persists_selection_and_order(self):
        """HAZIR olmayan profillerin parlak turuncu fontla gösterilip işaretlenemediğini, hazırların seçilip sıralanıp DB'ye kaydedildiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "batch_ui.db"))
            devices = [{"type": "DISK", "name": "C:", "path": "C:\\"}]
            profiles = [
                {"name": "Prof_Hazir_1", "device_type": "DISK", "device_name": "C:", "options": {},
                 "rules": [{"is_active": True, "source_display": "C:\\A", "target_dir": "D:\\A"}]},
                {"name": "Prof_Offline", "device_type": "MTP", "device_name": "BagliDegilTel", "options": {},
                 "rules": [{"is_active": True, "source_path": ["Internal"], "target_dir": "D:\\B"}]},
                {"name": "Prof_Hazir_2", "device_type": "DISK", "device_name": "C:", "options": {},
                 "rules": [{"is_active": True, "source_display": "C:\\C", "target_dir": "D:\\C"}]},
            ]
            # Önceden offline profil kayıtlı olsa bile hazır değilken kilitli/işaretsiz açılmalı
            save_batch_preferences(db, ["Prof_Hazir_1", "Prof_Offline", "Prof_Hazir_2"], ["Prof_Offline", "Prof_Hazir_1"], wait_after_each=True)

            started_payload = {}
            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = BatchBackupDialog(
                    root,
                    db,
                    profiles,
                    devices,
                    on_start_callback=lambda profs, wait: started_payload.update(profs=profs, wait=wait),
                    drive_check_fn=lambda _p: True,
                )
                dlg.update()

                # Turuncu renk etiketi ve kilitli satır kontrolü
                self.assertEqual(str(dlg.tree.tag_configure("row_not_ready", "foreground")).lower(), NOT_READY_ROW_FG.lower())
                row_by_name = {name: rid for rid, name in dlg._row_name_map.items()}
                self.assertIn("row_not_ready", dlg.tree.item(row_by_name["Prof_Offline"], "tags"))
                self.assertEqual(dlg.tree.item(row_by_name["Prof_Hazir_1"], "tags"), "")

                # Hazır olmayan profil tıklama veya + Tümünü Seç ile işaretlenememeli
                self.assertFalse(dlg._checked_map["Prof_Offline"])
                self.assertFalse(dlg.toggle_profile_check("Prof_Offline"))
                self.assertFalse(dlg._checked_map["Prof_Offline"])
                dlg.set_all_ready(True)
                self.assertTrue(dlg._checked_map["Prof_Hazir_1"])
                self.assertTrue(dlg._checked_map["Prof_Hazir_2"])
                self.assertFalse(dlg._checked_map["Prof_Offline"])

                # Sıralama: Prof_Hazir_2 yukarı taşınsın (index 2 -> 1 -> 0)
                dlg.tree.selection_set(row_by_name["Prof_Hazir_2"])
                self.assertTrue(dlg.move_selected_row(-1))
                self.assertTrue(dlg.move_selected_row(-1))
                self.assertEqual(dlg._ordered_names[0], "Prof_Hazir_2")

                # Başla -> callback yeni sırada yalnızca hazır seçilileri almalı ve DB'ye kaydetmeli
                dlg.on_start_clicked()
                self.assertEqual([p["name"] for p in started_payload["profs"]], ["Prof_Hazir_2", "Prof_Hazir_1"])
                self.assertTrue(started_payload["wait"])

                reloaded = load_batch_preferences(db, profiles)
                self.assertEqual(reloaded["ordered_names"][0], "Prof_Hazir_2")
                self.assertEqual(reloaded["selected_names"], ["Prof_Hazir_2", "Prof_Hazir_1"])
                self.assertTrue(reloaded["wait_after_each"])
            finally:
                destroy_tk_root(root)

    def test_batch_summary_dialog_profile_prefix_in_category_list_and_copy_btn_title(self):
        """Toplu analiz özet penceresi satırlarını, kategori listesinde [Profil Adı] gösterimini ve '🚀 Toplu Yedek' başlığını doğrular."""
        batch_sum = BackupAnalyzer.create_empty_summary()
        batch_sum["is_batch"] = True
        batch_sum["new_count"] = 2
        batch_sum["new_bytes"] = 2048
        batch_sum["updated_count"] = 1
        batch_sum["updated_bytes"] = 1024
        batch_sum["skipped_count"] = 4
        batch_sum["excluded_count"] = 1
        batch_sum["deleted_count"] = 1
        batch_sum["deleted_bytes"] = 512
        batch_sum["total_copy_count"] = 4
        batch_sum["total_copy_bytes"] = 3584
        batch_sum["tasks"] = [
            {"name": "foto1.jpg", "rel_path": "DCIM\\foto1.jpg", "size_bytes": 1024, "size_str": "1.00 KB", "action": "NEW", "profile_name": "Telefon", "selected": True},
            {"name": "rapor.md", "rel_path": "Docs\\rapor.md", "size_bytes": 1024, "size_str": "1.00 KB", "action": "NEW", "profile_name": "Belgeler", "selected": True},
        ]
        batch_sum["batch_profiles"] = [
            {
                "profile_name": "Telefon",
                "status": STATUS_ANALYZED,
                "summary": {"new_count": 1, "updated_count": 1, "skipped_count": 2, "excluded_count": 1, "deleted_count": 1, "total_copy_bytes": 2560},
            },
            {
                "profile_name": "Belgeler",
                "status": STATUS_UP_TO_DATE,
                "summary": {"new_count": 1, "updated_count": 0, "skipped_count": 2, "excluded_count": 0, "deleted_count": 0, "total_copy_bytes": 1024},
            },
        ]

        root = ctk.CTk()
        root.withdraw()
        try:
            # 1. BatchAnalysisSummaryDialog: 2 profil + 1 TOPLAM satırı
            sum_dlg = BatchAnalysisSummaryDialog(root, batch_sum)
            sum_dlg.update()
            top_ids = sum_dlg.tree.get_children()
            self.assertEqual(len(top_ids), 3)
            self.assertEqual(sum_dlg.tree.item(top_ids[0], "text"), "Telefon")
            vals0 = sum_dlg.tree.item(top_ids[0], "values")
            self.assertEqual((vals0[1], vals0[2], vals0[3], vals0[4], vals0[5]), ("1", "1", "2", "1", "1"))
            self.assertEqual(sum_dlg.tree.item(top_ids[2], "text"), "TOPLAM")
            self.assertEqual(sum_dlg.tree.item(top_ids[2], "values")[1], "2")
            sum_dlg.destroy()

            # 2. AnalysisCategoryDialog: [Profil Adı] öneki ve profil adına göre filtreleme + checkbox çıkarma
            cb_calls = []
            cat_dlg = AnalysisCategoryDialog(
                root,
                title="🟢 Yeni Dosyalar",
                items=batch_sum["tasks"],
                category_key="NEW",
                on_selection_changed=lambda: cb_calls.append(1),
            )
            cat_dlg.update()
            cat_rows = [cat_dlg.tree.item(rid, "values") for rid in cat_dlg.tree.get_children()]
            self.assertEqual(cat_rows[0][0], "[Telefon] foto1.jpg")
            self.assertEqual(cat_rows[1][0], "[Belgeler] rapor.md")
            cat_dlg.filter_var.set("belgeler")
            cat_dlg.render_rows()
            self.assertEqual(len(cat_dlg.tree.get_children()), 1)
            first_rid = cat_dlg.tree.get_children()[0]
            cat_dlg._toggle_row_check(first_rid)
            self.assertFalse(batch_sum["tasks"][1]["selected"])
            self.assertGreaterEqual(len(cb_calls), 1)
            cat_dlg.destroy()

            # 3. MobileExplorerBatchMixin: copy_btn başlığı '🚀 Toplu Yedek' olur ve özet penceresi açılır
            class _DummyMain(ctk.CTkToplevel, MobileExplorerBatchMixin):
                def __init__(self):
                    super().__init__(root)
                    self.withdraw()
                    self.copy_btn = ctk.CTkButton(self, text="🚀 Yedekle")
                    self.status_texts = []

                def set_status_text(self, txt):
                    self.status_texts.append(txt)

            dummy = _DummyMain()
            dummy._apply_batch_analysis_ui_state(batch_sum)
            self.assertEqual(dummy.copy_btn.cget("text"), "🚀 Toplu Yedek")
            self.assertIsNotNone(getattr(dummy, "_last_batch_summary_dialog", None))
            dummy._last_batch_summary_dialog.destroy()
            dummy.destroy()
        finally:
            destroy_tk_root(root)

    def test_analysis_category_dialog_matches_parent_width_and_expands_name_column(self):
        """AnalysisCategoryDialog penceresinin ana pencere genişliğine eşitlendiğini ve dosya sütununun aynı artış kadar genişlediğini doğrular."""
        root = ctk.CTk()
        root.geometry("1260x700+40+40")
        root.update()
        try:
            scale = float(root._get_window_scaling() or 1.0)
            parent_phys_w = int(root.winfo_width())
            parent_logical_w = int(round(parent_phys_w / scale))
            expected_delta = max(0, int(round((parent_logical_w - 940) * scale)))
            dlg = AnalysisCategoryDialog(
                root,
                title="🟢 Yeni Dosyalar",
                items=[{"name": "a.py", "rel_path": "a.py", "size_bytes": 10, "size_str": "10 B", "action": "NEW", "profile_name": "Proje"}],
                category_key="NEW",
            )
            dlg.update()
            self.assertEqual(dlg._width_delta, expected_delta)
            self.assertAlmostEqual(int(dlg.winfo_width()), parent_phys_w, delta=4)
            self.assertAlmostEqual(int(dlg.winfo_x()), int(root.winfo_x()), delta=4)
            self.assertAlmostEqual(int(dlg.winfo_y()), int(root.winfo_y()), delta=4)
            self.assertGreaterEqual(int(dlg.tree.column("name", "width")), 220 + expected_delta)
            dlg.destroy()
        finally:
            destroy_tk_root(root)


class TestBatchBackupPhase3CopyFlow(unittest.TestCase):
    """Faz 3: CopyProgressDialog toplu modu, Batch Banner, beklemeli (Sonraki turuncu / açıklama / Bitti), otomatik (Kapat) ve 0-dosyalı atlama testleri."""

    @staticmethod
    def _make_batch_summary_for_copy(tmp_dir, wait_after_each):
        """İki kopyalanacak profil (P1, P3) ve bir güncel 0-dosyalı profil (P2) içeren toplu analiz özeti üretir."""
        src1 = os.path.join(tmp_dir, "src1")
        src3 = os.path.join(tmp_dir, "src3")
        dst1 = os.path.join(tmp_dir, "dst1")
        dst3 = os.path.join(tmp_dir, "dst3")
        os.makedirs(src1, exist_ok=True)
        os.makedirs(src3, exist_ok=True)
        with open(os.path.join(src1, "f1.txt"), "w", encoding="utf-8") as fh:
            fh.write("birinci dosya")
        with open(os.path.join(src1, "skip_me.txt"), "w", encoding="utf-8") as fh:
            fh.write("cikarilan dosya")
        with open(os.path.join(src3, "f3.txt"), "w", encoding="utf-8") as fh:
            fh.write("ucuncu dosya")

        drive = os.path.splitdrive(os.path.abspath(tmp_dir))[0] or "C:"
        dev = {"type": "DISK", "name": f"Disk ({drive})", "path": f"{drive}\\"}
        t1_ok = {
            "name": "f1.txt", "action": "NEW", "size_bytes": 13, "size_str": "13 B",
            "source_type": "DISK", "source_folder_parts": [src1], "dest_folder": dst1,
            "rule_target_dir": dst1, "rel_path": "f1.txt", "profile_name": "Prof_1", "selected": True,
        }
        t1_unchecked = {
            "name": "skip_me.txt", "action": "NEW", "size_bytes": 15, "size_str": "15 B",
            "source_type": "DISK", "source_folder_parts": [src1], "dest_folder": dst1,
            "rule_target_dir": dst1, "rel_path": "skip_me.txt", "profile_name": "Prof_1", "selected": False,
        }
        t3_ok = {
            "name": "f3.txt", "action": "NEW", "size_bytes": 12, "size_str": "12 B",
            "source_type": "DISK", "source_folder_parts": [src3], "dest_folder": dst3,
            "rule_target_dir": dst3, "rel_path": "f3.txt", "profile_name": "Prof_3", "selected": True,
        }
        s1 = BackupAnalyzer.create_empty_summary()
        s1.update({"new_count": 2, "new_bytes": 28, "total_copy_count": 2, "total_copy_bytes": 28, "tasks": [t1_ok, t1_unchecked], "target_dirs": [dst1]})
        s2 = BackupAnalyzer.create_empty_summary()
        s2.update({"skipped_count": 3, "skipped_bytes": 300})
        s3 = BackupAnalyzer.create_empty_summary()
        s3.update({"new_count": 1, "new_bytes": 12, "total_copy_count": 1, "total_copy_bytes": 12, "tasks": [t3_ok], "target_dirs": [dst3]})

        batch_sum = BackupAnalyzer.create_empty_summary()
        batch_sum["is_batch"] = True
        batch_sum["batch_wait_after_each"] = wait_after_each
        batch_sum["tasks"] = [t1_ok, t1_unchecked, t3_ok]
        batch_sum["total_copy_count"] = 3
        batch_sum["total_copy_bytes"] = 40
        batch_sum["batch_profiles"] = [
            {"profile_name": "Prof_1", "device": dev, "profile_options": {}, "summary": s1, "status": STATUS_ANALYZED, "error": ""},
            {"profile_name": "Prof_2_Guncel", "device": dev, "profile_options": {}, "summary": s2, "status": STATUS_UP_TO_DATE, "error": ""},
            {"profile_name": "Prof_3", "device": dev, "profile_options": {}, "summary": s3, "status": STATUS_ANALYZED, "error": ""},
        ]
        return batch_sum, dst1, dst3

    def test_batch_copy_wait_mode_orange_next_notes_isolation_and_done_button(self):
        """Beklemeli modda 0-dosyalı profilin atlandığını, ara profilde turuncu '⏭️ Sonraki' çıkıp açıklama yazılabildiğini, son profilde '✅ Bitti' olduğunu doğrular."""
        import types

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "batch_wait.db"))
            batch_sum, _dst1, _dst3 = self._make_batch_summary_for_copy(tmp_dir, wait_after_each=True)
            queue_pkg = prepare_batch_copy_queue(batch_sum)
            self.assertEqual([j.profile_name for j in queue_pkg["jobs"]], ["Prof_1", "Prof_3"])
            self.assertEqual(queue_pkg["jobs"][0].total_copy_count, 1)  # skip_me.txt çıkarılmış!

            completed_cb = []

            def _fake_copy_run(**kw):
                for t in kw["tasks"]:
                    kw["row_cb"](t, True, "")
                return types.SimpleNamespace(status="COMPLETED", error_message="")

            root = ctk.CTk()
            root.withdraw()
            try:
                class _SyncThread:
                    def __init__(self, target, daemon=True):
                        self._target = target
                    def start(self):
                        self._target()

                root.on_backup_completed_callback = lambda c, b: completed_cb.append((c, b))
                with patch("ib_ui.dialogs.ib_copy_dialog.BackupCopyEngine.run", side_effect=_fake_copy_run), \
                     patch("ib_ui.dialogs.ib_copy_dialog.Thread", _SyncThread):
                    first_job = queue_pkg["jobs"][0]
                    dlg = CopyProgressDialog(
                        parent=root, db=db, current_device=first_job.device, analysis_summary=first_job.summary,
                        session_type="PROFILE", profile_name=first_job.profile_name,
                        profile_options=first_job.profile_options, batch_config=queue_pkg,
                    )
                    dlg.update()

                    # 1. profil bitti -> turuncu '⏭️ Sonraki' aktif, banner '1 / 2: Prof_1' gösteriyor, 2. profil henüz başlamadı
                    self.assertTrue(dlg._batch_waiting_next)
                    self.assertEqual(dlg.close_btn.cget("text"), "⏭️ Sonraki")
                    self.assertEqual(str(dlg.close_btn.cget("fg_color")).lower(), BATCH_NEXT_BTN_FG.lower())
                    self.assertEqual(dlg.close_btn.cget("state"), "normal")
                    self.assertIn("Prof_1", dlg.batch_profile_label.cget("text"))
                    self.assertIn("1 Güncel", dlg.batch_counts_label.cget("text"))
                    sid1 = dlg.session_id
                    self.assertIsNotNone(sid1)

                    # Açıklama düğmesi 1. profilin session_id'sine bağlı
                    with patch("ib_ui.dialogs.ib_copy_dialog.open_session_notes_editor") as m_notes:
                        dlg.open_session_notes_dialog()
                    self.assertEqual(m_notes.call_args.args[2], sid1)
                    self.assertEqual(m_notes.call_args.kwargs.get("profile_name"), "Prof_1")

                    # '⏭️ Sonraki' tıkla -> Prof_3 başlar ve biter -> '✅ Bitti' olur
                    dlg._on_batch_primary_action()
                    dlg.update()
                    self.assertTrue(dlg._batch_all_done)
                    self.assertEqual(dlg.profile_name, "Prof_3")
                    self.assertNotEqual(dlg.session_id, sid1)
                    self.assertEqual(dlg.close_btn.cget("text"), "✅ Bitti")
                    self.assertEqual(str(dlg.close_btn.cget("fg_color")).lower(), BATCH_DONE_BTN_FG.lower())
                    self.assertEqual(completed_cb, [(2, 25)])

                    # '✅ Bitti' tıkla -> pencere kapanır
                    dlg._on_batch_primary_action()
                    self.assertFalse(dlg.winfo_exists())

                # DB'de sadece 2 oturum açılmış olmalı (Prof_2_Guncel için boş oturum açılmamalı!)
                with db.get_connection() as conn:
                    prof_names = [r["profile_name"] for r in conn.execute("SELECT profile_name FROM backup_sessions ORDER BY id").fetchall()]
                self.assertEqual(prof_names, ["Prof_1", "Prof_3"])
            finally:
                destroy_tk_root(root)

    def test_batch_copy_auto_mode_advances_automatically_and_ends_with_kapat(self):
        """Otomatik modda (wait_after_each=False) profillerin beklemeden sırayla tamamlanıp sonunda 'Kapat' tuşunda beklediğini doğrular."""
        import types

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "batch_auto.db"))
            batch_sum, _dst1, _dst3 = self._make_batch_summary_for_copy(tmp_dir, wait_after_each=False)
            queue_pkg = prepare_batch_copy_queue(batch_sum)
            queue_pkg["auto_delay_ms"] = 0

            def _fake_copy_run(**kw):
                for t in kw["tasks"]:
                    kw["row_cb"](t, True, "")
                return types.SimpleNamespace(status="COMPLETED", error_message="")

            root = ctk.CTk()
            root.withdraw()
            try:
                class _SyncThread:
                    def __init__(self, target, daemon=True):
                        self._target = target
                    def start(self):
                        self._target()

                with patch("ib_ui.dialogs.ib_copy_dialog.BackupCopyEngine.run", side_effect=_fake_copy_run), \
                     patch("ib_ui.dialogs.ib_copy_dialog.Thread", _SyncThread):
                    first_job = queue_pkg["jobs"][0]
                    dlg = CopyProgressDialog(
                        parent=root, db=db, current_device=first_job.device, analysis_summary=first_job.summary,
                        session_type="PROFILE", profile_name=first_job.profile_name,
                        profile_options=first_job.profile_options, batch_config=queue_pkg,
                    )
                    dlg.update()

                    # Her iki profil otomatik tamamlanmalı, pencere açık kalıp 'Kapat' tuşunu beklemeli
                    self.assertTrue(dlg.winfo_exists())
                    self.assertTrue(dlg._batch_all_done)
                    self.assertEqual(len(dlg._batch_results), 2)
                    self.assertEqual([r.profile_name for r in dlg._batch_results], ["Prof_1", "Prof_3"])
                    self.assertEqual(dlg.close_btn.cget("text"), "Kapat")
                    self.assertEqual(dlg.close_btn.cget("state"), "normal")
                    dlg._on_batch_primary_action()
                    self.assertFalse(dlg.winfo_exists())
            finally:
                destroy_tk_root(root)

    def test_batch_fault_isolation_abort_all_bg_op_guard_and_summary_dialog(self):
        """Faz 4: İlk profil hata verince kuyruğun sürdüğünü, _active_bg_ops korumasını, tümünü iptali ve Toplu Özet tablosunu doğrular."""
        import types

        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "batch_f4.db"))
            batch_sum, _dst1, _dst3 = self._make_batch_summary_for_copy(tmp_dir, wait_after_each=False)
            queue_pkg = prepare_batch_copy_queue(batch_sum)
            queue_pkg["auto_delay_ms"] = 0

            def _fail_first_then_ok(**kw):
                if kw["profile_name"] == "Prof_1":
                    return types.SimpleNamespace(status="FAILED", error_message="Disk hatasi")
                for t in kw["tasks"]:
                    kw["row_cb"](t, True, "")
                return types.SimpleNamespace(status="COMPLETED", error_message="")

            root = ctk.CTk()
            root.withdraw()
            root._active_bg_ops = 0
            root.set_status_text = lambda _t: None
            try:
                class _SyncThread:
                    def __init__(self, target, daemon=True):
                        self._target = target
                    def start(self):
                        self._target()

                with patch("ib_ui.dialogs.ib_copy_dialog.BackupCopyEngine.run", side_effect=_fail_first_then_ok), \
                     patch("ib_ui.dialogs.ib_copy_dialog.Thread", _SyncThread):
                    j0 = queue_pkg["jobs"][0]
                    dlg = CopyProgressDialog(
                        parent=root, db=db, current_device=j0.device, analysis_summary=j0.summary,
                        session_type="PROFILE", profile_name=j0.profile_name,
                        profile_options=j0.profile_options, batch_config=queue_pkg,
                    )
                    dlg.update()
                    self.assertTrue(dlg._batch_all_done)
                    self.assertEqual(root._active_bg_ops, 0)
                    st_by_name = {r.profile_name: r.status for r in dlg.get_all_batch_summary_results()}
                    self.assertEqual(st_by_name["Prof_1"], STATUS_FAILED)
                    self.assertEqual(st_by_name["Prof_2_Guncel"], STATUS_UP_TO_DATE)
                    self.assertEqual(st_by_name["Prof_3"], "COMPLETED")

                    # Toplu Özet penceresi 3 profil + 1 TOPLAM satırı içermeli
                    sum_dlg = dlg.open_batch_copy_summary_dialog()
                    sum_dlg.update()
                    rows = [sum_dlg.tree.item(rid, "values") for rid in sum_dlg.tree.get_children()]
                    self.assertEqual(len(rows), 4)
                    self.assertEqual(rows[-1][0], "TOPLAM")
                    sum_dlg.destroy()
                    dlg.destroy()

                # Tüm kuyruğu iptal (Hayır -> _batch_abort_all=True) kalan profili CANCELLED işaretler
                queue_pkg2 = prepare_batch_copy_queue(batch_sum)
                queue_pkg2["wait_after_each"] = True
                with patch("ib_ui.dialogs.ib_copy_dialog.BackupCopyEngine.run", side_effect=lambda **kw: types.SimpleNamespace(status="CANCELLED", error_message="")), \
                     patch("ib_ui.dialogs.ib_copy_dialog.Thread", _SyncThread), \
                     patch("ib_ui.dialogs.ib_copy_batch_mixin.messagebox.askyesnocancel", return_value=False):
                    j0 = queue_pkg2["jobs"][0]
                    dlg2 = CopyProgressDialog(
                        parent=root, db=db, current_device=j0.device, analysis_summary=j0.summary,
                        session_type="PROFILE", profile_name=j0.profile_name,
                        profile_options=j0.profile_options, batch_config=queue_pkg2,
                    )
                    dlg2.is_finished = False
                    dlg2._batch_results.clear()
                    dlg2._batch_all_done = False
                    dlg2.request_cancel()
                    self.assertTrue(dlg2._batch_abort_all)
                    dlg2._handle_batch_profile_finished("CANCELLED")
                    self.assertTrue(dlg2._batch_all_done)
                    self.assertEqual([r.status for r in dlg2._batch_results], [STATUS_CANCELLED, STATUS_CANCELLED])
                    dlg2.destroy()
                    self.assertEqual(root._active_bg_ops, 0)
            finally:
                destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
