"""Faz 1 USB donanım kimliği okuma ve kural çözümleme motoru için izole birim/regresyon testleri."""

import unittest
from unittest.mock import patch

from ib_core.ib_mtp_service import MTPService
from ib_core.ib_usb_identity import (
    USB_MATCH_HARDWARE_SERIAL,
    USB_MATCH_VOLUME_FALLBACK,
    build_usb_key,
    clear_usb_identity_cache,
    create_binding_from_identity,
    extract_drive_letter_usb,
    format_usb_display_name,
    get_drive_usb_identity,
    is_reliable_hardware_serial,
    match_usb_binding,
)
from ib_core.ib_usb_resolver import (
    USB_RULE_AMBIGUOUS_MULTI,
    USB_RULE_CIRCULAR,
    USB_RULE_NO_USB_BINDING,
    USB_RULE_OFFLINE,
    USB_RULE_OK,
    USB_RULE_WRONG_USB_ON_DRIVE,
    build_path_on_drive,
    build_source_parts_on_drive,
    resolve_rule_usb_endpoints,
    split_usb_path,
    verify_task_usb_identities_live,
)


def _make_usb_identity(
    letter="D",
    vendor="SanDisk",
    product="Extreme 55AE",
    serial="2504B7404885",
    partition=1,
    volume_guid="\\\\?\\Volume{531adb01-b880-4da7-9fde-42b136c59823}\\",
    volume_serial="2AF6D96F",
    label="4TB Extreme",
    total_bytes=4000751516160,
):
    """Testler için gerçekçi ve standart biçimli sahte USB kimlik sözlüğü üretir."""
    ukey, mode = build_usb_key(
        vendor=vendor,
        product=product,
        hardware_serial=serial,
        partition_number=partition,
        volume_guid=volume_guid,
        volume_serial=volume_serial,
        total_bytes=total_bytes,
    )
    return {
        "usb_key": ukey,
        "match_mode": mode,
        "hardware_serial": serial,
        "vendor": vendor,
        "product": product,
        "revision": "8058",
        "bus_type": 7,
        "drive_type": 3,
        "disk_number": 1,
        "partition_number": partition,
        "volume_guid": volume_guid,
        "volume_serial": volume_serial,
        "file_system": "exFAT",
        "total_bytes": total_bytes,
        "drive_letter": letter.upper(),
        "last_drive_letter": letter.upper(),
        "label": label,
        "last_label": label,
    }


def _make_snapshot(*identities):
    """Verilen sahte USB kimliklerinden scan_connected_usb_identities uyumlu harita oluşturur."""
    by_key = {}
    by_letter = {}
    items = []
    for ident in identities:
        by_key[ident["usb_key"]] = ident
        by_letter[ident["drive_letter"]] = ident
        items.append(ident)
    return {"by_key": by_key, "by_letter": by_letter, "list": items}


