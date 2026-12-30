"""Harici paket kullanmadan ses dosyası etiket, süre, bit hızı, kapak ve WAV zarfı okuyucu."""

from dataclasses import dataclass, field
import os
import re
import struct
import sys
from typing import Dict, List, Optional
import wave

_MPEG_SAMPLE_RATES = {
    3: (44100, 48000, 32000),  # MPEG1
    2: (22050, 24000, 16000),  # MPEG2
    0: (11025, 12000, 8000),   # MPEG2.5
}

_MPEG_BITRATES = {
    (3, 1): (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0),  # V1 L3
    (3, 2): (0, 32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384, 0),  # V1 L2
    (3, 3): (0, 32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448, 0),  # V1 L1
    (2, 1): (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0),  # V2/2.5 L3
    (2, 2): (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0),  # V2/2.5 L2
    (2, 3): (0, 32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256, 0),  # V2/2.5 L1
}

_COVER_PALETTE = (
    "#1f538d", "#2e7d32", "#6a1b9a", "#00695c", "#c62828", "#ef6c00", "#283593", "#455a64"
)


@dataclass
class AudioMetadata:
    """Bir ses dosyasının etiket, teknik bilgi, albüm kapağı ve genlik zarfı özeti."""

    file_path: str
    file_name: str
    ext: str
    file_size: int = 0
    title: str = ""
    artist: str = ""
    album: str = ""
    year: str = ""
    duration_sec: float = 0.0
    bitrate_kbps: int = 0
    sample_rate_hz: int = 0
    channels: int = 0
    codec_label: str = ""
    cover_art_bytes: Optional[bytes] = None
    cover_art_mime: str = ""
    waveform_peaks: List[float] = field(default_factory=list)

    @property
    def has_cover_art(self) -> bool:
        """Gömülü albüm kapağı verisi mevcutsa True döndürür."""
        return bool(self.cover_art_bytes)

    @property
    def display_title(self) -> str:
        """Etiket başlığı varsa onu, yoksa uzantısız dosya adını döndürür."""
        clean = (self.title or "").strip()
        if clean:
            return clean
        return os.path.splitext(self.file_name)[0] or self.file_name

    @property
    def technical_summary(self) -> str:
        """Format, bit hızı ve örnekleme hızından kısa teknik özet metni üretir."""
        parts: List[str] = []
        fmt = (self.codec_label or self.ext.lstrip(".").upper() or "AUDIO").strip()
        if fmt:
            parts.append(fmt)
        if self.bitrate_kbps > 0:
            parts.append(f"{self.bitrate_kbps} kbps")
        if self.sample_rate_hz > 0:
            khz = self.sample_rate_hz / 1000.0
            parts.append(f"{khz:.1f} kHz".replace(".0 kHz", " kHz"))
        return " • ".join(parts)


def format_duration(seconds: float) -> str:
    """Saniye cinsinden süreyi MM:SS veya H:MM:SS biçimine dönüştürür."""
    total = max(0, int(round(float(seconds or 0.0))))
    hrs, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def get_default_cover_spec(metadata: AudioMetadata, theme_dict: Optional[dict] = None) -> Dict[str, str]:
    """Gömülü kapağı olmayan ses dosyaları için tema uyumlu varsayılan kapak tasarım bilgisini üretir."""
    seed_txt = f"{metadata.artist}|{metadata.album}|{metadata.display_title}"
    color_idx = sum(ord(ch) for ch in seed_txt) % len(_COVER_PALETTE)
    accent = _COVER_PALETTE[color_idx]
    if theme_dict and not metadata.artist and theme_dict.get("accent_blue"):
        accent = str(theme_dict["accent_blue"])
    words = [w for w in re.split(r"[\s_\-]+", metadata.display_title) if w]
    initials = "".join(w[0].upper() for w in words[:2]) or "♪"
    return {
        "initials": initials,
        "accent_color": accent,
        "subtitle": metadata.artist or metadata.album or "Ses Dosyası",
        "badge": (metadata.codec_label or metadata.ext.lstrip(".").upper() or "AUDIO"),
    }


