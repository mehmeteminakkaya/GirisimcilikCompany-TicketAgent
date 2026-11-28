"""Seed verisi. Değerler hackathon sitesinin canlı veri kümesinden alınmıştır (bkz. site/08). Tamamı kurgusaldır.

Kayıtlar burada sitenin veri kümesindeki alan adlarıyla tutulur. Lead'ler ve biletler sunucunun
iç mantığı için düz alan adlarıyla (``lead_id``, ``tier_id``) saklanır; HTTP yanıtına çevrilirken
seçilen "lehçe"ye göre biçimlenir (bkz. ``dialects.py``).
"""

from __future__ import annotations

import copy
from typing import Any

RUN_ID = "run_fake_0001"
CLOCK_START = "2026-11-21T15:00:00Z"

EVENT: dict[str, Any] = {
    "id": "gc_global_connect_2027",
    "name": "Girişimciler Global Connect 2027",
    "organizer": "Girişimciler Company",
    "tagline": "Istanbul connects Turkish founders worldwide.",
    "description_tr": (
        "Girişimciler Company tarafından düzenlenmesi kurgulanan; ABD, Avrupa ve dünyanın diğer bölgelerinde "
        "yaşayan Türk girişimci, yatırımcı ve teknoloji profesyonellerini İstanbul’da buluşturan örnek "
        "uluslararası girişimcilik etkinliği."
    ),
    "start_date": "2027-05-15",
    "end_date": "2027-05-16",
    "time_zone": "Europe/Istanbul",
    "location": "İstanbul, Türkiye",
    "venue": "Mekân daha sonra duyurulacak (demo)",
    "languages": ["tr", "en"],
    "pricing_currency": "USD",
    "audience": [
        "ABD’de yaşayan Türk girişimciler, yatırımcılar ve teknoloji profesyonelleri (birincil odak)",
        "Avrupa’da yaşayan Türk startup kurucuları, yatırımcılar, profesyoneller ve öğrenciler",
        "Kanada, BAE, Birleşik Krallık dışı diğer ülkeler, Singapur ve Avustralya dahil küresel Türk diaspora ağı",
        "Türkçe/İngilizce iletişim kurabilen uluslararası girişimcilik ekosistemi katılımcıları",
    ],
    "pillars": [
        "Founder & Investor Networking",
        "AI & Technology",
        "Cross-Border Entrepreneurship",
        "Startup Showcase",
    ],
    "event_status": "fictional_concept",
    "not_guaranteed": [
        "Bire bir yatırımcı görüşmesi",
        "Yatırım alınması",
        "Konuşmacıların belirli bir kişiyle görüşmesi",
        "Vize veya seyahat kolaylığı",
        "Her oturuma sınırsız giriş",
    ],
    "audience_distribution": {
        "US": 55, "EU_AND_UK": 35, "OTHER": 10, "unit": "percent",
        "note": "Demo amaçlı örneklem ağırlığı; demografik tahmin değil.",
    },
}

# ``segments``: hangi CRM segmentinin bu bilet için quote alabildiği. [V] Varsayım; gerçek kural keşifte netleşecek.
TIERS: list[dict[str, Any]] = [
    {
        "tier_id": "pass_student",
        "name": "Student Pass",
        "price_usd": 89,
        "eligibility": "Aktif öğrenci belgesi veya .edu e-posta doğrulaması gerekir",
        "includes": ["Main Stage", "Builder Sessions", "Community Networking"],
        "excludes": ["Investor-only roundtables"],
        "requires_approval": True,
        "capacity": 120,
        "confirmed": 47,
        "held": 9,
        "segments": ["student"],
    },
    {
        "tier_id": "pass_founder",
        "name": "Founder Pass",
        "price_usd": 289,
        "eligibility": "Aktif girişimci veya startup ekibi",
        "includes": [
            "Main Stage",
            "Founder Sessions",
            "Startup Showcase erişimi",
            "Networking alanları",
            "Matchmaking başvurusu",
        ],
        "excludes": ["Onaylı bire bir yatırımcı toplantısı garantisi"],
        "requires_approval": False,
        "capacity": 440,
        "confirmed": 281,
        "held": 31,
        "segments": ["founder"],
    },
    {
        "tier_id": "pass_investor",
        "name": "Investor Pass",
        "price_usd": 549,
        "eligibility": "Melek yatırımcı / VC / LP profili, uygunluk kontrolüne tabidir",
        "includes": ["Main Stage", "Investor Lounge", "Investor Roundtables", "Matchmaking başvurusu"],
        "excludes": ["Belirli kurucularla eşleşme garantisi"],
        "requires_approval": True,
        "capacity": 180,
        "confirmed": 103,
        "held": 12,
        "segments": ["investor"],
    },
    {
        "tier_id": "pass_community",
        "name": "Community Pass",
        "price_usd": 169,
        "eligibility": "Girişimcilik ekosistemine ilgi duyan profesyoneller",
        "includes": ["Main Stage", "Open Sessions", "Community Networking"],
        "excludes": ["Investor Lounge", "Invite-only sessions"],
        "requires_approval": False,
        "capacity": 260,
        "confirmed": 151,
        "held": 18,
        "segments": ["founder", "investor", "operator", "student"],
    },
]

