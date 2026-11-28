"""Kanıt raporu: ajanın yerel kayıtlarından lead başına okunabilir bir HTML sayfası üretir (ağa çıkmaz).

    python evals/report.py [veritabanı=kopru_live.sqlite] [çıktı=../docs/kanit-raporu.html]

Her tur için gösterir: müşteri ne dedi, ajan bunu nasıl anladı, hangi hamleyi seçti, ne söyledi ve
söylediği her olgu hangi kayda dayanıyor (teklif, bilet, SSS, oturum). Modelin yazdığı karşılama cümlesi,
reddedilen cümleler ve doğrulayıcının engellediği metinler ayrıca işaretlenir.
"""

from __future__ import annotations

import html
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CSS = """
:root{--bg:#f7f7f5;--card:#fff;--ink:#1c1c1a;--mute:#6b6b66;--line:#e2e2dc;--ok:#1f7a4d;--warn:#a15c00;--bad:#b3261e;--tag:#eef1f6}
@media (prefers-color-scheme:dark){:root{--bg:#161615;--card:#1f1f1d;--ink:#ecece8;--mute:#a3a39c;--line:#33332f;--tag:#2a2d33}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,Segoe UI,sans-serif}
main{max-width:980px;margin:0 auto;padding:24px 16px 64px}h1{font-size:24px;margin:0 0 4px}h2{font-size:19px;margin:0}
.sub{color:var(--mute);margin:0 0 20px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:0 0 24px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px}.stat b{display:block;font-size:22px}
.stat span{color:var(--mute);font-size:13px}section{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin:0 0 18px}
.meta{color:var(--mute);font-size:13px;margin:4px 0 12px}.turn{border-top:1px solid var(--line);padding:10px 0}
.who{font-size:12px;font-weight:600;letter-spacing:.04em;text-transform:uppercase;color:var(--mute)}
.cust{margin:2px 0 6px}.agent{margin:2px 0 6px;white-space:pre-wrap}.tag{display:inline-block;background:var(--tag);border-radius:6px;
padding:1px 7px;margin:2px 4px 2px 0;font-size:12px}.ok{color:var(--ok)}.warn{color:var(--warn)}.bad{color:var(--bad)}
.ack{border-left:3px solid var(--ok);padding-left:8px;margin:4px 0;font-size:13px}.note{font-size:13px;color:var(--mute)}
.ev{font-size:13px;margin:6px 0;padding:6px 8px;border-radius:8px;background:var(--tag)}
"""

CARD_NAMES = {"quote": "teklif", "ticket": "bilet kaydı", "faq": "SSS", "session": "oturum", "slot": "görüşme slotu",
              "policy": "politika", "event": "etkinlik kaydı", "campaign": "kampanya kaydı", "order": "sipariş"}


def esc(value: object) -> str:
    return html.escape(str(value))


def tags(items: list[str], cls: str = "") -> str:
    return "".join(f'<span class="tag {cls}">{esc(i)}</span>' for i in items)


def understood(u: dict) -> list[str]:
    out = []
    if u.get("opt_out"):
        out.append(f"opt-out: {u['opt_out']}")
    if u.get("purchase") not in (None, "none"):
        out.append(f"satın alma: {u['purchase']}")
    out += [f"soru: {q}" for q in u.get("questions", [])] + [f"itiraz: {o}" for o in u.get("objections", [])]
    out += [f"{k}: {v}" for k, v in (u.get("slots") or {}).items()]
    for flag, name in (("handoff", "insan istiyor"), ("not_interested", "ilgisiz"), ("busy", "meşgul"),
                       ("injection", "talimat enjeksiyonu")):
        if u.get(flag):
            out.append(name)
    if u.get("wants_channel"):
        out.append(f"kanal isteği: {u['wants_channel']}")
    return out + [f"dil: {u.get('language')}"]


