"""MobileFileExplorer ana penceresi için arka plan ses oynatma, mini ikon ve kuyruk koordinasyon Mixin'i."""

import os
import threading
from tkinter import messagebox
from typing import Any, Dict, Iterable, List, Optional

from ib_core.ib_format_utils import AUDIO_EXTS
from ib_core.ib_media_backends import PlaybackState
from ib_core.ib_media_engine import AudioCeilingProfile, AudioQueueItem, MediaEngine
from ib_core.ib_media_metadata import format_duration, read_audio_metadata
from ib_core.ib_media_playlist import MediaPlaylistManager
from ib_core.ib_media_prefs import MediaPrefsStore
from ib_core.ib_safety_utils import resolve_app_local_file_path
from ib_ui.explorer.ib_media_indicator import MediaIndicatorController


class MobileExplorerMediaHostMixin:
    """Ana gezginde çift tıklamayla arka plan ses çalma, sağ tık kuyruğa ekleme ve kapanış temizliğini yönetir."""

    def init_media_subsystem(self) -> None:
        """Ana pencerenin medya motoru, çalma listesi, tercih deposu, mini gösterge ve oynatıcı referanslarını ilklendirir."""
        self._media_engine: Optional[MediaEngine] = None
        self._media_playlist: Optional[MediaPlaylistManager] = None
        self._media_prefs: Optional[MediaPrefsStore] = None
        self._media_indicator: Optional[MediaIndicatorController] = None
        self._media_player_dialog: Any = None
        self._media_player_is_open: bool = False
        self._restoring_media_session: bool = False
        self._shutting_down_media: bool = False

    def setup_media_indicator(self) -> None:
        """Yer imleri çubuğu ve üst cihaz kartı hazır olduğunda mini ses göstergesini oluşturur."""
        if getattr(self, "_media_indicator", None) is not None:
            return
        bbar = getattr(self, "bookmarks_bar", None)
        primary_parent = getattr(bbar, "media_indicator_slot", None) or bbar
        fallback_parent = getattr(self, "device_card", None) or getattr(self, "top_bar", None) or primary_parent
        if primary_parent is None:
            return
        self._media_indicator = MediaIndicatorController(
            app=self,
            primary_parent=primary_parent,
            fallback_parent=fallback_parent,
            on_open_player=self.open_media_player_dialog,
            on_toggle_pause=self._toggle_media_play_pause,
            on_prev_track=self.skip_to_prev_audio,
            on_next_track=self.skip_to_next_queued_audio,
            on_stop=self.stop_media_playback,
        )
        if getattr(self, "_media_engine", None) is not None:
            self._media_indicator.bind_engine(self._media_engine)

    def get_media_prefs(self) -> MediaPrefsStore:
        """Ses oynatıcı kalıcılık ve resume deposunu tembel olarak döndürür."""
        if getattr(self, "_media_prefs", None) is None:
            self._media_prefs = MediaPrefsStore(db=getattr(self, "db", None))
        return self._media_prefs

    def get_media_engine(self) -> MediaEngine:
        """Medya motorunu tembel başlatır, kayıtlı tercihleri uygular ve mini göstergeye bağlar."""
        if getattr(self, "_media_engine", None) is None:
            eng = MediaEngine()
            prefs = self.get_media_prefs().load_prefs()
            eng.set_volume(prefs["volume"])
            eng.set_mute(prefs["muted"])
            eng.set_balance(prefs["balance"])
            try:
                eng.set_ceiling_profile(AudioCeilingProfile(prefs["ceiling"]))
            except Exception:
                pass
            eng.add_listener(self._on_media_engine_persist_event)
            eng.set_queue_shuffle_provider(self._is_media_shuffle_enabled)
            self._media_engine = eng
        if getattr(self, "_media_indicator", None) is not None:
            self._media_indicator.bind_engine(self._media_engine)
        return self._media_engine

    def _on_media_engine_persist_event(self, event_name: str, payload: Dict[str, Any]) -> None:
        """Parça geçişinde/kuyruk değişiminde oturumu anında kaydeder; doğal bitişte resume kaydını temizler."""
        if event_name == "track_ended":
            track = payload.get("track") or {}
            fp = str(track.get("file_path") or "")
            meta = track.get("metadata")
            sz = int(getattr(meta, "file_size", 0) or 0) if meta is not None else 0
            if fp:
                self.get_media_prefs().clear_resume_position(fp, sz)
        if getattr(self, "_restoring_media_session", False) or getattr(self, "_shutting_down_media", False):
            return
        if payload.get("reason") == "shutdown":
            return
        if event_name in ("track_changed", "queue_changed", "track_ended") or (
            event_name == "state_changed" and payload.get("state") in ("playing", "paused", "stopped")
        ):
            self._save_media_session()

    def get_media_playlist(self) -> MediaPlaylistManager:
        """Klasör çalma listesi yöneticisini tembel başlatır, tercihleri yükler ve motora bağlar."""
        if getattr(self, "_media_playlist", None) is None:
            pl = MediaPlaylistManager()
            prefs = self.get_media_prefs().load_prefs()
            try:
                pl.set_repeat_mode(prefs["repeat"])
                pl.set_shuffle(prefs["shuffle"])
            except Exception:
                pass
            self._media_playlist = pl
        engine = self.get_media_engine()
        engine.set_next_track_provider(self._resolve_next_track_on_end)
        engine.set_queue_shuffle_provider(self._is_media_shuffle_enabled)
        return self._media_playlist

    def _is_media_shuffle_enabled(self) -> bool:
        """Aktif çalma listesinde karıştırma (Shuffle) modunun açık olup olmadığını döndürür."""
        pl = getattr(self, "_media_playlist", None)
        return bool(pl.is_shuffle()) if pl is not None else False

    def _sync_played_queue_items_to_playlist(self) -> None:
        """Kuyrukta çalınmış parçaları ve aktif parçayı çalma listesinin karıştırma geçmişine işler."""
        pl = getattr(self, "_media_playlist", None)
        eng = getattr(self, "_media_engine", None)
        if pl is None or eng is None:
            return
        played_items = [it for it in eng.get_queue() if getattr(it, "played", False)]
        cur = eng.get_current_track()
        if cur:
            played_items.append(
                AudioQueueItem(
                    file_path=str(cur.get("file_path") or ""),
                    display_name=str(cur.get("display_name") or ""),
                )
            )
        if played_items:
            pl.mark_items_played(played_items)

    def save_current_media_state(self, clear_resume: bool = False) -> None:
        """Güncel ses tercihlerini ve 5 dk üzeri aktif parçanın saniyesini veritabanına kaydeder."""
        prefs_store = self.get_media_prefs()
        eng = getattr(self, "_media_engine", None)
        pl = getattr(self, "_media_playlist", None)
        updates: Dict[str, Any] = {}
        if eng is not None:
            updates.update({
                "volume": eng.get_volume(),
                "muted": eng.is_muted(),
                "ceiling": eng.get_ceiling_profile().value,
                "balance": eng.get_balance(),
            })
            track = eng.get_current_track() or {}
            fp = str(track.get("file_path") or "")
            meta = track.get("metadata")
            sz = int(getattr(meta, "file_size", 0) or 0) if meta is not None else 0
            dur = eng.get_duration()
            if fp:
                if clear_resume:
                    prefs_store.clear_resume_position(fp, sz)
                elif eng.has_active_track():
                    prefs_store.save_resume_position(fp, eng.get_position(), dur, file_size=sz)
        if pl is not None:
            updates["repeat"] = pl.get_repeat_mode().value
            updates["shuffle"] = pl.is_shuffle()
        if updates:
            prefs_store.save_prefs(updates)

    def _resolve_next_track_on_end(self) -> Optional[AudioQueueItem]:
        """Parça bitişinde kuyruk boşsa çalma listesi ve tekrar kurallarına göre sonraki parçayı döndürür."""
        playlist = getattr(self, "_media_playlist", None)
        if playlist is None:
            return None
        self._sync_played_queue_items_to_playlist()
        return playlist.next_item(from_track_end=True, player_open=self.is_media_player_open())

    def is_media_active(self) -> bool:
        """Şu anda aktif bir ses parçası çalıyor, duraklatılmış veya yükleniyorsa True döndürür."""
        eng = getattr(self, "_media_engine", None)
        return bool(eng is not None and eng.has_active_track())

    def is_media_player_open(self) -> bool:
        """Detaylı Media Player penceresi şu anda açıksa True döndürür (arka plan thread güvenlidir)."""
        if threading.current_thread() is not threading.main_thread():
            return bool(getattr(self, "_media_player_is_open", False))
        dlg = getattr(self, "_media_player_dialog", None)
        if dlg is None:
            self._media_player_is_open = False
            return False
        try:
            is_open = bool(dlg.winfo_exists())
        except Exception:
            is_open = False
        self._media_player_is_open = is_open
        return is_open

    def _build_audio_queue_item(self, info: Dict[str, Any]) -> AudioQueueItem:
        """Seçilen dosya bilgisi sözlüğünden yerel veya MTP AudioQueueItem üretir."""
        name = str(info.get("name") or "")
        direct = str(info.get("full_path") or "").strip()
        if direct and os.path.isfile(direct):
            return AudioQueueItem(file_path=os.path.normpath(direct), display_name=name, item_meta=dict(info))
        local_path = resolve_app_local_file_path(self, name)
        if local_path and os.path.isfile(local_path):
            return AudioQueueItem(file_path=os.path.normpath(local_path), display_name=name, item_meta=dict(info))
        return AudioQueueItem(
            file_path="",
            display_name=name,
            device=dict(self.current_device) if getattr(self, "current_device", None) else None,
            folder_parts=list(getattr(self, "current_folder_parts", None) or []),
            item_meta=dict(info),
        )

    def play_queue_item(self, q_item: AudioQueueItem) -> bool:
        """Verilen yerel veya MTP AudioQueueItem öğesini pencere açmadan oynatır."""
        engine = self.get_media_engine()
        pl = getattr(self, "_media_playlist", None)
        if pl is not None:
            pl.mark_items_played([q_item])
        indicator = getattr(self, "_media_indicator", None)
        if indicator is not None:
            indicator.show()
        self.sync_media_indicator_placement()

        if q_item.file_path and os.path.isfile(q_item.file_path):
            self.save_current_media_state()
            meta = read_audio_metadata(q_item.file_path)
            resume_pos = self.get_media_prefs().get_resume_position(
                q_item.file_path, meta.file_size, meta.duration_sec
            )
            ok = engine.play_file(
                q_item.file_path,
                display_name=q_item.display_name,
                metadata=meta,
                initial_position_sec=resume_pos,
            )
            if ok:
                if resume_pos > 0 and hasattr(self, "set_status_text"):
                    self.set_status_text(f"♪ Kaldığı yerden: {format_duration(resume_pos)} — {q_item.display_name}")
                elif hasattr(self, "set_status_text"):
                    self.set_status_text(f"♪ Çalınıyor: {q_item.display_name}")
            else:
                if indicator is not None and not engine.get_queue():
                    indicator.hide()
                if hasattr(self, "set_status_text"):
                    self.set_status_text(f"❌ Ses açılamadı: {q_item.display_name}")
            return ok

        if hasattr(self, "set_status_text"):
            self.set_status_text(f"⏳ Ses hazırlanıyor: {q_item.display_name}")

        def _on_ready(_path: str) -> None:
            if hasattr(self, "after") and hasattr(self, "set_status_text"):
                self.after(0, lambda n=q_item.display_name: self.set_status_text(f"🎵 Çalınıyor: {n}"))

        def _on_err(exc: Exception) -> None:
            if hasattr(self, "after"):
                self.after(0, lambda err=str(exc): (
                    self.set_status_text("❌ Ses hazırlanamadı") if hasattr(self, "set_status_text") else None,
                    messagebox.showerror("Ses Hatası", f"Ses dosyası açılamadı:\n{err}", parent=self),
                ))

        engine.play_source_async(q_item, on_ready=_on_ready, on_error=_on_err)
        return True

    def play_audio_item_from_explorer(self, info: Dict[str, Any]) -> bool:
        """Yalnızca çift tıklanan ses dosyasını yükleyip arka planda çalar (klasörün tamamını kuyruğa atmaz)."""
        q_item = self._build_audio_queue_item(info)
        self.get_media_playlist().load_from_items([q_item], active_item=q_item)
        return self.play_queue_item(q_item)

    def _collect_other_folder_audio_items(self) -> List[AudioQueueItem]:
        """Aktif klasörde çalan parça ve mevcut kuyrukta olmayan tüm ses dosyalarını sırayla döndürür."""
        eng = getattr(self, "_media_engine", None)
        cur_track = ((eng.get_current_track() if (eng is not None and eng.has_active_track()) else None) or {})
        cur_path = os.path.normcase(os.path.abspath(cur_track["file_path"])) if cur_track.get("file_path") else ""
        cur_name = str(cur_track.get("display_name") or "").strip().lower()

        queued_paths = set()
        queued_names = set()
        if eng is not None:
            for q_existing in eng.get_queue():
                if q_existing.file_path:
                    queued_paths.add(os.path.normcase(os.path.abspath(q_existing.file_path)))
                else:
                    lbl = q_existing.label.strip().lower()
                    if lbl:
                        queued_names.add(lbl)

        seen_paths = set()
        seen_names = set()
        results: List[AudioQueueItem] = []
        for it in getattr(self, "current_folder_all_items", None) or []:
            if not isinstance(it, dict) or it.get("is_folder") or it.get("is_parent_nav"):
                continue
            name = str(it.get("name") or "")
            if os.path.splitext(name)[1].lower() not in AUDIO_EXTS:
                continue
            q_it = self._build_audio_queue_item(it)
            it_path = os.path.normcase(os.path.abspath(q_it.file_path)) if q_it.file_path else ""
            it_name = q_it.display_name.strip().lower()
            if (cur_path and it_path and it_path == cur_path) or (
                not cur_path and cur_name and it_name == cur_name
            ):
                continue
            if it_path and (it_path in queued_paths or it_path in seen_paths):
                continue
            if not it_path and (it_name in queued_names or it_name in seen_names):
                continue
            if it_path:
                seen_paths.add(it_path)
            elif it_name:
                seen_names.add(it_name)
            results.append(q_it)
        return results

    def pause_background_audio_for_external(self) -> None:
        """Ses dosyası Windows varsayılan oynatıcıyla açılırken aktif dahili sesi kuyruğu bozmadan duraklatır."""
        eng = getattr(self, "_media_engine", None)
        if eng is not None and eng.get_state() == PlaybackState.PLAYING:
            eng.pause()

    def has_enqueueable_folder_audio(self) -> bool:
        """Klasörde kuyruğa eklenebilecek ses dosyası varsa (oynatıcı kapalı olsa bile) True döndürür."""
        return bool(self._collect_other_folder_audio_items())

    def enqueue_all_folder_audio_items(self) -> int:
        """Aktif klasördeki ses dosyalarını kuyruğa alır; oynatma kapalıysa ilk parçadan başlatır."""
        queue_items = self._collect_other_folder_audio_items()
        if not queue_items:
            if hasattr(self, "set_status_text"):
                self.set_status_text("ℹ️ Klasörde kuyruğa eklenecek başka ses dosyası yok")
            return 0
        engine = self.get_media_engine()
        was_active = bool(engine.has_active_track())
        total = engine.enqueue_many(queue_items)
        indicator = getattr(self, "_media_indicator", None)
        if indicator is not None:
            indicator.show()
        if not was_active:
            self.get_media_playlist()
            first_item = engine.pop_next_queued()
            if first_item is not None:
                self.play_queue_item(first_item)
            if hasattr(self, "set_status_text"):
                self.set_status_text(f"♪ Klasördeki {len(queue_items)} ses dosyası kuyruğa alındı ve başlatıldı")
        elif hasattr(self, "set_status_text"):
            self.set_status_text(f"♪ Klasördeki {len(queue_items)} ses dosyası kuyruğa alındı (Kuyruk: {total})")
        return len(queue_items)

    def stop_background_audio_for_video(self) -> None:
        """Video dosyası açılmadan önce çakışmayı önlemek için aktif arka plan sesini durdurur."""
        eng = getattr(self, "_media_engine", None)
        if eng is not None and eng.has_active_track():
            eng.stop(clear_queue=False)
            indicator = getattr(self, "_media_indicator", None)
            if indicator is not None and not eng.get_queue():
                indicator.hide()

    def enqueue_selected_audio_items(self, selected_items: Optional[Iterable[Dict[str, Any]]] = None) -> int:
        """Seçili ses dosyalarını mevcut şarkı bittikten sonra çalınmak üzere kuyruğa ekler."""
        raw_items = list(selected_items) if selected_items is not None else self.get_selected_right_panel_items()
        queue_items: List[AudioQueueItem] = []
        for it in raw_items:
            if not isinstance(it, dict) or it.get("is_folder") or it.get("is_parent_nav"):
                continue
            ext = os.path.splitext(str(it.get("name") or ""))[1].lower()
            if ext in AUDIO_EXTS:
                queue_items.append(self._build_audio_queue_item(it))
        if not queue_items:
            return 0
        engine = self.get_media_engine()
        total = engine.enqueue_many(queue_items)
        indicator = getattr(self, "_media_indicator", None)
        if indicator is not None and (engine.has_active_track() or total > 0):
            indicator.show()
        if hasattr(self, "set_status_text"):
            if len(queue_items) == 1:
                self.set_status_text(f"🎵 Kuyruğa eklendi: {queue_items[0].display_name} ({total})")
            else:
                self.set_status_text(f"🎵 {len(queue_items)} şarkı kuyruğa eklendi ({total})")
        return len(queue_items)

    def _toggle_media_play_pause(self) -> None:
        """Aktif ses parçasını duraklatır veya devam ettirir."""
        eng = getattr(self, "_media_engine", None)
        if eng is not None:
            eng.toggle_play_pause()

    def skip_to_next_queued_audio(self) -> bool:
        """Önce kuyruktaki, kuyruk boşsa klasör çalma listesindeki sıradaki parçayı başlatır."""
        eng = getattr(self, "_media_engine", None)
        if eng is None:
            return False
        if getattr(self, "_media_playlist", None) is None:
            self.get_media_playlist()
        nxt = eng.pop_next_queued()
        if nxt is None:
            playlist = getattr(self, "_media_playlist", None)
            if playlist is not None:
                self._sync_played_queue_items_to_playlist()
                nxt = playlist.next_item(from_track_end=False, player_open=True)
        if nxt is None:
            if hasattr(self, "set_status_text"):
                self.set_status_text("ℹ️ Sırada başka şarkı yok")
            return False
        return self.play_queue_item(nxt)

    def skip_to_prev_audio(self) -> bool:
        """3 saniyeden ilerideyse başa sarar; değilse geçmiş/çalma listesindeki önceki parçaya döner."""
        eng = getattr(self, "_media_engine", None)
        if eng is None or not eng.has_active_track():
            return False
        if eng.get_position() > 3.0:
            return eng.seek(0.0)
        playlist = getattr(self, "_media_playlist", None)
        if playlist is not None:
            prev_it = playlist.prev_item()
            if prev_it is not None:
                return self.play_queue_item(prev_it)
        return eng.seek(0.0)

    def stop_media_playback(self) -> None:
        """Oynatmayı ve kuyruğu durdurur, tercihleri kaydeder ve üstteki mini ses ikonunu gizler."""
        self.save_current_media_state()
        self.get_media_prefs().clear_session()
        eng = getattr(self, "_media_engine", None)
        if eng is not None:
            eng.stop(clear_queue=True)
        indicator = getattr(self, "_media_indicator", None)
        if indicator is not None:
            indicator.hide()
        if hasattr(self, "set_status_text"):
            self.set_status_text("⏹️ Ses oynatma durduruldu")

    def _save_media_session(self) -> None:
        """Oynatıcı PLAYING veya PAUSED iken kapanışta aktif parça ve kuyruk oturumunu kaydeder."""
        prefs_store = self.get_media_prefs()
        eng = getattr(self, "_media_engine", None)
        if eng is None:
            return
        if eng.get_state() not in (PlaybackState.PLAYING, PlaybackState.PAUSED):
            prefs_store.clear_session()
            return
        track = eng.get_current_track() or {}
        fp = str(track.get("file_path") or "").strip()
        if not fp or not os.path.isfile(fp):
            prefs_store.clear_session()
            return
        q_rows = [
            {"file_path": it.file_path, "display_name": it.label, "played": bool(it.played)}
            for it in eng.get_queue()
            if it.file_path and os.path.isfile(it.file_path)
        ]
        prefs_store.save_session(
            track_path=fp,
            display_name=str(track.get("display_name") or os.path.basename(fp)),
            position_sec=eng.get_position(),
            queue_items=q_rows,
        )

    def restore_media_session_on_startup(self) -> bool:
        """Önceki oturumda aktif kalan parça ve kuyruğu program açılışında PAUSED durumunda yükler."""
        prefs_store = self.get_media_prefs()
        session = prefs_store.load_session()
        if not session:
            return False
        track_path = str(session.get("track_path") or "").strip()
        if not track_path or not os.path.isfile(track_path):
            prefs_store.clear_session()
            return False
        display_name = str(session.get("display_name") or os.path.basename(track_path))
        pos_sec = float(session.get("position_sec", 0.0) or 0.0)
        engine = self.get_media_engine()
        self._restoring_media_session = True
        try:
            ok = engine.play_file(
                track_path,
                display_name=display_name,
                start_paused=True,
                initial_position_sec=pos_sec,
            )
            if not ok:
                prefs_store.clear_session()
                return False
            active_q = AudioQueueItem(file_path=os.path.normpath(track_path), display_name=display_name)
            self.get_media_playlist().load_from_items([active_q], active_item=active_q)
            restored_q: List[AudioQueueItem] = []
            for entry in session.get("queue") or []:
                q_fp = str(entry.get("file_path") or "").strip()
                if q_fp and os.path.isfile(q_fp):
                    restored_q.append(
                        AudioQueueItem(
                            file_path=os.path.normpath(q_fp),
                            display_name=str(entry.get("display_name") or os.path.basename(q_fp)),
                            played=bool(entry.get("played", False)),
                        )
                    )
            if restored_q:
                engine.enqueue_many(restored_q)
        finally:
            self._restoring_media_session = False
        self._save_media_session()
        indicator = getattr(self, "_media_indicator", None)
        if indicator is not None:
            indicator.show()
        self.sync_media_indicator_placement()
        if hasattr(self, "set_status_text"):
            self.set_status_text(f"❚❚ Kaldığı yerden hazır: {display_name} ({format_duration(pos_sec)})")
        return True

    def open_media_player_dialog(self) -> Any:
        """Detaylı Media Player penceresini açar; Faz 3 öncesi geçici özet bilgisi gösterir."""
        existing = getattr(self, "_media_player_dialog", None)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.lift()
                    existing.focus_force()
                    return existing
            except Exception:
                pass
        try:
            from ib_ui.viewers.ib_media_player_dialog import MediaPlayerDialog
        except ImportError:
            eng = getattr(self, "_media_engine", None)
            if eng is None or not eng.has_active_track():
                messagebox.showinfo("Ses Oynatıcı", "Şu anda çalan bir ses dosyası yok.", parent=self)
                return None
            track = eng.get_current_track() or {}
            name = track.get("display_name") or "Ses Dosyası"
            pos_str = format_duration(eng.get_position())
            dur_str = format_duration(eng.get_duration())
            q_items = eng.get_queue()
            q_preview = "\n".join(f"  {i + 1}. {it.label}" for i, it in enumerate(q_items[:8]))
            extra = f"\n\nSıradaki Kuyruk ({len(q_items)}):\n{q_preview}" if q_items else "\n\nSıradaki Kuyruk: Boş"
            messagebox.showinfo(
                "Ses Oynatıcı (Faz 2 Özet)",
                f"🎵 {name}\n⏱️ {pos_str} / {dur_str}{extra}\n\n"
                "(Detaylı Media Player penceresi Faz 3'te eklenecektir.)",
                parent=self,
            )
            return None
        dlg = MediaPlayerDialog(self, engine=self.get_media_engine())
        self._media_player_dialog = dlg
        self._media_player_is_open = True
        return dlg

    def sync_media_indicator_placement(self) -> None:
        """Yer imleri çubuğu görünürlüğüne göre mini ses ikonunun konumunu senkronlar."""
        indicator = getattr(self, "_media_indicator", None)
        if indicator is None:
            return
        bm_var = getattr(self, "show_bookmarks_var", None)
        visible = True if bm_var is None else bool(bm_var.get())
        indicator.sync_placement(visible)

    def shutdown_media_engine(self) -> None:
        """Uygulama kapanırken tercihleri kaydeder, açık oynatıcıyı ve ses motorunu güvenli kapatır."""
        try:
            self.save_current_media_state()
        except Exception:
            pass
        try:
            self._save_media_session()
        except Exception:
            pass
        self._shutting_down_media = True
        dlg = getattr(self, "_media_player_dialog", None)
        if dlg is not None:
            try:
                if hasattr(dlg, "_cleanup_and_destroy"):
                    dlg._cleanup_and_destroy()
                elif dlg.winfo_exists():
                    dlg.destroy()
            except Exception:
                pass
            self._media_player_dialog = None
        indicator = getattr(self, "_media_indicator", None)
        if indicator is not None:
            try:
                indicator.destroy()
            except Exception:
                pass
        eng = getattr(self, "_media_engine", None)
        if eng is not None:
            try:
                eng.remove_listener(self._on_media_engine_persist_event)
            except Exception:
                pass
            try:
                eng.shutdown()
            except Exception:
                pass
            self._media_engine = None
