"""Zengin yapısal Word (.docx) fark motoru (Faz-C1) için izole birim testleri."""

import os
import tempfile
import time
import unittest
from unittest import mock
from xml.sax.saxutils import escape as xml_escape
import zipfile

from ib_core.ib_docx_html_diff import export_docx_diff_html_report
from ib_core.ib_docx_parser import OLE2_MAGIC
from ib_core.ib_docx_rich_diff import (
    DocxRichDiffResult,
    DocxRichDiffRow,
    RichDiffItem,
    compute_docx_rich_diff,
    flatten_rich_document,
)
from ib_core.ib_docx_rich_parser import (
    DocxRichParagraph,
    DocxRichRun,
    parse_docx_rich_document,
)
from ib_tests.ib_test_docx_diff import _make_png_bytes
from ib_tests.ib_test_helpers import create_test_ctk_root, destroy_tk_root, wait_until
from ib_ui.restore.ib_version_diff_dialog import VersionDiffPreviewDialog
from ib_ui.restore.ib_version_diff_docx_rich import (
    DIFF_DEL_ROW_BG,
    DIFF_INS_ROW_BG,
    DIFF_WORD_DEL_BG,
    DIFF_WORD_DEL_FG,
    DIFF_WORD_INS_BG,
    DIFF_WORD_INS_FG,
    DocxRichDiffRenderer,
    PAPER_BG,
    PAPER_FG,
    iter_filtered_rich_rows,
    slice_runs_with_spans,
)


def _write_rich_docx(
    out_path: str,
    body_xml: str,
    headers: list = None,
    media_files: dict = None,
) -> None:
    """Geçici dizinde tema, stil, numaralandırma, tablo, üstbilgi ve medya içeren gerçek .docx üretir."""
    content_types_extra = ""
    rels_extra = ""
    header_entries = {}
    for idx, h_text in enumerate(headers or [], start=1):
        h_name = f"word/header{idx}.xml"
        header_entries[h_name] = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f'<w:p><w:r><w:t>{xml_escape(h_text)}</w:t></w:r></w:p></w:hdr>'
        )
        content_types_extra += (
            f'<Override PartName="/{h_name}" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>'
        )
        rels_extra += (
            f'<Relationship Id="rIdHdr{idx}" '
            f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header{idx}.xml"/>'
        )

    for idx, m_name in enumerate(sorted((media_files or {}).keys()), start=1):
        rels_extra += (
            f'<Relationship Id="rIdImg{idx}" '
            f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{m_name}"/>'
        )

    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-officedocument.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        '<Override PartName="/word/numbering.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml"/>'
        f"{content_types_extra}</Types>"
    )
    rels_root = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '</Relationships>'
    )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{rels_extra}</Relationships>"
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri"/><w:sz w:val="22"/></w:rPr></w:rPrDefault></w:docDefaults>'
        '</w:styles>'
    )
    numbering_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        '<w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:numFmt w:val="bullet"/></w:lvl></w:abstractNum>'
        '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>'
        '</w:numbering>'
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        f"<w:body>{body_xml}</w:body></w:document>"
    )

    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_root)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
        zf.writestr("word/styles.xml", styles_xml)
        zf.writestr("word/numbering.xml", numbering_xml)
        zf.writestr("word/document.xml", doc_xml)
        for h_name, h_xml in header_entries.items():
            zf.writestr(h_name, h_xml)
        for m_name, m_bytes in (media_files or {}).items():
            zf.writestr(f"word/media/{m_name}", m_bytes)


def _blue_box_xml(bullets: list, title: str = "Yapılan Değişiklikler") -> str:
    """Tek sütunlu açık mavi kutu tablo ve içinde çoklu madde paragrafları üretir."""
    paras_xml = [f'<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>{xml_escape(title)}</w:t></w:r></w:p>']
    for item in bullets:
        paras_xml.append(
            '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr>'
            f'<w:r><w:t>{xml_escape(item)}</w:t></w:r></w:p>'
        )
    return (
        '<w:tbl><w:tblPr><w:tblBorders><w:top w:val="single" w:color="334155"/></w:tblBorders></w:tblPr>'
        f'<w:tr><w:tc><w:tcPr><w:shd w:val="clear" w:fill="D9F2FF"/></w:tcPr>{"".join(paras_xml)}</w:tc></w:tr>'
        '</w:tbl>'
    )


def _table_2x2_xml(rows_data: list) -> str:
    """Çok sütunlu 2x2 tablo XML'i üretir."""
    trs = []
    for row in rows_data:
        tcs = "".join(
            f'<w:tc><w:p><w:r><w:t>{xml_escape(str(cell))}</w:t></w:r></w:p></w:tc>'
            for cell in row
        )
        trs.append(f"<w:tr>{tcs}</w:tr>")
    return f'<w:tbl>{"".join(trs)}</w:tbl>'


