"""Word (.docx) yapısal ayrıştırıcı, kelime bazlı diff, medya farkı ve arayüz entegrasyonu için izole test paketi."""

import io
import os
import tempfile
import unittest
from unittest import mock
from xml.sax.saxutils import escape as xml_escape
import zipfile
from PIL import Image

from ib_core.ib_docx_diff import (
    compute_docx_diff,
    compute_docx_diff_summary,
    compute_media_diff,
    compute_word_level_spans,
    format_docx_diff_summary_text,
)
from ib_core.ib_docx_parser import (
    OLE2_MAGIC,
    parse_docx_document,
    read_docx_media_bytes,
)
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root, wait_until
from ib_ui.dialogs.ib_analysis_list_dialog import AnalysisCategoryDialog
from ib_ui.restore.ib_version_diff_dialog import VersionDiffPreviewDialog
from ib_ui.restore.ib_version_diff_helpers import compute_file_diff_summary

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def _make_png_bytes(color_rgb):
    """Testlerde gerçek görsel baytı üretmek için 12x12 tek renkli PNG baytı oluşturur."""
    buf = io.BytesIO()
    Image.new("RGB", (12, 12), color_rgb).save(buf, format="PNG")
    return buf.getvalue()


def _create_test_docx(
    path,
    headings=None,
    paragraphs=None,
    tables=None,
    headers=None,
    footers=None,
    footnotes=None,
    comments=None,
    tracked_del_text="",
    tracked_ins_text="",
    media_files=None,
    author="Test Yazar",
    last_modified_by="Test Düzenleyen",
):
    """Geçici dizinde gerçek OOXML yapısına sahip bir .docx dosyası oluşturur."""
    body_parts = []
    for lvl, title in (headings or []):
        body_parts.append(
            f'<w:p><w:pPr><w:pStyle w:val="Heading{lvl}"/></w:pPr>'
            f'<w:r><w:t>{xml_escape(title)}</w:t></w:r></w:p>'
        )
    for text in (paragraphs or []):
        body_parts.append(f'<w:p><w:r><w:t>{xml_escape(text)}</w:t></w:r></w:p>')

    if tracked_del_text or tracked_ins_text:
        rev_p = '<w:p><w:r><w:t>Sabit başlangıç </w:t></w:r>'
        if tracked_del_text:
            rev_p += f'<w:del w:id="1" w:author="Ali"><w:r><w:delText>{xml_escape(tracked_del_text)}</w:delText></w:r></w:del>'
        if tracked_ins_text:
            rev_p += f'<w:ins w:id="2" w:author="Ali"><w:r><w:t>{xml_escape(tracked_ins_text)}</w:t></w:r></w:ins>'
        rev_p += '</w:p>'
        body_parts.append(rev_p)

    for tbl in (tables or []):
        tr_xml = []
        for row in tbl:
            tc_xml = "".join(
                f'<w:tc><w:p><w:r><w:t>{xml_escape(str(cell))}</w:t></w:r></w:p></w:tc>'
                for cell in row
            )
            tr_xml.append(f"<w:tr>{tc_xml}</w:tr>")
        body_parts.append(f'<w:tbl>{"".join(tr_xml)}</w:tbl>')

    doc_xml = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f'<w:document xmlns:w="{W_NS}"><w:body>{"".join(body_parts)}</w:body></w:document>'
    )
    core_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:creator>{xml_escape(author)}</dc:creator>'
        f'<cp:lastModifiedBy>{xml_escape(last_modified_by)}</cp:lastModifiedBy>'
        '<cp:revision>3</cp:revision>'
        '</cp:coreProperties>'
    )
    app_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        '<Pages>2</Pages></Properties>'
    )

    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", doc_xml.encode("utf-8"))
        zf.writestr("docProps/core.xml", core_xml.encode("utf-8"))
        zf.writestr("docProps/app.xml", app_xml.encode("utf-8"))

        for idx, h_txt in enumerate(headers or [], start=1):
            h_xml = f'<w:hdr xmlns:w="{W_NS}"><w:p><w:r><w:t>{xml_escape(h_txt)}</w:t></w:r></w:p></w:hdr>'
            zf.writestr(f"word/header{idx}.xml", h_xml.encode("utf-8"))
        for idx, f_txt in enumerate(footers or [], start=1):
            f_xml = f'<w:ftr xmlns:w="{W_NS}"><w:p><w:r><w:t>{xml_escape(f_txt)}</w:t></w:r></w:p></w:ftr>'
            zf.writestr(f"word/footer{idx}.xml", f_xml.encode("utf-8"))
        if footnotes:
            fn_body = "".join(
                f'<w:footnote w:id="{i}"><w:p><w:r><w:t>{xml_escape(t)}</w:t></w:r></w:p></w:footnote>'
                for i, t in enumerate(footnotes, start=1)
            )
            zf.writestr("word/footnotes.xml", f'<w:footnotes xmlns:w="{W_NS}">{fn_body}</w:footnotes>'.encode("utf-8"))
        if comments:
            cm_body = "".join(
                f'<w:comment w:id="{i}" w:author="{xml_escape(a)}"><w:p><w:r><w:t>{xml_escape(t)}</w:t></w:r></w:p></w:comment>'
                for i, (a, t) in enumerate(comments, start=1)
            )
            zf.writestr("word/comments.xml", f'<w:comments xmlns:w="{W_NS}">{cm_body}</w:comments>'.encode("utf-8"))
        for m_name, m_bytes in (media_files or {}).items():
            zf.writestr(f"word/media/{m_name}", m_bytes)