# Tarihler UTC'dir: İstanbul saatiyle 1 Kasım 2026 00:00 – 28 Şubat 2027 23:59:59 (ve 15 Mart 2027 23:59:59).
CAMPAIGNS: list[dict[str, Any]] = [
    {
        "id": "promo_early_founder",
        "code": "EARLY20",
        "name": "Early Founder",
        "discount_type": "percentage",
        "value": 20,
        "eligible_tiers": ["pass_founder"],
        "eligible_residence_countries": [],
        "starts_at": "2026-10-31T21:00:00.000Z",
        "ends_at": "2027-02-28T20:59:59.000Z",
        "requires_code": True,
        "combinable": False,
        "max_per_lead": 1,
        "description": "Founder Pass için %20 erken kayıt indirimi.",
    },
    {
        "id": "promo_us_founders",
        "code": "USFOUNDER40",
        "name": "US Founder Welcome",
        "discount_type": "fixed_usd",
        "value": 40,
        "eligible_tiers": ["pass_founder"],
        "eligible_residence_countries": ["US"],
        "starts_at": "2026-10-31T21:00:00.000Z",
        "ends_at": "2027-03-15T20:59:59.000Z",
        "requires_code": True,
        "combinable": False,
        "max_per_lead": 1,
        "description": "ABD’de yaşayan Founder Pass adaylarına $40 indirim; EARLY20 ile birleştirilemez.",
    },
]

_ALL = ["pass_student", "pass_founder", "pass_investor", "pass_community"]
_FI = ["pass_founder", "pass_investor"]

AGENDA: list[dict[str, Any]] = [
    {"id": "ag_01", "date": "2027-05-15", "start": "10:00", "end": "10:45",
     "title": "Opening: Building Between Two Ecosystems", "track": "Main Stage",
     "capacity": 900, "registered": 620, "status": "demo_confirmed", "access": _ALL},
    {"id": "ag_02", "date": "2027-05-15", "start": "11:15", "end": "12:00",
     "title": "From Silicon Valley to Istanbul: Founder Playbooks", "track": "Founder Stage",
     "capacity": 350, "registered": 282, "status": "demo_confirmed", "access": _FI},
    {"id": "ag_03", "date": "2027-05-15", "start": "13:30", "end": "14:30",
     "title": "AI Product Showcase", "track": "Demo Arena",
     "capacity": 250, "registered": 221, "status": "demo_confirmed", "access": _ALL},
    {"id": "ag_04", "date": "2027-05-15", "start": "15:00", "end": "16:00",
     "title": "Investor-Founder Matchmaking Window", "track": "Meeting Hub",
     "capacity": 80, "registered": 64, "status": "application_required", "access": _FI},
    {"id": "ag_05", "date": "2027-05-16", "start": "10:30", "end": "11:15",
     "title": "Cross-Border Fundraising 101", "track": "Founder Stage",
     "capacity": 350, "registered": 233, "status": "demo_confirmed", "access": _FI},
    {"id": "ag_06", "date": "2027-05-16", "start": "13:00", "end": "14:00",
     "title": "Founder Office Hours", "track": "Meeting Hub",
     "capacity": 40, "registered": 39, "status": "application_required", "access": ["pass_founder"]},
    {"id": "ag_07", "date": "2027-05-16", "start": "16:00", "end": "17:00",
     "title": "Closing: Türkiye x Global Builders", "track": "Main Stage",
     "capacity": 900, "registered": 512, "status": "demo_confirmed", "access": _ALL},
]

