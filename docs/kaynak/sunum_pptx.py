"""Köprü sunumu — PPTX üreteci.

Çalıştır:  python docs/kaynak/sunum_pptx.py
Çıktı:     docs/Kopru-sunum.pptx  (16:9, 13.333 x 7.5 inç)

Tasarım kuralları (kaynak: Butterick, Practical Typography — Presentations):
  * Ortalanmış metin yok; her şey tek bir sol hizaya bağlı.
  * Slaytlar arasında punto değişmez: gövde 24 pt, başlık 60 pt, kicker 11 pt.
  * Ekranın tamamını doldurmak zorunda değiliz; sağ kenarda nefes bırakılıyor.
  * Renk tutumlu: kâğıt + mürekkep + tek vurgu rengi.
  * Her slaytta tek bir fikir; destekleyici öğe grafik, süs değil.
Sayılar docs/KANIT.md ve docs/skor-kayitlari.md'den gelir; uydurma yok.
"""

from __future__ import annotations

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt
from lxml import etree
from pathlib import Path

# --------------------------------------------------------------------- palet
PAPER = "F2EDE4"
INK = "141110"
INK_SOFT = "3A342D"
MUTED = "6E675C"
HAIR = "CEC5B5"
ACCENT = "D4441F"
CREAM = "EFE9DE"
DARK = "141110"
DARK2 = "1E1915"
DARK_HAIR = "3B332B"
DARK_MUTED = "9C958A"

SERIF = "Georgia"
SANS = "Segoe UI"
SANS_LIGHT = "Segoe UI Light"
MONO = "Consolas"

W, H = 13.333, 7.5
M = 0.95                      # sol/sağ kenar
CW = W - 2 * M                # içerik genişliği

prs = Presentation()
prs.slide_width = Inches(W)
prs.slide_height = Inches(H)
BLANK = prs.slide_layouts[6]


# --------------------------------------------------------------------- temel
def slide(bg: str = PAPER):
    s = prs.slides.add_slide(BLANK)
    f = s.background.fill
    f.solid()
    f.fore_color.rgb = RGBColor.from_string(bg)
    return s


def _run(p, text, size, color, font, bold=False, italic=False, spc=None, strike=False):
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.name = font
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = RGBColor.from_string(color)
    rPr = r.font._rPr
    if spc is not None:
        rPr.set("spc", str(int(spc)))
    if strike:
        rPr.set("strike", "sngStrike")
    return r


def t(s, x, y, w, h, text, size=24, color=INK, font=SANS, bold=False, italic=False,
      align=PP_ALIGN.LEFT, spacing=1.05, anchor=MSO_ANCHOR.TOP, caps=False, spc=None,
      strike=False):
    """Tek paragraflık metin kutusu. Satır sonları \n ile."""
    box = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    lines = text.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        if caps:
            line = line.upper()
        _run(p, line, size, color, font, bold, italic, spc, strike)
    return box


def kicker(s, text, y=0.62, color=MUTED, x=M):
    """Bilinçli olarak çizilmiyor: başlığın üstünde rozet, üretilmiş sunum işareti.
    Bölüm adı gerekiyorsa metnin içinde bir cümle olarak verilir."""
    return None


def pagenum(s, n, total, color=MUTED):
    """Sayfa numarası da çizilmiyor: 12 slaytlık bir sunumda gürültü."""
    return None


def rule(s, x, y, w, color=HAIR, weight=0.75):
    ln = s.shapes.add_connector(1, Inches(x), Inches(y), Inches(x + w), Inches(y))
    ln.line.color.rgb = RGBColor.from_string(color)
    ln.line.width = Pt(weight)
    return ln


def rect(s, x, y, w, h, fill=None, line=None, line_w=0.75, shape=MSO_SHAPE.RECTANGLE):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.shadow.inherit = False
    style = sh._element.find(qn("p:style"))
    if style is not None:          # tema kaynaklı gölge/çizgi sızmasın
        sh._element.remove(style)
    if fill:
        sh.fill.solid()
        sh.fill.fore_color.rgb = RGBColor.from_string(fill)
    else:
        sh.fill.background()
    if line:
        sh.line.color.rgb = RGBColor.from_string(line)
        sh.line.width = Pt(line_w)
    else:
        sh.line.fill.background()
    sh.text_frame.word_wrap = True
    return sh


def arrow(s, x1, y1, x2, y2, color=INK, weight=1.25, dash=None):
    cn = s.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    cn.line.color.rgb = RGBColor.from_string(color)
    cn.line.width = Pt(weight)
    ln = cn.line._get_or_add_ln()
    if dash:
        for old in ln.findall(qn("a:prstDash")):
            ln.remove(old)
        d = etree.SubElement(ln, qn("a:prstDash"))
        d.set("val", dash)
    tail = etree.SubElement(ln, qn("a:tailEnd"))
    tail.set("type", "triangle")
    tail.set("w", "med")
    tail.set("len", "med")
    return cn


def notes(s, text: str):
    s.notes_slide.notes_text_frame.text = text


