"""Kural adı (rule_name), Kuralı Test Et doğrulaması ve kural bazlı Toplu Analiz izole regresyon testleri."""

import json
import os
import sqlite3
import tempfile
import types
import unittest
from unittest.mock import patch
import customtkinter as ctk

from ib_core.ib_batch_engine import (
    STATUS_READY,
    evaluate_profile_readiness,
    load_batch_preferences,
    prepare_batch_copy_queue,
    run_batch_analysis,
    save_batch_preferences,
)
from ib_db.ib_database import BackupDatabase
from ib_tests.ib_test_helpers import destroy_tk_root
from ib_ui.dialogs.ib_batch_backup_dialog import BatchBackupDialog
from ib_ui.dialogs.ib_batch_summary_dialog import BatchAnalysisSummaryDialog
from ib_ui.dialogs.ib_profile_dialog import ProfileDialog
from ib_ui.dialogs.ib_profile_validators import ProfileValidationMixin
from ib_ui.explorer.ib_batch_actions_mixin import MobileExplorerBatchMixin


class _LocalFakeShell:
    """Yalnızca geçici test dizinindeki yerel klasörleri çözümleyen izole sahte Shell."""

    def __init__(self, allowed_root):
        """Sahte Shell'i geçici kök dizinle sınırlar."""
        self.allowed_root = os.path.normcase(os.path.abspath(allowed_root))

    def Namespace(self, target):
        """Yalnızca izinli geçici klasörler için yerel klasör nesnesi döndürür."""
        if isinstance(target, int):
            return None
        norm = os.path.normpath(str(target))
        if not os.path.normcase(norm).startswith(self.allowed_root):
            return None
        if os.path.isdir(norm):
            return types.SimpleNamespace(Self=types.SimpleNamespace(Path=norm, Name=os.path.basename(norm)))
        return None


