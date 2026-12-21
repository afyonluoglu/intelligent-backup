"""DOCX zengin görüntüleyici için köprü etkileşimi, satır içi görsel ve belge sonu ek bölüm çizim eklentileri."""

import io
import tkinter as tk
from typing import Tuple
from PIL import Image, ImageOps, ImageTk

from ib_core.ib_docx_rich_parser import DocxRichDocument
from ib_core.ib_mtp_service import MTPService
from ib_ui.viewers.ib_docx_theme_mixin import get_docx_theme_palette
from ib_ui.viewers.ib_docx_viewer_helpers import open_safe_hyperlink


class DocxRichExtrasMixin:
    """DocxRichRenderer için bağlantı etkileşimi, görsel çizimi ve belge sonu ek bölüm yardımcılarını sağlar."""

    def _has_active_selection(self) -> bool:
        """Metin bileşeninde aktif bir kullanıcı seçimi bulunup bulunmadığını döndürür."""
        try:
            return bool(self.tb.tag_ranges("sel"))
        except tk.TclError:
            return False

    def _trigger_link_click(self, url: str) -> bool:
        """Tıklanan köprüyü tanımlı geri-çağırım veya güvenli tarayıcı açıcı üzerinden yürütür."""
        if callable(self._on_link_click):
            return bool(self._on_link_click(url))
        return open_safe_hyperlink(url, parent=self.owner)

    def _get_link_tag(self, url: str) -> str:
        """Verilen URL için üzerine gelme imleci ve tıklama olayları bağlı ortak bağlantı etiketini döndürür."""
        cleaned = str(url or "").strip()
        if not cleaned:
            return ""
        if cleaned in self._link_url_tags:
            return self._link_url_tags[cleaned]
        tag_name = f"docx_lnk_{len(self._link_url_tags)}"
        self._link_url_tags[cleaned] = tag_name
        self._link_tag_urls[tag_name] = cleaned

        def _on_enter(_event=None, target=cleaned):
            try:
                if self.tb.winfo_exists():
                    self.tb.configure(cursor="hand2")
            except tk.TclError:
                pass
            if callable(self._on_link_hover):
                self._on_link_hover(target)

        def _on_leave(_event=None):
            try:
                if self.tb.winfo_exists():
                    self.tb.configure(cursor="")
            except tk.TclError:
                pass
            if callable(self._on_link_hover):
                self._on_link_hover("")

        def _on_release(_event=None, target=cleaned):
            if self._has_active_selection():
                return None
            self._trigger_link_click(target)
            return "break"

        self.tb.tag_bind(tag_name, "<Enter>", _on_enter)
        self.tb.tag_bind(tag_name, "<Leave>", _on_leave)
        self.tb.tag_bind(tag_name, "<ButtonRelease-1>", _on_release)
        self._raise_search_tags()
        return tag_name

    def get_hyperlink_at_index(self, tk_index: str) -> str:
        """Belirtilen Tk metin konumunda varsa köprü URL adresini, yoksa boş metin döndürür."""
        try:
            tags = self.tb.tag_names(tk_index)
        except tk.TclError:
            return ""
        for tag in tags:
            if tag in self._link_tag_urls:
                return self._link_tag_urls[tag]
        return ""

    def _insert_inline_image(self, media_path: str, target_w: int = 0, target_h: int = 0, para_tag: str = "") -> bool:
        """Belge içindeki görseli tam bulunduğu noktaya ölçekli ve paragraf hizalamasıyla yerleştirir."""
        if not self.docx_path or not media_path:
            return False
        if self._max_images is not None and self._images_drawn >= self._max_images:
            return False
        raw = self._get_media_bytes(media_path)
        if not raw:
            return False
        try:
            with Image.open(io.BytesIO(raw)) as pil_img:
                pil_img = ImageOps.exif_transpose(pil_img)
                ow, oh = pil_img.size
                scale = (self._base_size / 11.0) * self._zoom_scale
                des_w = int(round(target_w * scale)) if target_w > 0 else int(round(ow * self._zoom_scale))
                max_w = max(120, int(round(self._max_img_w * self._zoom_scale)))
                if des_w > max_w or (target_w <= 0 and int(round(ow * self._zoom_scale)) > max_w):
                    final_w = max_w
                else:
                    final_w = max(24, des_w)
                final_h = max(16, int(oh * (final_w / max(1, ow))))
                if final_w != ow or final_h != oh:
                    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
                    resized = pil_img.resize((final_w, final_h), resample)
                else:
                    resized = pil_img.copy()
            if resized.mode not in ("RGB", "RGBA", "L", "1"):
                resized = resized.convert("RGBA")
            photo = ImageTk.PhotoImage(resized, master=self.tb)
            self.photo_refs.append(photo)
            img_pos = self.tb.index("end-1c")
            self.tb.image_create("end", image=photo)
            if para_tag:
                self.tb.insert("end", "\n", para_tag)
                self.tb.tag_add(para_tag, img_pos, "end-1c")
            else:
                self.tb.insert("end", "\n")
            self._images_drawn += 1
            return True
        except Exception:
            return False

    def _insert_floating_image(
        self,
        media_path: str,
        target_w: int = 0,
        target_h: int = 0,
        align: str = "right",
        pos_h_px: int = 0,
        pos_v_px: int = 0,
    ) -> bool:
        """Yüzen (<wp:anchor>) görseli metin akışını itmeden çapa paragrafı üzerinde overlay olarak yerleştirir."""
        if not self.docx_path or not media_path:
            return False
        if self._max_images is not None and self._images_drawn >= self._max_images:
            return False
        raw = self._get_media_bytes(media_path)
        if not raw:
            return False
        try:
            with Image.open(io.BytesIO(raw)) as pil_img:
                pil_img = ImageOps.exif_transpose(pil_img)
                ow, oh = pil_img.size
                scale = (self._base_size / 11.0) * self._zoom_scale
                des_w = int(round(target_w * scale)) if target_w > 0 else int(round(ow * self._zoom_scale))
                max_w = max(120, int(round(self._max_img_w * self._zoom_scale)))
                if des_w > max_w or (target_w <= 0 and int(round(ow * self._zoom_scale)) > max_w):
                    final_w = max_w
                else:
                    final_w = max(24, des_w)
                final_h = max(16, int(oh * (final_w / max(1, ow))))
                if final_w != ow or final_h != oh:
                    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
                    resized = pil_img.resize((final_w, final_h), resample)
                else:
                    resized = pil_img.copy()
            if resized.mode not in ("RGB", "RGBA", "L", "1"):
                resized = resized.convert("RGBA")
            photo = ImageTk.PhotoImage(resized, master=self.tb)
            self.photo_refs.append(photo)
            anchor_mark = f"ib_flt_img_{len(self._border_mgr._floating_overlays) + 1}"
            self.tb.mark_set(anchor_mark, self.tb.index("end-1c"))
            self.tb.mark_gravity(anchor_mark, "left")
            pal = get_docx_theme_palette(self._theme_key)
            lbl = tk.Label(self.tb, image=photo, bd=0, highlightthickness=0, bg=pal["paper_bg"])

            def _on_wheel(ev):
                delta = int(getattr(ev, "delta", 0) or 0)
                if delta:
                    step = -1 if delta > 0 else 1
                    try:
                        self.tb.yview_scroll(step * max(1, abs(delta) // 120), "units")
                    except tk.TclError:
                        pass
                return "break"

            def _on_ctrl_wheel(ev):
                if self.owner is not None and hasattr(self.owner, "_on_ctrl_mousewheel"):
                    return self.owner._on_ctrl_mousewheel(ev)
                return "break"

            def _on_right_click(ev, m_path=media_path):
                if self.owner is not None:
                    if hasattr(self.owner, "_on_doc_context_menu"):
                        self.owner._on_doc_context_menu(ev, media_path_override=m_path)
                        return "break"
                    if hasattr(self.owner, "_show_media_context_menu"):
                        self.owner._show_media_context_menu(ev, m_path)
                        return "break"
                return None

            def _on_double_click(_ev, m_path=media_path):
                if self.owner is not None and hasattr(self.owner, "open_image_lightbox"):
                    self.owner.open_image_lightbox(m_path)
                    return "break"
                return None

            lbl.bind("<MouseWheel>", _on_wheel, add="+")
            lbl.bind("<Control-MouseWheel>", _on_ctrl_wheel, add="+")
            lbl.bind("<Button-3>", _on_right_click, add="+")
            lbl.bind("<Double-Button-1>", _on_double_click, add="+")
            scaled_h = int(round(pos_h_px * scale))
            scaled_v = int(round(pos_v_px * scale))
            self._border_mgr.add_floating_overlay(lbl, anchor_mark, align or "right", final_w, final_h, scaled_h, scaled_v)
            self._images_drawn += 1
            return True
        except Exception:
            return False

    def _insert_cell_inline_image(
        self,
        media_path: str,
        target_w: int = 0,
        target_h: int = 0,
        max_box_w: int = 160,
        para_tag: str = "",
    ) -> bool:
        """Tablo hücresi içindeki gömülü görseli sütun genişliğine sığacak biçimde satır içi yerleştirir."""
        if not self.docx_path or not media_path:
            return False
        if self._max_images is not None and self._images_drawn >= self._max_images:
            return False
        raw = self._get_media_bytes(media_path)
        if not raw:
            return False
        try:
            with Image.open(io.BytesIO(raw)) as pil_img:
                pil_img = ImageOps.exif_transpose(pil_img)
                ow, oh = pil_img.size
                scale = (self._base_size / 11.0) * self._zoom_scale
                des_w = int(round(target_w * scale)) if target_w > 0 else int(round(ow * self._zoom_scale))
                max_w = max(40, int(max_box_w))
                final_w = min(max_w, max(20, des_w)) if des_w > 0 else min(max_w, max(20, ow))
                final_h = max(14, int(oh * (final_w / max(1, ow))))
                if final_w != ow or final_h != oh:
                    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
                    resized = pil_img.resize((final_w, final_h), resample)
                else:
                    resized = pil_img.copy()
            if resized.mode not in ("RGB", "RGBA", "L", "1"):
                resized = resized.convert("RGBA")
            photo = ImageTk.PhotoImage(resized, master=self.tb)
            self.photo_refs.append(photo)
            img_pos = self.tb.index("end-1c")
            self.tb.image_create("end", image=photo, align="center")
            if para_tag:
                self.tb.tag_add(para_tag, img_pos, "end-1c")
            self._images_drawn += 1
            return True
        except Exception:
            return False

    def _insert_floating_image(
        self,
        media_path: str,
        target_w: int = 0,
        target_h: int = 0,
        align: str = "right",
        pos_h_px: int = 0,
        pos_v_px: int = 0,
    ) -> bool:
        """Yüzen (<wp:anchor>) görseli metin akışını itmeden çapa paragrafı üzerinde overlay olarak yerleştirir."""
        if not self.docx_path or not media_path:
            return False
        if self._max_images is not None and self._images_drawn >= self._max_images:
            return False
        raw = self._get_media_bytes(media_path)
        if not raw:
            return False
        try:
            with Image.open(io.BytesIO(raw)) as pil_img:
                pil_img = ImageOps.exif_transpose(pil_img)
                ow, oh = pil_img.size
                scale = (self._base_size / 11.0) * self._zoom_scale
                des_w = int(round(target_w * scale)) if target_w > 0 else int(round(ow * self._zoom_scale))
                max_w = max(120, int(round(self._max_img_w * self._zoom_scale)))
                if des_w > max_w or (target_w <= 0 and int(round(ow * self._zoom_scale)) > max_w):
                    final_w = max_w
                else:
                    final_w = max(24, des_w)
                final_h = max(16, int(oh * (final_w / max(1, ow))))
                if final_w != ow or final_h != oh:
                    resample = getattr(getattr(Image, "Resampling", Image), "LANCZOS", Image.LANCZOS)
                    resized = pil_img.resize((final_w, final_h), resample)
                else:
                    resized = pil_img.copy()
            if resized.mode not in ("RGB", "RGBA", "L", "1"):
                resized = resized.convert("RGBA")
            photo = ImageTk.PhotoImage(resized, master=self.tb)
            self.photo_refs.append(photo)
            anchor_mark = f"ib_flt_img_{len(self._border_mgr._floating_overlays) + 1}"
            self.tb.mark_set(anchor_mark, self.tb.index("end-1c"))
            self.tb.mark_gravity(anchor_mark, "left")
            pal = get_docx_theme_palette(self._theme_key)
            lbl = tk.Label(self.tb, image=photo, bd=0, highlightthickness=0, bg=pal["paper_bg"])

            def _on_wheel(ev):
                delta = int(getattr(ev, "delta", 0) or 0)
                if delta:
                    step = -1 if delta > 0 else 1
                    try:
                        self.tb.yview_scroll(step * max(1, abs(delta) // 120), "units")
                    except tk.TclError:
                        pass
                return "break"

            def _on_ctrl_wheel(ev):
                if self.owner is not None and hasattr(self.owner, "_on_ctrl_mousewheel"):
                    return self.owner._on_ctrl_mousewheel(ev)
                return "break"

            def _on_right_click(ev, m_path=media_path):
                if self.owner is not None:
                    if hasattr(self.owner, "_on_doc_context_menu"):
                        self.owner._on_doc_context_menu(ev, media_path_override=m_path)
                        return "break"
                    if hasattr(self.owner, "_show_media_context_menu"):
                        self.owner._show_media_context_menu(ev, m_path)
                        return "break"
                return None

            def _on_double_click(_ev, m_path=media_path):
                if self.owner is not None and hasattr(self.owner, "open_image_lightbox"):
                    self.owner.open_image_lightbox(m_path)
                    return "break"
                return None

            lbl.bind("<MouseWheel>", _on_wheel, add="+")
            lbl.bind("<Control-MouseWheel>", _on_ctrl_wheel, add="+")
            lbl.bind("<Button-3>", _on_right_click, add="+")
            lbl.bind("<Double-Button-1>", _on_double_click, add="+")
            scaled_h = int(round(pos_h_px * scale))
            scaled_v = int(round(pos_v_px * scale))
            self._border_mgr.add_floating_overlay(lbl, anchor_mark, align or "right", final_w, final_h, scaled_h, scaled_v)
            self._images_drawn += 1
            return True
        except Exception:
            return False

    def _build_note_previews(self, doc: DocxRichDocument) -> None:
        """Belgedeki dipnot ve sonnot öğelerinden durum çubuğu kısa önizleme metinlerini hazırlar."""
        self._note_previews = {}
        for aux in (getattr(doc, "aux_items", ()) or ()):
            kind = getattr(aux, "kind", "")
            note_id = str(getattr(aux, "note_id", "") or "").strip()
            if kind not in ("footnote", "endnote") or not note_id:
                continue
            body = " ".join((p.plain_text or "").strip() for p in (aux.paragraphs or ()) if (p.plain_text or "").strip())
            icon = "📌" if kind == "footnote" else "📎"
            short = (body[:110] + "…") if len(body) > 110 else body
            self._note_previews[(kind, note_id)] = f"{icon} {aux.section_label} {note_id}: {short}" if short else f"{icon} {aux.section_label} {note_id}"

    def _get_note_ref_tag(self, kind: str, note_id: str) -> str:
        """Dipnot veya sonnot numarası için üzerine gelme önizlemesi ve tıklamayla atlama etiketi döndürür."""
        cleaned_kind = str(kind or "").strip().lower()
        cleaned_id = str(note_id or "").strip()
        if cleaned_kind not in ("footnote", "endnote") or not cleaned_id:
            return ""
        cache_key = (cleaned_kind, cleaned_id)
        if cache_key in self._note_ref_tags:
            return self._note_ref_tags[cache_key]
        tag_name = f"docx_nref_{len(self._note_ref_tags)}"
        self._note_ref_tags[cache_key] = tag_name
        self._note_ref_meta[tag_name] = cache_key

        def _on_enter(_event=None, key=cache_key):
            try:
                if self.tb.winfo_exists():
                    self.tb.configure(cursor="hand2")
            except tk.TclError:
                pass
            if callable(self._on_note_hover):
                fallback = f"{'📌 Dipnot' if key[0] == 'footnote' else '📎 Sonnot'} {key[1]}"
                self._on_note_hover(self._note_previews.get(key, fallback))

        def _on_leave(_event=None):
            try:
                if self.tb.winfo_exists():
                    self.tb.configure(cursor="")
            except tk.TclError:
                pass
            if callable(self._on_note_hover):
                self._on_note_hover("")

        def _on_release(_event=None, key=cache_key):
            if self._has_active_selection():
                return None
            self.jump_to_note(key[0], key[1])
            return "break"

        self.tb.tag_bind(tag_name, "<Enter>", _on_enter)
        self.tb.tag_bind(tag_name, "<Leave>", _on_leave)
        self.tb.tag_bind(tag_name, "<ButtonRelease-1>", _on_release)
        self._raise_search_tags()
        return tag_name

    def get_note_ref_at_index(self, tk_index: str) -> Tuple[str, str]:
        """Belirtilen Tk metin konumunda dipnot/sonnot referansı varsa (kind, note_id) döndürür."""
        try:
            tags = self.tb.tag_names(tk_index)
        except tk.TclError:
            return ("", "")
        for tag in tags:
            if tag in self._note_ref_meta:
                return self._note_ref_meta[tag]
        return ("", "")

    def jump_to_note(self, kind: str, note_id: str) -> bool:
        """Tıklanan referansın karşılık geldiği dipnot/sonnot bölümüne kaydırır."""
        cleaned_kind = str(kind or "").strip().lower()
        cleaned_id = str(note_id or "").strip()
        mark = self._note_marks.get((cleaned_kind, cleaned_id), "")
        if not mark:
            try:
                self.tb.index("toc_aux_section")
                mark = "toc_aux_section"
            except tk.TclError:
                mark = ""
        if not mark:
            return False
        if callable(self._on_note_click):
            self._on_note_click(cleaned_kind, cleaned_id, mark)
            return True
        try:
            self.tb.mark_set("insert", mark)
            self.tb.see(mark)
            return True
        except tk.TclError:
            return False

    def _get_rev_tag(self, rev_type: str, author: str, date: str) -> str:
        """İzlenen revizyon (ekleme/silme) parçası için fare üzerine gelmede yazar/tarih bilgisi gösteren tag döndürür."""
        rtype = str(rev_type or "").strip().lower()
        if rtype not in ("ins", "del"):
            return ""
        r_auth = str(author or "").strip()
        r_date = str(date or "").strip()
        cache_key = (rtype, r_auth, r_date)
        if cache_key in self._rev_tags:
            return self._rev_tags[cache_key]
        tag_name = f"docx_rev_{len(self._rev_tags)}"
        self._rev_tags[cache_key] = tag_name
        self._rev_tag_meta[tag_name] = cache_key

        prefix = "➕ Eklenen" if rtype == "ins" else "➖ Silinen"
        meta = " • ".join(b for b in (r_auth, r_date) if b)
        preview = f"{prefix} ({meta})" if meta else prefix

        def _on_enter(_event=None, msg=preview):
            if callable(self._on_rev_hover):
                self._on_rev_hover(msg)

        def _on_leave(_event=None):
            if callable(self._on_rev_hover):
                self._on_rev_hover("")

        self.tb.tag_bind(tag_name, "<Enter>", _on_enter)
        self.tb.tag_bind(tag_name, "<Leave>", _on_leave)
        self._raise_search_tags()
        return tag_name

    def get_revision_at_index(self, tk_index: str) -> Tuple[str, str, str]:
        """Belirtilen Tk metin konumunda Track Changes revizyonu varsa (rev_type, author, date) döndürür."""
        try:
            tags = self.tb.tag_names(tk_index)
        except tk.TclError:
            return ("", "", "")
        for tag in tags:
            if tag in self._rev_tag_meta:
                return self._rev_tag_meta[tag]
        return ("", "", "")

    def _render_tail(self, doc: DocxRichDocument, truncated_cnt: int = 0) -> None:
        """Belge sonundaki ek bölümleri, satır içi çizilmemiş görselleri ve kırpılma notunu ekler."""
        if doc.aux_items:
            mark_name = "toc_aux_section"
            self.tb.mark_set(mark_name, "end-1c")
            self.tb.mark_gravity(mark_name, "left")
            self.tb.insert("end", "\n── 📌 Ek Bölümler (Üstbilgi / Altbilgi / Dipnot / Sonnot / Yorum) ──\n", "rich_aux_hdr")
            self._toc_entries.append(("📌 Ek Bölümler", 1, mark_name))
            for aux in doc.aux_items:
                aux_start = self.tb.index("end-1c")
                note_id = str(getattr(aux, "note_id", "") or "").strip()
                if aux.kind in ("footnote", "endnote") and note_id:
                    note_mark = f"docx_note_{aux.kind}_{note_id}"
                    self.tb.mark_set(note_mark, aux_start)
                    self.tb.mark_gravity(note_mark, "left")
                    self._note_marks[(aux.kind, note_id)] = note_mark
                badge = f"[{aux.section_label}] "
                if aux.kind == "comment":
                    meta = " • ".join(b for b in (getattr(aux, "author", ""), getattr(aux, "date", "")) if b)
                    if meta:
                        badge = f"[{aux.section_label} • {meta}] "
                elif aux.kind in ("footnote", "endnote") and note_id:
                    badge = f"[{aux.section_label} {note_id}] "
                for p in aux.paragraphs:
                    self.tb.insert("end", badge, "rich_aux_badge")
                    self.tb.insert("end", f"{p.plain_text}\n", "rich_aux_body")
                self.tb.tag_add("docx_scope_aux", aux_start, "end-1c")
                if aux.kind in ("footnote", "endnote", "comment"):
                    self.tb.tag_add("docx_scope_fn_comment", aux_start, "end-1c")

        unplaced = [
            m for m in (doc.media or [])
            if m.is_previewable_image and m.media_path not in doc.inline_media_paths
        ]
        if unplaced and self.docx_path and (self._max_images is None or self._images_drawn < self._max_images):
            img_mark = "toc_media_gallery"
            self.tb.mark_set(img_mark, "end-1c")
            self.tb.mark_gravity(img_mark, "left")
            self.tb.insert("end", f"\n── 🖼️ Gömülü Görseller ({len(unplaced)}) ──\n", "rich_aux_hdr")
            self._toc_entries.append((f"🖼️ Görseller ({len(unplaced)})", 1, img_mark))
            for m_item in unplaced[:24]:
                if self._max_images is not None and self._images_drawn >= self._max_images:
                    break
                if self._insert_inline_image(m_item.media_path):
                    sz_txt = MTPService.format_file_size(m_item.size_bytes)
                    self.tb.insert("end", f"📷 {m_item.filename} ({sz_txt})\n", "rich_img_cap")

        if truncated_cnt > 0:
            self.tb.insert(
                "end",
                f"\n⋯ Önizleme sınırına ulaşıldı (+{truncated_cnt} blok daha var). Tamamı için 'Tamamını Göster'e basın. ⋯\n",
                "rich_err_note",
            )