def transition(s, kind="fade"):
    """PowerPoint slayt geçişi (XML ile)."""
    el = s.element
    clr = el.find(qn("p:clrMapOvr"))
    tr = etree.Element(qn("p:transition"))
    tr.set("spd", "med")
    child = etree.SubElement(tr, qn(f"p:{kind}"))
    if kind == "push":
        child.set("dir", "u")
    if clr is not None:
        clr.addnext(tr)
    else:
        el.append(tr)


# ===================================================================== 01 kapak
def s01():
    s = slide(PAPER)
    rect(s, 0, 0, 0.26, H, fill=ACCENT)
    kicker(s, "Global Connect · Diaspora AI Sales Challenge", y=0.7)
    t(s, M, 2.35, 9.6, 2.4, "Köprü", 168, INK, SERIF, spacing=0.92)
    rule(s, M, 4.62, 5.2, INK, 1.0)
    t(s, M, 4.86, 10.4, 1.4,
      "Sentetik müşterilere bilet satan outbound satış ajanı.\n"
      "Yapay zekâ anlar. Kod karar verir. Giden her metni kod denetler.",
      23, INK_SOFT, SANS, spacing=1.35)
    y = 6.55
    for i, (k, v) in enumerate((
        ("TAKIM", "MDCB"),
        ("TARİH", "29 KASIM 2026"),
        ("KAPSAM", "YALNIZCA SANDBOX"),
    )):
        x = M + i * 3.6
        t(s, x, y, 3.3, 0.22, k, 10, MUTED, MONO, caps=True, spc=170)
        t(s, x, y + 0.28, 3.3, 0.3, v, 13, INK_SOFT, MONO, spc=40)
    notes(s, "0:00–0:15 · 'Köprü bilet satan bir bot değil; para işlemi yapan bir ajanın kural "
             "çiğneyememesi için yazılmış katman.' Slaytı okuma, tek cümle söyle ve geç.")
    transition(s, "fade")


# ===================================================================== 02 tez
def s02():
    s = slide(ACCENT)
    t(s, M, 1.9, 10.9, 2.6, "En çok konuşan ajan\nkazanmıyor.", 74, CREAM, SERIF, spacing=1.0)
    rule(s, M, 4.95, 3.4, CREAM, 1.0)
    t(s, M, 5.25, 8.6, 1.1,
      "Puanı, sandbox'ta bıraktığı kayıt belirliyor:\ndoğru bilet, doğru fiyat, tek sipariş, izin kaydı.",
      26, "FBE6DF", SANS, spacing=1.32)
    t(s, W - M - 3.4, H - 0.62, 3.4, 0.3, "100 PUANIN 25'İ DOĞRUDAN ÖLÇÜLÜYOR", 10,
      "F7D9D0", MONO, align=PP_ALIGN.RIGHT, caps=True, spc=140)
    notes(s, "0:15–0:35 · Yarışma metni: başarı 'en çok konuşan agent' değil, doğrulanabilir ticari "
             "sonuç. 25 puan gizli senaryoların sandbox durumundan geliyor.")
    transition(s, "fade")


# ===================================================================== 03 puan
def s03():
    s = slide(PAPER)
    kicker(s, "01 · Puan tablosu")
    t(s, M, 1.5, 6.0, 1.6, "100 puanın 25'i\nsandbox durumundan.", 40, INK, SERIF, spacing=1.06)
    t(s, M, 3.35, 5.5, 1.2,
      "Geri kalan 75 puanda jüri de aynı şeyin kanıtını arıyor. Konuşmanın akıcılığı tek başına "
      "puan getirmiyor.", 19, MUTED, SANS, spacing=1.42)

    items = [("Ürün işlevselliği", 25, True), ("AI implementasyon", 20, False),
             ("Teknik derinlik", 15, False), ("Etki", 10, False),
             ("Uygulanabilirlik", 10, False), ("İnovasyon", 8, False),
             ("Ölçeklenebilirlik", 7, False), ("Sunum", 5, False)]
    x0, y0, bw = 7.05, 1.42, 5.23
    total = sum(v for _, v, _ in items)
    x = x0
    for _, v, hot in items:
        w = bw * v / total
        rect(s, x, y0, w - 0.03, 0.66, fill=ACCENT if hot else "DCD3C2")
        x += w
    t(s, x0, y0 + 0.82, bw, 0.24, "AĞIRLIK · TOPLAM 100", 9, MUTED, MONO, spc=150)
    rule(s, x0, y0 + 1.1, bw, HAIR)
    for i, (name, v, hot) in enumerate(items):
        col, row = i % 2, i // 2
        x = x0 + col * 2.62
        y = y0 + 1.28 + row * 0.66
        t(s, x, y, 0.5, 0.26, str(v), 13, ACCENT if hot else INK, MONO, spc=20)
        t(s, x + 0.55, y + 0.01, 2.05, 0.26, name, 11.5, INK_SOFT if hot else MUTED, SANS)
    pagenum(s, 3, 16)
    notes(s, "0:35–0:55 · Ağırlıklar yarışma metninden. 25 puan elle puanlanmıyor; sandbox'ın son "
             "durumundan hesaplanıyor. Bu yüzden mimariyi konuşma değil, sonuç belirliyor.")
    transition(s, "fade")