class TestUsbIdentityCore(unittest.TestCase):
    """ib_usb_identity modülünün seri no filtresi, anahtar üretimi, önbellek ve eşleştirme testleri."""

    def setUp(self):
        """Her test öncesinde USB kimlik önbelleğini temizler."""
        clear_usb_identity_cache()

    def tearDown(self):
        """Her test sonrasında USB kimlik önbelleğini temizler."""
        clear_usb_identity_cache()

    def test_reliable_hardware_serial_filter(self):
        """Gerçek fabrika seri numaralarını kabul etmeli; boş, kısa, tekrarlı, jenerik ve port ID'leri reddetmeli."""
        for valid in ("2504B7404885", "4C530001230412115233", "SN-9988-XY", "A1B2"):
            self.assertTrue(is_reliable_hardware_serial(valid), f"Geçerli olmalıydı: {valid}")

        for invalid in (
            "", "   ", "123", "00000000", "FFFFFFFF", "11111111", "----",
            "0123456789", "12345678", "NONE", "UNKNOWN", "GENERIC",
            "6&345B33&0&000000", "7&1a2b3c4d&0",
        ):
            self.assertFalse(is_reliable_hardware_serial(invalid), f"Reddedilmeliydi: {invalid}")

    def test_build_usb_key_hardware_and_fallback_and_partitions(self):
        """Donanım seri no, çok bölümlü ayrım ve GUID/VSN yedek anahtar üretimini doğrular."""
        k1, m1 = build_usb_key("SanDisk", "Extreme 55AE", "2504B7404885", partition_number=1)
        k2, m2 = build_usb_key("SanDisk", "Extreme 55AE", "2504B7404885", partition_number=2)
        self.assertEqual(m1, USB_MATCH_HARDWARE_SERIAL)
        self.assertEqual(m2, USB_MATCH_HARDWARE_SERIAL)
        self.assertEqual(k1, "HW:SANDISK:EXTREME_55AE:2504B7404885:P1")
        self.assertNotEqual(k1, k2)

        k_guid, m_guid = build_usb_key(
            "Generic", "Flash", "00000000", partition_number=1,
            volume_guid="\\\\?\\Volume{531adb01-b880-4da7-9fde-42b136c59823}\\",
            volume_serial="2AF6D96F",
        )
        self.assertEqual(m_guid, USB_MATCH_VOLUME_FALLBACK)
        self.assertEqual(k_guid, "VOL:531ADB01-B880-4DA7-9FDE-42B136C59823")

        k_vsn, m_vsn = build_usb_key(
            "Generic", "Flash", "", partition_number=1,
            volume_guid="", volume_serial="ABCD1234", total_bytes=128 * (1024 ** 3),
        )
        self.assertEqual(m_vsn, USB_MATCH_VOLUME_FALLBACK)
        self.assertEqual(k_vsn, "VSN:ABCD1234:128G:P1")

    def test_extract_drive_letter_and_display_name(self):
        """Sürücü harfi ayrıştırma ve takma adlı/etiketli görüntüleme adını doğrular."""
        self.assertEqual(extract_drive_letter_usb("d"), "D")
        self.assertEqual(extract_drive_letter_usb("E:\\Belgeler"), "E")
        self.assertEqual(extract_drive_letter_usb("4TB Extreme (F:)"), "F")
        self.assertIsNone(extract_drive_letter_usb("Dahili depolama"))

        ident = _make_usb_identity(label="4TB Extreme")
        self.assertEqual(format_usb_display_name(ident), "SanDisk Extreme 55AE (4TB Extreme)")
        binding = create_binding_from_identity(ident, alias="Mavi SanDisk")
        self.assertEqual(format_usb_display_name(binding), "Mavi SanDisk (4TB Extreme)")

    def test_get_drive_usb_identity_cache_and_fresh_bypass(self):
        """TTL önbellek kullanımını ve fresh=True ile canlı yeniden okumayı doğrular."""
        raw_a = {
            "drive_letter": "D", "drive_type": 3, "bus_type": 7,
            "vendor": "SanDisk", "product": "Extreme 55AE", "revision": "8058",
            "hardware_serial": "2504B7404885", "disk_number": 1, "partition_number": 1,
            "volume_guid": "\\\\?\\Volume{531adb01-b880-4da7-9fde-42b136c59823}\\",
            "volume_serial": "2AF6D96F", "file_system": "exFAT", "label": "4TB Extreme",
            "total_bytes": 4000751516160,
        }
        raw_b = dict(raw_a, vendor="Kingston", product="DT30", hardware_serial="KING99887766", label="USB-B")

        with patch("ib_core.ib_usb_identity._read_drive_raw_hardware_info", side_effect=[raw_a, raw_b]) as mock_read:
            first = get_drive_usb_identity("D:\\")
            cached = get_drive_usb_identity("D:")
            self.assertEqual(mock_read.call_count, 1)
            self.assertEqual(first["hardware_serial"], "2504B7404885")
            self.assertEqual(cached["hardware_serial"], "2504B7404885")

            live = get_drive_usb_identity("D:", fresh=True)
            self.assertEqual(mock_read.call_count, 2)
            self.assertEqual(live["hardware_serial"], "KING99887766")

    def test_match_usb_binding_across_drive_letter_label_and_format_change(self):
        """Sürücü harfi, disk adı ve format (GUID/VSN) değişse dahi gerçek seri no ile eşleştiğini doğrular."""
        usb_a_saved = _make_usb_identity(letter="D", label="USB-A", serial="2504B7404885", partition=1)
        binding_a = create_binding_from_identity(usb_a_saved, alias="İş Diski")

        usb_a_reformatted_on_g = _make_usb_identity(
            letter="G", label="YEDEK_2026", serial="2504B7404885", partition=1,
            volume_guid="\\\\?\\Volume{99999999-1111-2222-3333-444444444444}\\",
            volume_serial="DEADBEEF",
        )
        usb_a_part2 = _make_usb_identity(letter="H", label="Bölüm 2", serial="2504B7404885", partition=2)
        usb_b_on_d = _make_usb_identity(
            letter="D", vendor="Kingston", product="DataTraveler", serial="KING11223344", label="USB-B",
        )

        # Sadece USB-B ve Bölüm-2 takılıysa eşleşmemeli
        self.assertIsNone(match_usb_binding(binding_a, _make_snapshot(usb_b_on_d, usb_a_part2)))
        # USB-A formatlanıp G: harfine geçse bile kesin eşleşmeli
        matched = match_usb_binding(binding_a, _make_snapshot(usb_b_on_d, usb_a_part2, usb_a_reformatted_on_g))
        self.assertIsNotNone(matched)
        self.assertEqual(matched["drive_letter"], "G")

    def test_match_usb_binding_volume_fallback_for_cheap_usb(self):
        """Donanım seri numarası sahte olan ucuz USB'nin Volume GUID ile ayırt edildiğini doğrular."""
        cheap_a = _make_usb_identity(
            letter="E", vendor="Generic", product="Flash", serial="00000000",
            volume_guid="\\\\?\\Volume{11111111-aaaa-bbbb-cccc-000000000001}\\",
            volume_serial="11223344", label="Promo-A",
        )
        cheap_b = _make_usb_identity(
            letter="E", vendor="Generic", product="Flash", serial="00000000",
            volume_guid="\\\\?\\Volume{22222222-aaaa-bbbb-cccc-000000000002}\\",
            volume_serial="55667788", label="Promo-B",
        )
        binding_cheap_a = create_binding_from_identity(cheap_a)
        self.assertEqual(binding_cheap_a["match_mode"], USB_MATCH_VOLUME_FALLBACK)
        self.assertIsNone(match_usb_binding(binding_cheap_a, _make_snapshot(cheap_b)))

        cheap_a_on_k = dict(cheap_a, drive_letter="K", last_drive_letter="K", label="YeniAd")
        hit = match_usb_binding(binding_cheap_a, _make_snapshot(cheap_a_on_k))
        self.assertIsNotNone(hit)
        self.assertEqual(hit["drive_letter"], "K")