class TestDocxParserAndDiff(unittest.TestCase):
    """Word (.docx) yapısal ayrıştırıcı ve kelime/tablo/medya diff birim testleri."""

    def test_parse_docx_structure_tables_media_metadata_and_tracked_changes(self):
        """Başlık, tablo, üst/alt bilgi, dipnot, yorum, tracked changes filtresi ve medya SHA-256 çıkarımını doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            docx_path = os.path.join(tmp, "rapor.docx")
            png1 = _make_png_bytes((20, 120, 220))
            _create_test_docx(
                docx_path,
                headings=[(1, "Giriş Bölümü")],
                paragraphs=["Proje bütçesi güncellendi."],
                tables=[[["Kalem", "Tutar"], ["Sunucu", "1500 TL"]]],
                headers=["Şirket Gizli Raporu"],
                footers=["Sayfa Altı"],
                footnotes=["Birinci dipnot"],
                comments=[("Ayşe", "Burayı kontrol edelim")],
                tracked_del_text="ESKİ SİLİNEN ",
                tracked_ins_text="YENİ EKLENEN",
                media_files={"image1.png": png1},
                author="Mehmet",
                last_modified_by="Zeynep",
            )

            doc = parse_docx_document(docx_path, include_media=True)
            self.assertEqual(doc.error, "")
            self.assertTrue(doc.metadata.has_tracked_changes)
            self.assertEqual(doc.metadata.author, "Mehmet")
            self.assertEqual(doc.metadata.last_modified_by, "Zeynep")
            self.assertEqual(doc.metadata.table_count, 1)
            self.assertEqual(doc.metadata.media_count, 1)

            texts = [b.text for b in doc.blocks]
            self.assertIn("Giriş Bölümü", texts)
            self.assertIn("Proje bütçesi güncellendi.", texts)
            self.assertIn("Kalem | Tutar", texts)
            self.assertIn("Sunucu | 1500 TL", texts)
            self.assertIn("Şirket Gizli Raporu", texts)
            self.assertIn("Birinci dipnot", texts)
            self.assertIn("Burayı kontrol edelim", texts)
            self.assertIn("Sabit başlangıç YENİ EKLENEN", texts)
            self.assertFalse(any("ESKİ SİLİNEN" in t for t in texts))

            self.assertEqual(doc.media[0].filename, "image1.png")
            self.assertTrue(doc.media[0].is_previewable_image)
            self.assertEqual(read_docx_media_bytes(docx_path, "word/media/image1.png"), png1)

    def test_parse_docx_encrypted_ole_and_corrupted_files(self):
        """OLE2 şifreli, bozuk ZIP, eksik XML ve bulunamayan dosyaların hata vermeden raporlandığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            enc_path = os.path.join(tmp, "sifreli.docx")
            with open(enc_path, "wb") as fh:
                fh.write(OLE2_MAGIC + b"\x00" * 32)
            doc_enc = parse_docx_document(enc_path)
            self.assertIn("şifreli", doc_enc.error.lower())

            bad_path = os.path.join(tmp, "bozuk.docx")
            with open(bad_path, "wb") as fh:
                fh.write(b"not a zip archive")
            doc_bad = parse_docx_document(bad_path)
            self.assertTrue(bool(doc_bad.error))

            empty_zip = os.path.join(tmp, "eksik.docx")
            with zipfile.ZipFile(empty_zip, "w") as zf:
                zf.writestr("other.txt", "abc")
            doc_missing_xml = parse_docx_document(empty_zip)
            self.assertIn("document.xml", doc_missing_xml.error)

            doc_none = parse_docx_document(os.path.join(tmp, "yok.docx"))
            self.assertTrue(bool(doc_none.error))

    def test_word_level_spans_turkish_text(self):
        """Uzun Türkçe cümlede yalnızca değişen kelimelerin karakter aralıklarının işaretlendiğini doğrular."""
        old_s = "2026 yılı bütçe raporu onay için yönetime sunuldu."
        new_s = "2026 yılı revize bütçe raporu hızlı onay için üst yönetime sunuldu."
        old_sp, new_sp = compute_word_level_spans(old_s, new_s)

        self.assertEqual(old_sp, [])
        extracted = [new_s[s:e] for s, e in new_sp]
        self.assertTrue(any("revize" in x for x in extracted))
        self.assertTrue(any("hızlı" in x for x in extracted))
        self.assertTrue(any("üst" in x for x in extracted))

    def test_media_diff_sha256_avoids_renumbering_false_positive(self):
        """Başa yeni görsel eklenip eskisi image2.png olarak kaydığında SHA-256 eşleşmesinin korunduğunu doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            old_p = os.path.join(tmp, "old.docx")
            new_p = os.path.join(tmp, "new.docx")
            img_existing = _make_png_bytes((10, 200, 30))
            img_new = _make_png_bytes((220, 40, 40))

            _create_test_docx(old_p, paragraphs=["Belge"], media_files={"image1.png": img_existing})
            _create_test_docx(new_p, paragraphs=["Belge"], media_files={"image1.png": img_new, "image2.png": img_existing})

            diff_res = compute_docx_diff(old_p, new_p, include_media=True)
            self.assertEqual(diff_res.added_media, 1)
            self.assertEqual(diff_res.deleted_media, 0)
            self.assertEqual(diff_res.changed_media, 0)
            statuses = {m.label: m.status for m in diff_res.media_diffs}
            self.assertEqual(statuses.get("image1.png"), "added")
            self.assertEqual(statuses.get("image1.png → image2.png"), "unchanged")

    def test_compute_docx_diff_and_summary_text(self):
        """Paragraf, tablo, görsel fark özetini, aynı içerik durumunu ve compute_file_diff_summary yönlendirmesini test eder."""
        with tempfile.TemporaryDirectory() as tmp:
            old_p = os.path.join(tmp, "v1.docx")
            new_p = os.path.join(tmp, "v2.docx")
            same_p = os.path.join(tmp, "v1_copy.docx")
            img1 = _make_png_bytes((0, 0, 255))
            img2 = _make_png_bytes((255, 255, 0))

            _create_test_docx(
                old_p,
                headings=[(1, "Özet")],
                paragraphs=["İlk cümle burada."],
                tables=[[["Ad", "Değer"], ["A", "10"]]],
                media_files={"image1.png": img1},
            )
            _create_test_docx(
                same_p,
                headings=[(1, "Özet")],
                paragraphs=["İlk cümle burada."],
                tables=[[["Ad", "Değer"], ["A", "10"]]],
                media_files={"image1.png": img1},
                last_modified_by="Başka Kullanıcı",
            )
            _create_test_docx(
                new_p,
                headings=[(1, "Özet")],
                paragraphs=["İlk cümle güncellendi.", "Yeni eklenen ikinci paragraf."],
                tables=[[["Ad", "Değer"], ["A", "25"]]],
                media_files={"image1.png": img1, "image2.png": img2},
            )

            same_summary = compute_docx_diff_summary(same_p, old_p)
            self.assertEqual(same_summary, "İçerik aynı (tarih/meta farklı)")

            diff_res = compute_docx_diff(old_p, new_p, include_media=True)
            self.assertFalse(diff_res.is_identical_content)
            self.assertEqual(diff_res.added_blocks, 1)
            self.assertEqual(diff_res.changed_blocks, 2)
            self.assertEqual(diff_res.changed_tables, 1)
            self.assertEqual(diff_res.added_media, 1)

            summary = compute_file_diff_summary(new_p, old_p)
            self.assertIn("+1 eklendi", summary)
            self.assertIn("~2 değişti", summary)
            self.assertIn("1 tablo", summary)
            self.assertIn("görsel", summary)
            self.assertIsNone(compute_file_diff_summary("dosya.bin", "eski.bin"))
            self.assertEqual(
                compute_docx_diff_summary(new_p, old_p, max_bytes=10),
                "Büyük Word belgesi (sağ tık: Değişenler)",
            )
            self.assertEqual(format_docx_diff_summary_text(diff_res), summary)


class TestDocxDiffUI(unittest.TestCase):
    """Word sürüm karşılaştırma penceresi ve Güncellenen Dosyalar UI entegrasyonu testleri."""

    def test_version_diff_dialog_and_analysis_dialog_docx_ui(self):
        """VersionDiffPreviewDialog'da .docx görünümleri ve AnalysisCategoryDialog arka plan özeti test edilir."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                old_p = os.path.join(tmp, "eski.docx")
                new_p = os.path.join(tmp, "guncel.docx")
                _create_test_docx(
                    old_p,
                    headings=[(1, "Başlık")],
                    paragraphs=["Sabit paragraf.", "Eski cümle burada."],
                    media_files={"image1.png": _make_png_bytes((30, 30, 200))},
                )
                _create_test_docx(
                    new_p,
                    headings=[(1, "Başlık")],
                    paragraphs=["Sabit paragraf.", "Yeni cümle burada."],
                    media_files={"image1.png": _make_png_bytes((200, 30, 30))},
                )

                entry = {
                    "file_name": "teklif.docx",
                    "relative_path": "Belgeler\\teklif.docx",
                    "source_copy_path": old_p,
                    "target_file_path": new_p,
                    "live_source_path": new_p,
                    "backup_at": "2026-12-08 10:00:00",
                    "size_bytes": os.path.getsize(old_p),
                    "file_modified_at": "2026-12-08 10:00:00",
                }
                with mock.patch("ib_ui.restore.ib_version_diff_dialog.enable_maximize_button"):
                    dlg = VersionDiffPreviewDialog(root, entry)
                root.update()

                self.assertTrue(hasattr(dlg, "_docx_diff"))
                self.assertGreaterEqual(len(dlg._docx_change_marks), 1)
                dlg._jump_to_docx_change(1)

                dlg._docx_only_changed_var.set(True)
                dlg._on_docx_filter_toggled()
                self.assertIn("değişmeyen blok gizlendi", dlg._left_txt.get("1.0", "end"))

                dlg._on_docx_mode_switch("Birleşik")
                self.assertIsNotNone(dlg._unified_txt)
                self.assertIn("Yeni cümle", dlg._unified_txt.get("1.0", "end"))

                dlg._on_docx_mode_switch("🖼️ Görseller (1)")
                self.assertGreaterEqual(len(dlg._docx_photo_refs), 1)
                dlg.destroy()
                root.update()

                # Güncellenen Dosyalar penceresinde .docx arka plan fark özetini doğrula
                src_dir = os.path.join(tmp, "src")
                os.makedirs(src_dir, exist_ok=True)
                live_docx = os.path.join(src_dir, "teklif.docx")
                with open(new_p, "rb") as fin, open(live_docx, "wb") as fout:
                    fout.write(fin.read())

                items = [{
                    "name": "teklif.docx",
                    "rel_path": "teklif.docx",
                    "size_bytes": os.path.getsize(live_docx),
                    "size_str": "2 KB",
                    "action": "UPDATED",
                    "reason": "Hedefte farklı/eski",
                    "is_folder": False,
                    "source_folder_parts": [src_dir],
                    "target_file_path": old_p,
                }]
                with mock.patch("ib_ui.dialogs.ib_analysis_list_dialog._resolve_local_dir_from_parts", return_value=src_dir):
                    cat_dlg = AnalysisCategoryDialog(root, "🟡 Güncellenen Dosyalar", items, "UPDATED")
                    ok = wait_until(
                        lambda: "değişti" in str(items[0].get("_py_diff_summary") or ""),
                        timeout_sec=4.0,
                        on_tick=root.update,
                    )
                    self.assertTrue(ok)
                    cat_dlg.destroy()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