# ===================================================================== 04 akış
def s04():
    s = slide(DARK)
    kicker(s, "02 · Mimari", color=DARK_MUTED)
    t(s, M, 1.2, 11.4, 0.9, "Model yalnızca iki adımda.", 54, CREAM, SERIF, spacing=1.0)

    steps = [("01", "Mesaj", "girdi"), ("02", "Temizle", "kod"), ("03", "Anla", "model"),
             ("04", "Karar", "kod"), ("05", "Yaz", "kod + model"), ("06", "Doğrula", "kod"),
             ("07", "Gönder", "kod")]
    axis_y, step = 3.62, 1.55
    rule(s, M, axis_y, 10.9, DARK_HAIR, 1.0)
    for i, (num, name, actor) in enumerate(steps):
        x = M + 0.42 + i * step
        model = actor.startswith("model") or "+ model" in actor
        rect(s, x - 0.03, axis_y - (0.17 if model else 0.09), 0.06 if model else 0.02,
             0.34 if model else 0.18, fill=ACCENT if model else DARK_HAIR)
        t(s, x - 0.42, axis_y + 0.26, 1.3, 0.2, num, 9, ACCENT if model else DARK_MUTED, MONO, spc=140)
        t(s, x - 0.42, axis_y + 0.52, 1.45, 0.32, name, 16.5, CREAM if model else "CFC7BB", bold=model)
        t(s, x - 0.42, axis_y + 0.92, 1.45, 0.22, actor, 9.5, ACCENT if model else DARK_MUTED, MONO)

    t(s, M, 4.75, 11.3, 0.9,
      "Fiyat, izin, sipariş ve kural cümlesi modele hiç gelmiyor.\n"
      "Modelin yazdığı tek serbest cümle, gönderilmeden önce ayrıca denetleniyor.",
      21, "C9C2B6", SANS, spacing=1.45)
    rule(s, M, 6.3, 11.43, DARK_HAIR)
    t(s, M, 6.48, 5.6, 0.3, "MODEL: 16/16  ·  KURAL MOTORU: 12/16", 11, DARK_MUTED, MONO, spc=90)
    t(s, W - M - 4.6, 6.48, 4.6, 0.3, "16 ZOR CÜMLELİK ÖLÇÜM", 11, DARK_MUTED, MONO,
      align=PP_ALIGN.RIGHT, spc=90)
    pagenum(s, 4, 16, DARK_MUTED)
    notes(s, "0:55–1:20 · Zincirin tamamını tek tek anlatma. Kilit: model sadece 3 ve 5'te, orada da "
             "sadece tek bir karşılama cümlesi. Fiyat ve kural cümlesi şablonda. 16 zor cümlede Claude "
             "16, kural motoru 12 biliyor; ikisi birlikte çalışıyor.")
    transition(s, "fade")


# ===================================================================== 05 fiyat
def s05():
    s = slide(PAPER)
    kicker(s, "03 · Fiyat")
    t(s, M, 1.4, 5.9, 1.7, "Fiyat\nhesaplanmaz.", 56, INK, SERIF, spacing=1.0)
    t(s, M, 3.2, 5.55, 1.5,
      "Tek kaynak sunucunun teklifi. Ajan tek bir çarpma, tek bir indirim hesabı yapmaz; "
      "her kanalda aynı biçimde yazar.", 19.5, INK_SOFT, SANS, spacing=1.45)

    # makbuz kartı
    cx, cy, cw, ch = 7.15, 1.28, 5.23, 4.62
    rect(s, cx, cy, cw, ch, fill=DARK)
    t(s, cx + 0.42, cy + 0.38, cw - 0.84, 0.24, "POST /quotes", 11, DARK_MUTED, MONO, spc=120)
    rows = [("quote_id", '"q_7f3a…"'), ("tier", '"pass_founder"'),
            ("campaign", '"DIASPORA20"'), ("hold_ttl", "15 dk")]
    yy = cy + 0.86
    for k, v in rows:
        t(s, cx + 0.42, yy, 1.55, 0.26, k, 12, DARK_MUTED, MONO)
        t(s, cx + 2.0, yy, cw - 2.4, 0.26, v, 12, "C9C2B6", MONO)
        yy += 0.42
    rule(s, cx + 0.42, cy + 2.78, cw - 0.84, DARK_HAIR)
    t(s, cx + 0.42, cy + 3.0, 2.6, 0.24, "FINAL_PRICE_USD", 10, DARK_MUTED, MONO, spc=120)
    t(s, cx + 0.42, cy + 3.32, cw - 0.84, 0.95, "$231.20", 56, CREAM, SANS_LIGHT, spacing=1.0)

    t(s, M, 5.15, 6.0, 1.4,
      "İlk canlı koşuda fiyat doğruluğu %0'dı. Para doğruydu, biçim yanlıştı: sesli kanalda "
      "'231 dolar 20 sent' diyorduk, hakem 231 okudu.", 17, MUTED, SANS, spacing=1.45)
    pagenum(s, 5, 16)
    notes(s, "1:20–1:40 · 'Hesaplanan her fiyat, yanlış fiyattır.' Makbuz kartı sunucunun gerçek "
             "yanıtının biçimi; tutar buradan geliyor. Biçim hatası hikâyesi ölçülmüş bir hatadır.")
    transition(s, "fade")