class TestRuleNameAndBatchRuleSelection(unittest.TestCase):
    """Kural adı şema geçişi, zorunluluk/benzersizlik, Kuralı Test Et pasif/aktif ve kural bazlı toplu analiz testleri."""

    def test_schema_v4_to_v5_backfills_unique_rule_names(self):
        """v4 veritabanında rule_name sütunu yokken v5 geçişinin kaynak klasör son adından benzersiz isim ürettiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db_path = os.path.join(tmp_dir, "legacy_v4.db")
            conn = sqlite3.connect(db_path)
            conn.executescript("""
                CREATE TABLE backup_profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_name TEXT UNIQUE NOT NULL,
                    device_name TEXT DEFAULT '',
                    device_type TEXT DEFAULT 'MTP',
                    options_json TEXT DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE profile_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id INTEGER NOT NULL,
                    source_path_json TEXT NOT NULL,
                    source_display TEXT NOT NULL,
                    target_dir TEXT NOT NULL,
                    include_mask TEXT DEFAULT '*.*',
                    exclude_mask TEXT DEFAULT '',
                    include_subfolders INTEGER DEFAULT 1,
                    is_active INTEGER DEFAULT 1,
                    sort_order INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                INSERT INTO backup_profiles (id, profile_name, device_name, device_type, created_at, updated_at)
                VALUES (1, 'Telefon', 'Galaxy', 'MTP', '2026-01-01T00:00:00', '2026-01-01T00:00:00');
                INSERT INTO profile_rules (profile_id, source_path_json, source_display, target_dir, sort_order, created_at)
                VALUES
                    (1, '["Dahili", "DCIM", "Camera"]', 'Dahili\\DCIM\\Camera', 'D:\\Y1', 0, '2026-01-01T00:00:00'),
                    (1, '["SD", "DCIM", "Camera"]', 'SD\\DCIM\\Camera', 'D:\\Y2', 1, '2026-01-01T00:00:00'),
                    (1, '["C:\\\\Belgelerim"]', 'C:\\Belgelerim', 'D:\\Y3', 2, '2026-01-01T00:00:00');
                PRAGMA user_version = 4;
            """)
            conn.commit()
            conn.close()

            db = BackupDatabase(db_path=db_path)
            self.assertGreaterEqual(db.SCHEMA_VERSION, 5)
            prof = db.get_profile_by_name("Telefon")
            self.assertIsNotNone(prof)
            self.assertEqual([r["rule_name"] for r in prof["rules"]], ["Camera", "Camera (2)", "Belgelerim"])

    def test_save_profile_enforces_unique_rule_names_json_roundtrip_and_rename_sync(self):
        """Aynı profilde yinelenen kural adının engellendiğini, JSON dışa/içe aktarımın ve profil ad değişikliğinin kural seçimini koruduğunu doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "rules.db"))
            dup_rules = [
                {"rule_name": "Belgeler", "source_path": ["C:", "A"], "source_display": "C:\\A", "target_dir": "D:\\A"},
                {"rule_name": "belgeler", "source_path": ["C:", "B"], "source_display": "C:\\B", "target_dir": "D:\\B"},
            ]
            with self.assertRaises(ValueError):
                db.save_profile("CakisanProf", dup_rules)

            valid_rules = [
                {"rule_name": "Foto", "source_path": ["C:", "Foto"], "source_display": "C:\\Foto", "target_dir": "D:\\Foto"},
                {"rule_name": "Video", "source_path": ["C:", "Video"], "source_display": "C:\\Video", "target_dir": "D:\\Video"},
            ]
            db.save_profile("EskiP", valid_rules, device_name="C:", device_type="DISK")
            save_batch_preferences(db, ["EskiP"], ["EskiP"], wait_after_each=False, selected_rules_by_profile={"EskiP": ["Foto"]})

            # Profil adı değişince selected_rules içindeki profil anahtarı da güncellenmeli
            db.save_profile("YeniP", valid_rules, original_name="EskiP", device_name="C:", device_type="DISK")
            prefs = load_batch_preferences(db, db.get_all_profiles())
            self.assertEqual(prefs["selected_rules_by_profile"].get("YeniP"), ["Foto"])

            # JSON export / import rule_name alanını korumalı
            json_path = os.path.join(tmp_dir, "out.json")
            db.export_profiles_to_json(json_path)
            db2 = BackupDatabase(db_path=os.path.join(tmp_dir, "rules2.db"))
            db2.import_profiles_from_json(json_path)
            imported = db2.get_profile_by_name("YeniP")
            self.assertEqual([r["rule_name"] for r in imported["rules"]], ["Foto", "Video"])

    def test_rule_test_button_validation_logic(self):
        """Kaynak ve hedef klasör geçerliliğine göre Kuralı Test Et uygunluğunun doğru hesaplandığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            src_dir = os.path.join(tmp_dir, "Kaynak")
            os.makedirs(src_dir, exist_ok=True)
            new_target = os.path.join(tmp_dir, "HenuzOlusmamisHedef")

            # Boş kaynak veya boş hedef -> False
            self.assertFalse(ProfileValidationMixin._evaluate_rule_test_readiness("", new_target, dev_type="DISK"))
            self.assertFalse(ProfileValidationMixin._evaluate_rule_test_readiness(src_dir, "", dev_type="DISK"))
            # Olmayan yerel kaynak -> False
            self.assertFalse(ProfileValidationMixin._evaluate_rule_test_readiness(os.path.join(tmp_dir, "Yok"), new_target, dev_type="DISK"))
            # Var olan yerel kaynak + çevrimiçi sürücüde henüz oluşmamış hedef -> True
            self.assertTrue(ProfileValidationMixin._evaluate_rule_test_readiness(src_dir, new_target, dev_type="DISK"))
            # Döngüsel yol -> False
            self.assertFalse(ProfileValidationMixin._evaluate_rule_test_readiness(src_dir, os.path.join(src_dir, "Alt"), dev_type="DISK"))
            # Geçersiz maske -> False
            self.assertFalse(ProfileValidationMixin._evaluate_rule_test_readiness(src_dir, new_target, dev_type="DISK", inc_mask="bad<mask"))
            # Çevrimdışı sürücüdeki hedef -> False
            real_isdir = os.path.isdir
            with patch("os.path.isdir", side_effect=lambda p: False if str(p).upper().startswith("Q:") else real_isdir(p)):
                self.assertFalse(ProfileValidationMixin._evaluate_rule_test_readiness(src_dir, "Q:\\Yedek", dev_type="DISK"))
            # MTP kaynak dolu ve geçerli + çevrimiçi hedef -> True; geçersiz karakterli MTP -> False
            self.assertTrue(ProfileValidationMixin._evaluate_rule_test_readiness("Dahili depolama\\DCIM\\Camera", new_target, dev_type="MTP"))
            self.assertFalse(ProfileValidationMixin._evaluate_rule_test_readiness("DCIM\\Bad?Name", new_target, dev_type="MTP"))

    def test_profile_dialog_requires_rule_name_and_auto_suggests(self):
        """ProfileDialog'da Kuralı Test Et'in boşken pasif başladığını, Kural Adı boşsa/tekrarlıysa uyarı verildiğini ve otomatik öneri yapıldığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "dlg.db"))
            src_a = os.path.join(tmp_dir, "Belgelerim")
            tgt_a = os.path.join(tmp_dir, "Hedef_A")
            os.makedirs(src_a, exist_ok=True)
            os.makedirs(tgt_a, exist_ok=True)

            root = ctk.CTk()
            root.withdraw()
            root.device_list = [{"type": "DISK", "name": "Yerel Disk (C:)", "path": "C:\\"}]
            try:
                dlg = ProfileDialog(root, db, existing_profile=None)
                dlg.update()

                # Başlangıçta kutular boş -> Kuralı Test Et pasif
                self.assertEqual(dlg.test_rule_btn.cget("state"), "disabled")

                # Kaynak seçildiğinde Kural Adı otomatik önerilmeli
                dlg.set_source_path_parts([src_a])
                self.assertEqual(dlg.rule_name_entry.get().strip(), "Belgelerim")

                # Kural adı silinip eklemeye çalışılırsa uyarı verip None dönmeli
                dlg.rule_name_entry.delete(0, "end")
                dlg.target_entry.insert(0, tgt_a)
                with patch("ib_ui.dialogs.ib_profile_dialog.messagebox.showwarning") as mock_warn:
                    self.assertIsNone(dlg.read_rule_from_inputs(require_name=True))
                    mock_warn.assert_called_once()
                    # require_name=False (test için) yine de kuralı okuyabilmeli
                    self.assertIsNotNone(dlg.read_rule_from_inputs(require_name=False))

                # Kuralı geçerli isimle ekle, aynı isimle 2. kuralı eklemeye çalışınca reddedilmeli
                dlg.rule_name_entry.insert(0, "Ana Belgeler")
                dlg.add_rule_to_list()
                self.assertEqual(len(dlg.rules), 1)
                first_row = dlg.rules_tree.item(dlg.rules_tree.get_children()[0], "values")
                self.assertEqual(first_row[0], "Ana Belgeler")

                dlg.rule_name_entry.insert(0, "ana belgeler")
                dlg.source_entry.insert(0, src_a)
                dlg.target_entry.insert(0, tgt_a)
                with patch("ib_ui.dialogs.ib_profile_dialog.messagebox.showwarning") as mock_warn2:
                    self.assertIsNone(dlg.read_rule_from_inputs(require_name=True))
                    mock_warn2.assert_called_once()
            finally:
                destroy_tk_root(root)

    def test_partial_online_profile_and_rule_level_batch_analysis_and_copy_queue(self):
        """Toplu Analizde kural bazlı seçim, üç durumlu profil ikonu, pasif/offline kural kilidi ve sadece seçili kuralların analiz+yedeklenmesini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "batch_rules.db"))
            src_a = os.path.join(tmp_dir, "SrcA")
            src_b = os.path.join(tmp_dir, "SrcB")
            tgt_a = os.path.join(tmp_dir, "TgtA")
            tgt_b = os.path.join(tmp_dir, "TgtB")
            for d in (src_a, src_b, tgt_a, tgt_b):
                os.makedirs(d, exist_ok=True)
            with open(os.path.join(src_a, "dosya_a.txt"), "w", encoding="utf-8") as fh:
                fh.write("AAA")
            with open(os.path.join(src_b, "dosya_b.txt"), "w", encoding="utf-8") as fh:
                fh.write("BBBB")

            drive_letter = os.path.splitdrive(tmp_dir)[0].upper() or "C:"
            devices = [{"type": "DISK", "name": f"Yerel Disk ({drive_letter})", "path": drive_letter + "\\"}]
            rules = [
                {"rule_name": "Kural_A", "source_path": [src_a], "source_display": src_a, "target_dir": tgt_a, "is_active": True},
                {"rule_name": "Kural_B", "source_path": [src_b], "source_display": src_b, "target_dir": tgt_b, "is_active": True},
                {"rule_name": "Pasif_Kural", "source_path": [src_a], "source_display": src_a, "target_dir": tgt_a, "is_active": False},
                {"rule_name": "Offline_Kural", "source_path": [src_a], "source_display": src_a, "target_dir": "Z:\\TakiliDegil", "is_active": True},
            ]
            db.save_profile("KarmaProf", rules, device_name=f"Yerel Disk ({drive_letter})", device_type="DISK")
            profiles = db.get_all_profiles()
            drive_check = lambda p: not str(p).upper().startswith("Z:")

            # Kısmi hazır denetimi: 3 aktif kuraldan 2'si hazır, 1'i offline -> profil seçilebilir (ready=True)
            readiness = evaluate_profile_readiness(profiles[0], devices, drive_check_fn=drive_check)
            self.assertTrue(readiness.ready)
            self.assertEqual(readiness.status_code, STATUS_READY)
            self.assertEqual(readiness.ready_rules_count, 2)
            rr_by_name = {rr.rule_name: rr for rr in readiness.rule_readiness}
            self.assertTrue(rr_by_name["Kural_A"].ready)
            self.assertTrue(rr_by_name["Kural_B"].ready)
            self.assertFalse(rr_by_name["Pasif_Kural"].ready)
            self.assertEqual(rr_by_name["Pasif_Kural"].status_code, "INACTIVE")
            self.assertFalse(rr_by_name["Offline_Kural"].ready)
            self.assertEqual(rr_by_name["Offline_Kural"].status_code, "TARGET_OFFLINE")

            started = {}
            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = BatchBackupDialog(
                    root, db, profiles, devices,
                    on_start_callback=lambda profs, wait: started.update(profs=profs, wait=wait),
                    drive_check_fn=drive_check,
                )
                dlg.update()

                # Profil başlangıçta açık (expanded) ve 4 alt kural satırına sahip olmalı
                self.assertEqual(tuple(dlg.tree["columns"]), ("device", "target", "rules", "status"))
                prof_rid = dlg._prof_rid_map["KarmaProf"]
                self.assertTrue(bool(dlg.tree.item(prof_rid, "open")))
                self.assertEqual(len(dlg.tree.get_children(prof_rid)), 4)

                # Hedef sütunu profilde hedef cihazları, kural satırında kaynak ve hedef yolunu ayrı göstermeli
                prof_vals = dlg.tree.item(prof_rid, "values")
                self.assertIn(drive_letter, prof_vals[1])
                self.assertIn("Z:", prof_vals[1])
                first_child_vals = dlg.tree.item(dlg.tree.get_children(prof_rid)[0], "values")
                self.assertEqual(os.path.normcase(first_child_vals[0]), os.path.normcase(src_a))
                self.assertEqual(os.path.normcase(first_child_vals[1]), os.path.normcase(tgt_a))

                # Pasif ve offline kurallar işaretlenememeli
                self.assertFalse(dlg.toggle_rule_check("KarmaProf", "Pasif_Kural"))
                self.assertFalse(dlg.toggle_rule_check("KarmaProf", "Offline_Kural"))

                # Sadece Kural_A seçildiğinde üst profil 'chk_partial' durumuna geçmeli ve kural sayacı (sütun 2) güncellenmeli
                self.assertTrue(dlg.toggle_rule_check("KarmaProf", "Kural_A"))
                self.assertEqual(dlg.tree.item(prof_rid, "values")[2], "1 / 4")
                any_chk, icon_key, sel_cnt, ready_cnt = dlg._compute_profile_visual_state("KarmaProf")
                self.assertTrue(any_chk)
                self.assertEqual(icon_key, "chk_partial")
                self.assertEqual((sel_cnt, ready_cnt), (1, 2))

                # Başla -> callback yalnızca Kural_A kuralını içeren profili almalı ve DB'ye kaydetmeli
                dlg.on_start_clicked()
                self.assertEqual(len(started["profs"]), 1)
                self.assertEqual([r["rule_name"] for r in started["profs"][0]["rules"]], ["Kural_A"])

                reloaded_prefs = load_batch_preferences(db, profiles)
                self.assertEqual(reloaded_prefs["selected_rules_by_profile"].get("KarmaProf"), ["Kural_A"])
            finally:
                destroy_tk_root(root)

            # Gerçek BackupAnalyzer ile toplu analiz + kopyalama kuyruğu: sadece dosya_a.txt işlenmeli!
            batch_sum = run_batch_analysis(
                shell=_LocalFakeShell(tmp_dir),
                profiles=started["profs"],
                device_list=devices,
                drive_check_fn=drive_check,
            )
            task_names = [t["name"] for t in batch_sum["tasks"]]
            self.assertEqual(task_names, ["dosya_a.txt"])
            self.assertEqual(batch_sum["tasks"][0].get("rule_name"), "Kural_A")

            queue_pkg = prepare_batch_copy_queue(batch_sum)
            self.assertEqual(len(queue_pkg["jobs"]), 1)
            self.assertEqual([t["name"] for t in queue_pkg["jobs"][0].tasks], ["dosya_a.txt"])

    def test_batch_dialog_ignores_stale_4col_widths_and_saves_5_columns(self):
        """Eski 4 sütunlu genişlik kaydının yoksayılıp 5 sütunun tamamının veritabanına kaydedilip geri yüklendiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "col_widths.db"))
            # Eski 4 sütunlu kayıt (target yok)
            db.set_setting(
                "batch_profile_col_widths",
                json.dumps({"#0": 310, "device": 420, "rules": 190, "status": 110}),
            )
            devices = [{"type": "DISK", "name": "Yerel Disk (C:)", "path": "C:\\"}]
            profiles = [{
                "name": "P1", "device_type": "DISK", "device_name": "Yerel Disk (C:)", "options": {},
                "rules": [{"rule_name": "K1", "source_display": "C:\\A", "target_dir": "D:\\A", "is_active": True}],
            }]

            root = ctk.CTk()
            root.withdraw()
            try:
                dlg = BatchBackupDialog(root, db, profiles, devices, drive_check_fn=lambda _p: True)
                dlg.update()
                # Eski 4 sütunlu kayıt uygulanmamış olmalı (rules 190 yerine 75)
                self.assertEqual(int(dlg.tree.column("rules", "width")), 75)
                self.assertFalse(bool(dlg.tree.column("rules", "stretch")))

                # 5 sütun genişliğini özelleştirip yerleşim sonrası kaydetmeyi tetikle
                dlg.tree.column("device", width=265)
                dlg.tree.column("target", width=255)
                dlg.update()
                dlg.tree.event_generate("<ButtonRelease-1>")
                dlg.update()

                saved = json.loads(db.get_setting("batch_profile_col_widths", "{}"))
                self.assertEqual(set(saved.keys()), {"#0", "device", "target", "rules", "status"})
                self.assertEqual(saved["rules"], 75)
                dlg.destroy()

                # İkinci açılışta 5 sütunlu kayıt geri yüklenmeli
                dlg2 = BatchBackupDialog(root, db, profiles, devices, drive_check_fn=lambda _p: True)
                dlg2.update()
                self.assertEqual(int(dlg2.tree.column("device", "width")), saved["device"])
                self.assertEqual(int(dlg2.tree.column("target", "width")), saved["target"])
                self.assertEqual(int(dlg2.tree.column("rules", "width")), 75)
                dlg2.destroy()
            finally:
                destroy_tk_root(root)

    def test_batch_summary_dialog_shows_rule_level_breakdown_under_profiles(self):
        """Toplu Analiz Sonuç Özeti penceresinde her profilin altında analiz edilen kuralların ayrı ayrı istatistiklerle gösterildiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            src_a = os.path.join(tmp_dir, "SrcA")
            src_b = os.path.join(tmp_dir, "SrcB")
            src_c = os.path.join(tmp_dir, "SrcC")
            tgt_a = os.path.join(tmp_dir, "TgtA")
            tgt_b = os.path.join(tmp_dir, "TgtB")
            tgt_c = os.path.join(tmp_dir, "TgtC")
            for d in (src_a, src_b, src_c, tgt_a, tgt_b, tgt_c):
                os.makedirs(d, exist_ok=True)
            os.makedirs(os.path.join(src_b, "cache"), exist_ok=True)

            # Kural_A: 1 yeni dosya
            with open(os.path.join(src_a, "yeni.txt"), "w", encoding="utf-8") as fh:
                fh.write("12345")
            # Kural_B: 1 atlanan dosya + 1 hariç tutulan klasör
            same_src = os.path.join(src_b, "ayni.txt")
            same_tgt = os.path.join(tgt_b, "ayni.txt")
            with open(same_src, "w", encoding="utf-8") as fh:
                fh.write("ABCD")
            with open(same_tgt, "w", encoding="utf-8") as fh:
                fh.write("ABCD")
            st = os.stat(same_src)
            os.utime(same_tgt, (st.st_atime, st.st_mtime))
            with open(os.path.join(src_b, "cache", "tmp.dat"), "w", encoding="utf-8") as fh:
                fh.write("ignore")
            # Kural_C: tamamen boş klasör (0 dosya -> yine de özet altında Güncel olarak görünmeli)

            drive_letter = os.path.splitdrive(tmp_dir)[0].upper() or "C:"
            devices = [{"type": "DISK", "name": f"Yerel Disk ({drive_letter})", "path": drive_letter + "\\"}]
            profiles = [{
                "name": "Genel",
                "device_type": "DISK",
                "device_name": f"Yerel Disk ({drive_letter})",
                "options": {},
                "rules": [
                    {"rule_name": "Kural_A", "source_path": [src_a], "source_display": src_a, "target_dir": tgt_a, "is_active": True},
                    {"rule_name": "Kural_B", "source_path": [src_b], "source_display": src_b, "target_dir": tgt_b, "exclude_mask": "cache\\*", "is_active": True},
                    {"rule_name": "Kural_C", "source_path": [src_c], "source_display": src_c, "target_dir": tgt_c, "is_active": True},
                ],
            }]

            batch_sum = run_batch_analysis(
                shell=_LocalFakeShell(tmp_dir),
                profiles=profiles,
                device_list=devices,
                drive_check_fn=lambda _p: True,
            )
            self.assertEqual(batch_sum["batch_profiles"][0]["analyzed_rules"], ["Kural_A", "Kural_B", "Kural_C"])

            root = ctk.CTk()
            root.withdraw()
            try:
                sum_dlg = BatchAnalysisSummaryDialog(root, batch_sum)
                sum_dlg.update()
                top_ids = sum_dlg.tree.get_children()
                self.assertEqual(len(top_ids), 2)  # 1 profil + TOPLAM
                prof_rid = top_ids[0]
                self.assertEqual(sum_dlg.tree.item(prof_rid, "text"), "Genel")
                self.assertTrue(bool(sum_dlg.tree.item(prof_rid, "open")))

                child_ids = sum_dlg.tree.get_children(prof_rid)
                self.assertEqual(len(child_ids), 3)
                child_by_label = {
                    sum_dlg.tree.item(cid, "text"): sum_dlg.tree.item(cid, "values")
                    for cid in child_ids
                }
                # Kural_A: Yeni=1, Atlanan=0, Filtrelenen=0
                self.assertEqual(child_by_label["🏷️ Kural_A"][1], "1")
                self.assertIn("Analiz Edildi", child_by_label["🏷️ Kural_A"][0])
                # Kural_B: Yeni=0, Atlanan=1, Filtrelenen=1 (cache klasörü)
                self.assertEqual(child_by_label["🏷️ Kural_B"][1], "0")
                self.assertEqual(child_by_label["🏷️ Kural_B"][3], "1")
                self.assertEqual(child_by_label["🏷️ Kural_B"][4], "1")
                self.assertIn("Güncel", child_by_label["🏷️ Kural_B"][0])
                # Kural_C: 0 dosya -> Güncel satırı olarak görünmeli
                self.assertEqual(child_by_label["🏷️ Kural_C"][1:6], ("0", "0", "0", "0", "0"))
                self.assertIn("Güncel", child_by_label["🏷️ Kural_C"][0])

                # TOPLAM satırı profil + kural sayısını göstermeli
                tot_vals = sum_dlg.tree.item(top_ids[1], "values")
                self.assertEqual(tot_vals[0], "1 Profil (3 Kural)")
                self.assertEqual(tot_vals[1], "1")

                # Daralt / Genişlet düğmesi çalışmalı
                sum_dlg.toggle_expand_all()
                self.assertFalse(bool(sum_dlg.tree.item(prof_rid, "open")))
                sum_dlg.toggle_expand_all()
                self.assertTrue(bool(sum_dlg.tree.item(prof_rid, "open")))
                sum_dlg.destroy()
            finally:
                destroy_tk_root(root)

    def test_analyze_context_menu_and_single_profile_rule_analysis_flow(self):
        """Manuel modda 'Kural Bazında Analiz Yap' seçeneğinin çıkmadığını, aktif profilde çıkıp toplu tercihleri bozmadan çalıştığını ve butonun '🚀 Yedekle' kaldığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            db = BackupDatabase(db_path=os.path.join(tmp_dir, "single_rule_mode.db"))
            devices = [{"type": "DISK", "name": "Yerel Disk (C:)", "path": "C:\\"}]
            rules_p1 = [
                {"rule_name": "K1", "source_display": "C:\\S1", "target_dir": "D:\\T1", "is_active": True},
                {"rule_name": "K2", "source_display": "C:\\S2", "target_dir": "D:\\T2", "is_active": True},
            ]
            rules_p2 = [
                {"rule_name": "K3", "source_display": "C:\\S3", "target_dir": "D:\\T3", "is_active": True},
            ]
            db.save_profile("Prof1", rules_p1, device_name="Yerel Disk (C:)", device_type="DISK")
            db.save_profile("Prof2", rules_p2, device_name="Yerel Disk (C:)", device_type="DISK")
            save_batch_preferences(
                db, ["Prof1", "Prof2"], ["Prof2"], wait_after_each=True,
                selected_rules_by_profile={"Prof2": ["K3"]},
            )
            all_profs = db.get_all_profiles()
            prof1 = next(p for p in all_profs if p["name"] == "Prof1")

            captured_menus = []

            class _FakeMenu:
                def __init__(self, *args, **kwargs):
                    self.labels = []
                    captured_menus.append(self.labels)

                def add_command(self, label="", command=None):
                    self.labels.append(label)

                def add_separator(self):
                    self.labels.append("---")

                def tk_popup(self, _x, _y):
                    pass

                def grab_release(self):
                    pass

            root = ctk.CTk()
            root.withdraw()
            try:
                host = types.SimpleNamespace(
                    db=db,
                    device_list=devices,
                    is_analyzing=False,
                    last_analysis_summary=None,
                    _auto_open_batch_summary=False,
                    winfo_pointerx=lambda: 0,
                    winfo_pointery=lambda: 0,
                    get_active_profile_object=lambda: None,
                    open_rule_based_analysis_dialog=lambda: None,
                    open_batch_analysis_dialog=lambda: None,
                    open_batch_analysis_summary_dialog=lambda _s: None,
                    set_status_text=lambda _t: None,
                    copy_btn=ctk.CTkButton(root, text="🚀 Yedekle"),
                )

                # 1. Manuel modda (active_prof=None) "Kural Bazında Analiz Yap..." menüde olmamalı
                with patch("ib_ui.explorer.ib_batch_actions_mixin.Menu", _FakeMenu):
                    MobileExplorerBatchMixin.show_analyze_btn_context_menu(host)
                self.assertEqual(captured_menus[-1], ["📦 Toplu Analiz..."])

                # 2. Aktif profil seçiliyken "🎯 Kural Bazında Analiz Yap..." menüde olmalı
                host.get_active_profile_object = lambda: prof1
                with patch("ib_ui.explorer.ib_batch_actions_mixin.Menu", _FakeMenu):
                    MobileExplorerBatchMixin.show_analyze_btn_context_menu(host)
                self.assertIn("🎯 Kural Bazında Analiz Yap...", captured_menus[-1])
                self.assertIn("📦 Toplu Analiz...", captured_menus[-1])

                # 3. Single-profile dialog: tüm hazır kurallar işaretli başlamalı, wait_chk olmamalı, toplu tercihler korunmalı
                started = {}
                dlg = BatchBackupDialog(
                    root, db, [prof1], devices,
                    on_start_callback=lambda profs, wait: started.update(profs=profs, wait=wait),
                    drive_check_fn=lambda _p: True,
                    single_profile_mode=True,
                )
                dlg.update()
                self.assertIn("Kural Bazında Analiz", dlg.title())
                self.assertFalse(hasattr(dlg, "wait_chk"))
                self.assertEqual(dlg.get_selected_rules_by_profile(), {"Prof1": ["K1", "K2"]})

                # K2'nin işaretini kaldırıp başlat -> sadece K1 gitmeli, Toplu Analiz DB tercihi değişmemeli
                self.assertTrue(dlg.toggle_rule_check("Prof1", "K2"))
                dlg.on_start_clicked()
                self.assertEqual([r["rule_name"] for r in started["profs"][0]["rules"]], ["K1"])
                self.assertFalse(started["wait"])

                prefs_after = load_batch_preferences(db, all_profs)
                self.assertEqual(prefs_after["selected_names"], ["Prof2"])
                self.assertEqual(prefs_after["selected_rules_by_profile"], {"Prof2": ["K3"]})
                self.assertTrue(prefs_after["wait_after_each"])

                # 4. _apply_batch_analysis_ui_state tek profil kural bazlı modda butonu '🚀 Yedekle' tutmalı
                MobileExplorerBatchMixin._apply_batch_analysis_ui_state(
                    host,
                    {"is_batch": True, "is_single_profile_rule_batch": True, "batch_profiles": [{}], "total_copy_count": 2},
                )
                self.assertEqual(host.copy_btn.cget("text"), "🚀 Yedekle")
            finally:
                destroy_tk_root(root)

    def test_analysis_category_dialog_shows_profile_and_rule_name_prefixes(self):
        """Toplu/Kural bazlı analizde [Profil] [Kural] dosya, normal analizde [Kural] dosya gösterimini ve kural filtresini doğrular."""
        from ib_ui.dialogs.ib_analysis_list_dialog import AnalysisCategoryDialog

        items = [
            {
                "name": "ib_profile_dialog.py", "rel_path": "a\\ib_profile_dialog.py",
                "size_bytes": 3000, "size_str": "3.00 KB", "action": "UPDATED",
                "profile_name": "Python - 4TB", "rule_name": "Intelligent Backup", "selected": True,
            },
            {
                "name": "notlar.docx", "rel_path": "b\\notlar.docx",
                "size_bytes": 2000, "size_str": "2.00 KB", "action": "NEW",
                "rule_name": "Belgeler", "selected": True,
            },
            {
                "name": "manuel.txt", "rel_path": "c\\manuel.txt",
                "size_bytes": 1000, "size_str": "1.00 KB", "action": "NEW",
                "selected": True,
            },
        ]
        root = ctk.CTk()
        root.withdraw()
        try:
            dlg = AnalysisCategoryDialog(root, title="🟢 Yeni Dosyalar", items=items, category_key="NEW")
            dlg.update()
            rows = [dlg.tree.item(rid, "values")[0] for rid in dlg.tree.get_children()]
            self.assertEqual(
                rows,
                [
                    "[Python - 4TB] [Intelligent Backup] ib_profile_dialog.py",
                    "[Belgeler] notlar.docx",
                    "manuel.txt",
                ],
            )
            # Kural adına göre arama çalışmalı
            dlg.filter_var.set("belgeler")
            dlg.render_rows()
            filtered_rows = [dlg.tree.item(rid, "values")[0] for rid in dlg.tree.get_children()]
            self.assertEqual(filtered_rows, ["[Belgeler] notlar.docx"])
            dlg.destroy()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