def _inline_image_xml(rel_id: str) -> str:
    """Belge içi <w:drawing> görsel paragrafı üretir."""
    return (
        '<w:p><w:r><w:drawing><wp:inline><wp:extent cx="914400" cy="457200"/>'
        f'<a:graphic><a:graphicData><a:blip r:embed="{rel_id}"/></a:graphicData></a:graphic>'
        '</wp:inline></w:drawing></w:r></w:p>'
    )


class TestDocxRichDiffPhaseC1(unittest.TestCase):
    """Zengin Word fark motoru Faz-C1 için izole birim ve regresyon testleri."""

    def test_flatten_rich_document_preserves_cell_paragraphs_box_and_aux(self):
        """Tablo içi paragrafların ' / ' ile birleştirilmediğini ve kutu/tablo/üstbilgi bağlamının korunduğunu doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "sample.docx")
            body = (
                '<w:p><w:pPr><w:shd w:val="clear" w:fill="D9F2D0"/></w:pPr>'
                '<w:r><w:rPr><w:b/><w:color w:val="38761D"/><w:sz w:val="32"/></w:rPr>'
                '<w:t>INTELLIGENT BACKUP</w:t></w:r></w:p>'
                + _blue_box_xml(["Madde A", "Madde B"])
                + _table_2x2_xml([["Başlık 1", "Başlık 2"], ["Hücre 1", "Hücre 2"]])
            )
            _write_rich_docx(path, body, headers=["Üst Bilgi Metni"])

            doc = parse_docx_rich_document(path)
            self.assertEqual(doc.error, "")
            items = flatten_rich_document(doc)

            # 1 başlık + 3 mavi kutu paragrafı + 4 (2x2) tablo hücresi + 1 üstbilgi = 9 öğe
            self.assertEqual(len(items), 9)
            self.assertFalse(any(" / " in it.display_text for it in items))
            self.assertEqual(items[0].kind, "heading")

            box_items = items[1:4]
            self.assertTrue(all(it.kind == "table_box_para" and it.is_single_col_box for it in box_items))
            self.assertTrue(all(it.box_bg == "#d9f2ff" for it in box_items))
            self.assertTrue(box_items[0].is_box_start)
            self.assertFalse(box_items[0].is_box_end)
            self.assertTrue(box_items[-1].is_box_end)
            self.assertEqual(box_items[1].paragraph.list_prefix.strip(), "•")

            multi_items = items[4:8]
            self.assertTrue(all(it.kind == "table_cell_para" and not it.is_single_col_box for it in multi_items))
            self.assertEqual((multi_items[3].row_index, multi_items[3].col_index, multi_items[3].col_count), (2, 2, 2))
            self.assertTrue(multi_items[0].is_row_start and multi_items[1].is_row_end)

            self.assertEqual(items[8].kind, "aux_para")
            self.assertEqual(items[8].section_label, "Üstbilgi")

    def test_single_bullet_edit_in_blue_box_isolates_change_and_word_spans(self):
        """Mavi kutu içindeki 4 paragraftan yalnızca değişen maddenin replace işaretlendiğini doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            old_path = os.path.join(tmp, "old.docx")
            new_path = os.path.join(tmp, "new.docx")
            old_box = _blue_box_xml(["İlk sabit madde", "Kurulum 181 test ile tamamlandı", "Son sabit madde"])
            new_box = _blue_box_xml(["İlk sabit madde", "Kurulum 434 test ile tamamlandı", "Son sabit madde"])
            _write_rich_docx(old_path, old_box)
            _write_rich_docx(new_path, new_box)

            res = compute_docx_rich_diff(old_path, new_path)
            self.assertEqual(res.error, "")
            self.assertEqual(res.changed_blocks, 1)
            self.assertEqual(res.added_blocks, 0)
            self.assertEqual(res.deleted_blocks, 0)
            self.assertEqual(res.changed_tables, 1)
            self.assertEqual(len(res.rows), 4)
            self.assertEqual([r.op for r in res.rows], ["equal", "equal", "replace", "equal"])

            rep = res.rows[2]
            self.assertEqual(rep.old_item.box_bg, "#d9f2ff")
            self.assertEqual(rep.new_item.box_bg, "#d9f2ff")
            old_changed = [rep.old_item.display_text[s:e] for s, e in rep.old_word_spans]
            new_changed = [rep.new_item.display_text[s:e] for s, e in rep.new_word_spans]
            self.assertEqual(old_changed, ["181"])
            self.assertEqual(new_changed, ["434"])

    def test_table_insertion_above_multi_col_table_preserves_alignment(self):
        """Çok sütunlu tablonun üstüne yeni kutu eklendiğinde alttaki değişmeyen hücrelerin equal kaldığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            old_path = os.path.join(tmp, "old.docx")
            new_path = os.path.join(tmp, "new.docx")
            old_tbl = _table_2x2_xml([["Sütun A", "Sütun B"], ["Değer 10", "Sabit hücre"]])
            new_tbl = _table_2x2_xml([["Sütun A", "Sütun B"], ["Değer 25", "Sabit hücre"]])
            _write_rich_docx(old_path, old_tbl)
            _write_rich_docx(new_path, _blue_box_xml(["Yeni özet notu"]) + new_tbl)

            res = compute_docx_rich_diff(old_path, new_path)
            self.assertEqual(res.error, "")
            self.assertEqual(res.added_blocks, 2)
            self.assertEqual(res.changed_blocks, 1)
            ops = [r.op for r in res.rows]
            self.assertEqual(ops[:2], ["insert", "insert"])
            self.assertEqual(ops.count("equal"), 3)
            self.assertEqual(ops.count("replace"), 1)
            rep_row = next(r for r in res.rows if r.op == "replace")
            self.assertEqual([rep_row.old_item.display_text[s:e] for s, e in rep_row.old_word_spans], ["10"])
            self.assertEqual([rep_row.new_item.display_text[s:e] for s, e in rep_row.new_word_spans], ["25"])

    def test_smart_replace_hunk_handles_insert_before_edited_bullet(self):
        """Değiştirilen bir maddenin hemen üstüne yeni madde eklendiğinde kayma olmadan eşleşme yapıldığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            old_path = os.path.join(tmp, "old.docx")
            new_path = os.path.join(tmp, "new.docx")
            old_box = _blue_box_xml(["Modül yapısı güncellendi ve doğrulandı."])
            new_box = _blue_box_xml([
                "Tamamen yeni güvenlik maddesi eklendi.",
                "Modül yapısı tamamen güncellendi ve doğrulandı.",
            ])
            _write_rich_docx(old_path, old_box)
            _write_rich_docx(new_path, new_box)

            res = compute_docx_rich_diff(old_path, new_path)
            self.assertEqual(res.error, "")
            self.assertEqual([r.op for r in res.rows], ["equal", "insert", "replace"])
            self.assertEqual(res.rows[1].new_item.display_text, "Tamamen yeni güvenlik maddesi eklendi.")
            rep = res.rows[2]
            self.assertEqual([rep.new_item.display_text[s:e].strip() for s, e in rep.new_word_spans], ["tamamen"])

    def test_media_diff_sha256_rename_unchanged_and_changed_media(self):
        """Aynı SHA-256 görselin isim kaymasında unchanged, içerik değişiminde ise changed raporlandığını doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            same_png = _make_png_bytes((20, 120, 220))
            alt_png = _make_png_bytes((220, 40, 40))

            old_path = os.path.join(tmp, "old.docx")
            new_same_name_shift = os.path.join(tmp, "shift.docx")
            new_changed_img = os.path.join(tmp, "changed.docx")

            _write_rich_docx(old_path, _inline_image_xml("rIdImg1"), media_files={"image1.png": same_png})
            _write_rich_docx(new_same_name_shift, _inline_image_xml("rIdImg1"), media_files={"image2.png": same_png})
            _write_rich_docx(new_changed_img, _inline_image_xml("rIdImg1"), media_files={"image1.png": alt_png})

            res_shift = compute_docx_rich_diff(old_path, new_same_name_shift)
            self.assertEqual(res_shift.error, "")
            self.assertEqual(res_shift.changed_media, 0)
            self.assertEqual(res_shift.added_media, 0)
            self.assertEqual(res_shift.deleted_media, 0)
            self.assertEqual(res_shift.media_diffs[0].status, "unchanged")
            self.assertTrue(res_shift.is_identical_content)
            self.assertEqual([r.op for r in res_shift.rows], ["equal"])

            res_changed = compute_docx_rich_diff(old_path, new_changed_img)
            self.assertEqual(res_changed.error, "")
            self.assertEqual(res_changed.changed_media, 1)
            self.assertFalse(res_changed.is_identical_content)
            self.assertEqual([r.op for r in res_changed.rows], ["replace"])

    def test_identical_single_side_missing_corrupt_zip_and_encrypted_ole2(self):
        """Aynı belge, tek taraflı, eksik dosya, bozuk ZIP ve şifreli OLE2 hata durumlarını doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            doc_a = os.path.join(tmp, "a.docx")
            doc_b = os.path.join(tmp, "b.docx")
            corrupt = os.path.join(tmp, "corrupt.docx")
            ole2 = os.path.join(tmp, "encrypted.docx")
            missing = os.path.join(tmp, "missing.docx")

            body = '<w:p><w:r><w:t>Sabit içerik satırı</w:t></w:r></w:p>'
            _write_rich_docx(doc_a, body)
            _write_rich_docx(doc_b, body)
            with open(corrupt, "wb") as fp:
                fp.write(b"not-a-zip-archive")
            with open(ole2, "wb") as fp:
                fp.write(OLE2_MAGIC + b"\x00" * 64)

            same_res = compute_docx_rich_diff(doc_a, doc_b)
            self.assertIsInstance(same_res, DocxRichDiffResult)
            self.assertEqual(same_res.error, "")
            self.assertTrue(same_res.is_identical_content)

            only_new = compute_docx_rich_diff(missing, doc_b)
            self.assertEqual(only_new.error, "")
            self.assertEqual(only_new.added_blocks, 1)
            self.assertEqual(only_new.rows[0].op, "insert")

            only_old = compute_docx_rich_diff(doc_a, missing)
            self.assertEqual(only_old.error, "")
            self.assertEqual(only_old.deleted_blocks, 1)
            self.assertEqual(only_old.rows[0].op, "delete")

            both_missing = compute_docx_rich_diff(missing, missing)
            self.assertTrue(bool(both_missing.error))

            corrupt_res = compute_docx_rich_diff(doc_a, corrupt)
            self.assertIn("Güncel sürüm okunamadı", corrupt_res.error)

            ole_res = compute_docx_rich_diff(ole2, doc_b)
            self.assertIn("Eski sürüm okunamadı", ole_res.error)