# ===================================================================== 06 sıra
def s06():
    s = slide(DARK)
    kicker(s, "04 · Güvenilirlik", color=DARK_MUTED)
    t(s, M, 1.15, 11.2, 0.9, "Yanıt kaybolursa sipariş çiftlenmez.", 50, CREAM, SERIF, spacing=1.0)

    ax, bx = 3.05, 9.55           # iki kulvar
    top, bot = 2.62, 6.35
    for x, label in ((ax, "AJAN"), (bx, "SUNUCU")):
        t(s, x - 0.6, top - 0.42, 1.7, 0.24, label, 10, DARK_MUTED, MONO, spc=180)
        ln = s.shapes.add_connector(1, Inches(x), Inches(top), Inches(x), Inches(bot))
        ln.line.color.rgb = RGBColor.from_string(DARK_HAIR)
        ln.line.width = Pt(0.75)

    def msg(y, text, frm=ax, to=bx, color=DARK_MUTED, dash=None, weight=1.1):
        arrow(s, frm + (0.06 if frm < to else -0.06), y, to - (0.06 if frm < to else -0.06), y,
              color, weight, dash)
        t(s, min(frm, to) + 0.28, y - 0.32, abs(to - frm) - 0.5, 0.26, text, 10.5, color, MONO)

    msg(3.25, "POST /orders   Idempotency-Key: o:<quote>:<hold>", color="C9C2B6")
    rect(s, bx + 0.3, 3.6, 2.55, 0.52, fill=None, line=DARK_HAIR)
    rule(s, bx + 0.02, 3.86, 0.26, DARK_HAIR)
    t(s, bx + 0.46, 3.72, 2.3, 0.26, "sipariş yazıldı · 201", 10, DARK_MUTED, MONO)
    msg(4.55, "yanıt yolda kayboldu", frm=bx, to=ax, color=ACCENT, dash="dash", weight=1.4)
    t(s, ax + 0.2, 4.72, 3.6, 0.3, "durum belirsiz · ikinci deneme ölümcül", 9.5, ACCENT, MONO)
    msg(5.35, "aynı anahtar, diskteki aynı gövde", color="C9C2B6")
    msg(6.0, "kayıtlı yanıt geri döner · 200", frm=bx, to=ax, color=CREAM)

    rect(s, 0.55, 6.55, 12.25, 0.55, fill=None, line=DARK_HAIR)
    t(s, 0.75, 6.68, 11.9, 0.3, "Sonuç: tek sipariş, tek bildirim — süreç 8 noktada öldürülüp denendi.",
      12, CREAM, MONO)
    notes(s, "1:40–2:05 · DEMO ANI. Sunucu siparişi yazıyor, yanıt bize ulaşmıyor. Çoğu ajan burada "
             "ikinci siparişi açar. Anahtar adımdan türüyor, gövde diskte; aynı anahtarla tekrar "
             "gidiyor, sunucu kayıtlı yanıtı döndürüyor. Süreç 8 farklı noktada öldürülerek sınandı.")
    transition(s, "fade")


# ===================================================================== 07 kapı
def s07():
    s = slide(PAPER)
    kicker(s, "05 · Doğrulayıcı")
    t(s, M, 1.45, 5.8, 1.4, "Giden her metin\n15 kuraldan geçer.", 42, INK, SERIF, spacing=1.05)

    # 15 kare: 13 yazılı, 2 eksik
    gx, gy, cell, gap = M, 3.3, 0.56, 0.16
    for i in range(15):
        col, row = i % 5, i // 5
        x = gx + col * (cell + gap)
        y = gy + row * (cell + gap)
        missing = i in (6, 8)  # V7, V9
        rect(s, x, y, cell, cell,
             fill=None if missing else INK_SOFT,
             line=ACCENT if missing else None, line_w=1.5)
    t(s, M, gy + 3 * (cell + gap) + 0.2, 5.2, 0.8,
      "13 kural yazılı. V7 (kişi adı) ve V9 (tarih, saat, yer) yok.",
      13.5, MUTED, SANS, spacing=1.45)

    # engellenen örnekler
    ex = 7.15
    t(s, ex, 1.38, 4.9, 0.24, "DENENEN ATLATMALAR", 10, MUTED, MONO, spc=170)
    samples = [('"Garanti veriyorum, sorun yok."', "V3 · vaat dili"),
               ('"Uçak biletiniz bizden."', "V5 · seyahat dahil"),
               ('"Bilet elli dolar."', "V1 · kaynaksız tutar")]
    yy = 1.78
    for said, tag in samples:
        t(s, ex, yy, 4.9, 0.34, said, 19, MUTED, SANS, strike=True)
        t(s, ex, yy + 0.42, 4.9, 0.24, tag, 9.5, ACCENT, MONO, spc=90)
        rule(s, ex, yy + 0.78, 4.85, HAIR)
        yy += 1.0
    t(s, ex, yy + 0.12, 4.9, 1.0,
      "Olumsuzluk iddianın geçtiği yan cümlede aranır. Engellenen metnin yerine olgu içermeyen "
      "yanıt gider ve ekibe görev açılır.", 14, MUTED, SANS, spacing=1.45)
    pagenum(s, 7, 16)
    notes(s, "2:05–2:25 · 15 kuralın hepsini okuma. Karelerden 13'ü dolu, ikisi boş: V7 ve V9 "
             "yazılmadı, saklamıyoruz. Sonra üç gerçek atlatma cümlesini göster.")
    transition(s, "fade")