def _syncsafe_to_int(data: bytes) -> int:
    """4 baytlık ID3v2.4 syncsafe tam sayısını dönüştürür."""
    if len(data) < 4:
        return 0
    return ((data[0] & 0x7F) << 21) | ((data[1] & 0x7F) << 14) | ((data[2] & 0x7F) << 7) | (data[3] & 0x7F)


def _decode_id3_text(payload: bytes) -> str:
    """ID3v2 metin çerçeve verisini kodlama baytına göre Unicode metne çözer."""
    if not payload:
        return ""
    enc = payload[0]
    raw = payload[1:]
    try:
        if enc == 0:
            text = raw.decode("latin-1", errors="ignore")
        elif enc == 1:
            text = raw.decode("utf-16", errors="ignore")
        elif enc == 2:
            text = raw.decode("utf-16-be", errors="ignore")
        else:
            text = raw.decode("utf-8", errors="ignore")
    except Exception:
        text = raw.decode("latin-1", errors="ignore")
    return text.replace("\x00", " ").strip()


def _parse_id3_apic(payload: bytes, is_v22: bool = False) -> tuple:
    """ID3v2 APIC/PIC çerçevesinden (mime_type, image_bytes) çıkarır."""
    if len(payload) < 5:
        return "", None
    enc = payload[0]
    pos = 1
    if is_v22:
        fmt = payload[pos:pos + 3].decode("ascii", errors="ignore").upper()
        mime = "image/png" if fmt == "PNG" else "image/jpeg"
        pos += 3
    else:
        nul = payload.find(b"\x00", pos)
        if nul < 0:
            return "", None
        mime = payload[pos:nul].decode("latin-1", errors="ignore").strip() or "image/jpeg"
        pos = nul + 1
    if pos >= len(payload):
        return "", None
    pos += 1  # picture type
    if enc in (1, 2):
        end = pos
        while end + 1 < len(payload):
            if payload[end:end + 2] == b"\x00\x00":
                pos = end + 2
                break
            end += 2
        else:
            pos = len(payload)
    else:
        nul = payload.find(b"\x00", pos)
        pos = (nul + 1) if nul >= 0 else len(payload)
    img_bytes = payload[pos:]
    return (mime, img_bytes) if img_bytes else ("", None)


def _parse_id3v2(data: bytes, meta: AudioMetadata, include_cover: bool) -> int:
    """ID3v2.2/2.3/2.4 etiketini ayrıştırır ve ses verisinin başladığı ofseti döndürür."""
    if len(data) < 10 or data[:3] != b"ID3":
        return 0
    major = data[3]
    tag_size = _syncsafe_to_int(data[6:10])
    tag_end = min(len(data), 10 + tag_size)
    pos = 10
    if (data[5] & 0x40) and pos + 4 <= tag_end:
        ext_size = _syncsafe_to_int(data[pos:pos + 4]) if major == 4 else struct.unpack(">I", data[pos:pos + 4])[0]
        pos += ext_size if major == 4 else (4 + ext_size)

    while pos < tag_end:
        if major == 2:
            if pos + 6 > tag_end:
                break
            fid = data[pos:pos + 3].decode("latin-1", errors="ignore")
            fsize = (data[pos + 3] << 16) | (data[pos + 4] << 8) | data[pos + 5]
            pos += 6
        else:
            if pos + 10 > tag_end:
                break
            fid = data[pos:pos + 4].decode("latin-1", errors="ignore")
            raw_sz = data[pos + 4:pos + 8]
            fsize = _syncsafe_to_int(raw_sz) if major == 4 else struct.unpack(">I", raw_sz)[0]
            pos += 10
        if not fid.strip("\x00") or fsize <= 0 or pos + fsize > tag_end:
            break
        payload = data[pos:pos + fsize]
        pos += fsize

        if fid in ("TIT2", "TT2") and not meta.title:
            meta.title = _decode_id3_text(payload)
        elif fid in ("TPE1", "TP1") and not meta.artist:
            meta.artist = _decode_id3_text(payload)
        elif fid in ("TALB", "TAL") and not meta.album:
            meta.album = _decode_id3_text(payload)
        elif fid in ("TYER", "TDRC", "TYE") and not meta.year:
            meta.year = _decode_id3_text(payload)[:4]
        elif include_cover and fid in ("APIC", "PIC") and not meta.cover_art_bytes:
            mime, img = _parse_id3_apic(payload, is_v22=(major == 2))
            if img:
                meta.cover_art_mime = mime
                meta.cover_art_bytes = img
    return 10 + tag_size


