from pathlib import Path
import html
import os
import re

import mistune
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, KeepTogether, PageTemplate, Paragraph, Spacer,
    PageBreak, LongTable, TableStyle, ListFlowable, ListItem, Image,
)
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("THESIS_REVIEW_SRC", ROOT / "docs" / "thesis-draft.md"))
OUT = Path(os.environ.get("THESIS_REVIEW_OUT", ROOT / ".local" / "runs" / "final-delivery-colab-20261220" / "thesis-draft-review.pdf"))
FONT_DIR = Path("/System/Library/Fonts/Supplemental")

pdfmetrics.registerFont(TTFont("Review", str(FONT_DIR / "Times New Roman.ttf")))
pdfmetrics.registerFont(TTFont("Review-Bold", str(FONT_DIR / "Times New Roman Bold.ttf")))
pdfmetrics.registerFont(TTFont("Review-Italic", str(FONT_DIR / "Times New Roman Italic.ttf")))
pdfmetrics.registerFont(TTFont("Review-BoldItalic", str(FONT_DIR / "Times New Roman Bold Italic.ttf")))
pdfmetrics.registerFontFamily("Review", normal="Review", bold="Review-Bold", italic="Review-Italic", boldItalic="Review-BoldItalic")

styles = {
    "body": ParagraphStyle("Body", fontName="Review", fontSize=13, leading=19.5, firstLineIndent=12.7*mm, alignment=TA_JUSTIFY, spaceAfter=0, splitLongWords=True),
    "h1": ParagraphStyle("H1", fontName="Review-Bold", fontSize=16, leading=24, alignment=TA_CENTER, spaceBefore=10, spaceAfter=13, keepWithNext=True),
    "h2": ParagraphStyle("H2", fontName="Review-Bold", fontSize=14, leading=21, alignment=TA_LEFT, spaceBefore=13, spaceAfter=8, keepWithNext=True),
    "h3": ParagraphStyle("H3", fontName="Review-BoldItalic", fontSize=14, leading=21, alignment=TA_LEFT, spaceBefore=10, spaceAfter=5, keepWithNext=True),
    "h4": ParagraphStyle("H4", fontName="Review", fontSize=14, leading=21, alignment=TA_LEFT, spaceBefore=8, spaceAfter=4, keepWithNext=True),
    "chapter": ParagraphStyle("Chapter", fontName="Review-Bold", fontSize=16, leading=24, alignment=TA_CENTER, spaceBefore=12, spaceAfter=18, keepWithNext=True),
    "cover": ParagraphStyle("Cover", fontName="Review", fontSize=13, leading=19.5, alignment=TA_CENTER, spaceBefore=2, spaceAfter=5),
    "small": ParagraphStyle("Small", fontName="Review", fontSize=12, leading=18, alignment=TA_LEFT),
    "quote": ParagraphStyle("Quote", fontName="Review-Italic", fontSize=13, leading=19.5, leftIndent=20*mm, rightIndent=7*mm, spaceBefore=3, spaceAfter=9),
    "toc0": ParagraphStyle("TOC0", fontName="Review", fontSize=11, leading=16, leftIndent=0, firstLineIndent=0, spaceAfter=3),
    "toc1": ParagraphStyle("TOC1", fontName="Review", fontSize=10, leading=14, leftIndent=8*mm, firstLineIndent=0, spaceAfter=2),
    "list0": ParagraphStyle("List0", fontName="Review", fontSize=11, leading=16, leftIndent=0, firstLineIndent=0, spaceAfter=5),
    "caption": ParagraphStyle("Caption", fontName="Review-Bold", fontSize=12, leading=18, alignment=TA_CENTER, firstLineIndent=0, spaceBefore=3, spaceAfter=6, keepWithNext=True),
}