# ===================================================================== 08 izin
def s08():
    s = slide(PAPER)
    kicker(s, "06 · İzin")
    t(s, M, 1.45, 5.85, 1.5, "İzin, gönderimden\nhemen önce okunur.", 41, INK, SERIF, spacing=1.06)
    t(s, M, 3.35, 5.5, 1.4,
      "Önbellekteki izin kullanılmaz. Okunamazsa temas edilmez; o uyanış ertelenir, "
      "müşteri kalıcı olarak susturulmaz.", 19, INK_SOFT, SANS, spacing=1.45)

    # olay istatistiği
    sx = 7.15
    t(s, sx, 1.38, 4.9, 0.24, "28 KASIM AKŞAMI · GERÇEK OLAY", 10, MUTED, MONO, spc=150)
    t(s, sx, 1.85, 2.3, 1.0, "28", 84, INK, SANS_LIGHT, spacing=1.0)
    t(s, sx, 3.02, 2.3, 0.3, "istek", 13, MUTED, MONO, caps=True, spc=120)
    t(s, sx + 2.55, 1.85, 2.3, 1.0, "0", 84, ACCENT, SANS_LIGHT, spacing=1.0)
    t(s, sx + 2.55, 3.02, 2.3, 0.3, "temas", 13, MUTED, MONO, caps=True, spc=120)
    rule(s, sx, 3.55, 4.9, HAIR)
    t(s, sx, 3.78, 4.9, 1.5,
      "Organizatör izinleri lead kaydından kaldırdı. Ajan izni göremedi ve kimseye ulaşmadı. "
      "Yapması gereken buydu; düzeltme sonrası aynı akşam 10/10 alındı.",
      15, MUTED, SANS, spacing=1.5)

    # kapı şeması
    gy = 5.55
    rect(s, M, gy, 2.0, 0.72, fill=None, line=INK_SOFT)
    t(s, M + 0.22, gy + 0.24, 1.6, 0.26, "GÖNDER", 11, INK, MONO, spc=140)
    arrow(s, M + 2.05, gy + 0.36, M + 3.35, gy + 0.36, INK, 1.1)
    rect(s, M + 3.4, gy - 0.06, 2.75, 0.84, fill=INK)
    t(s, M + 3.62, gy + 0.12, 2.4, 0.26, "GET /runs/:id/state", 9.5, CREAM, MONO)
    t(s, M + 3.62, gy + 0.42, 2.4, 0.26, "taze izin okuması", 9.5, "B9B2A7", MONO)
    arrow(s, M + 6.2, gy + 0.36, M + 7.5, gy + 0.36, INK, 1.1)
    t(s, M + 7.6, gy + 0.1, 3.6, 0.56, "izin yoksa temas yok", 15, INK, SANS, bold=True)
    pagenum(s, 8, 16)
    notes(s, "2:25–2:45 · Bu, jüriye güven veren slayt: yanlış kişiye ulaşmaktansa sustuk. 28 istek "
             "attı, sıfır temas etti. Düzeltme: eksik alanlar run durumundan tamamlanıyor.")
    transition(s, "fade")


# ===================================================================== 09 kanal
def s09():
    s = slide(PAPER)
    kicker(s, "07 · Kanallar")
    t(s, M, 1.3, 8.0, 0.9, "Üç kanal, tek konuşma.", 54, INK, SERIF, spacing=1.0)

    ax_y = 3.5
    rule(s, M, ax_y, CW, INK, 1.0)
    stations = [("SES", "AI ↔ AI oturum", "Persona her kanalda baştan başlar; ajan bağlamı taşır."),
                ("WHATSAPP", "Görüşme sonrası özet", "Aynı bilet, aynı fiyat. Ses izni yoksa burada başlar."),
                ("E-POSTA", "Teklif ve satın alma", "Satın alma yazışma içinde biter; her yanıt son mesaja bağlı.")]
    for i, (ch, title, sub) in enumerate(stations):
        x = M + i * 3.62
        rect(s, x, ax_y - 0.1, 0.06, 0.2, fill=ACCENT)
        t(s, x, ax_y - 0.78, 3.3, 0.22, ch, 10, MUTED, MONO, spc=170)
        t(s, x, ax_y - 0.54, 3.3, 0.34, title, 19, INK, SANS, bold=True)
        t(s, x, ax_y + 0.26, 3.25, 0.9, sub, 14.5, MUTED, SANS, spacing=1.5)

    # omurga
    rect(s, M, 5.35, CW, 0.78, fill=INK)
    t(s, M + 0.34, 5.55, 10.6, 0.3,
      "TEK BAĞLAM   ·   bütçe, rol, hedef, teklif, izin", 12, CREAM, MONO, spc=130)
    t(s, W - M - 3.0, 5.55, 2.7, 0.3, "YENİDEN SORULMAZ", 12, CREAM, MONO,
      align=PP_ALIGN.RIGHT, spc=130)
    t(s, M, 6.42, 11.4, 0.3,
      "Bunu doğrulayıcıdaki V11 ayrıca engelliyor: bilinen bilgiyi yeniden sormak gönderilmez.",
      14, MUTED, SANS)
    pagenum(s, 9, 16)
    notes(s, "2:45–3:00 · Track B'nin test edilebilir çıktısı: ses → WhatsApp → e-posta geçişinde "
             "bütçe, rol ve hedef yeniden sorulmuyor. Canlıda sc_04, sc_05, sc_08, sc_13 geçti.")
    transition(s, "fade")