def _parse_id3v1(fp, file_size: int, meta: AudioMetadata) -> None:
    """ID3v2 alanları eksikse dosya sonundaki 128 baytlık ID3v1 etiketini okur."""
    if file_size < 128:
        return
    fp.seek(file_size - 128)
    tail = fp.read(128)
    if len(tail) != 128 or tail[:3] != b"TAG":
        return
    if not meta.title:
        meta.title = tail[3:33].decode("latin-1", errors="ignore").strip("\x00 ")
    if not meta.artist:
        meta.artist = tail[33:63].decode("latin-1", errors="ignore").strip("\x00 ")
    if not meta.album:
        meta.album = tail[63:93].decode("latin-1", errors="ignore").strip("\x00 ")
    if not meta.year:
        meta.year = tail[93:97].decode("latin-1", errors="ignore").strip("\x00 ")


def _parse_mp3(file_path: str, meta: AudioMetadata, include_cover: bool) -> None:
    """MP3 dosyasından ID3v2/ID3v1 etiketlerini, kapak görselini ve MPEG ses başlığını okur."""
    meta.codec_label = "MP3"
    with open(file_path, "rb") as fp:
        head = fp.read(10)
        audio_start = 0
        if len(head) == 10 and head[:3] == b"ID3":
            tag_sz = _syncsafe_to_int(head[6:10])
            read_sz = min(tag_sz + 10, 4 * 1024 * 1024)
            fp.seek(0)
            id3_data = fp.read(read_sz)
            audio_start = _parse_id3v2(id3_data, meta, include_cover=include_cover)

        if not (meta.title and meta.artist and meta.album and meta.year):
            _parse_id3v1(fp, meta.file_size, meta)

        fp.seek(min(audio_start, meta.file_size))
        scan = fp.read(65536)
        for idx in range(0, max(0, len(scan) - 4)):
            if scan[idx] != 0xFF or (scan[idx + 1] & 0xE0) != 0xE0:
                continue
            b1, b2, b3 = scan[idx + 1], scan[idx + 2], scan[idx + 3]
            ver_id = (b1 >> 3) & 0x03
            layer_bits = (b1 >> 1) & 0x03
            br_idx = (b2 >> 4) & 0x0F
            sr_idx = (b2 >> 2) & 0x03
            ch_mode = (b3 >> 6) & 0x03
            if ver_id == 1 or layer_bits == 0 or br_idx in (0, 15) or sr_idx == 3:
                continue
            ver_key = 3 if ver_id == 3 else 2
            br_table = _MPEG_BITRATES.get((ver_key, layer_bits))
            sr_table = _MPEG_SAMPLE_RATES.get(ver_id)
            if not br_table or not sr_table:
                continue
            meta.bitrate_kbps = br_table[br_idx]
            meta.sample_rate_hz = sr_table[sr_idx]
            meta.channels = 1 if ch_mode == 3 else 2
            audio_bytes = max(0, meta.file_size - (audio_start + idx))
            samples_per_frame = 1152 if ver_id == 3 else 576
            if meta.bitrate_kbps > 0 and audio_bytes > 0:
                meta.duration_sec = (audio_bytes * 8.0) / (meta.bitrate_kbps * 1000.0)
            # Xing / Info VBR çerçeve sayısı varsa daha doğru süre hesapla
            xing_off = idx + (36 if (ver_id == 3 and meta.channels == 2) else 21)
            if xing_off + 12 <= len(scan) and scan[xing_off:xing_off + 4] in (b"Xing", b"Info"):
                flags = struct.unpack(">I", scan[xing_off + 4:xing_off + 8])[0]
                if flags & 0x01:
                    frames = struct.unpack(">I", scan[xing_off + 8:xing_off + 12])[0]
                    if frames > 0 and meta.sample_rate_hz > 0:
                        meta.duration_sec = (frames * samples_per_frame) / float(meta.sample_rate_hz)
                        meta.bitrate_kbps = int((audio_bytes * 8.0) / max(0.001, meta.duration_sec) / 1000.0)
            break