def build(db_path: Path) -> str:
    db = sqlite3.connect(db_path)
    db.row_factory = sqlite3.Row
    run = db.execute("SELECT run FROM trace ORDER BY seq DESC LIMIT 1").fetchone()
    if not run:
        raise SystemExit("Kayıt yok.")
    rows = [dict(r, data=json.loads(r["data"])) for r in db.execute("SELECT * FROM trace WHERE run=? ORDER BY seq", (run["run"],))]
    ctxs = {r["lead_id"]: json.loads(r["data"]) for r in db.execute("SELECT * FROM lead_ctx WHERE run=?", (run["run"],))}
    effects = db.execute("SELECT status, COUNT(*) n FROM outbox WHERE run=? GROUP BY status", (run["run"],)).fetchall()
    leads = [lead for lead in ctxs if any(r["lead_id"] == lead for r in rows)]
    count = lambda kind: sum(1 for r in rows if r["kind"] == kind)  # noqa: E731
    orders = [c["order"] for c in ctxs.values() if c.get("order")]
    replies = [r for r in rows if r["kind"] == "reply"]
    cited = sum(1 for r in replies if r["data"].get("cards"))
    first = datetime.fromtimestamp(rows[0]["ts"], timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    out = [f"<!doctype html><html lang=tr><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
           f"<title>Köprü kanıt raporu</title><style>{CSS}</style><main><h1>Köprü — kanıt raporu</h1>"
           f"<p class=sub>Ajanın kendi kayıtlarından üretildi. Koşu başlangıcı: {first}. Müşteriler sentetik personalardır.</p>"
           "<div class=grid>"]
    for value, label in ((len(leads), "lead"), (len(orders), "sipariş"), (len(replies), "ajan turu"),
                         (cited, "kayda dayalı tur"), (count("ack"), "kabul edilen karşılama"),
                         (count("ack_rejected"), "reddedilen karşılama"), (count("verifier_block"), "engellenen metin"),
                         (sum(e["n"] for e in effects if e["status"] == "done"), "tekil yan etki")):
        out.append(f"<div class=stat><b>{value}</b><span>{label}</span></div>")
    out.append("</div>")
    for lead in leads:
        c = ctxs[lead]
        order, quote = c.get("order") or {}, c.get("quote") or {}
        perms = [k for k in ("voice", "whatsapp", "email") if (c.get("permissions") or {}).get(k)]
        out.append(f"<section><h2>{esc(c.get('name') or lead)} <span class=note>({esc(lead)})</span></h2><p class=meta>"
                   f"segment: {esc(c.get('segment'))} · bilet: {esc(c.get('tier_id'))} · aşama: {esc(c.get('crm_stage'))} · "
                   f"izinli kanallar: {esc(', '.join(perms) or 'yok')}<br>teklif: {esc(quote.get('quote_id', '-'))} "
                   f"({esc(quote.get('final_price_usd', '-'))} USD, kod: {esc(quote.get('campaign_code') or 'yok')}) · "
                   f"sipariş: {esc(order.get('order_id', 'yok'))} {esc(order.get('state', ''))} "
                   f"{esc(order.get('payment_status', ''))}</p>")
        acks = {r["data"].get("ack") for r in rows if r["lead_id"] == lead and r["kind"] == "ack"}
        for r in (r for r in rows if r["lead_id"] == lead):
            d, kind = r["data"], r["kind"]
            if kind == "understand":
                out.append(f"<div class=turn><div class=who>müşteri · {esc(d.get('channel'))}</div>"
                           f"<div class=cust>{esc(d.get('text'))}</div><div class=note>ajan şöyle anladı: "
                           f"{tags(understood(d.get('u') or {}))}</div></div>")
            elif kind == "reply":
                text = d.get("text", "")
                ack = next((a for a in acks if a and text.startswith(a)), None)
                cards = [f"{CARD_NAMES.get(c2.get('kind'), c2.get('kind'))}: {c2.get('ref')}" for c2 in d.get("cards") or [] if c2.get("ref")]
                out.append(f"<div class=turn><div class=who>köprü · {esc(d.get('channel'))}</div><div class=agent>{esc(text)}</div>"
                           f"<div class=note>hamle: {tags(d.get('moves') or [])}</div>"
                           + (f"<div class=note>dayandığı kayıtlar: {tags(cards, 'ok')}</div>" if cards else "")
                           + (f"<div class=ack>Modelin yazdığı karşılama cümlesi (denetimden geçti): {esc(ack)}</div>" if ack else "")
                           + "</div>")
            elif kind == "ack_rejected":
                out.append(f"<div class='ev warn'>Modelin önerdiği cümle denetimden geçmedi, gönderilmedi: {esc(d.get('ack'))}</div>")
            elif kind == "verifier_block":
                rules = ", ".join(f"{v.get('rule')} {v.get('detail')}" for v in d.get("violations") or [])
                out.append(f"<div class='ev bad'>Doğrulayıcı metni engelledi ({esc(rules)}): {esc(d.get('text'))}</div>")
            elif kind == "safe_fallback":
                out.append("<div class='ev warn'>Engellenen metnin yerine güvenli yanıt gönderildi; ekibe takip görevi açıldı.</div>")
            elif kind == "commerce":
                detail = ", ".join(f"{k}: {v}" for k, v in d.items() if k != "what")
                out.append(f"<div class='ev'>İşlem · {esc(d.get('what'))} · {esc(detail)}</div>")
            elif kind in ("skip", "contact_skipped", "repeat_avoided", "voice_failed"):
                out.append(f"<div class='ev warn'>{esc(kind)}: {esc(json.dumps(d, ensure_ascii=False)[:300])}</div>")
        out.append("</section>")
    out.append("</main></html>")
    return "".join(out)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "kopru_live.sqlite"
    target = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT.parent / "docs" / "kanit-raporu.html"
    target.write_text(build(source), encoding="utf-8")
    print(f"yazıldı: {target} ({target.stat().st_size} bayt)")