class TestUsbRuleResolver(unittest.TestCase):
    """ib_usb_resolver modülünün yol ayrıştırma, dinamik harf, yanlış USB ve çoklu USB genişletme testleri."""

    def test_split_and_build_usb_paths(self):
        """Sürücü yollarının parça ve metin biçiminde doğru ayrıştırılıp yeniden kurulduğunu doğrular."""
        self.assertEqual(split_usb_path("D:\\Belgeler\\2026"), ("D", "Belgeler\\2026"))
        self.assertEqual(split_usb_path("D:\\"), ("D", ""))
        self.assertEqual(split_usb_path(["4TB Extreme (E:)", "İş", "Raporlar"]), ("E", "İş\\Raporlar"))
        self.assertEqual(split_usb_path(["Dahili depolama", "DCIM"]), (None, ""))
        self.assertEqual(build_path_on_drive("G", "Belgeler\\2026"), "G:\\Belgeler\\2026")
        self.assertEqual(build_path_on_drive("G", ""), "G:\\")
        self.assertEqual(build_source_parts_on_drive("G", "Belgeler\\2026"), ["G:", "Belgeler", "2026"])
        self.assertEqual(build_source_parts_on_drive("G", ""), ["G:"])

    def test_legacy_rule_without_bindings_passes_through(self):
        """USB bağlaması olmayan eski kurallar NO_USB_BINDING ile değiştirilmeden geçmeli."""
        rule = {
            "rule_name": "Belgeler",
            "source_path": ["C:", "Users", "Belgeler"],
            "source_display": "C:\\Users\\Belgeler",
            "target_dir": "D:\\Yedekler",
        }
        res = resolve_rule_usb_endpoints(rule, connected_snapshot=_make_snapshot())
        self.assertEqual(res["status"], USB_RULE_NO_USB_BINDING)
        self.assertEqual(len(res["expanded_rules"]), 1)
        self.assertEqual(res["expanded_rules"][0]["target_dir"], "D:\\Yedekler")

    def test_source_usb_dynamic_drive_letter_remapping(self):
        """D: olarak kaydedilen kaynak USB-A bugün G: harfiyle takılıysa yol otomatik G: olarak çözülmeli."""
        usb_a_orig = _make_usb_identity(letter="D", serial="2504B7404885", label="USB-A")
        usb_a_now = _make_usb_identity(letter="G", serial="2504B7404885", label="YeniEtiket")
        rule = {
            "rule_name": "İş Belgeleri",
            "source_path": ["D:", "İş", "Belgeler"],
            "source_display": "D:\\İş\\Belgeler",
            "source_rel_path": "İş\\Belgeler",
            "target_dir": "C:\\Yedekler\\Is",
            "source_usb_bindings": [create_binding_from_identity(usb_a_orig, alias="Ana SanDisk")],
            "target_usb_bindings": [],
        }
        res = resolve_rule_usb_endpoints(rule, connected_snapshot=_make_snapshot(usb_a_now))
        self.assertEqual(res["status"], USB_RULE_OK)
        self.assertEqual(len(res["expanded_rules"]), 1)
        eff = res["expanded_rules"][0]
        self.assertEqual(eff["source_path"], ["G:", "İş", "Belgeler"])
        self.assertEqual(eff["source_display"], "G:\\İş\\Belgeler")
        self.assertEqual(eff["target_dir"], "C:\\Yedekler\\Is")
        self.assertEqual(eff["expected_source_usb_key"], usb_a_orig["usb_key"])
        self.assertTrue(eff["usb_drive_remapped"])

    def test_wrong_usb_on_same_drive_letter_is_blocked(self):
        """Eski harfte (D:) farklı bir USB (USB-B) takılıysa WRONG_USB_ON_DRIVE ile kesinlikle engellenmeli."""
        usb_a = _make_usb_identity(letter="D", serial="2504B7404885", label="USB-A")
        usb_b = _make_usb_identity(
            letter="D", vendor="Kingston", product="DT30", serial="KING99887766", label="USB-B",
        )
        rule = {
            "rule_name": "Hedef USB Yedeği",
            "source_path": ["C:", "Projeler"],
            "source_display": "C:\\Projeler",
            "target_dir": "D:\\Yedekler\\Projeler",
            "target_rel_path": "Yedekler\\Projeler",
            "source_usb_bindings": [],
            "target_usb_bindings": [create_binding_from_identity(usb_a, alias="Ana SanDisk")],
        }
        res = resolve_rule_usb_endpoints(rule, connected_snapshot=_make_snapshot(usb_b))
        self.assertEqual(res["status"], USB_RULE_WRONG_USB_ON_DRIVE)
        self.assertEqual(res["expanded_rules"], [])
        self.assertIsNotNone(res["wrong_usb_info"])
        self.assertEqual(res["wrong_usb_info"]["drive_letter"], "D")
        self.assertIn("yanlış USB", res["message"])

        # D: tamamen boşsa USB_OFFLINE dönmeli
        res_off = resolve_rule_usb_endpoints(rule, connected_snapshot=_make_snapshot())
        self.assertEqual(res_off["status"], USB_RULE_OFFLINE)
        self.assertEqual(res_off["expanded_rules"], [])

    def test_multi_usb_rule_modes_ask_all_first_and_selection(self):
        """Aynı kurala 2 USB tanıtıldığında tekil takılma, yanlış 3. USB ve ikili takılma modlarını doğrular."""
        usb_a = _make_usb_identity(letter="D", serial="2504B7404885", label="USB-A")
        usb_b = _make_usb_identity(
            letter="F", vendor="Kingston", product="DT30", serial="KING99887766", label="USB-B",
        )
        usb_c = _make_usb_identity(
            letter="D", vendor="Toshiba", product="TransMemory", serial="TOSH55554444", label="USB-C",
        )
        base_rule = {
            "rule_name": "Fotoğraflar",
            "source_path": ["C:", "Foto"],
            "source_display": "C:\\Foto",
            "target_dir": "D:\\Yedek\\Foto",
            "target_rel_path": "Yedek\\Foto",
            "source_usb_bindings": [],
            "target_usb_bindings": [
                create_binding_from_identity(usb_a, alias="Yedek-1"),
                create_binding_from_identity(usb_b, alias="Yedek-2"),
            ],
            "multi_usb_mode": "ask",
        }

        # Yalnızca USB-B takılıysa otomatik USB-B (F:) ile çalışmalı
        res_only_b = resolve_rule_usb_endpoints(base_rule, connected_snapshot=_make_snapshot(usb_b))
        self.assertEqual(res_only_b["status"], USB_RULE_OK)
        self.assertEqual(len(res_only_b["expanded_rules"]), 1)
        self.assertEqual(res_only_b["expanded_rules"][0]["target_dir"], "F:\\Yedek\\Foto")

        # Tanıtılmamış USB-C D: harfinde takılıysa engellenmeli
        res_c = resolve_rule_usb_endpoints(base_rule, connected_snapshot=_make_snapshot(usb_c))
        self.assertEqual(res_c["status"], USB_RULE_WRONG_USB_ON_DRIVE)

        # Hem USB-A hem USB-B aynı anda takılı -> ask modunda AMBIGUOUS_MULTI_USB dönmeli
        both_snap = _make_snapshot(usb_a, usb_b)
        res_ask = resolve_rule_usb_endpoints(base_rule, connected_snapshot=both_snap)
        self.assertEqual(res_ask["status"], USB_RULE_AMBIGUOUS_MULTI)
        self.assertEqual(res_ask["ambiguous_side"], "target")
        self.assertEqual(len(res_ask["target_candidates"]), 2)

        # Kullanıcı seçim penceresinden yalnızca USB-B'yi seçerse yalnızca USB-B dönmeli
        res_selected = resolve_rule_usb_endpoints(
            base_rule, connected_snapshot=both_snap, selected_target_keys=[usb_b["usb_key"]],
        )
        self.assertEqual(res_selected["status"], USB_RULE_OK)
        self.assertEqual(len(res_selected["expanded_rules"]), 1)
        self.assertEqual(res_selected["expanded_rules"][0]["target_dir"], "F:\\Yedek\\Foto")

        # multi_usb_mode == "all" -> 2 genişletilmiş kural üretmeli
        rule_all = dict(base_rule, multi_usb_mode="all")
        res_all = resolve_rule_usb_endpoints(rule_all, connected_snapshot=both_snap)
        self.assertEqual(res_all["status"], USB_RULE_OK)
        self.assertEqual(len(res_all["expanded_rules"]), 2)
        self.assertEqual(
            {r["target_dir"] for r in res_all["expanded_rules"]},
            {"D:\\Yedek\\Foto", "F:\\Yedek\\Foto"},
        )
        self.assertIn("Yedek-1", res_all["expanded_rules"][0]["rule_name"])
        self.assertIn("Yedek-2", res_all["expanded_rules"][1]["rule_name"])

        # multi_usb_mode == "first" -> ilk tanıtılan USB-A'yı seçmeli
        rule_first = dict(base_rule, multi_usb_mode="first")
        res_first = resolve_rule_usb_endpoints(rule_first, connected_snapshot=both_snap)
        self.assertEqual(res_first["status"], USB_RULE_OK)
        self.assertEqual(len(res_first["expanded_rules"]), 1)
        self.assertEqual(res_first["expanded_rules"][0]["target_dir"], "D:\\Yedek\\Foto")

    def test_circular_backup_on_same_usb_blocked(self):
        """Kaynak ve hedef aynı fiziksel USB üzerinde çakıştığında CIRCULAR_PATH döndürmeli."""
        usb_a = _make_usb_identity(letter="G", serial="2504B7404885", label="USB-A")
        bind_a = create_binding_from_identity(usb_a)
        rule = {
            "rule_name": "Kendi İçine Kopya",
            "source_path": ["D:", "Belgeler"],
            "source_rel_path": "Belgeler",
            "target_dir": "D:\\Belgeler\\Yedek",
            "target_rel_path": "Belgeler\\Yedek",
            "source_usb_bindings": [bind_a],
            "target_usb_bindings": [bind_a],
        }
        res = resolve_rule_usb_endpoints(rule, connected_snapshot=_make_snapshot(usb_a))
        self.assertEqual(res["status"], USB_RULE_CIRCULAR)
        self.assertEqual(res["expanded_rules"], [])

    def test_verify_task_usb_identities_live_detects_swap_and_disconnect(self):
        """Analiz sonrası USB değiştirildiğinde veya çıkarıldığında canlı doğrulamanın engellediğini test eder."""
        usb_a = _make_usb_identity(letter="D", serial="2504B7404885", label="USB-A")
        usb_b = _make_usb_identity(
            letter="D", vendor="Kingston", product="DT30", serial="KING99887766", label="USB-B",
        )
        tasks = [
            {
                "action": "NEW",
                "source_folder_parts": ["C:", "Belgeler"],
                "dest_folder": "D:\\Yedek\\Belgeler",
                "rule_target_dir": "D:\\Yedek",
                "expected_target_usb_key": usb_a["usb_key"],
            },
            {
                "action": "DELETED",
                "source_folder_parts": [],
                "dest_folder": "D:\\Yedek",
                "rule_target_dir": "D:\\Yedek",
                "expected_source_usb_key": usb_a["usb_key"],
                "expected_target_usb_key": usb_a["usb_key"],
            },
        ]

        ok_same, viol_same, _ = verify_task_usb_identities_live(tasks, connected_snapshot=_make_snapshot(usb_a))
        self.assertTrue(ok_same)
        self.assertEqual(viol_same, [])

        ok_swap, viol_swap, msg_swap = verify_task_usb_identities_live(tasks, connected_snapshot=_make_snapshot(usb_b))
        self.assertFalse(ok_swap)
        self.assertEqual(len(viol_swap), 1)
        self.assertEqual(viol_swap[0]["reason"], "USB_SWAPPED")
        self.assertIn("değiştirilmiş", msg_swap)

        ok_disc, viol_disc, _ = verify_task_usb_identities_live(tasks, connected_snapshot=_make_snapshot())
        self.assertFalse(ok_disc)
        self.assertEqual(viol_disc[0]["reason"], "USB_DISCONNECTED")