def inline(nodes):
    out = []
    for n in nodes or []:
        typ = n.get("type")
        raw = html.escape(n.get("raw", ""), quote=False)
        if typ in ("text", "codespan"):
            out.append(raw)
        elif typ == "strong":
            out.append("<b>" + inline(n.get("children")) + "</b>")
        elif typ == "emphasis":
            out.append("<i>" + inline(n.get("children")) + "</i>")
        elif typ == "link":
            label = inline(n.get("children"))
            url = n.get("attrs", {}).get("url", "")
            if url.startswith(("https://", "http://", "mailto:")):
                out.append(f'<link href="{html.escape(url, quote=True)}" color="#174a73">{label}</link>')
            else:
                out.append(label)
        elif typ == "image":
            out.append(inline(n.get("children")))
        elif typ in ("softbreak", "linebreak"):
            out.append("<br/>")
        elif "children" in n:
            out.append(inline(n["children"]))
    return "".join(out)

def paragraph_text(node):
    return inline(node.get("children", []))

def walk(nodes, story):
    cover = True
    in_declaration = False
    for node in nodes:
        typ = node.get("type")
        if typ in ("blank_line", "thematic_break"):
            if typ == "thematic_break":
                if cover:
                    story.append(PageBreak())
                    cover = False
                elif in_declaration:
                    story.append(PageBreak())
                    in_declaration = False
                elif not cover:
                    story.append(Spacer(1, 5*mm))
            continue
        if typ == "heading":
            level = min(node.get("attrs", {}).get("level", 2), 4)
            title = paragraph_text(node)
            if cover:
                story.append(Paragraph(title, styles["cover"]))
            elif level == 2 and title.startswith("Chương "):
                story.append(PageBreak())
                paragraph = Paragraph(html.escape(title.upper()), styles["chapter"])
                paragraph._toc_level = 0
                paragraph._toc_text = title
                story.append(paragraph)
            else:
                paragraph = Paragraph(title, styles[f"h{level}"])
                paragraph._toc_level = 0 if level == 2 else 1
                paragraph._toc_text = title
                story.append(paragraph)
                if level == 2 and title.startswith("Lời cam đoan"):
                    in_declaration = True
        elif typ in ("paragraph", "block_text"):
            image_nodes = [child for child in node.get("children", []) if child.get("type") == "image"]
            if image_nodes:
                for image_node in image_nodes:
                    image_url = image_node.get("attrs", {}).get("url", "")
                    image_path = (SRC.parent / image_url).resolve()
                    if not image_path.is_file():
                        raise FileNotFoundError(f"Markdown image does not exist: {image_path}")
                    story.append(Image(str(image_path), width=155*mm, height=125*mm, kind="proportional", hAlign="CENTER"))
                other_nodes = [child for child in node.get("children", []) if child.get("type") != "image"]
                if other_nodes:
                    story.append(Paragraph(inline(other_nodes), styles["body"]))
            else:
                plain = html.unescape(re.sub(r"<[^>]+>", "", paragraph_text(node)))
                match = re.match(r"^(Bảng|Hình)\s+\d+(?:\.\d+)*\.", plain) if not cover else None
                if match:
                    story.append(Paragraph(html.escape(plain), styles["caption"]))
                else:
                    story.append(Paragraph(paragraph_text(node), styles["cover"] if cover else styles["body"]))
                if not cover:
                    if match:
                        story[-1]._list_kind = "ListTablesEntry" if match.group(1) == "Bảng" else "ListFiguresEntry"
                        story[-1]._list_text = plain
        elif typ == "block_quote":
            for child in node.get("children", []):
                if child.get("type") in ("paragraph", "block_text"):
                    story.append(Paragraph(paragraph_text(child), styles["quote"]))
                else:
                    walk([child], story)
        elif typ == "list":
            if cover:
                for item in node.get("children", []):
                    for child in item.get("children", []):
                        if child.get("type") in ("paragraph", "block_text"):
                            story.append(Paragraph(paragraph_text(child), styles["cover"]))
                continue
            items = []
            for item in node.get("children", []):
                substory = []
                walk(item.get("children", []), substory)
                if not substory:
                    continue
                items.append(ListItem(substory, leftIndent=3*mm, rightIndent=1*mm))
            attrs = node.get("attrs", {})
            ordered = attrs.get("ordered", False)
            opts = {"bulletType": "1" if ordered else "bullet", "leftIndent": 6*mm, "bulletFontName": "Review", "bulletFontSize": 8, "spaceAfter": 4}
            if ordered:
                opts["start"] = str(attrs.get("start", 1))
            story.append(ListFlowable(items, **opts))
        elif typ == "table":
            rows = []
            for section in node.get("children", []):
                if section.get("type") == "table_head":
                    for row in [section]:
                        rows.append([Paragraph("<b>" + paragraph_text(cell) + "</b>", styles["small"]) for cell in row.get("children", [])])
                elif section.get("type") == "table_body":
                    for row in section.get("children", []):
                        rows.append([Paragraph(paragraph_text(cell), styles["small"]) for cell in row.get("children", [])])
            if rows:
                col_count = max(map(len, rows))
                widths = [None] * col_count
                table = LongTable(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
                table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eef3")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#172b3a")),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#9daab5")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]))
                story.extend([Spacer(1, 2*mm), table, Spacer(1, 4*mm)])
        elif typ == "block_code":
            story.append(Paragraph(html.escape(node.get("raw", "")).replace("\n", "<br/>"), styles["small"]))
        elif typ == "block_html":
            continue