def _parse_wav(file_path: str, meta: AudioMetadata) -> None:
    """WAV dosyasından teknik özellikleri ve varsa RIFF LIST/INFO etiketlerini okur."""
    meta.codec_label = "WAV"
    try:
        with wave.open(file_path, "rb") as wf:
            meta.channels = wf.getnchannels()
            meta.sample_rate_hz = wf.getframerate()
            samp_width = wf.getsampwidth()
            n_frames = wf.getnframes()
            if meta.sample_rate_hz > 0:
                meta.duration_sec = n_frames / float(meta.sample_rate_hz)
                meta.bitrate_kbps = int((meta.sample_rate_hz * meta.channels * samp_width * 8) / 1000)
    except Exception:
        return

    try:
        with open(file_path, "rb") as fp:
            header = fp.read(12)
            if len(header) < 12 or header[:4] != b"RIFF" or header[8:12] != b"WAVE":
                return
            pos = 12
            while pos + 8 <= meta.file_size:
                fp.seek(pos)
                ck_id, ck_sz = struct.unpack("<4sI", fp.read(8))
                data_pos = pos + 8
                if ck_id == b"LIST" and ck_sz >= 4:
                    list_type = fp.read(4)
                    if list_type == b"INFO":
                        end = min(meta.file_size, data_pos + ck_sz)
                        sub = data_pos + 4
                        while sub + 8 <= end:
                            fp.seek(sub)
                            sub_id, sub_sz = struct.unpack("<4sI", fp.read(8))
                            raw_val = fp.read(min(sub_sz, 512)).decode("latin-1", errors="ignore").strip("\x00 ")
                            if sub_id == b"INAM" and not meta.title:
                                meta.title = raw_val
                            elif sub_id == b"IART" and not meta.artist:
                                meta.artist = raw_val
                            elif sub_id == b"IPRD" and not meta.album:
                                meta.album = raw_val
                            elif sub_id == b"ICRD" and not meta.year:
                                meta.year = raw_val[:4]
                            sub += 8 + sub_sz + (sub_sz & 1)
                pos = data_pos + ck_sz + (ck_sz & 1)
    except Exception:
        pass