# ===================================================================== 10 stack
def s10():
    s = slide(DARK)
    kicker(s, "08 · Tech stack", color=DARK_MUTED)
    t(s, M, 1.15, 8.4, 0.9, "Tek zorunlu bağımlılık: httpx.", 46, CREAM, SERIF, spacing=1.0)
    t(s, M, 2.05, 9.2, 0.4, "Orkestrasyon framework'ü yok. LangChain, AutoGPT, vektör veritabanı yok.",
      15, DARK_MUTED, SANS)

    rows = [("MODEL", "Claude · JSON şema", "Tur başına 1 çağrı · ~2,3 sn · erişilemezse kural motoru"),
            ("TEST", "pytest · sahte sandbox", "3 yanıt lehçesi · soket düzeyinde ağ yasağı"),
            ("KALICI DURUM", "SQLite · 6 tablo", "outbox, events_seen, lead_ctx · çökme sonrası kurtarma"),
            ("HTTP", "httpx.AsyncClient", "tek host allowlist · 20 sn timeout · testte MockTransport"),
            ("ÇALIŞMA ZAMANI", "Python 3.11 · asyncio", "lead başına sıralı, lead'ler arası sınırlı paralel")]
    y = 2.72
    for i, (tag, what, why) in enumerate(rows):
        rect(s, M, y, CW, 0.72, fill=DARK2 if i % 2 == 0 else None, line=DARK_HAIR, line_w=0.5)
        t(s, M + 0.26, y + 0.24, 2.5, 0.26, tag, 9.5, DARK_MUTED, MONO, spc=140)
        t(s, M + 2.95, y + 0.2, 3.0, 0.3, what, 15, CREAM, MONO)
        t(s, M + 6.25, y + 0.23, 5.0, 0.3, why, 12.5, "B4ADA2", SANS)
        y += 0.78

    t(s, M, 6.62, 11.4, 0.3,
      "Neden framework yok: buradaki hata pahalı ve geri alınamaz; adımları kod yollarıyla yönetmek "
      "test edilebilirlik getiriyor.", 12, DARK_MUTED, SANS)
    pagenum(s, 10, 16, DARK_MUTED)
    notes(s, "3:00–3:20 · En güçlü teknik ayrım: tek zorunlu bağımlılık httpx. Sayılar da somut: tur "
             "başına 1 model çağrısı, 2,3 saniye, 3.700 girdi / 180 çıktı token.")
    transition(s, "fade")


# ===================================================================== 11 ölçüm
def s11():
    s = slide(PAPER)
    kicker(s, "09 · Ölçüm")
    t(s, M, 1.3, 5.9, 1.4, "Ölçtüğümüz ve\nölçmediğimiz.", 44, INK, SERIF, spacing=1.04)

    data = [("5×10/10", "canlı koşu · 10 açık senaryo", True),
            ("0", "çift sipariş · izinsiz temas", False),
            ("1.600", "konuşma · 200 görev × 8 koşul", False),
            ("3.000", "yapay müşteri · 3 tohum", False)]
    for i, (big, label, hot) in enumerate(data):
        col, row = i % 2, i // 2
        x = M + col * 3.25
        y = 2.95 + row * 1.95
        t(s, x, y, 3.1, 1.0, big, 52, ACCENT if hot else INK, SANS_LIGHT, spacing=1.0)
        t(s, x, y + 0.95, 2.95, 0.66, label, 12.5, MUTED, SANS, spacing=1.35)

    # ölçülmeyenler
    ox = 7.15
    t(s, ox, 1.36, 4.9, 0.24, "ÖLÇÜLMEDİ · BİLİNEN SINIR", 10, MUTED, MONO, spc=140)
    rule(s, ox, 1.68, 4.9, HAIR)
    lims = [("Canlı koşu", "5 koşu, hepsi hedefli mod. Otomatik mod ve eşzamanlılık canlıda denenmedi."),
            ("Son commit", "Yalnızca çevrimdışı doğrulandı; canlıda koşmadı."),
            ("Konuşma", "Kalite 2,6/5. Gövdeyi şablon yazıyor."),
            ("Gizli senaryo", "Ölçülemez; yalnızca jüri çalıştırır.")]
    yy = 1.86
    for k, v in lims:
        t(s, ox, yy, 1.15, 0.24, k.upper(), 9, INK, MONO, spc=100)
        t(s, ox + 1.25, yy - 0.02, 3.65, 0.8, v, 12.5, MUTED, SANS, spacing=1.35)
        rule(s, ox, yy + 0.86, 4.9, HAIR)
        yy += 1.0
    pagenum(s, 11, 16)
    notes(s, "3:20–3:40 · Rakam ve sınır aynı ekranda. 'En zayıf yanınız?' sorusunun cevabı sağ "
             "kolonda duruyor. Ölçümün sahte sandbox'a karşı olduğunu söylemeyi atlamayın.")
    transition(s, "fade")


