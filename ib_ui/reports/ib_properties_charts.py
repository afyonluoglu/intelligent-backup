from ib_core.ib_mtp_service import MTPService
from ib_core.ib_properties_export import PropertiesExporter

PROPERTIES_CHART_FONT_SIZE = 13


class PropertiesChartRenderer:
    """Klasör Özellikleri için Tkinter Canvas üzerinde koyu temalı Halka, Yatay Bar, Yaş ve İnteraktif Treemap çizer."""

    PALETTE = [
        "#42a5f5", "#66bb6a", "#ffa726", "#ab47bc",
        "#26c6da", "#ec407a", "#ffca28", "#7e57c2",
        "#26a69a", "#ef5350", "#5c6bc0", "#8d6e63"
    ]

    fmt_num = staticmethod(PropertiesExporter.fmt_num)

    @staticmethod
    def _draw_empty(canvas, title, msg="Veri bulunamadı"):
        """Veri olmadığında grafik alanında bilgilendirici boş durum metni çizer."""
        canvas.delete("all")
        w = max(canvas.winfo_width(), 240)
        h = max(canvas.winfo_height(), 160)
        canvas.create_text(12, 10, text=title, anchor="nw", fill="#e0e0e0", font=("Segoe UI", PROPERTIES_CHART_FONT_SIZE, "bold"))
        canvas.create_text(w / 2, h / 2 + 6, text=msg, fill="#90a4ae", font=("Segoe UI", PROPERTIES_CHART_FONT_SIZE))

    @classmethod
    def draw_type_donut(cls, canvas, type_bytes, total_bytes):
        """İçerik türlerinin bayt bazlı dağılımını halka grafik ve lejand olarak çizer."""
        items = sorted((type_bytes or {}).items(), key=lambda kv: kv[1], reverse=True)
        items = [(k, v) for k, v in items if v > 0]
        if not items or total_bytes <= 0:
            cls._draw_empty(canvas, "🍩 İçerik Türü Dağılımı (Boyut)")
            return

        canvas.delete("all")
        w = max(canvas.winfo_width(), 360)
        h = max(canvas.winfo_height(), 200)
        canvas.create_text(12, 10, text="🍩 İçerik Türü Dağılımı (Boyut)", anchor="nw", fill="#e0e0e0", font=("Segoe UI", PROPERTIES_CHART_FONT_SIZE, "bold"))

        cx = min(w * 0.28, 125)
        cy = (h + 24) / 2
        r = max(38, min(cx - 20, (h - 52) / 2))
        top_items = items[:6]
        other_sum = sum(v for _, v in items[6:])
        if other_sum > 0:
            top_items.append(("Diğer", other_sum))

        start_ang = 90.0
        for idx, (label, val) in enumerate(top_items):
            extent = -(val / total_bytes) * 360.0
            color = cls.PALETTE[idx % len(cls.PALETTE)]
            if abs(extent) >= 359.9:
                canvas.create_oval(cx - r, cy - r, cx + r, cy + r, fill=color, outline="#1e1e1e", width=2)
            else:
                canvas.create_arc(
                    cx - r, cy - r, cx + r, cy + r,
                    start=start_ang, extent=extent, fill=color, outline="#1e1e1e", width=2
                )
            start_ang += extent

        ir = r * 0.54
        canvas.create_oval(cx - ir, cy - ir, cx + ir, cy + ir, fill="#23272e", outline="")
        canvas.create_text(
            cx, cy, text=MTPService.format_file_size(total_bytes),
            fill="#ffffff", font=("Segoe UI", PROPERTIES_CHART_FONT_SIZE, "bold")
        )

        lx = cx + r + 22
        ly = 42
        for idx, (label, val) in enumerate(top_items):
            if ly > h - 18:
                break
            color = cls.PALETTE[idx % len(cls.PALETTE)]
            pct = (val / total_bytes) * 100.0
            canvas.create_rectangle(lx, ly + 3, lx + 12, ly + 15, fill=color, outline="")
            txt = f"{label}: {MTPService.format_file_size(val)} (%{pct:.1f})"
            canvas.create_text(lx + 18, ly + 9, text=txt, anchor="w", fill="#cfd8dc", font=("Segoe UI", PROPERTIES_CHART_FONT_SIZE))
            ly += 24

    @classmethod
    def draw_subfolders_bar(cls, canvas, subfolders_map, total_bytes):
        """En çok yer kaplayan ilk 7 alt klasörü yatay bar grafik olarak çizer."""
        items = sorted((subfolders_map or {}).items(), key=lambda kv: kv[1]["bytes"], reverse=True)[:7]
        items = [(k, v) for k, v in items if v["bytes"] > 0]
        if not items:
            cls._draw_empty(canvas, "📊 En Büyük Alt Klasörler")
            return

        canvas.delete("all")
        w = max(canvas.winfo_width(), 360)
        h = max(canvas.winfo_height(), 200)
        canvas.create_text(12, 10, text="📊 En Büyük Alt Klasörler", anchor="nw", fill="#e0e0e0", font=("Segoe UI", PROPERTIES_CHART_FONT_SIZE, "bold"))

        max_b = max(v["bytes"] for _, v in items) or 1
        label_w = min(145, w * 0.34)
        right_pad = 130
        bar_area_w = max(60, w - label_w - right_pad - 20)
        y = 40
        row_h = max(22, min(28, int((h - 50) / len(items))))

        for idx, (name, info) in enumerate(items):
            b = info["bytes"]
            pct = (b / total_bytes) * 100.0 if total_bytes > 0 else 0.0
            disp_name = name if len(name) <= 16 else name[:13] + "..."
            canvas.create_text(12, y + row_h / 2, text=disp_name, anchor="w", fill="#cfd8dc", font=("Segoe UI", PROPERTIES_CHART_FONT_SIZE))

            bx1 = label_w + 10
            bw = max(4, (b / max_b) * bar_area_w)
            color = cls.PALETTE[idx % len(cls.PALETTE)]
            canvas.create_rectangle(bx1, y + 4, bx1 + bw, y + row_h - 4, fill=color, outline="")

            val_txt = f"{MTPService.format_file_size(b)} (%{pct:.1f})"
            canvas.create_text(bx1 + bw + 8, y + row_h / 2, text=val_txt, anchor="w", fill="#b0bec5", font=("Segoe UI", PROPERTIES_CHART_FONT_SIZE))
            y += row_h

    @classmethod
    def draw_age_bar(cls, canvas, age_buckets):
        """Dosya yaşı dağılımını sütun grafik olarak çizer."""
        order = [
            ("7d", "≤7 Gün"),
            ("1_6m", "1–6 Ay"),
            ("6_12m", "6–12 Ay"),
            ("1_3y", "1–3 Yıl"),
            ("3y_plus", "3+ Yıl"),
        ]
        buckets = age_buckets or {}
        if not any(buckets.get(k, [0, 0])[0] > 0 for k, _ in order):
            cls._draw_empty(canvas, "⏳ Dosya Yaşı Dağılımı")
            return

        canvas.delete("all")
        w = max(canvas.winfo_width(), 380)
        h = max(canvas.winfo_height(), 190)
        canvas.create_text(12, 10, text="⏳ Dosya Yaşı Dağılımı (Adet & Boyut)", anchor="nw", fill="#e0e0e0", font=("Segoe UI", PROPERTIES_CHART_FONT_SIZE, "bold"))

        max_cnt = max((buckets.get(k, [0, 0])[0] for k, _ in order), default=1) or 1
        top_pad, bot_pad = 44, 34
        plot_h = max(40, h - top_pad - bot_pad)
        col_w = (w - 40) / len(order)

        for idx, (key, lbl) in enumerate(order):
            cnt, b_tot = buckets.get(key, [0, 0])
            cx = 20 + idx * col_w + col_w / 2
            bw = min(56, col_w * 0.56)
            bh = (cnt / max_cnt) * plot_h if cnt > 0 else 0
            y2 = h - bot_pad
            y1 = y2 - max(2 if cnt > 0 else 0, bh)
            color = cls.PALETTE[idx % len(cls.PALETTE)]
            if cnt > 0:
                canvas.create_rectangle(cx - bw / 2, y1, cx + bw / 2, y2, fill=color, outline="")
                canvas.create_text(
                    cx, y1 - 10, text=f"{cls.fmt_num(cnt)} ({MTPService.format_file_size(b_tot)})",
                    fill="#cfd8dc", font=("Segoe UI", PROPERTIES_CHART_FONT_SIZE, "bold")
                )
            canvas.create_text(cx, y2 + 16, text=lbl, fill="#b0bec5", font=("Segoe UI", PROPERTIES_CHART_FONT_SIZE))

    @classmethod
    def draw_treemap(cls, canvas, stats, hover_cb=None, click_cb=None):
        """En büyük alt klasörleri ve dosya gruplarını etkileşimli ve tıklanabilir Treemap dikdörtgenleri olarak çizer."""
        total_bytes = stats.get("bytes", 0)
        sub_map = stats.get("subfolders_map", {}) or {}
        nodes = []
        top_sub_names = set()
        used_sub_bytes = 0
        used_sub_files = 0
        for name, info in sorted(sub_map.items(), key=lambda kv: kv[1]["bytes"], reverse=True)[:14]:
            if info["bytes"] > 0:
                nodes.append((name, info["bytes"], info["files"], False))
                top_sub_names.add(name)
                used_sub_bytes += info["bytes"]
                used_sub_files += int(info.get("files", 0) or 0)

        rem_bytes = max(0, total_bytes - used_sub_bytes)
        rem_files = max(0, int(stats.get("files", 0) or 0) - used_sub_files)
        if rem_bytes > 0:
            nodes.append(("Kök / Diğer Öğeler", rem_bytes, rem_files, True))

        if not nodes or total_bytes <= 0:
            cls._draw_empty(canvas, "🗺️ İnteraktif Treemap")
            return

        canvas.delete("all")
        w = max(canvas.winfo_width(), 460)
        h = max(canvas.winfo_height(), 280)
        pad = 10

        rects = []
        cls._slice_treemap(nodes, pad, pad, w - pad * 2, h - pad * 2, rects)
        default_hint = (
            "Fareyi kutuların üzerine getirin; kapsamındaki dosyaları görmek için bir kutuya tıklayın."
            if click_cb
            else "Fareyi kutuların üzerine getirerek detayları görün."
        )

        for idx, (x, y, rw, rh, label, b_val, f_cnt, is_other) in enumerate(rects):
            color = cls.PALETTE[idx % len(cls.PALETTE)]
            tag = f"tm_{idx}"
            rect_id = canvas.create_rectangle(
                x, y, x + rw, y + rh, fill=color, outline="#1e1e1e", width=2, tags=(tag,)
            )
            pct = (b_val / total_bytes) * 100.0
            if rw >= 68 and rh >= 32:
                short_lbl = label if len(label) <= int(rw / 9) else label[:max(3, int(rw / 9) - 2)] + ".."
                canvas.create_text(
                    x + 6, y + 6, text=short_lbl, anchor="nw", fill="#111111",
                    font=("Segoe UI", PROPERTIES_CHART_FONT_SIZE, "bold"), tags=(tag,)
                )
                if rh >= 52:
                    canvas.create_text(
                        x + 6, y + 28, text=f"{MTPService.format_file_size(b_val)} (%{pct:.1f})",
                        anchor="nw", fill="#1b1b1b", font=("Segoe UI", PROPERTIES_CHART_FONT_SIZE), tags=(tag,)
                    )

            node_info = {
                "label": label,
                "bytes": b_val,
                "files": f_cnt,
                "total_bytes": total_bytes,
                "pct": pct,
                "is_other": bool(is_other),
                "top_sub_names": set(top_sub_names),
            }
            if hover_cb or click_cb:
                cnt_txt = f" | {cls.fmt_num(f_cnt)} dosya" if f_cnt > 0 else ""
                click_hint = "  •  Detay için tıklayın" if click_cb else ""
                msg = f"📦 {label}  —  {MTPService.format_file_size(b_val)} (%{pct:.1f}){cnt_txt}{click_hint}"

                def _on_enter(_e, m=msg, rid=rect_id):
                    if click_cb:
                        canvas.configure(cursor="hand2")
                        canvas.itemconfigure(rid, outline="#ffffff")
                    if hover_cb:
                        hover_cb(m)

                def _on_leave(_e, rid=rect_id):
                    if click_cb:
                        canvas.configure(cursor="")
                        canvas.itemconfigure(rid, outline="#1e1e1e")
                    if hover_cb:
                        hover_cb(default_hint)

                canvas.tag_bind(tag, "<Enter>", _on_enter)
                if hover_cb:
                    canvas.tag_bind(tag, "<Motion>", lambda _e, m=msg: hover_cb(m))
                canvas.tag_bind(tag, "<Leave>", _on_leave)
            if click_cb:
                canvas.tag_bind(tag, "<Button-1>", lambda _e, ni=node_info: click_cb(ni))

    @classmethod
    def _slice_treemap(cls, items, x, y, w, h, out_rects):
        """Özyinelemeli ikiye bölme (Binary/Slice) ile orantılı Treemap dikdörtgenleri hesaplar."""
        if not items or w <= 2 or h <= 2:
            return
        if len(items) == 1:
            entry = items[0]
            if len(entry) >= 4:
                name, b_val, f_cnt, is_other = entry[0], entry[1], entry[2], bool(entry[3])
            else:
                name, b_val, f_cnt = entry[0], entry[1], entry[2]
                is_other = False
            out_rects.append((x, y, w, h, name, b_val, f_cnt, is_other))
            return

        total = sum(it[1] for it in items) or 1
        half = total / 2.0
        acc = 0
        split_idx = 1
        for i, it in enumerate(items[:-1], start=1):
            acc += it[1]
            split_idx = i
            if acc >= half:
                break

        left_items = items[:split_idx]
        right_items = items[split_idx:]
        left_ratio = sum(it[1] for it in left_items) / total

        if w >= h:
            lw = w * left_ratio
            cls._slice_treemap(left_items, x, y, lw, h, out_rects)
            cls._slice_treemap(right_items, x + lw, y, w - lw, h, out_rects)
        else:
            lh = h * left_ratio
            cls._slice_treemap(left_items, x, y, w, lh, out_rects)
            cls._slice_treemap(right_items, x, y + lh, w, h - lh, out_rects)
