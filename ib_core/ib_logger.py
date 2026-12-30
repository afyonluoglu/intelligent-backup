import atexit
import hashlib
import logging
from logging.handlers import RotatingFileHandler
import os
import sys
import threading

_LOGGER_LOCK = threading.Lock()
_ROOT_LOGGERS = {}
_CONFIGURED_LOGGERS = {}


class _DurableRotatingFileHandler(RotatingFileHandler):
    """Her log kaydından sonra flush ve os.fsync ile verinin diske yazılmasını garanti eden handler."""

    def _sync_to_disk(self) -> None:
        """Aktif log akışını tamponlardan boşaltıp işletim sistemi düzeyinde diske yazar."""
        try:
            self.flush()
            stream = getattr(self, "stream", None)
            if stream is not None and not getattr(stream, "closed", True):
                os.fsync(stream.fileno())
        except (OSError, ValueError, AttributeError):
            pass

    def emit(self, record) -> None:
        """Log kaydını yazar ve hemen ardından diske senkronlar."""
        super().emit(record)
        self._sync_to_disk()


def _is_dir_writable(dir_path):
    """Belirtilen dizinin yazılabilir olup olmadığını güvenli biçimde test eder."""
    try:
        if not dir_path or not os.path.isdir(dir_path):
            return False
        probe = os.path.join(dir_path, f".ib_write_probe_{os.getpid()}")
        with open(probe, "w", encoding="utf-8"):
            pass
        os.remove(probe)
        return True
    except OSError:
        return False


def get_app_data_dir(base_dir=None):
    """Uygulama log/veri dizinini döndürür; kaynak dizin salt-okunursa %LOCALAPPDATA%\\IntelligentBackup kullanır."""
    if base_dir:
        return os.path.abspath(base_dir)
    env_dir = os.environ.get("IB_DATA_DIR", "").strip()
    if env_dir:
        return os.path.abspath(env_dir)
    app_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    is_frozen = bool(getattr(sys, "frozen", False))
    force_localappdata = os.environ.get("IB_USE_LOCALAPPDATA", "").strip().lower() in ("1", "true", "yes")
    if is_frozen or force_localappdata or not _is_dir_writable(app_root):
        local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(local_app, "IntelligentBackup")
    return app_root


def get_log_file_path(base_dir=None):
    """Uygulamanın dönen teknik hata günlüğü dosyasının (ib_app.log) tam yolunu döndürür."""
    return os.path.join(get_app_data_dir(base_dir=base_dir), "ib_app.log")


def _get_or_create_root_logger(target_path, is_default=False):
    """Verilen log dosyası için tek bir RotatingFileHandler'a sahip kök logger nesnesini döndürür."""
    norm_key = os.path.normcase(os.path.abspath(target_path))
    existing = _ROOT_LOGGERS.get(norm_key)
    if existing is not None and existing.handlers:
        return existing

    if is_default:
        root_name = "intelligent_backup"
    else:
        path_tag = hashlib.sha1(norm_key.encode("utf-8", errors="replace")).hexdigest()[:12]
        root_name = f"intelligent_backup_file.{path_tag}"

    root_logger = logging.getLogger(root_name)
    root_logger.setLevel(logging.INFO)
    root_logger.propagate = False

    if not root_logger.handlers:
        try:
            os.makedirs(os.path.dirname(target_path), exist_ok=True)
            handler = _DurableRotatingFileHandler(
                target_path,
                maxBytes=2 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            )
            handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
            root_logger.addHandler(handler)
        except OSError:
            root_logger.addHandler(logging.NullHandler())

    _ROOT_LOGGERS[norm_key] = root_logger
    return root_logger


def get_logger(name="intelligent_backup", log_path=None):
    """Tekil kök RotatingFileHandler üzerinden kayıt yazan merkezi uygulama logger nesnesini döndürür."""
    is_default = log_path is None
    target_path = os.path.abspath(log_path or get_log_file_path())
    norm_key = os.path.normcase(target_path)
    clean_name = str(name or "intelligent_backup").strip().lstrip(".")
    cache_key = (clean_name, norm_key)

    with _LOGGER_LOCK:
        root_logger = _get_or_create_root_logger(target_path, is_default=is_default)
        if cache_key in _CONFIGURED_LOGGERS:
            return _CONFIGURED_LOGGERS[cache_key]

        if is_default and clean_name == "intelligent_backup":
            logger = root_logger
        else:
            child_name = f"{root_logger.name}.{clean_name}"
            logger = logging.getLogger(child_name)
            logger.setLevel(logging.INFO)
            logger.propagate = True

        _CONFIGURED_LOGGERS[cache_key] = logger
        return logger


def flush_all_loggers() -> None:
    """Açık tüm kök logger handler tamponlarını diske boşaltıp senkronlar."""
    with _LOGGER_LOCK:
        loggers = list(_ROOT_LOGGERS.values())
    for root_logger in loggers:
        for h in list(root_logger.handlers):
            try:
                sync_fn = getattr(h, "_sync_to_disk", None)
                if callable(sync_fn):
                    sync_fn()
                else:
                    h.flush()
            except Exception:
                pass


atexit.register(flush_all_loggers)


def close_logger_handlers(log_path=None):
    """Belirtilen log dosyasına bağlı kök RotatingFileHandler tanıtıcılarını güvenle kapatır ve serbest bırakır."""
    target_path = os.path.abspath(log_path or get_log_file_path())
    norm_key = os.path.normcase(target_path)
    with _LOGGER_LOCK:
        root_logger = _ROOT_LOGGERS.pop(norm_key, None)
        if root_logger is not None:
            for h in list(root_logger.handlers):
                try:
                    h.flush()
                    h.close()
                except Exception:
                    pass
                root_logger.removeHandler(h)
        for key in [k for k in _CONFIGURED_LOGGERS if k[1] == norm_key]:
            _CONFIGURED_LOGGERS.pop(key, None)