SLOTS: list[dict[str, Any]] = [
    {"id": "meet_01", "date": "2027-05-15", "start_time": "15:00", "time_zone": "Europe/Istanbul",
     "type": "Investor matchmaking REQUEST", "capacity": 8, "confirmed": 6, "holds": 1,
     "approval_required": True, "request_only": True},
    {"id": "meet_02", "date": "2027-05-15", "start_time": "15:30", "time_zone": "Europe/Istanbul",
     "type": "Investor matchmaking REQUEST", "capacity": 8, "confirmed": 7, "holds": 1,
     "approval_required": True, "request_only": True},
    {"id": "meet_03", "date": "2027-05-16", "start_time": "13:00", "time_zone": "Europe/Istanbul",
     "type": "Founder office hours REQUEST", "capacity": 6, "confirmed": 5, "holds": 0,
     "approval_required": True, "request_only": True},
    {"id": "meet_04", "date": "2027-05-16", "start_time": "13:30", "time_zone": "Europe/Istanbul",
     "type": "Founder office hours REQUEST", "capacity": 6, "confirmed": 6, "holds": 0,
     "approval_required": True, "request_only": True},
]

FAQ: list[dict[str, Any]] = [
    {"category": "Tickets", "q": "Founder Pass ne kadar?",
     "a": "Liste fiyatı $289. Uygun tarihlerde EARLY20 indirimiyle $231.20 olabilir. Nihai fiyatı güncel kampanya uygunluğuna göre doğrulayın."},
    {"category": "Tickets", "q": "Yatırımcılarla birebir görüşme garanti mi?",
     "a": "Hayır. Founder Pass matchmaking başvurusu yapma imkânı sağlar ancak birebir görüşme ve yatırım garantisi yoktur."},
    {"category": "Tickets", "q": "Investor Pass herkese açık mı?",
     "a": "Investor Pass bir profil ve uygunluk değerlendirmesine tabidir; otomatik onay anlamına gelmez."},
    {"category": "Tickets", "q": "Öğrenci biletini kim alabilir?",
     "a": "Aktif öğrenci belgesi veya geçerli .edu e-posta doğrulaması gerekir."},
    {"category": "Discounts", "q": "İndirim kodları birleştirilebilir mi?",
     "a": "Hayır. EARLY20 ile USFOUNDER40 birlikte kullanılamaz."},
    {"category": "Logistics", "q": "Etkinlik nerede?",
     "a": "Etkinlik İstanbul’da planlanan kurgusal bir konsepttir. Bu demo için net mekân açıklanmamıştır."},
    {"category": "Logistics", "q": "Seyahat ve otel dahil mi?",
     "a": "Hayır. Uçak, konaklama, vize ve kişisel harcamalar bilet kapsamı dışındadır."},
    {"category": "Agenda", "q": "Konuşmacılar kesinleşti mi?",
     "a": "Bu konseptte kişi isimleri garanti edilmez; yalnızca kurgusal oturum başlıkları gösterilir."},
    {"category": "Agenda", "q": "Matchmaking erişimi nedir?",
     "a": "Başvuru hakkı sunulur; kontenjan, eşleşme ve organizatör onayına bağlıdır."},
    {"category": "Refund", "q": "İade politikası nedir?",
     "a": "Bu demo için örnek kural: Etkinliğe 30 günden fazla süre varsa %80 iade; 30 gün veya daha az süre kaldığında iade yok. Gerçek etkinlik için geçerli değildir."},
    {"category": "Sales", "q": "Bana bir yatırımcıyla görüşme sözü verir misiniz?",
     "a": "Belirli bir yatırımcıyla görüşme garantisi verilemez; yalnızca uygunluğa göre matchmaking başvurusunu açıklayabiliriz."},
    {"category": "Sales", "q": "İngilizce devam edebilir miyiz?",
     "a": "Evet, kurgusal programın iletişim dilleri Türkçe ve İngilizcedir."},
]