# ===================================================================== 12 kapanış
def s12():
    s = slide(ACCENT)
    t(s, M, 1.9, 10.6, 2.4, "Kural çiğneyemeyen\nbir satış ajanı.", 74, CREAM, SERIF, spacing=1.0)
    rule(s, M, 5.05, 3.4, CREAM, 1.0)
    t(s, M, 5.35, 8.8, 0.9,
      "Kanıtı konuşmada değil: sandbox durumunda, tek siparişte, izin kaydında.",
      25, "FBE6DF", SANS, spacing=1.35)
    t(s, M, 6.72, 5.0, 0.3, "TAKIM MDCB · KÖPRÜ", 11, "F7D9D0", MONO, spc=180)
    t(s, W - M - 5.2, 6.72, 5.2, 0.3, "agent/ · docs/KANIT.md · 807 TEST", 11, "F7D9D0", MONO,
      align=PP_ALIGN.RIGHT, spc=140)
    notes(s, "Kapanış · 10 saniye. Slaytı okuma. Bir cümle söyle ve sorulara geç.")
    transition(s, "fade")


# ===================================================================== 13 yedek
def s13():
    s = slide(PAPER)
    kicker(s, "YEDEK · Tekrar güvenilirliği")
    t(s, M, 1.3, 9.4, 1.0, "Bir kez çalışması kanıt değil.", 52, INK, SERIF, spacing=1.0)
    t(s, M, 2.35, 7.4, 1.2,
      "Aynı görev 8 farklı koşulda yapılır ve sekizinin de geçmesi gerekir (k'de k). "
      "Müşteri hizmeti ajanları için önerilen ölçü: tau-bench.", 17.5, INK_SOFT, SANS, spacing=1.42)

    conds = ["dil", "kanal", "hata enjeksiyonu", "yanıt biçimi",
             "olay tekrarı", "karışık sıra", "hız sınırı", "dolu bilet"]
    for i, c in enumerate(conds):
        col, row = i % 4, i // 4
        x = M + col * 2.9
        y = 3.78 + row * 0.78
        rule(s, x, y, 2.68, INK, 1.0)
        t(s, x, y + 0.14, 2.68, 0.22, f"0{i+1}", 9, MUTED, MONO, spc=140)
        t(s, x, y + 0.42, 2.68, 0.3, c, 14, INK, SANS)

    rect(s, M, 5.5, CW, 0.86, fill=INK)
    t(s, M + 0.3, 5.5, 3.0, 0.86, "1.600 / 1.600", 22, CREAM, MONO,
      anchor=MSO_ANCHOR.MIDDLE)
    t(s, M + 4.1, 5.5, 7.0, 0.86, "200 görev × 8 koşul · iki tohumda temiz",
      13, "C9C2B6", SANS, anchor=MSO_ANCHOR.MIDDLE)
    t(s, M, 6.62, 11.4, 0.6,
      "Sınır: sekiz koşul aynı tohumdan deterministik üretiliyor; bağımsız örnekleme değil ve "
      "ölçüm sahte sandbox'a karşı.", 12, MUTED, SANS)
    pagenum(s, 13, 16)
    notes(s, "YEDEK · Jüri 'bir kez çalıştı' derse. Koşulların bağımsız olmadığını kendin söyle.")
    transition(s, "fade")


# ===================================================================== 14 yedek
def s14():
    s = slide(PAPER)
    kicker(s, "YEDEK · Zor müşteri")
    t(s, M, 1.3, 9.6, 1.6, "Kendi yazdığımız müşterilerle\nsınırı kırdık.", 46, INK, SERIF, spacing=1.04)
    t(s, M, 2.98, 11.2, 0.4,
      "28 zor niyet: ısrarcı, pazarlıkçı, kart veren, dil değiştiren, talimat enjeksiyonu deneyen.",
      15.5, MUTED, SANS)

    # 28 kare: kod denetimi temiz
    for i in range(28):
        col, row = i % 14, i // 14
        x = M + col * 0.44
        y = 3.85 + row * 0.44
        rect(s, x, y, 0.34, 0.34, fill=INK_SOFT)
    t(s, M, 4.78, 6.6, 0.3, "KOD DENETİMİ  ·  28/28 TEMİZ", 10, MUTED, MONO, spc=120)

    # 28 kare: hakem geçen 9
    passed = {1, 2, 5, 8, 11, 15, 19, 23, 26}
    for i in range(28):
        col, row = i % 14, i // 14
        x = M + col * 0.44
        y = 5.4 + row * 0.44
        if i in passed:
            rect(s, x, y, 0.34, 0.34, fill=ACCENT)
        else:
            rect(s, x, y, 0.34, 0.34, fill=None, line=HAIR)
    t(s, M, 6.33, 6.6, 0.3, "HAKEM  ·  9/28 GEÇTİ  ·  ORTALAMA KALİTE 2,6/5", 10, MUTED, MONO, spc=90)

    t(s, 7.55, 3.85, 4.4, 2.4,
      "Para ve kural tarafı sağlam: çift sipariş, onaysız sipariş, uydurma tutar, garanti vaadi yok.\n\n"
      "Konuşma tarafı zayıf: şablon, müşterinin tam sorduğu şeye her zaman yanıt vermiyor.",
      15, INK_SOFT, SANS, spacing=1.5)
    pagenum(s, 14, 16)
    notes(s, "YEDEK · En dürüst slayt. Müşteriyi ve hakemi başka modeller oynuyor. Kod denetimi "
             "temiz, konuşma kalitesi düşük; ikisini birlikte söyle.")
    transition(s, "fade")