def _parse_flac(file_path: str, meta: AudioMetadata, include_cover: bool) -> None:
    """FLAC dosyasından STREAMINFO, VORBIS_COMMENT ve PICTURE bloklarını okur."""
    meta.codec_label = "FLAC"
    with open(file_path, "rb") as fp:
        if fp.read(4) != b"fLaC":
            return
        while True:
            hdr = fp.read(4)
            if len(hdr) < 4:
                break
            is_last = bool(hdr[0] & 0x80)
            block_type = hdr[0] & 0x7F
            length = (hdr[1] << 16) | (hdr[2] << 8) | hdr[3]
            payload = fp.read(length) if length <= 4 * 1024 * 1024 else b""
            if len(payload) < length:
                fp.seek(max(0, length - len(payload)), os.SEEK_CUR)

            if block_type == 0 and len(payload) >= 18:
                sr_ch_bps = struct.unpack(">Q", payload[10:18])[0]
                meta.sample_rate_hz = (sr_ch_bps >> 44) & 0xFFFFF
                meta.channels = ((sr_ch_bps >> 41) & 0x07) + 1
                total_samples = sr_ch_bps & 0xFFFFFFFFF
                if meta.sample_rate_hz > 0 and total_samples > 0:
                    meta.duration_sec = total_samples / float(meta.sample_rate_hz)
                    meta.bitrate_kbps = int((meta.file_size * 8.0) / max(0.001, meta.duration_sec) / 1000.0)
            elif block_type == 4 and len(payload) >= 8:
                v_len = struct.unpack("<I", payload[:4])[0]
                pos = 4 + v_len
                if pos + 4 <= len(payload):
                    count = struct.unpack("<I", payload[pos:pos + 4])[0]
                    pos += 4
                    for _ in range(min(count, 256)):
                        if pos + 4 > len(payload):
                            break
                        c_len = struct.unpack("<I", payload[pos:pos + 4])[0]
                        pos += 4
                        entry = payload[pos:pos + c_len].decode("utf-8", errors="ignore")
                        pos += c_len
                        if "=" in entry:
                            k, v = entry.split("=", 1)
                            ku = k.upper()
                            if ku == "TITLE" and not meta.title:
                                meta.title = v.strip()
                            elif ku == "ARTIST" and not meta.artist:
                                meta.artist = v.strip()
                            elif ku == "ALBUM" and not meta.album:
                                meta.album = v.strip()
                            elif ku == "DATE" and not meta.year:
                                meta.year = v.strip()[:4]
            elif include_cover and block_type == 6 and len(payload) >= 32 and not meta.cover_art_bytes:
                pos = 4
                mime_len = struct.unpack(">I", payload[pos:pos + 4])[0]
                pos += 4
                mime = payload[pos:pos + mime_len].decode("latin-1", errors="ignore")
                pos += mime_len
                desc_len = struct.unpack(">I", payload[pos:pos + 4])[0]
                pos += 4 + desc_len + 16
                if pos + 4 <= len(payload):
                    pic_len = struct.unpack(">I", payload[pos:pos + 4])[0]
                    pos += 4
                    if pos + pic_len <= len(payload):
                        meta.cover_art_mime = mime or "image/jpeg"
                        meta.cover_art_bytes = payload[pos:pos + pic_len]
            if is_last:
                break