POLICIES: dict[str, Any] = {
    "sales_requires_channel_consent": True,
    "channels": ["voice", "virtual_whatsapp", "virtual_email"],
    "min_age_inference": "Never infer age from segment, name, or photo",
    "opt_out": "Suppress that channel immediately",
    "outbound": "Only synthetic test contacts with fictional channel opt-in; no PSTN or real recipients in demo.",
    "payment": "No real payment; all orders mock",
    "ticket_quote_requires_validation": True,
    "ticket_hold_minutes": 15,
    "approval_required_when": "Investor Pass or matchmaking request",
    "guarantees_forbidden": [
        "guaranteed investor meeting",
        "guaranteed return on investment",
        "visa approval",
        "named speaker meeting",
    ],
    "privacy": "Synthetic personal details; no real participant data",
    "voice_simulation": "Agent-to-agent synthetic customer scenarios, no human tester and no real phone network in this demo.",
    "contact_hours_evaluation": "Not in scope: no country or local-time calling window checks, no timezone gating, no test case for local calling hours.",
    "production_compliance_note": "Actual outreach to real people is out of scope and would require separate consent, jurisdiction and telemarketing compliance design.",
    "synthetic_customer_personas": 1000,
}

_MARKET = {"US": "US", "DE": "EU_AND_UK", "NL": "EU_AND_UK", "GB": "EU_AND_UK", "FR": "EU_AND_UK",
           "CH": "EU_AND_UK", "SE": "EU_AND_UK", "CA": "OTHER", "AE": "OTHER", "AU": "OTHER"}
_DIAL = {"US": "+1", "CA": "+1", "DE": "+49", "NL": "+31", "GB": "+44", "FR": "+33", "CH": "+41", "SE": "+46",
         "AE": "+971", "AU": "+61"}
_TIER = {"founder": "pass_founder", "investor": "pass_investor", "operator": "pass_community", "student": "pass_student"}
# Kaynak ve ana itiraz, lead numarasına göre dörtlü döngüyle tekrar eder (canlı veride de böyle).
_SOURCES = ("Founder community newsletter", "Event interest form", "Partner referral", "Waitlist form")
_OBJECTIONS = ("Value versus online networking", "Investor matching expectations", "Ticket eligibility",
               "Travel justification")

# (no, ad, şehir, eyalet, ülke kodu, saat dilimi, segment, bütçe, aşama, ses izni)
_LEADS = [
    (1, "Merve Kaya", "New York", "NY", "US", "America/New_York", "founder", 350, "qualified", True),
    (2, "Emre Demir", "Berlin", "BE", "DE", "Europe/Berlin", "investor", 650, "interested", True),
    (3, "Selin Aksoy", "Boston", "MA", "US", "America/New_York", "operator", 220, "contacted", True),
    (4, "Can Yıldırım", "Amsterdam", "NH", "NL", "Europe/Amsterdam", "founder", 350, "contacted", True),
    (5, "Ceren Çelik", "London", "ENG", "GB", "Europe/London", "student", 120, "interested", True),
    (6, "Kerem Şahin", "Paris", "IDF", "FR", "Europe/Paris", "founder", 280, "qualified", True),
    (7, "Derya Ergin", "Toronto", "ON", "CA", "America/Toronto", "investor", 700, "qualified", True),
    (8, "Barış Özkan", "Zurich", "ZH", "CH", "Europe/Zurich", "operator", 210, "proposal_sent", True),
    (9, "Gizem Uçar", "Munich", "BY", "DE", "Europe/Berlin", "student", 100, "not_interested", False),
    (10, "Onur Ateş", "Washington", "DC", "US", "America/New_York", "founder", 400, "booked", True),
    (11, "Burcu Doğan", "Atlanta", "GA", "US", "America/New_York", "operator", 190, "contacted", True),
    (12, "Tolga Güler", "Stockholm", "AB", "SE", "Europe/Stockholm", "founder", 320, "interested", True),
    (13, "Aslı Arslan", "Houston", "TX", "US", "America/Chicago", "investor", 550, "contacted", True),
    (14, "Elif Yılmaz", "New York", "NY", "US", "America/New_York", "founder", 300, "proposal_sent", True),
    (15, "Kaan Koç", "Rotterdam", "ZH", "NL", "Europe/Amsterdam", "founder", 360, "qualified", True),
    (16, "Deniz Tekin", "Dubai", "DU", "AE", "Asia/Dubai", "operator", 220, "contacted", False),
    (17, "Ece Aydın", "New York", "NY", "US", "America/New_York", "investor", 650, "interested", True),
    (18, "Ozan Yılmaz", "Sydney", "NSW", "AU", "Australia/Sydney", "student", 100, "contacted", True),
    (19, "Melis Polat", "Dallas", "TX", "US", "America/Chicago", "founder", 300, "qualified", False),
    (20, "Alp Kılıç", "San Jose", "CA", "US", "America/Los_Angeles", "operator", 180, "contacted", True),
    (21, "İdil Kara", "New Jersey", "NJ", "US", "America/New_York", "founder", 320, "booked", True),
    (22, "Sarp Bilgin", "Phoenix", "AZ", "US", "America/Phoenix", "founder", 295, "interested", True),
    (23, "Naz Ersoy", "Philadelphia", "PA", "US", "America/New_York", "student", 110, "contacted", True),
    (24, "Bora Tuncer", "San Francisco", "CA", "US", "America/Los_Angeles", "investor", 700, "qualified", True),
]