class TestMtpServiceUsbHook(unittest.TestCase):
    """MTPService.get_available_drives ve clear_usb_drive_cache USB kimlik bağlantısı testi."""

    def test_available_drives_attaches_usb_identity_only_for_usb(self):
        """USB sürücüye usb_identity/usb_key eklenmeli, DISK sürücüsüne eklenmemeli."""
        fake_usb = _make_usb_identity(letter="D", serial="2504B7404885", label="4TB Extreme")

        def _fake_exists(p):
            return p in ("C:\\", "D:\\")

        with patch("ib_core.ib_mtp_service.os.path.exists", side_effect=_fake_exists), \
             patch("ib_core.ib_mtp_service.os.listdir", return_value=[]), \
             patch.object(MTPService, "is_usb_drive", side_effect=lambda ltr: ltr == "D"), \
             patch.object(MTPService, "get_mtp_devices", return_value=[]), \
             patch("ib_core.ib_mtp_service.get_drive_usb_identity", return_value=fake_usb), \
             patch("ib_core.ib_mtp_service._get_typed_kernel32") as mock_k32:
            mock_k32.return_value.GetVolumeInformationW.return_value = 0
            drives = MTPService.get_available_drives()

        by_path = {d["path"]: d for d in drives}
        self.assertIn("C:\\", by_path)
        self.assertNotIn("usb_key", by_path["C:\\"])
        self.assertIn("D:\\", by_path)
        self.assertEqual(by_path["D:\\"]["type"], "USB")
        self.assertEqual(by_path["D:\\"]["usb_key"], fake_usb["usb_key"])
        self.assertEqual(by_path["D:\\"]["usb_identity"]["hardware_serial"], "2504B7404885")

    def test_clear_usb_drive_cache_also_clears_identity_cache(self):
        """MTPService.clear_usb_drive_cache() çağrısı ib_usb_identity önbelleğini de temizlemeli."""
        with patch("ib_core.ib_mtp_service.clear_usb_identity_cache") as mock_clr:
            MTPService.clear_usb_drive_cache()
            mock_clr.assert_called_once()


if __name__ == "__main__":
    unittest.main()
