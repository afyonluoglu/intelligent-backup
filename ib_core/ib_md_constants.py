"""UI ve Tkinter bağımlılığı olmadan Markdown sabitleri (emoji haritası, uyarı stilleri ve başlık slugify)."""

import re

EMOJI_MAP = {
    ":rocket:": "🚀", ":smile:": "😄", ":tada:": "🎉", ":fire:": "🔥",
    ":check:": "✅", ":white_check_mark:": "✅", ":x:": "❌", ":warning:": "⚠️",
    ":bulb:": "💡", ":book:": "📘", ":star:": "⭐", ":heart:": "❤️",
    ":thumbsup:": "👍", ":eyes:": "👀", ":gear:": "⚙️", ":folder:": "📁",
    ":file_folder:": "📁", ":memo:": "📝", ":sparkles:": "✨", ":bug:": "🐛",
}

ALERT_STYLES = {
    "NOTE": ("ℹ️ Not", "#1f3a5f", "#58a6ff"),
    "TIP": ("💡 İpucu", "#1b3a24", "#66bb6a"),
    "IMPORTANT": ("❗ Önemli", "#3b2354", "#c084fc"),
    "WARNING": ("⚠️ Uyarı", "#4a3b10", "#ffb74d"),
    "CAUTION": ("🚨 Dikkat", "#4a1c1c", "#ef9a9a"),
}


def slugify_md_heading(text):
    """Başlık metnini Markdown iç bağlantı (#anchor) kimliğine dönüştürür."""
    cleaned = re.sub(r"[^\w\s-]", "", str(text or "").strip().lower())
    return re.sub(r"\s+", "-", cleaned).strip("-")


_slugify = slugify_md_heading