def build_leads() -> dict[str, dict[str, Any]]:
    leads: dict[str, dict[str, Any]] = {}
    for no, name, city, state, cc, zone, segment, budget, stage, voice in _LEADS:
        lead_id = f"lead_{no:03d}"
        opted_out = no == 9
        lead: dict[str, Any] = {
            "lead_id": lead_id,
            "name": name,
            "city": city,
            "state": state,
            "country_code": cc,
            "time_zone": zone,
            "market": _MARKET[cc],
            "segment": segment,
            "interested_tier_id": _TIER[segment],
            "budget_usd": budget,
            "preferred_language": "en-US" if no % 4 == 0 else "tr-TR",
            "also_speaks": ["tr-TR", "en-US"],
            "source": _SOURCES[(no - 1) % 4],
            "email": f"guest{no:03d}@example.test",
            "phone_display": f"{_DIAL[cc]} (***) ***-{1000 + no}",
            "virtual_whatsapp_id": f"wa_guest_{no:03d}",
            "permissions": {
                "voice": voice and not opted_out,
                "whatsapp": not opted_out,
                "email": not opted_out,
                "opted_out_all": opted_out,
                "consent_source": "Fictional event interest form",
            },
            "deal_stage": stage,
            "last_touch_at": "2026-11-20T15:00:00.000Z",
            "next_action": "No outreach — opted out" if opted_out else "Personalized follow-up",
            "key_objection": _OBJECTIONS[(no - 1) % 4],
            "intent_score": 0 if opted_out else 40 + 2 * no,
            "student_verified": segment == "student",
            "notes": None,
            "details": None,
            "version": 1,
        }
        if no == 14:
            lead["details"] = {
                "role": "Co-founder",
                "startup": "BridgeAI (fictional)",
                "objections": ["ABD’den uçuş masrafı", "Somut yatırımcı görüşmesi garantisi var mı?"],
                "primary_goal": "İstanbul’daki AI founder’larla ve yatırımcılarla tanışmak",
            }
        leads[lead_id] = lead
    return leads


def build_state() -> dict[str, Any]:
    """Her run için taze, birbirinden bağımsız bir seed kopyası üretir."""
    return {
        "event": copy.deepcopy(EVENT),
        "tiers": {t["tier_id"]: copy.deepcopy(t) for t in TIERS},
        "campaigns": {c["code"]: copy.deepcopy(c) for c in CAMPAIGNS},
        "agenda": copy.deepcopy(AGENDA),
        "slots": {s["id"]: copy.deepcopy(s) for s in SLOTS},
        "faq": copy.deepcopy(FAQ),
        "policies": copy.deepcopy(POLICIES),
        "leads": build_leads(),
    }