class TestDocxRichDiffRendererPhaseC2(unittest.TestCase):
    """Beyaz kağıt zengin Yan Yana ve Birleşik fark çizicisi Faz-C2 testleri."""

    def test_slice_runs_with_spans_splits_formatted_runs_accurately(self):
        """Biçimli run parçalarının kelime içi span aralıklarında karakter kaybı olmadan bölündüğünü doğrular."""
        runs = [
            DocxRichRun(text="Kurulum "),
            DocxRichRun(text="181", bold=True, color_hex="#ff0000"),
            DocxRichRun(text=" izole test ile bitti."),
        ]
        # '181' -> [8, 11), 'bitti' -> [27, 32)
        parts = slice_runs_with_spans(runs, [(8, 11), (27, 32)])
        rebuilt = "".join(sub for _, sub, _ in parts)
        self.assertEqual(rebuilt, "Kurulum 181 izole test ile bitti.")
        changed_texts = [sub for _, sub, is_chg in parts if is_chg]
        self.assertEqual(changed_texts, ["181", "bitti"])
        self.assertTrue(parts[1][0].bold)
        self.assertEqual(parts[1][0].color_hex, "#ff0000")

    def test_iter_filtered_rich_rows_collapses_equals_and_emits_table_ctx_hint(self):
        """Sadece Değişenler akışının değişmeyenleri daraltıp tablo bağlam ipucunu çıkardığını doğrular."""
        p_body = DocxRichParagraph(plain_text="Sabit")
        p_tbl = DocxRichParagraph(plain_text="Madde")
        it_body = RichDiffItem(paragraph=p_body, display_text="Sabit")
        it_tbl = RichDiffItem(paragraph=p_tbl, in_table=True, table_index=1, section_label="Tablo 1", display_text="Madde")
        rows = [
            DocxRichDiffRow("equal", 1, 1, it_body, it_body),
            DocxRichDiffRow("equal", 2, 2, it_body, it_body),
            DocxRichDiffRow("replace", 3, 3, it_tbl, it_tbl),
            DocxRichDiffRow("equal", 4, 4, it_tbl, it_tbl),
        ]
        stream = list(iter_filtered_rich_rows(rows, only_changed=True))
        self.assertEqual(stream[0], ("collapsed", 2))
        self.assertEqual(stream[1], ("ctx_hint", "Tablo 1"))
        self.assertEqual(stream[2][0], "row")
        self.assertEqual(stream[2][1].op, "replace")
        self.assertEqual(stream[3], ("collapsed", 1))

    def test_renderer_side_by_side_white_paper_color_priority_marks_and_pad(self):
        """Yan Yana çizicide beyaz kağıt, diff/belge renk önceliği, kelime vurgusu, pad ve markları doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            old_path = os.path.join(tmp, "old.docx")
            new_path = os.path.join(tmp, "new.docx")
            green_hdr = (
                '<w:p><w:pPr><w:shd w:val="clear" w:fill="D9F2D0"/></w:pPr>'
                '<w:r><w:rPr><w:b/><w:color w:val="38761D"/><w:sz w:val="32"/></w:rPr>'
                '<w:t>INTELLIGENT BACKUP</w:t></w:r></w:p>'
            )
            old_body = green_hdr + _blue_box_xml(["Sabit mavi kutu satırı", "Kurulum 181 test içerir", "Silinecek eski madde"])
            new_body = green_hdr + _blue_box_xml(["Sabit mavi kutu satırı", "Kurulum 434 test içerir"])
            _write_rich_docx(old_path, old_body)
            _write_rich_docx(new_path, new_body)

            diff_res = compute_docx_rich_diff(old_path, new_path)
            root = create_test_ctk_root()
            try:
                renderer = DocxRichDiffRenderer(root)
                _body, left_txt, right_txt = renderer.create_side_by_side_widgets(root, font_size=11)
                marks = renderer.render_side_by_side(
                    left_txt, right_txt, diff_res, font_size=11, old_path=old_path, new_path=new_path,
                )

                self.assertEqual(left_txt.cget("bg"), PAPER_BG)
                self.assertEqual(left_txt.cget("fg"), PAPER_FG)
                self.assertEqual(right_txt.cget("bg"), PAPER_BG)
                self.assertEqual(len(marks), 2)
                for m_l, m_r in marks:
                    self.assertTrue(left_txt.index(m_l))
                    self.assertTrue(right_txt.index(m_r))

                # Değişmeyen yeşil şerit başlıkta #d9f2d0 rengi korunur
                hdr_idx = left_txt.search("INTELLIGENT BACKUP", "1.0", stopindex="end")
                self.assertTrue(hdr_idx)
                hdr_bgs = [left_txt.tag_cget(t, "background") for t in left_txt.tag_names(hdr_idx) if t.startswith("rp_")]
                self.assertIn("#d9f2d0", hdr_bgs)

                # Değişmeyen mavi kutu maddesinde #d9f2ff korunur
                eq_idx = left_txt.search("Sabit mavi kutu", "1.0", stopindex="end")
                self.assertTrue(eq_idx)
                eq_bgs = [left_txt.tag_cget(t, "background") for t in left_txt.tag_names(eq_idx) if t.startswith("rp_")]
                self.assertIn("#d9f2ff", eq_bgs)

                # Replace satırında diff arka planı kutu arka planını örter; kelimede overstrike / bold baskındır
                w_old = left_txt.search("181", "1.0", stopindex="end")
                w_new = right_txt.search("434", "1.0", stopindex="end")
                self.assertTrue(w_old and w_new)
                l_tags = left_txt.tag_names(w_old)
                r_tags = right_txt.tag_names(w_new)
                self.assertIn("diff_word_del", l_tags)
                self.assertIn("diff_word_ins", r_tags)
                l_rp_bg = [left_txt.tag_cget(t, "background") for t in l_tags if t.startswith("rp_")]
                r_rp_bg = [right_txt.tag_cget(t, "background") for t in r_tags if t.startswith("rp_")]
                self.assertIn(DIFF_DEL_ROW_BG, l_rp_bg)
                self.assertIn(DIFF_INS_ROW_BG, r_rp_bg)
                l_dw = next(t for t in l_tags if t.startswith("dw_"))
                r_dw = next(t for t in r_tags if t.startswith("dw_"))
                self.assertEqual(left_txt.tag_cget(l_dw, "background"), DIFF_WORD_DEL_BG)
                self.assertEqual(left_txt.tag_cget(l_dw, "foreground"), DIFF_WORD_DEL_FG)
                self.assertIn("overstrike", str(left_txt.tag_cget(l_dw, "font")))
                self.assertEqual(right_txt.tag_cget(r_dw, "background"), DIFF_WORD_INS_BG)
                self.assertEqual(right_txt.tag_cget(r_dw, "foreground"), DIFF_WORD_INS_FG)
                self.assertIn("bold", str(right_txt.tag_cget(r_dw, "font")))

                # Silinen satır sağda pad bloğu üretir
                del_idx = left_txt.search("Silinecek eski madde", "1.0", stopindex="end")
                self.assertTrue(del_idx)
                self.assertIn("diff_row_del", left_txt.tag_names(del_idx))
                self.assertTrue(right_txt.tag_ranges("diff_row_pad"))
            finally:
                destroy_tk_root(root)

    def test_renderer_unified_only_changed_context_and_zoom_callback(self):
        """Birleşik çizicide Sadece Değişenler bağlam başlığını, kelime etiketlerini ve Ctrl+Scroll zoom'u doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            old_path = os.path.join(tmp, "old.docx")
            new_path = os.path.join(tmp, "new.docx")
            _write_rich_docx(old_path, _blue_box_xml(["İlk sabit satır", "Eski değer 100"]))
            _write_rich_docx(new_path, _blue_box_xml(["İlk sabit satır", "Yeni değer 200"]))

            diff_res = compute_docx_rich_diff(old_path, new_path)
            root = create_test_ctk_root()
            try:
                zoom_calls = []
                renderer = DocxRichDiffRenderer(root)
                _body, txt = renderer.create_unified_widget(root, font_size=12, on_zoom=zoom_calls.append)
                marks = renderer.render_unified(
                    txt, diff_res, font_size=12, only_changed=True, old_path=old_path, new_path=new_path,
                )
                content = txt.get("1.0", "end")
                self.assertEqual(txt.cget("bg"), PAPER_BG)
                self.assertIn("değişmeyen blok gizlendi", content)
                self.assertIn("Tablo 1", content)
                self.assertEqual(len(marks), 1)
                self.assertTrue(txt.tag_ranges("diff_word_del"))
                self.assertTrue(txt.tag_ranges("diff_word_ins"))

                class _FakeWheelEvent:
                    delta = 120

                DocxRichDiffRenderer._handle_zoom_event(_FakeWheelEvent(), zoom_calls.append)
                _FakeWheelEvent.delta = -120
                DocxRichDiffRenderer._handle_zoom_event(_FakeWheelEvent(), zoom_calls.append)
                self.assertEqual(zoom_calls, [1, -1])
            finally:
                destroy_tk_root(root)