class ReviewDoc(BaseDocTemplate):
    def __init__(self, filename):
        super().__init__(filename, pagesize=A4, leftMargin=35*mm, rightMargin=20*mm, topMargin=35*mm, bottomMargin=30*mm, title="Bản thảo đề án XAI-IDS PTIT – bản review", author="Thạch Tuấn Cường")
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="normal", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates([PageTemplate(id="review", frames=[frame], onPage=self.page_chrome)])
    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and hasattr(flowable, "_toc_level"):
            self.notify("TOCEntry", (flowable._toc_level, flowable._toc_text, self.page))
        if isinstance(flowable, Paragraph) and hasattr(flowable, "_list_kind"):
            self.notify(flowable._list_kind, (0, flowable._list_text, self.page))
    def page_chrome(self, canvas, doc):
        canvas.saveState()
        w, h = A4
        canvas.setFillColor(colors.HexColor("#476171"))
        canvas.setFont("Review", 8)
        canvas.drawString(35*mm, h-20*mm, "XAI-IDS  |  BẢN REVIEW PTIT — CHƯA DUYỆT THỂ THỨC")
        canvas.setStrokeColor(colors.HexColor("#c5d0d8"))
        canvas.line(35*mm, h-22*mm, w-20*mm, h-22*mm)
        canvas.line(35*mm, 20*mm, w-20*mm, 20*mm)
        canvas.setFont("Review", 8)
        canvas.drawString(35*mm, 14*mm, "Bản thảo theo artifacts đã kiểm đến 20/12/2026; cần review học thuật.")
        canvas.drawRightString(w-20*mm, 14*mm, str(doc.page))
        canvas.restoreState()

doc = mistune.create_markdown(renderer="ast", plugins=["table", "url"])
tree = doc(SRC.read_text(encoding="utf-8"))
story = []
walk(tree, story)
toc = TableOfContents()
toc.levelStyles = [styles["toc0"], styles["toc1"]]
toc.dotsMinLevel = 0
lot = TableOfContents(notifyKind="ListTablesEntry")
lot.levelStyles = [styles["list0"]]
lot.dotsMinLevel = 0
lof = TableOfContents(notifyKind="ListFiguresEntry")
lof.levelStyles = [styles["list0"]]
lof.dotsMinLevel = 0
if SRC.name == "thesis-draft.md":
    section_breaks = [i for i, item in enumerate(story) if isinstance(item, PageBreak)]
    insert_at = section_breaks[1] + 1 if len(section_breaks) > 1 else section_breaks[0] + 1
    story[insert_at:insert_at] = [
        Paragraph("MỤC LỤC", styles["chapter"]), toc, PageBreak(),
        Paragraph("DANH MỤC BẢNG", styles["chapter"]), lot, PageBreak(),
        Paragraph("DANH MỤC HÌNH", styles["chapter"]), lof, PageBreak()
    ]
OUT.parent.mkdir(parents=True, exist_ok=True)
ReviewDoc(str(OUT)).multiBuild(story)
print(OUT)
