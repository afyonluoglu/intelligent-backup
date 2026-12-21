from ib_core.ib_mtp_service import MTPService


class ReportChartRenderer:
    """Tkinter Canvas üzerinde koyu temaya uyumlu sütun, halka, yığılmış bar ve yatay bar grafiklerini çizen sınıf."""

    PALETTE = [
        "#42a5f5", "#66bb6a", "#ffa726", "#ab47bc",
        "#26c6da", "#ec407a", "#ffca28", "#7e57c2",
        "#26a69a", "#ef5350", "#5c6bc0", "#8d6e63"
    ]
    CHART_FONT_SIZE = 12
    STACKED_SAVINGS_FONT_SIZE = 14

    @staticmethod
    def _draw_empty_state(canvas, width, height, title, msg="Henüz görüntülenecek veri bulunmuyor"):
        """Veri olmadığında grafik alanında bilgilendirici boş durum mesajı çizer."""
        canvas.delete("all")
        if title:
            canvas.create_text(
                16, 16, text=title, anchor="nw",
                fill="#e0e0e0", font=("Segoe UI", 11, "bold")
            )
        canvas.create_text(
            width / 2, height / 2 + 8,
            text=f"📊 {msg}",
            fill="#888888",
            font=("Segoe UI", 11)
        )

    @classmethod
    def draw_vertical_bar_chart(cls, canvas, items, title, value_key="value",
                                label_key="label", sub_key=None,
                                value_formatter=None, bar_color="#42a5f5"):
        """Dikey sütun/trend grafiği çizer (Zaman serisi, yıllık medya tüneli ve hız trendi için)."""
        canvas.update_idletasks()
        w = max(canvas.winfo_width(), 380)
        h = max(canvas.winfo_height(), 230)
        canvas.delete("all")

        if not items:
            cls._draw_empty_state(canvas, w, h, title)
            return

        if value_formatter is None:
            value_formatter = lambda v: str(v)

        canvas.create_text(16, 12, text=title, anchor="nw", fill="#ffffff", font=("Segoe UI", cls.CHART_FONT_SIZE, "bold"))

        top_pad = 86
        bottom_pad = 52
        left_pad = 96
        right_pad = 24
        plot_w = max(w - left_pad - right_pad, 100)
        plot_h = max(h - top_pad - bottom_pad, 80)

        max_val = max(float(it.get(value_key, 0) or 0) for it in items)
        if max_val <= 0:
            max_val = 1.0

        # Yatay kılavuz çizgileri
        for step in range(5):
            ratio = step / 4.0
            y = top_pad + plot_h - (ratio * plot_h)
            grid_val = max_val * ratio
            canvas.create_line(left_pad, y, left_pad + plot_w, y, fill="#333333", dash=(3, 3))
            canvas.create_text(
                left_pad - 8, y,
                text=value_formatter(grid_val),
                anchor="e",
                fill="#9e9e9e",
                font=("Segoe UI", cls.CHART_FONT_SIZE)
            )

        n = len(items)
        slot_w = plot_w / n
        bar_w = min(max(slot_w * 0.58, 12), 54)

        prev_cx, prev_cy = None, None
        for idx, it in enumerate(items):
            val = float(it.get(value_key, 0) or 0)
            ratio = min(max(val / max_val, 0.0), 1.0)
            bh = max(ratio * plot_h, 3 if val > 0 else 0)

            cx = left_pad + (idx + 0.5) * slot_w
            x1 = cx - bar_w / 2
            x2 = cx + bar_w / 2
            y2 = top_pad + plot_h
            y1 = y2 - bh

            color = it.get("color") or bar_color
            canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline="#1e1e1e", width=1)

            # Değer etiketi
            val_text = value_formatter(val)
            if sub_key and it.get(sub_key) is not None:
                val_text = f"{val_text}\n({it.get(sub_key)})"
            canvas.create_text(
                cx, max(y1 - 4, top_pad - 4),
                text=val_text,
                anchor="s",
                justify="center",
                fill="#bbdefb",
                font=("Segoe UI", cls.CHART_FONT_SIZE, "bold")
            )

            # Alt eksen etiketi
            lbl = str(it.get(label_key, ""))
            if len(lbl) > 12 and n > 7:
                lbl = lbl[-10:]
            canvas.create_text(
                cx, y2 + 10,
                text=lbl,
                anchor="n",
                fill="#cccccc",
                font=("Segoe UI", cls.CHART_FONT_SIZE)
            )

            # Trend çizgisi noktası
            cy = y1
            if prev_cx is not None:
                canvas.create_line(prev_cx, prev_cy, cx, cy, fill="#ffd54f", width=2)
            canvas.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill="#ffd54f", outline="#222222")
            prev_cx, prev_cy = cx, cy

    @classmethod
    def draw_donut_chart(cls, canvas, slices, title, center_title="", value_formatter=None):
        """Sağ tarafında açıklamalı lejandı olan halka (donut) grafiği çizer."""
        canvas.update_idletasks()
        w = max(canvas.winfo_width(), 360)
        h = max(canvas.winfo_height(), 230)
        canvas.delete("all")

        total = sum(float(s.get("value", 0) or 0) for s in slices)
        if not slices or total <= 0:
            cls._draw_empty_state(canvas, w, h, title)
            return

        if value_formatter is None:
            value_formatter = lambda v: str(int(v))

        canvas.create_text(16, 12, text=title, anchor="nw", fill="#ffffff", font=("Segoe UI", 11, "bold"))

        avail_h = h - 46
        radius = min(max(int(min(w * 0.36, avail_h) * 0.42), 48), 92)
        cx = 24 + radius + 10
        cy = 40 + avail_h / 2

        start_angle = 90.0
        non_zero_slices = [s for s in slices if float(s.get("value", 0) or 0) > 0]

        for idx, s in enumerate(non_zero_slices):
            val = float(s.get("value", 0) or 0)
            extent = -360.0 * (val / total)
            color = s.get("color") or cls.PALETTE[idx % len(cls.PALETTE)]
            if len(non_zero_slices) == 1:
                canvas.create_oval(
                    cx - radius, cy - radius, cx + radius, cy + radius,
                    fill=color, outline="#222222", width=2
                )
            else:
                canvas.create_arc(
                    cx - radius, cy - radius, cx + radius, cy + radius,
                    start=start_angle, extent=extent,
                    fill=color, outline="#222222", width=2, style="pieslice"
                )
            start_angle += extent

        # İç boşluk (Donut deliği)
        inner_r = int(radius * 0.56)
        canvas.create_oval(
            cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r,
            fill="#222222", outline="#222222"
        )
        center_txt = center_title or value_formatter(total)
        canvas.create_text(
            cx, cy,
            text=center_txt,
            justify="center",
            fill="#ffffff",
            font=("Segoe UI", 11, "bold")
        )

        # Sağ Lejand Alanı
        leg_x = cx + radius + 22
        leg_y = 44
        row_h = min(max(int(avail_h / max(len(non_zero_slices), 1)), 24), 34)

        for idx, s in enumerate(non_zero_slices[:8]):
            val = float(s.get("value", 0) or 0)
            pct = (val / total) * 100.0
            color = s.get("color") or cls.PALETTE[idx % len(cls.PALETTE)]
            lbl = str(s.get("label", ""))
            extra = s.get("extra", "")
            extra_str = f" • {extra}" if extra else ""

            y_pos = leg_y + idx * row_h
            canvas.create_rectangle(leg_x, y_pos + 2, leg_x + 14, y_pos + 16, fill=color, outline="")
            canvas.create_text(
                leg_x + 22, y_pos + 9,
                text=f"{lbl}: %{pct:.1f} ({value_formatter(val)}{extra_str})",
                anchor="w",
                fill="#e0e0e0",
                font=("Segoe UI", cls.CHART_FONT_SIZE)
            )

    @classmethod
    def draw_horizontal_bar_chart(cls, canvas, items, title, value_key="bytes",
                                  label_key="label", count_key="count",
                                  value_formatter=None):
        """Yatay orantısal çubuk grafiği çizer (En aktif klasörler, uzantılar, cihaz ve profil payları için)."""
        canvas.update_idletasks()
        w = max(canvas.winfo_width(), 380)
        h = max(canvas.winfo_height(), 230)
        canvas.delete("all")

        if not items:
            cls._draw_empty_state(canvas, w, h, title)
            return

        if value_formatter is None:
            value_formatter = MTPService.format_file_size

        canvas.create_text(16, 12, text=title, anchor="nw", fill="#ffffff", font=("Segoe UI", 11, "bold"))

        top_y = 42
        avail_h = max(h - top_y - 12, 80)
        display_items = items[:10]
        n = len(display_items)
        row_h = min(max(avail_h / n, 22), 34)

        max_val = max(float(it.get(value_key, 0) or 0) for it in display_items)
        if max_val <= 0:
            max_val = 1.0

        label_col_w = min(max(int(w * 0.48), 150), 600)
        right_text_w = 185 if w >= 700 else 160
        bar_start_x = 16 + label_col_w
        bar_max_w = max(w - bar_start_x - right_text_w - 16, 60)

        for idx, it in enumerate(display_items):
            val = float(it.get(value_key, 0) or 0)
            cnt = it.get(count_key)
            raw_lbl = str(it.get(label_key, ""))
            max_lbl_chars = max(int(label_col_w / 8.5), 12)
            if len(raw_lbl) > max_lbl_chars:
                raw_lbl = "..." + raw_lbl[-(max_lbl_chars - 3):]

            y_center = top_y + idx * row_h + row_h / 2
            bar_h = min(max(row_h * 0.56, 10), 18)

            canvas.create_text(
                16, y_center,
                text=raw_lbl,
                anchor="w",
                fill="#e0e0e0",
                font=("Segoe UI", cls.CHART_FONT_SIZE)
            )

            ratio = min(max(val / max_val, 0.0), 1.0)
            bw = max(ratio * bar_max_w, 4 if val > 0 else 0)
            color = it.get("color") or cls.PALETTE[idx % len(cls.PALETTE)]

            # Arka plan izi
            canvas.create_rectangle(
                bar_start_x, y_center - bar_h / 2,
                bar_start_x + bar_max_w, y_center + bar_h / 2,
                fill="#2d2d2d", outline=""
            )
            # Dolu çubuk
            if bw > 0:
                canvas.create_rectangle(
                    bar_start_x, y_center - bar_h / 2,
                    bar_start_x + bw, y_center + bar_h / 2,
                    fill=color, outline=""
                )

            val_str = value_formatter(val)
            if cnt is not None:
                val_str = f"{val_str} ({cnt:,} ds)"
            canvas.create_text(
                bar_start_x + bar_max_w + 8, y_center,
                text=val_str,
                anchor="w",
                fill="#90caf9",
                font=("Segoe UI", cls.CHART_FONT_SIZE, "bold")
            )

    @classmethod
    def draw_stacked_savings_chart(cls, canvas, outcome, title):
        """Yeni, Güncellenen, Atlanan (Tasarruf) ve Filtrelenen dosya dağılımını hem Adet hem Boyut olarak yığılmış çubukla çizer."""
        canvas.update_idletasks()
        w = max(canvas.winfo_width(), 380)
        h = max(canvas.winfo_height(), 220)
        canvas.delete("all")

        new_c = int(outcome.get("new_count", 0) or 0)
        upd_c = int(outcome.get("updated_count", 0) or 0)
        skp_c = int(outcome.get("skipped_count", 0) or 0)
        exc_c = int(outcome.get("excluded_count", 0) or 0)

        new_b = int(outcome.get("new_bytes", 0) or 0)
        upd_b = int(outcome.get("updated_bytes", 0) or 0)
        skp_b = int(outcome.get("skipped_bytes", 0) or 0)

        tot_c = new_c + upd_c + skp_c + exc_c
        tot_b = new_b + upd_b + skp_b

        if tot_c <= 0 and tot_b <= 0:
            cls._draw_empty_state(canvas, w, h, title)
            return

        canvas.create_text(16, 12, text=title, anchor="nw", fill="#ffffff", font=("Segoe UI", cls.STACKED_SAVINGS_FONT_SIZE, "bold"))

        bar_x = 16
        bar_w = max(w - 32, 160)

        # 1. Çubuk: Dosya Sayısı Oranı
        canvas.create_text(
            bar_x, 40,
            text=f"📄 Dosya Adedi Dağılımı (Toplam İncelenen: {tot_c:,} Dosya)",
            anchor="nw", fill="#cccccc", font=("Segoe UI", cls.STACKED_SAVINGS_FONT_SIZE, "bold")
        )
        segments_c = [
            ("Yeni", new_c, "#4caf50"),
            ("Güncellenen", upd_c, "#ffb300"),
            ("Atlanan (Tasarruf)", skp_c, "#78909c"),
            ("Filtrelenen", exc_c, "#e53935")
        ]
        cur_x = bar_x
        y1, y2 = 68, 96
        for lbl, val, col in segments_c:
            if val <= 0 or tot_c <= 0:
                continue
            seg_w = (val / tot_c) * bar_w
            canvas.create_rectangle(cur_x, y1, cur_x + seg_w, y2, fill=col, outline="#222222")
            if seg_w > 48:
                pct = (val / tot_c) * 100
                canvas.create_text(
                    cur_x + seg_w / 2, (y1 + y2) / 2,
                    text=f"%{pct:.0f}", fill="#ffffff", font=("Segoe UI", cls.STACKED_SAVINGS_FONT_SIZE, "bold")
                )
            cur_x += seg_w

        # 2. Çubuk: Veri Boyutu (GB) ve Akıllı Yedekleme Tasarrufu
        saved_pct = (skp_b / tot_b * 100.0) if tot_b > 0 else 0.0
        canvas.create_text(
            bar_x, 108,
            text=f"💾 Veri Boyutu Dağılımı — Akıllı Yedekleme Tasarrufu: {MTPService.format_file_size(skp_b)} (%{saved_pct:.1f} tekrar kopyalanmadı)",
            anchor="nw", fill="#a5d6a7", font=("Segoe UI", cls.STACKED_SAVINGS_FONT_SIZE, "bold")
        )
        segments_b = [
            ("Yeni Boyut", new_b, "#4caf50"),
            ("Güncellenen Boyut", upd_b, "#ffb300"),
            ("Atlanan (Kazanılan Veri)", skp_b, "#26a69a")
        ]
        cur_x = bar_x
        by1, by2 = 136, 164
        if tot_b > 0:
            for lbl, val, col in segments_b:
                if val <= 0:
                    continue
                seg_w = (val / tot_b) * bar_w
                canvas.create_rectangle(cur_x, by1, cur_x + seg_w, by2, fill=col, outline="#222222")
                if seg_w > 65:
                    canvas.create_text(
                        cur_x + seg_w / 2, (by1 + by2) / 2,
                        text=MTPService.format_file_size(val),
                        fill="#ffffff", font=("Segoe UI", cls.STACKED_SAVINGS_FONT_SIZE, "bold")
                    )
                cur_x += seg_w
        else:
            canvas.create_rectangle(bar_x, by1, bar_x + bar_w, by2, fill="#333333", outline="")

        # Alt Lejand
        leg_items = [
            (f"🟢 Yeni: {new_c:,} ({MTPService.format_file_size(new_b)})", "#81c784"),
            (f"🟡 Güncel: {upd_c:,} ({MTPService.format_file_size(upd_b)})", "#ffd54f"),
            (f"🛡️ Atlanan/Kazanılan: {skp_c:,} ({MTPService.format_file_size(skp_b)})", "#4db6ac"),
            (f"🚫 Filtrelenen: {exc_c:,}", "#ef9a9a")
        ]
        lx = bar_x
        ly = 176
        step_x = max(bar_w / 4, 140)
        for idx, (txt, col) in enumerate(leg_items):
            canvas.create_text(
                lx + idx * step_x, ly,
                text=txt, anchor="nw", fill=col, font=("Segoe UI", cls.STACKED_SAVINGS_FONT_SIZE, "bold")
            )

    @classmethod
    def draw_environment_comparison_chart(cls, canvas, env_map, title):
        """MTP (Telefon), USB (Harici/Flash Disk) ve DISK (Yerel Disk) ortamlarının aktarım hızını ve dosya başı süresini karşılaştırır."""
        canvas.update_idletasks()
        w = max(canvas.winfo_width(), 380)
        h = max(canvas.winfo_height(), 220)
        canvas.delete("all")

        if not env_map:
            cls._draw_empty_state(canvas, w, h, title)
            return

        canvas.create_text(16, 12, text=title, anchor="nw", fill="#ffffff", font=("Segoe UI", 11, "bold"))

        mtp = env_map.get("MTP", {"file_count": 0, "total_bytes": 0, "avg_speed_mbps": 0.0, "avg_file_ms": 0})
        usb = env_map.get("USB", {"file_count": 0, "total_bytes": 0, "avg_speed_mbps": 0.0, "avg_file_ms": 0})
        dsk = env_map.get("DISK", {"file_count": 0, "total_bytes": 0, "avg_speed_mbps": 0.0, "avg_file_ms": 0})

        cards = [
            ("📱 Mobil Cihaz (MTP)", mtp, "#1e88e5", "#90caf9"),
            ("🔌 USB Disk / Bellek (USB)", usb, "#fb8c00", "#ffcc80"),
            ("💻 Yerel Disk (DISK)", dsk, "#43a047", "#a5d6a7")
        ]

        card_w = (w - 64) / 3
        card_h = max(h - 62, 150)
        max_spd = max(mtp["avg_speed_mbps"], usb["avg_speed_mbps"], dsk["avg_speed_mbps"], 1.0)

        for idx, (hdr, data, bar_col, txt_col) in enumerate(cards):
            x1 = 16 + idx * (card_w + 16)
            y1 = 44
            x2 = x1 + card_w
            y2 = y1 + card_h

            canvas.create_rectangle(x1, y1, x2, y2, fill="#262626", outline="#3a3a3a", width=1)
            canvas.create_text(x1 + 12, y1 + 10, text=hdr, anchor="nw", fill=txt_col, font=("Segoe UI", 10, "bold"))

            spd = data["avg_speed_mbps"]
            f_cnt = data["file_count"]
            t_bytes = MTPService.format_file_size(data["total_bytes"])
            avg_ms = data["avg_file_ms"]

            canvas.create_text(
                x1 + 12, y1 + 36,
                text=f"⚡ Ortalama Hız: {spd:.2f} MB/sn",
                anchor="nw", fill="#ffffff", font=("Segoe UI", 12, "bold")
            )

            # Hız oran çubuğu
            bx1 = x1 + 12
            bx2 = x2 - 12
            bw_max = max(bx2 - bx1, 40)
            bw = max((spd / max_spd) * bw_max, 4 if spd > 0 else 0)
            canvas.create_rectangle(bx1, y1 + 66, bx2, y1 + 80, fill="#333333", outline="")
            if bw > 0:
                canvas.create_rectangle(bx1, y1 + 66, bx1 + bw, y1 + 80, fill=bar_col, outline="")

            canvas.create_text(
                x1 + 12, y1 + 90,
                text=f"📦 Toplam Aktarılan: {t_bytes} ({f_cnt:,} dosya)",
                anchor="nw", fill="#cccccc", font=("Segoe UI", cls.CHART_FONT_SIZE)
            )
            canvas.create_text(
                x1 + 12, y1 + 118,
                text=f"⏱️ Dosya Başına Ort. Süre: {avg_ms:,} ms",
                anchor="nw", fill="#bdbdbd", font=("Segoe UI", cls.CHART_FONT_SIZE)
            )