class TestDocxRichDiffIntegrationPhaseC3(unittest.TestCase):
    """VersionDiffPreviewDialog zengin entegrasyon, 2 MB+ arka plan yükleme ve HTML raporu testleri."""

    def test_version_diff_dialog_rich_white_paper_zoom_and_modes(self):
        """Karşılaştırma penceresinin beyaz kağıt zengin görünümü, zoom ve sekme geçişlerini doğrular."""
        root = create_test_ctk_root()
        try:
            root.db = mock.MagicMock()
            root.db.get_setting.return_value = "11"
            with tempfile.TemporaryDirectory() as tmp:
                old_p = os.path.join(tmp, "eski.docx")
                new_p = os.path.join(tmp, "guncel.docx")
                hdr = '<w:p><w:pPr><w:shd w:val="clear" w:fill="D9F2D0"/></w:pPr><w:r><w:t>BAŞLIK</w:t></w:r></w:p>'
                _write_rich_docx(old_p, hdr + _blue_box_xml(["Sabit madde", "Kurulum 181 test"]) + _inline_image_xml("rIdImg1"), media_files={"image1.png": _make_png_bytes((20, 40, 200))})
                _write_rich_docx(new_p, hdr + _blue_box_xml(["Sabit madde", "Kurulum 434 test"]) + _inline_image_xml("rIdImg1"), media_files={"image1.png": _make_png_bytes((200, 40, 20))})
                entry = {
                    "file_name": "rapor.docx",
                    "relative_path": "Belgeler\\rapor.docx",
                    "source_copy_path": old_p,
                    "target_file_path": new_p,
                    "live_source_path": new_p,
                    "backup_at": "2026-12-08 18:00:00",
                    "size_bytes": os.path.getsize(old_p),
                    "file_modified_at": "2026-12-08 18:00:00",
                }
                with mock.patch("ib_ui.restore.ib_version_diff_dialog.enable_maximize_button"):
                    dlg = VersionDiffPreviewDialog(root, entry)
                root.update()

                self.assertIsInstance(dlg._docx_diff, DocxRichDiffResult)
                self.assertEqual(dlg._left_txt.cget("bg"), PAPER_BG)
                self.assertEqual(dlg._right_txt.cget("bg"), PAPER_BG)
                self.assertEqual(len(dlg._docx_change_marks), 2)
                dlg._jump_to_docx_change(1)

                dlg._on_docx_zoom_step(1)
                root.db.set_setting.assert_any_call("diff_viewer_font_size", "12")

                dlg._docx_only_changed_var.set(True)
                dlg._on_docx_filter_toggled()
                self.assertIn("Tablo 1", dlg._left_txt.get("1.0", "end"))

                dlg._on_docx_mode_switch("Birleşik")
                self.assertEqual(dlg._unified_txt.cget("bg"), PAPER_BG)

                dlg._on_docx_mode_switch("🖼️ Görseller (1)")
                self.assertGreaterEqual(len(dlg._docx_photo_refs), 1)
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)

    def test_version_diff_dialog_async_large_docx_and_early_cancel(self):
        """2 MB üstü Word belgelerinde arka plan hesaplamasını ve erken pencere kapatmada güvenli iptali doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                old_p = os.path.join(tmp, "eski.docx")
                new_p = os.path.join(tmp, "guncel.docx")
                _write_rich_docx(old_p, _blue_box_xml(["Eski metin 100"]))
                _write_rich_docx(new_p, _blue_box_xml(["Yeni metin 200"]))
                entry = {
                    "file_name": "buyuk.docx",
                    "relative_path": "Belgeler\\buyuk.docx",
                    "source_copy_path": old_p,
                    "target_file_path": new_p,
                    "live_source_path": new_p,
                    "backup_at": "2026-12-08 18:00:00",
                    "size_bytes": os.path.getsize(old_p),
                    "file_modified_at": "2026-12-08 18:00:00",
                }
                with mock.patch("ib_ui.restore.ib_version_diff_dialog.enable_maximize_button"), mock.patch(
                    "ib_ui.restore.ib_version_diff_docx.ASYNC_DOCX_DIFF_THRESHOLD_BYTES", 10
                ):
                    dlg = VersionDiffPreviewDialog(root, entry)
                    self.assertIsNotNone(dlg._docx_loading_frame)
                    ok = wait_until(lambda: dlg._docx_diff is not None and dlg._left_txt is not None, timeout_sec=5.0, on_tick=root.update)
                    self.assertTrue(ok)
                    self.assertEqual(dlg._left_txt.cget("bg"), PAPER_BG)
                    dlg.destroy()
                    root.update()

                    def _slow_diff(o_p, n_p, include_media=True):
                        time.sleep(0.08)
                        return compute_docx_rich_diff(o_p, n_p, include_media=include_media)

                    with mock.patch("ib_ui.restore.ib_version_diff_docx.compute_docx_rich_diff", side_effect=_slow_diff):
                        dlg2 = VersionDiffPreviewDialog(root, entry)
                        dlg2.destroy()
                        deadline = time.time() + 0.16
                        while time.time() < deadline:
                            root.update()
                            time.sleep(0.02)
        finally:
            destroy_tk_root(root)

    def test_html_diff_report_with_rich_diff_result_preserves_box_and_xss(self):
        """HTML raporunun DocxRichDiffResult ile kutu renklerini, kelime vurgusunu ve XSS kaçışını koruduğunu doğrular."""
        with tempfile.TemporaryDirectory() as tmp:
            old_p = os.path.join(tmp, "eski.docx")
            new_p = os.path.join(tmp, "guncel.docx")
            out_html = os.path.join(tmp, "zengin_rapor.html")
            _write_rich_docx(old_p, _blue_box_xml(["Sabit kutu <script>alert(1)</script>", "Kurulum 181 test"]))
            _write_rich_docx(new_p, _blue_box_xml(["Sabit kutu <script>alert(1)</script>", "Kurulum 434 test"]))

            diff_res = compute_docx_rich_diff(old_p, new_p)
            saved = export_docx_diff_html_report(diff_res, old_path=old_p, new_path=new_p, output_path=out_html, file_name="zengin.docx")
            with open(saved, "r", encoding="utf-8") as fh:
                html_txt = fh.read()
            tbody_html = html_txt.split("<tbody>", 1)[1]
            self.assertNotIn(" / ", tbody_html)
            self.assertIn("#d9f2ff", html_txt)
            self.assertIn("<del>181</del>", html_txt)
            self.assertIn("<ins>434</ins>", html_txt)
            self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_txt)
            self.assertNotIn("<script>alert(1)</script>", html_txt)

    def test_version_diff_dialog_encrypted_offline_and_zoom_reset(self):
        """Şifreli .docx, çevrimdışı eksik dosya, zoom sıfırlama ve değişiklik atlama döngüsünü doğrular."""
        root = create_test_ctk_root()
        try:
            root.db = mock.MagicMock()
            root.db.get_setting.return_value = "10"
            with tempfile.TemporaryDirectory() as tmp:
                enc_p = os.path.join(tmp, "sifreli.docx")
                old_p = os.path.join(tmp, "eski.docx")
                new_p = os.path.join(tmp, "guncel.docx")
                with open(enc_p, "wb") as fh:
                    fh.write(OLE2_MAGIC + b"\x00" * 64)
                _write_rich_docx(old_p, _blue_box_xml(["Birinci madde A", "İkinci madde B"]))
                _write_rich_docx(new_p, _blue_box_xml(["Birinci madde C", "İkinci madde D"]))

                base_entry = {
                    "file_name": "belge.docx",
                    "relative_path": "belge.docx",
                    "backup_at": "2026-12-08 18:45:00",
                    "file_modified_at": "2026-12-08 18:45:00",
                }
                with mock.patch("ib_ui.restore.ib_version_diff_dialog.enable_maximize_button"):
                    dlg_enc = VersionDiffPreviewDialog(root, {**base_entry, "source_copy_path": enc_p, "target_file_path": new_p, "live_source_path": new_p, "size_bytes": 72})
                    root.update()
                    self.assertTrue(bool(dlg_enc._docx_diff.error))
                    dlg_enc.destroy()

                    miss = os.path.join(tmp, "yok.docx")
                    dlg_off = VersionDiffPreviewDialog(root, {**base_entry, "source_copy_path": miss, "target_file_path": miss, "live_source_path": miss, "size_bytes": 0})
                    root.update()
                    dlg_off.destroy()

                    dlg = VersionDiffPreviewDialog(root, {**base_entry, "source_copy_path": old_p, "target_file_path": new_p, "live_source_path": new_p, "size_bytes": os.path.getsize(old_p)})
                    root.update()
                    dlg._on_docx_zoom_step(1)
                    dlg._on_docx_zoom_step(0)
                    root.db.set_setting.assert_called_with("diff_viewer_font_size", "10")
                    self.assertEqual(dlg._font_size, 10)
                    dlg._jump_to_docx_change(-1)
                    dlg._jump_to_docx_change(1)
                    dlg.destroy()
                    root.update()
        finally:
            destroy_tk_root(root)

    def test_version_diff_dialog_bw_monochrome_toggle_side_by_side_and_unified(self):
        """'S/B Metin' düğmesinin Yan Yana ve Birleşik görünümlerde belge renklerini siyah-beyaza çevirip diff vurgularını koruduğunu doğrular."""
        root = create_test_ctk_root()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                old_p, new_p = os.path.join(tmp, "eski.docx"), os.path.join(tmp, "guncel.docx")
                hdr = '<w:p><w:pPr><w:shd w:val="clear" w:fill="D9F2D0"/></w:pPr><w:r><w:rPr><w:b/><w:color w:val="38761D"/></w:rPr><w:t>YESIL BASLIK</w:t></w:r></w:p>'
                red_run = '<w:p><w:r><w:rPr><w:color w:val="FF0000"/></w:rPr><w:t>Kirmizi Sabit</w:t></w:r></w:p>'
                _write_rich_docx(old_p, hdr + red_run + _blue_box_xml(["Mavi kutu sabit", "Kurulum 181 test"]))
                _write_rich_docx(new_p, hdr + red_run + _blue_box_xml(["Mavi kutu sabit", "Kurulum 434 test"]))
                entry = {"file_name": "renkli.docx", "relative_path": "renkli.docx", "source_copy_path": old_p, "target_file_path": new_p, "live_source_path": new_p, "backup_at": "2026-12-09 10:00:00", "size_bytes": os.path.getsize(old_p), "file_modified_at": "2026-12-09 10:00:00"}
                with mock.patch("ib_ui.restore.ib_version_diff_dialog.enable_maximize_button"):
                    dlg = VersionDiffPreviewDialog(root, entry)
                root.update()
                self.assertEqual(dlg._docx_bw_btn.cget("text"), "S/B Metin")
                self.assertFalse(dlg._docx_monochrome_var.get())

                dlg._on_docx_bw_toggled()
                self.assertTrue(dlg._docx_monochrome_var.get())
                for w in (dlg._left_txt, dlg._right_txt):
                    self.assertNotIn("#d9f2d0", [w.tag_cget(t, "background") for t in w.tag_names(w.search("YESIL", "1.0"))])
                    self.assertEqual([w.tag_cget(t, "foreground") for t in w.tag_names(w.search("Kirmizi", "1.0")) if t.startswith("rr_")], [PAPER_FG])
                    self.assertNotIn("#d9f2ff", [w.tag_cget(t, "background") for t in w.tag_names(w.search("Mavi kutu", "1.0"))])
                self.assertTrue(dlg._left_txt.tag_ranges("diff_word_del"))
                self.assertTrue(dlg._right_txt.tag_ranges("diff_word_ins"))

                dlg._on_docx_mode_switch("Birleşik")
                self.assertEqual([dlg._unified_txt.tag_cget(t, "foreground") for t in dlg._unified_txt.tag_names(dlg._unified_txt.search("Kirmizi", "1.0")) if t.startswith("rr_")], [PAPER_FG])
                self.assertTrue(dlg._unified_txt.tag_ranges("diff_word_del"))
                self.assertTrue(dlg._unified_txt.tag_ranges("diff_word_ins"))

                dlg._on_docx_bw_toggled()
                self.assertFalse(dlg._docx_monochrome_var.get())
                dlg._on_docx_mode_switch("Yan Yana")
                self.assertIn("#d9f2d0", [dlg._left_txt.tag_cget(t, "background") for t in dlg._left_txt.tag_names(dlg._left_txt.search("YESIL", "1.0"))])
                dlg.destroy()
                root.update()
        finally:
            destroy_tk_root(root)


if __name__ == "__main__":
    unittest.main()
