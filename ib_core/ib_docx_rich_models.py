"""Zengin biçimli Word (.docx) ayrıştırıcı veri modelleri."""

from dataclasses import dataclass, field
from typing import Any, List

from ib_core.ib_docx_parser import DocxMediaItem, DocxMetadata


@dataclass
class DocxRichRun:
    """Paragraf içindeki tek bir metin veya satır içi görsel parçasının biçim ve içerik bilgisini taşır."""

    text: str = ""
    bold: bool = False
    italic: bool = False
    underline: bool = False
    strike: bool = False
    color_hex: str = ""
    highlight_hex: str = ""
    font_size_pt: float = 0.0
    font_family: str = ""
    image_media_path: str = ""
    image_w_px: int = 0
    image_h_px: int = 0
    image_align: str = ""
    image_floating: bool = False
    image_pos_h_px: int = 0
    image_pos_v_px: int = 0
    hyperlink_url: str = ""
    is_page_break: bool = False
    page_break_kind: str = ""
    vert_align: str = ""
    note_ref_kind: str = ""
    note_ref_id: str = ""
    rev_type: str = ""
    rev_author: str = ""
    rev_date: str = ""


@dataclass
class DocxRichParagraph:
    """Biçimli metin parçaları, arka plan dolgusu, alt kenar çizgisi, liste öneki ve başlık düzeyi içeren paragraf."""

    runs: List[DocxRichRun] = field(default_factory=list)
    style_id: str = ""
    heading_level: int = 0
    is_visual_heading: bool = False
    align: str = "left"
    bg_hex: str = ""
    border_bottom_hex: str = ""
    border_bottom_px: int = 0
    indent_left_px: int = 0
    space_before_px: int = 0
    space_after_px: int = 0
    list_prefix: str = ""
    list_level: int = 0
    plain_text: str = ""
    page_break_before: bool = False
    page_break_after: bool = False


@dataclass
class DocxRichCell:
    """Tablo hücresi içindeki tüm paragrafları, iç içe blokları, arka plan rengini ve kenarlık rengini taşır."""

    paragraphs: List[DocxRichParagraph] = field(default_factory=list)
    blocks: List[Any] = field(default_factory=list)
    bg_hex: str = ""
    border_hex: str = ""
    border_top_hex: str = ""
    border_bottom_hex: str = ""
    border_left_hex: str = ""
    border_right_hex: str = ""
    border_top_px: int = 0
    border_bottom_px: int = 0
    border_left_px: int = 0
    border_right_px: int = 0
    has_explicit_borders: bool = False
    grid_span: int = 1


@dataclass
class DocxRichTable:
    """Gerçek çok-paragraflı hücreleri ve tablo geneli renk/kenarlık bilgisini taşıyan tablo nesnesi."""

    table_index: int = 0
    rows: List[List[DocxRichCell]] = field(default_factory=list)
    border_hex: str = ""
    border_top_hex: str = ""
    border_bottom_hex: str = ""
    border_left_hex: str = ""
    border_right_hex: str = ""
    border_inside_h_hex: str = ""
    border_inside_v_hex: str = ""
    border_top_px: int = 0
    border_bottom_px: int = 0
    border_left_px: int = 0
    border_right_px: int = 0
    border_inside_h_px: int = 0
    border_inside_v_px: int = 0
    has_explicit_borders: bool = False
    has_header_row: bool = False
    bg_hex: str = ""
    align: str = "left"
    col_widths_dxa: List[int] = field(default_factory=list)


@dataclass
class DocxRichAuxItem:
    """Üstbilgi, altbilgi, dipnot veya yorum bölümünden çözümlenmiş zengin paragrafları taşır."""

    kind: str = ""
    section_label: str = ""
    paragraphs: List[DocxRichParagraph] = field(default_factory=list)
    author: str = ""
    date: str = ""
    note_id: str = ""


@dataclass
class DocxRichDocument:
    """Zengin OOXML ayrıştırma sonucunda elde edilen belge öğeleri, görseller ve meta veriyi tutar."""

    elements: List[Any] = field(default_factory=list)
    aux_items: List[DocxRichAuxItem] = field(default_factory=list)
    media: List[DocxMediaItem] = field(default_factory=list)
    metadata: DocxMetadata = field(default_factory=DocxMetadata)
    inline_media_paths: set = field(default_factory=set)
    truncated_elements: int = 0
    error: str = ""