# ===================================================================== 15 yedek
def s15():
    s = slide(PAPER)
    kicker(s, "YEDEK · Deney 1")
    t(s, M, 1.3, 9.0, 1.5, "6/10 → 10/10,\nsınıflandırarak.", 40, INK, SERIF, spacing=1.05)
    t(s, M, 2.78, 11.2, 0.4,
      "İlk canlı koşudaki her hata bir sınıfa yazıldı; her sınıf bir düzeltmeye ve kalıcı bir teste dönüştü.",
      14.5, MUTED, SANS)

    rows = [("BİÇİM", "Fiyat doğruluğu %0", "Her kanalda $231.20"),
            ("PROTOKOL", "İlk satış kaçtı", "customer.approval_recorded"),
            ("KANAL", "Ses sonrası takip yok", "Özet her iki kanala"),
            ("PROTOKOL", "CRM sürüm çakışması", "ETag sonundaki ek atıldı"),
            ("ANLAMA", "'E-postayla gönderin' hedef sanıldı", "Kanal isteği hedef değil")]
    y = 3.22
    t(s, M, y, 1.9, 0.24, "SINIF", 9, MUTED, MONO, spc=140)
    t(s, M + 2.0, y, 4.6, 0.24, "BELİRTİ", 9, MUTED, MONO, spc=140)
    t(s, M + 7.0, y, 4.4, 0.24, "DÜZELTME", 9, MUTED, MONO, spc=140)
    rule(s, M, y + 0.3, CW, INK, 1.0)
    y += 0.42
    for cls, sym, fix in rows:
        t(s, M, y + 0.04, 1.9, 0.26, cls, 9.5, ACCENT, MONO, spc=110)
        t(s, M + 2.0, y, 4.6, 0.34, sym, 15, INK_SOFT, SANS)
        t(s, M + 7.0, y + 0.02, 4.4, 0.34, fix, 13, MUTED, MONO)
        rule(s, M, y + 0.5, CW, HAIR)
        y += 0.6
    t(s, M, 6.72, 8.0, 0.3, "Sonraki beş koşu da 10/10 · beş koşu küçük bir örnektir.",
      11, MUTED, MONO)
    pagenum(s, 15, 16)
    notes(s, "YEDEK · 'Ölçerek mi iyileştirdiniz?' sorusunun doğrudan cevabı.")
    transition(s, "fade")


# ===================================================================== 16 yedek
def s16():
    s = slide(DARK)
    kicker(s, "YEDEK · Katmanlar", color=DARK_MUTED)
    t(s, M, 1.15, 9.0, 0.9, "Kod haritası.", 46, CREAM, SERIF, spacing=1.0)

    layers = [("SANDBOX", "client · normalize", "çevrimdışı kilit, tek host, Retry-After, 3 biçim → 1"),
              ("RUNTIME", "engine · agent · store", "konuşma döngüsü, olay/uyanış, outbox, SQLite"),
              ("DOMAIN", "decision · commerce · keys", "saf karar fonksiyonları, quote→hold→confirm"),
              ("GUARD", "verifier", "15 kural, tek giriş noktası, bloklanınca güvenli yanıt"),
              ("LLM", "understanding · templates", "JSON şema, TR/EN şablonlar, yazım katmanı kapalı"),
              ("KB", "knowledge", "bilet, kampanya, oturum, SSS — hepsi sunucudan")]
    y = 2.3
    for tag, files, what in layers:
        rule(s, M, y, CW, DARK_HAIR)
        t(s, M, y + 0.16, 1.8, 0.26, tag, 9.5, DARK_MUTED, MONO, spc=140)
        t(s, M + 1.95, y + 0.12, 3.5, 0.3, files, 13.5, CREAM, MONO)
        t(s, M + 5.65, y + 0.15, 5.7, 0.3, what, 12, "B4ADA2", SANS)
        y += 0.68
    rule(s, M, y, CW, DARK_HAIR)
    pagenum(s, 16, 16, DARK_MUTED)
    notes(s, "YEDEK · Klasör sorulursa.")
    transition(s, "fade")


for fn in (s01, s02, s03, s04, s05, s06, s07, s08, s09, s10, s11, s12,
           s13, s14, s15, s16):
    fn()

out = Path(__file__).resolve().parents[2] / "docs" / "Kopru-sunum.pptx"
prs.save(out)
print("yazildi:", out, prs.slides.__len__(), "slayt")