def _iter_bmff_boxes(data: bytes, start: int, end: int):
    """ISO BMFF (M4A/MP4) kutularını (box_type, payload_start, box_end) olarak üretir."""
    pos = start
    while pos + 8 <= end:
        size, btype = struct.unpack(">I4s", data[pos:pos + 8])
        hdr = 8
        if size == 1 and pos + 16 <= end:
            size = struct.unpack(">Q", data[pos + 8:pos + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - pos
        box_end = pos + size
        if size < hdr or box_end > end:
            break
        yield btype, pos + hdr, box_end
        pos = box_end


def _parse_m4a(file_path: str, meta: AudioMetadata, include_cover: bool) -> None:
    """M4A/AAC konteynerinden süre, temel etiketler ve kapak resmini okur."""
    meta.codec_label = "M4A"
    with open(file_path, "rb") as fp:
        data = fp.read(min(meta.file_size, 4 * 1024 * 1024))
    for btype, pstart, bend in _iter_bmff_boxes(data, 0, len(data)):
        if btype != b"moov":
            continue
        for ctype, cstart, cend in _iter_bmff_boxes(data, pstart, bend):
            if ctype == b"mvhd" and cend - cstart >= 20:
                ver = data[cstart]
                if ver == 1 and cend - cstart >= 32:
                    timescale = struct.unpack(">I", data[cstart + 20:cstart + 24])[0]
                    dur = struct.unpack(">Q", data[cstart + 24:cstart + 32])[0]
                else:
                    timescale = struct.unpack(">I", data[cstart + 12:cstart + 16])[0]
                    dur = struct.unpack(">I", data[cstart + 16:cstart + 20])[0]
                if timescale > 0 and dur > 0:
                    meta.duration_sec = dur / float(timescale)
                    meta.bitrate_kbps = int((meta.file_size * 8.0) / max(0.001, meta.duration_sec) / 1000.0)
            elif ctype == b"udta":
                for utype, ustart, uend in _iter_bmff_boxes(data, cstart, cend):
                    if utype != b"meta" or uend - ustart < 4:
                        continue
                    for mtype, mstart, mend in _iter_bmff_boxes(data, ustart + 4, uend):
                        if mtype != b"ilst":
                            continue
                        for itype, istart, iend in _iter_bmff_boxes(data, mstart, mend):
                            for dtype, dstart, dend in _iter_bmff_boxes(data, istart, iend):
                                if dtype != b"data" or dend - dstart < 8:
                                    continue
                                raw_val = data[dstart + 8:dend]
                                if itype == b"\xa9nam" and not meta.title:
                                    meta.title = raw_val.decode("utf-8", errors="ignore").strip()
                                elif itype == b"\xa9ART" and not meta.artist:
                                    meta.artist = raw_val.decode("utf-8", errors="ignore").strip()
                                elif itype == b"\xa9alb" and not meta.album:
                                    meta.album = raw_val.decode("utf-8", errors="ignore").strip()
                                elif itype == b"\xa9day" and not meta.year:
                                    meta.year = raw_val.decode("utf-8", errors="ignore").strip()[:4]
                                elif include_cover and itype == b"covr" and not meta.cover_art_bytes:
                                    flags = struct.unpack(">I", data[dstart:dstart + 4])[0] & 0xFFFFFF
                                    meta.cover_art_mime = "image/png" if flags == 14 else "image/jpeg"
                                    meta.cover_art_bytes = raw_val


def _parse_shell_duration(text: str) -> float:
    """Windows Shell 'HH:MM:SS' süre metnini saniyeye çevirir."""
    m = re.search(r"(\d+):(\d{2}):(\d{2})", str(text or ""))
    if not m:
        return 0.0
    return int(m.group(1)) * 3600.0 + int(m.group(2)) * 60.0 + int(m.group(3))


def _fill_from_windows_shell(file_path: str, meta: AudioMetadata) -> None:
    """Eksik ses etiket ve süre bilgilerini Windows Shell COM GetDetailsOf ile tamamlar."""
    if os.name != "nt":
        return
    try:
        from ib_core.ib_mtp_service import com_shell
        abs_path = os.path.abspath(file_path)
        folder = os.path.dirname(abs_path)
        fname = os.path.basename(abs_path)
        with com_shell() as shell:
            ns = shell.Namespace(folder)
            item = ns.ParseName(fname) if ns else None
            if not item:
                return
            for idx in range(0, 35):
                col = str(ns.GetDetailsOf(None, idx) or "").strip().lower()
                val = str(ns.GetDetailsOf(item, idx) or "").strip()
                if not col or not val:
                    continue
                if meta.duration_sec <= 0 and col in ("length", "uzunluk", "süre"):
                    meta.duration_sec = _parse_shell_duration(val)
                elif not meta.artist and col in ("contributing artists", "katkıda bulunan sanatçılar", "artists", "sanatçılar"):
                    meta.artist = val
                elif not meta.album and col in ("album", "albüm"):
                    meta.album = val
                elif not meta.title and col in ("title", "başlık"):
                    meta.title = val
                elif not meta.year and col in ("year", "yıl"):
                    meta.year = val[:4]
                elif meta.bitrate_kbps <= 0 and col in ("bit rate", "bit hızı"):
                    digits = re.findall(r"\d+", val)
                    if digits:
                        meta.bitrate_kbps = int(digits[0])
    except Exception:
        pass


def extract_wav_rms_envelope(file_path: str, num_bars: int = 48) -> List[float]:
    """WAV dosyası için saf Python wave+struct ile normalize [0.0..1.0] RMS genlik zarfı çıkarır."""
    bars = max(8, min(128, int(num_bars)))
    if not file_path or not os.path.isfile(file_path):
        return []
    try:
        with wave.open(file_path, "rb") as wf:
            n_ch = wf.getnchannels()
            sw = wf.getsampwidth()
            n_frames = wf.getnframes()
            if n_frames <= 0 or n_ch <= 0 or sw not in (1, 2, 3, 4):
                return []
            step = max(1, n_frames // bars)
            peaks: List[float] = []
            max_amp = float(128 if sw == 1 else (1 << (8 * sw - 1)))
            for _ in range(bars):
                raw = wf.readframes(min(step, 4096))
                if not raw:
                    break
                if sw == 1:
                    vals = [b - 128 for b in raw]
                elif sw == 2:
                    cnt = len(raw) // 2
                    vals = struct.unpack(f"<{cnt}h", raw[:cnt * 2])
                elif sw == 4:
                    cnt = len(raw) // 4
                    vals = struct.unpack(f"<{cnt}i", raw[:cnt * 4])
                else:
                    vals = []
                    for i in range(0, len(raw) - 2, 3):
                        chunk = raw[i:i + 3] + (b"\xff" if raw[i + 2] & 0x80 else b"\x00")
                        vals.append(struct.unpack("<i", chunk)[0] >> 8)
                if not vals:
                    peaks.append(0.0)
                    continue
                rms = (sum(v * v for v in vals) / float(len(vals))) ** 0.5
                peaks.append(min(1.0, rms / max_amp))
            top = max(peaks) if peaks else 0.0
            if top > 0.001:
                peaks = [round(p / top, 3) for p in peaks]
            return peaks
    except Exception:
        return []


def read_audio_metadata(file_path: str, include_cover: bool = True, use_shell_fallback: bool = True) -> AudioMetadata:
    """Ses dosyasının uzantısına göre saf Python okuyucusu ve gerekirse Shell COM ile metadata üretir."""
    abs_path = os.path.abspath(file_path) if file_path else ""
    file_name = os.path.basename(abs_path)
    ext = os.path.splitext(file_name)[1].lower()
    size = os.path.getsize(abs_path) if abs_path and os.path.isfile(abs_path) else 0
    meta = AudioMetadata(file_path=abs_path, file_name=file_name, ext=ext, file_size=size, codec_label=ext.lstrip(".").upper())
    if not abs_path or not os.path.isfile(abs_path):
        return meta
    try:
        if ext == ".mp3":
            _parse_mp3(abs_path, meta, include_cover=include_cover)
        elif ext == ".wav":
            _parse_wav(abs_path, meta)
        elif ext == ".flac":
            _parse_flac(abs_path, meta, include_cover=include_cover)
        elif ext in (".m4a", ".mp4"):
            _parse_m4a(abs_path, meta, include_cover=include_cover)
    except Exception:
        pass
    if use_shell_fallback and (meta.duration_sec <= 0 or ext in (".wma", ".ogg", ".aac")):
        _fill_from_windows_shell(abs_path, meta)
    return meta


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Kullanım: python -m ib_core.ib_media_metadata <ses_dosyasi_yolu>")
        raise SystemExit(1)
    m = read_audio_metadata(sys.argv[1])
    print(f"Başlık  : {m.display_title}")
    print(f"Sanatçı : {m.artist or '-'}")
    print(f"Albüm   : {m.album or '-'}")
    print(f"Yıl     : {m.year or '-'}")
    print(f"Süre    : {format_duration(m.duration_sec)}")
    print(f"Teknik  : {m.technical_summary}")
    print(f"Kapak   : {'Var (' + str(len(m.cover_art_bytes or b'')) + ' bayt)' if m.has_cover_art else 'Yok'}")
