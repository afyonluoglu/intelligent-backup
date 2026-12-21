"""Microsoft Word COM arayüzü üzerinden izole geçici kopyalarla yerel Track Changes karşılaştırması açar."""

import os
import re
import shutil
import uuid

from ib_core.ib_safety_utils import get_session_preview_dir

WORD_COMPARE_EXTS = (".docx", ".doc")
WD_COMPARE_DESTINATION_NEW = 2
WD_GRANULARITY_WORD_LEVEL = 1
WD_DO_NOT_SAVE_CHANGES = 0


def is_microsoft_word_installed() -> bool:
    """Windows kayıt defterinde Word.Application COM kaydının bulunup bulunmadığını döndürür."""
    if os.name != "nt":
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, "Word.Application"):
            return True
    except (ImportError, OSError):
        return False


def _copy_pair_to_temp_compare_dir(old_path: str, new_path: str, display_name: str = "") -> tuple[str, str]:
    """Orijinal ve yedek dosyaları kilitlememek için ikisini oturum geçici klasörüne kopyalar."""
    cmp_dir = os.path.join(get_session_preview_dir(), f"word_cmp_{uuid.uuid4().hex[:8]}")
    os.makedirs(cmp_dir, exist_ok=True)
    base_name = display_name or os.path.basename(new_path or old_path or "belge.docx")
    stem = os.path.splitext(base_name)[0] or "belge"
    safe_stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("_")[:48] or "belge"
    old_ext = os.path.splitext(old_path)[1].lower() or ".docx"
    new_ext = os.path.splitext(new_path)[1].lower() or ".docx"
    tmp_old = os.path.join(cmp_dir, f"Eski_{safe_stem}{old_ext}")
    tmp_new = os.path.join(cmp_dir, f"Guncel_{safe_stem}{new_ext}")
    shutil.copy2(old_path, tmp_old)
    shutil.copy2(new_path, tmp_new)
    return tmp_old, tmp_new


def _safe_close_word_doc(doc) -> None:
    """Açık Word belgesini değişiklikleri kaydetmeden güvenli biçimde kapatır."""
    if doc is None:
        return
    try:
        doc.Close(SaveChanges=WD_DO_NOT_SAVE_CHANGES)
    except Exception:
        pass


def open_word_com_comparison(old_path: str, new_path: str, display_name: str = "") -> tuple[bool, str]:
    """Eski ve güncel Word dosyalarının izole kopyalarını Microsoft Word CompareDocuments ile karşılaştırır."""
    if os.name != "nt":
        return False, "Microsoft Word COM karşılaştırması yalnızca Windows üzerinde desteklenir."
    if not old_path or not os.path.isfile(old_path):
        return False, "Eski sürüm dosyası diskte bulunamadı."
    if not new_path or not os.path.isfile(new_path):
        return False, "Güncel sürüm dosyası diskte bulunamadı."

    old_ext = os.path.splitext(old_path)[1].lower()
    new_ext = os.path.splitext(new_path)[1].lower()
    if old_ext not in WORD_COMPARE_EXTS or new_ext not in WORD_COMPARE_EXTS:
        return False, "Yalnızca .docx ve .doc dosyaları Microsoft Word'de karşılaştırılabilir."
    if not is_microsoft_word_installed():
        return False, "Bu bilgisayarda Microsoft Word yüklü değil."

    try:
        import pythoncom
        import win32com.client
    except ImportError:
        return False, "pywin32 COM bileşeni bulunamadı."

    try:
        tmp_old, tmp_new = _copy_pair_to_temp_compare_dir(old_path, new_path, display_name=display_name)
    except OSError as err:
        return False, f"Geçici karşılaştırma kopyası hazırlanamadı: {err}"

    pythoncom.CoInitialize()
    word = None
    orig_doc = None
    rev_doc = None
    try:
        word = win32com.client.DispatchEx("Word.Application")
        try:
            word.Visible = False
            word.DisplayAlerts = 0
        except Exception:
            pass

        orig_doc = word.Documents.Open(
            os.path.abspath(tmp_old),
            ConfirmConversions=False,
            ReadOnly=True,
            AddToRecentFiles=False,
            Visible=False,
        )
        rev_doc = word.Documents.Open(
            os.path.abspath(tmp_new),
            ConfirmConversions=False,
            ReadOnly=True,
            AddToRecentFiles=False,
            Visible=False,
        )
        cmp_doc = word.CompareDocuments(
            OriginalDocument=orig_doc,
            RevisedDocument=rev_doc,
            Destination=WD_COMPARE_DESTINATION_NEW,
            Granularity=WD_GRANULARITY_WORD_LEVEL,
            CompareFormatting=True,
            CompareCaseChanges=True,
            CompareWhitespace=True,
            CompareTables=True,
            CompareHeaders=True,
            CompareFootnotes=True,
            CompareTextboxes=True,
            CompareFields=True,
            CompareComments=True,
            CompareMoves=True,
            RevisedAuthor="Intelligent Backup",
            IgnoreAllComparisonWarnings=True,
        )
        _safe_close_word_doc(orig_doc)
        orig_doc = None
        _safe_close_word_doc(rev_doc)
        rev_doc = None

        word.Visible = True
        try:
            word.Activate()
            if cmp_doc is not None:
                cmp_doc.Activate()
        except Exception:
            pass
        return True, "Microsoft Word karşılaştırması açıldı."
    except Exception as err:
        _safe_close_word_doc(orig_doc)
        _safe_close_word_doc(rev_doc)
        if word is not None:
            try:
                word.Quit(SaveChanges=WD_DO_NOT_SAVE_CHANGES)
            except Exception:
                pass
        return False, f"Microsoft Word karşılaştırması başlatılamadı: {err}"
    finally:
        pythoncom.CoUninitialize()
