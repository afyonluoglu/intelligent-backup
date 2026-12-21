import csv
import html
from datetime import datetime
from ib_core.ib_format_utils import format_number_tr
from ib_core.ib_mtp_service import MTPService


class PropertiesExporter:
    """Klasör Özellikleri tarama sonuçlarını Panoya, Excel uyumlu CSV'ye ve modern HTML raporuna aktaran sınıf."""

    fmt_num = staticmethod(format_number_tr)

    @staticmethod
    def _sanitize_csv_cell(val):
        """Excel/Calc formül enjeksiyonuna karşı tehlikeli önek (=, +, -, @, tab, CR, LF ve boşluk sonrası) taşıyan hücreleri sterilize eder."""
        if val is None:
            return ""
        text = str(val)
        if not text or text == "-":
            return text
        stripped = text.lstrip(" \t\r\n")
        if text[0] in ("=", "+", "-", "@", "\t", "\r", "\n") or (stripped and stripped != "-" and stripped[0] in ("=", "+", "-", "@")):
            return "'" + text
        return text

    @classmethod
    def build_clipboard_summary(cls, folder_title, loc_str, stats):
        """Tarama özetini panoya kopyalanabilir düz metin olarak oluşturur."""
        tot_b = stats.get("bytes", 0)
        excl_f = stats.get("excluded_dot_files", 0) + stats.get("excluded_hidden_files", 0)
        excl_b = stats.get("excluded_dot_bytes", 0) + stats.get("excluded_hidden_bytes", 0)
        bkp_f = max(0, stats.get("files", 0) - excl_f)
        bkp_b = max(0, tot_b - excl_b)

        lines = [
            f"Klasör: {folder_title}",
            f"Konum: {loc_str}",
            f"Toplam Dosya: {cls.fmt_num(stats.get('files', 0))}",
            f"Alt Klasör: {cls.fmt_num(stats.get('folders', 0))}",
            f"Toplam Boyut: {MTPService.format_file_size(tot_b)} ({cls.fmt_num(tot_b)} bayt)",
            f"Yedeklenebilir: {cls.fmt_num(bkp_f)} dosya ({MTPService.format_file_size(bkp_b)})",
            f"Tarih Aralığı: {stats.get('min_date') or '-'} -> {stats.get('max_date') or '-'}",
            (
                f"Sağlık: Boş Klasör={cls.fmt_num(stats.get('empty_folder_count', 0))}, "
                f"0 B={cls.fmt_num(stats.get('zero_byte_count', 0))}, "
                f">260 Krk={cls.fmt_num(stats.get('long_path_count', 0))}"
            ),
        ]
        return "\n".join(lines)

    @classmethod
    def export_csv(cls, file_path, folder_title, loc_str, stats, duplicate_groups=None, wasted_bytes=0):
        """Tüm istatistik ve tabloları UTF-8 BOM (Excel uyumlu) CSV dosyasına yazar."""
        tot_b = stats.get("bytes", 0)
        with open(file_path, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")

            def _write_row(cells):
                w.writerow([cls._sanitize_csv_cell(c) for c in cells])

            _write_row(["Bölüm", "Alan / Öğe", "Adet / Değer", "Boyut", "Ek Bilgi"])
            _write_row(["Genel Özet", "Klasör", folder_title, "", loc_str])
            _write_row(["Genel Özet", "Toplam Dosya", cls.fmt_num(stats.get("files", 0)), MTPService.format_file_size(tot_b), f"{cls.fmt_num(tot_b)} bayt"])
            _write_row(["Genel Özet", "Alt Klasör", cls.fmt_num(stats.get("folders", 0)), "", ""])
            _write_row(["Genel Özet", "Tarih Aralığı", f"{stats.get('min_date') or '-'} -> {stats.get('max_date') or '-'}", "", ""])
            _write_row([])

            _write_row(["Alt Klasörler", "Klasör Adı", "Dosya Sayısı", "Toplam Boyut", "Pay %"])
            for name, info in sorted((stats.get("subfolders_map") or {}).items(), key=lambda kv: kv[1]["bytes"], reverse=True):
                pct = (info["bytes"] / tot_b * 100.0) if tot_b > 0 else 0.0
                _write_row(["Alt Klasör", name, cls.fmt_num(info["files"]), MTPService.format_file_size(info["bytes"]), f"%{pct:.1f}"])
            _write_row([])

            _write_row(["Top 50 Dosya", "Dosya Adı", "Göreli Yol", "Boyut", "Tarih"])
            for fsize, _tie, fname, rel_p, _full_p, d_str in sorted(stats.get("top_files", []), key=lambda x: x[0], reverse=True):
                _write_row(["Top Dosya", fname, rel_p, MTPService.format_file_size(fsize), d_str])
            _write_row([])

            _write_row(["Uzantılar", "Uzantı", "Dosya Adedi", "Toplam Boyut", "Pay %"])
            for ext_k, info in sorted((stats.get("ext_stats") or {}).items(), key=lambda kv: kv[1]["bytes"], reverse=True):
                pct = (info["bytes"] / tot_b * 100.0) if tot_b > 0 else 0.0
                _write_row(["Uzantı", ext_k, cls.fmt_num(info["count"]), MTPService.format_file_size(info["bytes"]), f"%{pct:.1f}"])

            if duplicate_groups:
                _write_row([])
                _write_row(["Çift Dosyalar", "Grup / Hash", "Dosya Yolu", "Boyut", f"Gereksiz Toplam: {MTPService.format_file_size(wasted_bytes)}"])
                for g_idx, (h_short, fsize, paths) in enumerate(duplicate_groups, start=1):
                    for p in paths:
                        _write_row(["Çift Dosya", f"#{g_idx} ({h_short})", p, MTPService.format_file_size(fsize), ""])

    @classmethod
    def export_html(cls, file_path, folder_title, loc_str, stats, duplicate_groups=None, wasted_bytes=0):
        """Koyu/modern CSS tasarımlı tek dosyalık HTML analiz raporu üretir."""
        tot_b = stats.get("bytes", 0)
        esc = html.escape

        sub_rows = []
        for name, info in sorted((stats.get("subfolders_map") or {}).items(), key=lambda kv: kv[1]["bytes"], reverse=True)[:30]:
            pct = (info["bytes"] / tot_b * 100.0) if tot_b > 0 else 0.0
            sub_rows.append(
                f"<tr><td>{esc(name)}</td><td class='num'>{cls.fmt_num(info['files'])}</td>"
                f"<td class='num'>{esc(MTPService.format_file_size(info['bytes']))}</td><td class='num'>%{pct:.1f}</td></tr>"
            )

        top_rows = []
        for fsize, _tie, fname, rel_p, _full_p, d_str in sorted(stats.get("top_files", []), key=lambda x: x[0], reverse=True):
            top_rows.append(
                f"<tr><td>{esc(fname)}</td><td>{esc(rel_p)}</td>"
                f"<td class='num'>{esc(MTPService.format_file_size(fsize))}</td><td>{esc(d_str)}</td></tr>"
            )

        ext_rows = []
        for ext_k, info in sorted((stats.get("ext_stats") or {}).items(), key=lambda kv: kv[1]["bytes"], reverse=True)[:40]:
            pct = (info["bytes"] / tot_b * 100.0) if tot_b > 0 else 0.0
            ext_rows.append(
                f"<tr><td>{esc(ext_k)}</td><td class='num'>{cls.fmt_num(info['count'])}</td>"
                f"<td class='num'>{esc(MTPService.format_file_size(info['bytes']))}</td><td class='num'>%{pct:.1f}</td></tr>"
            )

        dup_section = ""
        if duplicate_groups:
            d_rows = []
            for g_idx, (h_short, fsize, paths) in enumerate(duplicate_groups[:100], start=1):
                sz_s = MTPService.format_file_size(fsize)
                for p in paths:
                    d_rows.append(f"<tr><td>#{g_idx} ({esc(h_short)})</td><td class='num'>{esc(sz_s)}</td><td>{esc(p)}</td></tr>")
            dup_section = (
                f"<h2>👯 Çift Dosyalar (Gereksiz Alan: {esc(MTPService.format_file_size(wasted_bytes))})</h2>"
                f"<table><thead><tr><th>Grup</th><th>Boyut</th><th>Tam Yol</th></tr></thead>"
                f"<tbody>{''.join(d_rows)}</tbody></table>"
            )

        html_doc = f"""<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8">
<title>Klasör Analiz Raporu — {esc(folder_title)}</title>
<style>
body{{font-family:'Segoe UI',sans-serif;background:#181b20;color:#e0e0e0;margin:28px;line-height:1.5}}
h1{{color:#90caf9;margin-bottom:4px}} h2{{color:#a5d6a7;margin-top:26px;border-bottom:1px solid #333;padding-bottom:4px}}
.meta{{color:#90a4ae;font-size:13px;margin-bottom:18px}}
.cards{{display:flex;gap:14px;flex-wrap:wrap;margin-bottom:18px}}
.card{{background:#23272e;padding:12px 18px;border-radius:8px;min-width:170px}}
.card .lbl{{color:#90a4ae;font-size:12px}} .card .val{{font-size:18px;font-weight:bold;color:#fff}}
table{{width:100%;border-collapse:collapse;background:#23272e;border-radius:6px;overflow:hidden;font-size:13px}}
th{{background:#333942;text-align:left;padding:8px 10px;color:#fff}}
td{{padding:7px 10px;border-top:1px solid #2e343d}} td.num{{text-align:right;font-variant-numeric:tabular-nums}}
</style></head><body>
<h1>📋 {esc(folder_title)}</h1>
<div class="meta">Konum: {esc(loc_str)} &nbsp;|&nbsp; Oluşturulma: {datetime.now():%Y-%m-%d %H:%M}</div>
<div class="cards">
  <div class="card"><div class="lbl">Toplam Dosya</div><div class="val">{cls.fmt_num(stats.get('files', 0))}</div></div>
  <div class="card"><div class="lbl">Alt Klasör</div><div class="val">{cls.fmt_num(stats.get('folders', 0))}</div></div>
  <div class="card"><div class="lbl">Toplam Boyut</div><div class="val">{esc(MTPService.format_file_size(tot_b))}</div></div>
  <div class="card"><div class="lbl">Sağlık (Boş / 0B / &gt;260)</div><div class="val">{cls.fmt_num(stats.get('empty_folder_count',0))} / {cls.fmt_num(stats.get('zero_byte_count',0))} / {cls.fmt_num(stats.get('long_path_count',0))}</div></div>
</div>
<h2>📁 En Büyük Alt Klasörler</h2>
<table><thead><tr><th>Alt Klasör</th><th>Dosya</th><th>Boyut</th><th>Pay</th></tr></thead><tbody>{''.join(sub_rows) or '<tr><td colspan="4">Veri yok</td></tr>'}</tbody></table>
<h2>🏆 En Büyük 50 Dosya</h2>
<table><thead><tr><th>Dosya</th><th>Göreli Yol</th><th>Boyut</th><th>Tarih</th></tr></thead><tbody>{''.join(top_rows) or '<tr><td colspan="4">Veri yok</td></tr>'}</tbody></table>
<h2>🧩 Uzantı Dağılımı</h2>
<table><thead><tr><th>Uzantı</th><th>Adet</th><th>Boyut</th><th>Pay</th></tr></thead><tbody>{''.join(ext_rows) or '<tr><td colspan="4">Veri yok</td></tr>'}</tbody></table>
{dup_section}
</body></html>"""
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(html_doc)
