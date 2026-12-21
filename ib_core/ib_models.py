"""Yedekleme profilleri, kuralları, USB donanım kimlikleri, görevleri ve oturum sonuçları için tipli dataclass modelleri."""

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class UsbIdentity:
    """Bir USB sürücü bölümünün donanım seri numarası ve birim bilgilerini taşıyan tipli veri modeli."""

    usb_key: str
    alias: str = ""
    match_mode: str = "HARDWARE_SERIAL"
    hardware_serial: str = ""
    vendor: str = ""
    product: str = ""
    partition_number: int = 1
    volume_guid: str = ""
    volume_serial: str = ""
    total_bytes: int = 0
    last_label: str = ""
    last_drive_letter: str = ""

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UsbIdentity":
        """Sözlük verisinden UsbIdentity örneği oluşturur."""
        src = data if isinstance(data, dict) else {}
        return cls(
            usb_key=str(src.get("usb_key", "") or "").strip(),
            alias=str(src.get("alias", "") or "").strip(),
            match_mode=str(src.get("match_mode", "HARDWARE_SERIAL") or "HARDWARE_SERIAL").strip(),
            hardware_serial=str(src.get("hardware_serial", "") or "").strip(),
            vendor=str(src.get("vendor", "") or "").strip(),
            product=str(src.get("product", "") or "").strip(),
            partition_number=int(src.get("partition_number", 1) or 0),
            volume_guid=str(src.get("volume_guid", "") or "").strip(),
            volume_serial=str(src.get("volume_serial", "") or "").strip().upper(),
            total_bytes=int(src.get("total_bytes", 0) or 0),
            last_label=str(src.get("last_label") or src.get("label") or "").strip(),
            last_drive_letter=str(src.get("last_drive_letter") or src.get("drive_letter") or "").strip().upper(),
        )

    def to_dict(self) -> Dict[str, Any]:
        """UsbIdentity örneğini veritabanı ve JSON uyumlu sözlüğe dönüştürür."""
        return {
            "usb_key": self.usb_key,
            "alias": self.alias,
            "match_mode": self.match_mode,
            "hardware_serial": self.hardware_serial,
            "vendor": self.vendor,
            "product": self.product,
            "partition_number": int(self.partition_number),
            "volume_guid": self.volume_guid,
            "volume_serial": self.volume_serial,
            "total_bytes": int(self.total_bytes),
            "last_label": self.last_label,
            "last_drive_letter": self.last_drive_letter,
        }


@dataclass
class ProfileRule:
    """Bir yedekleme profilindeki tekil kaynak-hedef kuralını ve USB bağlamalarını temsil eden tipli veri modeli."""

    source_path: List[str]
    target_dir: str
    source_display: str = ""
    include_mask: str = "*.*"
    exclude_mask: str = ""
    include_subfolders: bool = True
    is_active: bool = True
    rule_id: int = 0
    rule_name: str = ""
    source_usb_bindings: List[Dict[str, Any]] = field(default_factory=list)
    target_usb_bindings: List[Dict[str, Any]] = field(default_factory=list)
    source_rel_path: str = ""
    target_rel_path: str = ""
    multi_usb_mode: str = "ask"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ProfileRule":
        """Sözlük verisinden ProfileRule örneği oluşturur."""
        raw_src = data.get("source_path", [])
        if isinstance(raw_src, str):
            src_list = [p.strip() for p in raw_src.replace("/", "\\").split("\\") if p.strip()]
        else:
            src_list = [str(p) for p in (raw_src or []) if str(p).strip()]
        src_usb = [
            UsbIdentity.from_dict(b).to_dict()
            for b in (data.get("source_usb_bindings") or [])
            if isinstance(b, dict) and str(b.get("usb_key") or "").strip()
        ]
        tgt_usb = [
            UsbIdentity.from_dict(b).to_dict()
            for b in (data.get("target_usb_bindings") or [])
            if isinstance(b, dict) and str(b.get("usb_key") or "").strip()
        ]
        return cls(
            source_path=src_list,
            target_dir=str(data.get("target_dir", "") or "").strip(),
            source_display=str(data.get("source_display") or "\\".join(src_list)),
            include_mask=str(data.get("include_mask") or "*.*"),
            exclude_mask=str(data.get("exclude_mask") or ""),
            include_subfolders=bool(data.get("include_subfolders", True)),
            is_active=bool(data.get("is_active", True)),
            rule_id=int(data.get("id", 0) or 0),
            rule_name=str(data.get("rule_name", "") or "").strip(),
            source_usb_bindings=src_usb,
            target_usb_bindings=tgt_usb,
            source_rel_path=str(data.get("source_rel_path", "") or "").strip(),
            target_rel_path=str(data.get("target_rel_path", "") or "").strip(),
            multi_usb_mode=str(data.get("multi_usb_mode", "ask") or "ask").strip().lower(),
        )

    def to_dict(self) -> Dict[str, Any]:
        """ProfileRule örneğini veritabanı/JSON uyumlu sözlüğe dönüştürür."""
        return {
            "id": self.rule_id,
            "rule_name": self.rule_name,
            "source_path": list(self.source_path),
            "source_display": self.source_display or "\\".join(self.source_path),
            "target_dir": self.target_dir,
            "include_mask": self.include_mask or "*.*",
            "exclude_mask": self.exclude_mask or "",
            "include_subfolders": bool(self.include_subfolders),
            "is_active": bool(self.is_active),
            "source_usb_bindings": [dict(b) for b in self.source_usb_bindings],
            "target_usb_bindings": [dict(b) for b in self.target_usb_bindings],
            "source_rel_path": self.source_rel_path,
            "target_rel_path": self.target_rel_path,
            "multi_usb_mode": self.multi_usb_mode or "ask",
        }


@dataclass
class BackupProfile:
    """Yedekleme profilinin meta verilerini, USB cihaz anahtarını, seçeneklerini ve kurallarını tutan tipli veri modeli."""

    name: str
    device_name: str = ""
    device_type: str = "MTP"
    device_usb_key: str = ""
    options: Dict[str, Any] = field(default_factory=dict)
    rules: List[ProfileRule] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BackupProfile":
        """Sözlük verisinden BackupProfile örneği oluşturur."""
        opts = data.get("options", {})
        return cls(
            name=str(data.get("name", "") or "").strip(),
            device_name=str(data.get("device_name", "") or "").strip(),
            device_type=str(data.get("device_type", "MTP") or "MTP").strip(),
            device_usb_key=str(data.get("device_usb_key", "") or "").strip(),
            options=dict(opts) if isinstance(opts, dict) else {},
            rules=[ProfileRule.from_dict(r) for r in (data.get("rules") or []) if isinstance(r, dict)],
        )

    def to_dict(self) -> Dict[str, Any]:
        """BackupProfile örneğini JSON dışa aktarım uyumlu sözlüğe dönüştürür."""
        return {
            "name": self.name,
            "device_name": self.device_name,
            "device_type": self.device_type,
            "device_usb_key": self.device_usb_key,
            "options": dict(self.options),
            "rules": [r.to_dict() for r in self.rules],
        }


@dataclass
class CopySessionResult:
    """Bir yedekleme kopyalama oturumunun özet sonuç metriklerini tutan tipli veri modeli."""

    session_id: int
    status: str
    copied_count: int = 0
    failed_count: int = 0
    copied_bytes: int = 0
    error_message: str = ""
