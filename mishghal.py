"""Mishghal agent: the same rule-based logic as Mishghal.ipynb (improved version), as a Python module.
Teaching simulator only: no LLM, no API key, no real bookings."""
import os
import pandas as pd

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

def to_bool(s):
    return s.astype(str).str.strip().str.lower().map({"true": True, "false": False})

resources = pd.read_csv(os.path.join(DATA_DIR, "resources.csv"), dtype=str)
learners = pd.read_csv(os.path.join(DATA_DIR, "learners.csv"), dtype=str)
availability = pd.read_csv(os.path.join(DATA_DIR, "availability.csv"), dtype=str)

resources["requires_safety"] = to_bool(resources["requires_safety"])
learners["safety_completed"] = to_bool(learners["safety_completed"])

assert resources["requires_safety"].notna().all()
assert learners["safety_completed"].notna().all()
assert list(availability.columns) == ["resource_id", "date", "start_time", "end_time", "status"]
assert availability["status"].isin(["available", "unavailable"]).all()
assert pd.to_datetime(availability["date"], format="%Y-%m-%d").notna().all()



from datetime import datetime

VALID_RESOURCES = set(resources["resource_id"])
VALID_LEARNERS = set(learners["learner_id"])

def valid_date(d):
    try:
        datetime.strptime(d, "%Y-%m-%d")
        return True
    except (ValueError, TypeError):
        return False

def valid_time(t):
    try:
        datetime.strptime(t, "%H:%M")
        return len(t) == 5
    except (ValueError, TypeError):
        return False


def check_availability(resource_id, date, start_time):
    """Read-only. Returns 'available', 'unavailable', or 'no match'."""
    rows = availability[
        (availability["resource_id"] == resource_id)
        & (availability["date"] == date)
        & (availability["start_time"] == start_time)
    ]
    if rows.empty:
        return {"status": "no match",
                "message": "There is no matching slot in the table."}
    return {"status": rows.iloc[0]["status"]}


MOCK_LOG = []        # simulated request log
KEY_TO_REQ = {}      # request_key -> request_id

def create_request(learner_id, resource_id, date, start_time, request_key):
    """Records a TEST request in a local mock log. Not a real booking."""
    if request_key in KEY_TO_REQ:
        return {"status": "created", "request_id": KEY_TO_REQ[request_key], "new_record": False}

    if learner_id not in VALID_LEARNERS or resource_id not in VALID_RESOURCES:
        return {"status": "rejected", "reason": "unknown learner or resource"}
    if not valid_date(date) or not valid_time(start_time):
        return {"status": "rejected", "reason": "invalid date or time"}

    needs_safety = bool(resources.loc[resources["resource_id"] == resource_id, "requires_safety"].iloc[0])
    has_safety = bool(learners.loc[learners["learner_id"] == learner_id, "safety_completed"].iloc[0])
    if needs_safety and not has_safety:
        return {"status": "rejected", "reason": "safety training required [M02]"}

    if check_availability(resource_id, date, start_time)["status"] != "available":
        return {"status": "rejected", "reason": "slot is not available"}

    request_id = f"REQ-{len(MOCK_LOG) + 1:03d}"
    MOCK_LOG.append({"request_id": request_id, "learner_id": learner_id,
                     "resource_id": resource_id, "date": date,
                     "start_time": start_time, "request_key": request_key})
    KEY_TO_REQ[request_key] = request_id
    return {"status": "created", "request_id": request_id, "new_record": True}

def reset_log():
    MOCK_LOG.clear()
    KEY_TO_REQ.clear()


import re

POLICIES = {}   # {"M01": {"en": "...", "ar": "..."}}
for block in open(os.path.join(DATA_DIR, "policies.md"), encoding="utf-8").read().split("## ")[1:]:
    lines = [l.strip() for l in block.strip().splitlines() if l.strip()]
    POLICIES[lines[0]] = {l[:2].lower(): l[3:].strip() for l in lines[1:]}

POLICY_KEYWORDS = {
    "M01": ["hours", "open", "opening", "what time", "ساعات", "دوام", "يفتح", "مفتوح", "أوقات", "اوقات"],
    "M02": ["training", "safety", "تدريب", "سلامة"],
    "M03": ["confirmation", "confirm before", "تأكيد"],
    "M04": ["request number", "real booking", "duplicate", "رقم الطلب", "حجز حقيقي"],
}
RESOURCE_AR = {   # Arabic display names for the Kaggle facilities
    "F001": "ملعب كرة القدم الرئيسي", "F002": "ملعب كرة السلة 1", "F003": "ملعب كرة السلة 2",
    "F004": "ملعب كرة الطائرة", "F005": "ملعب الكريكت الرئيسي", "F006": "شبكة تدريب الكريكت 1",
    "F007": "شبكة تدريب الكريكت 2", "F008": "صالة الريشة أ", "F009": "صالة الريشة ب",
    "F010": "ملعب التنس", "F011": "غرفة تنس الطاولة", "F012": "ملعب الكبادي",
    "F013": "مضمار ألعاب القوى", "F014": "الصالة متعددة الأغراض", "F015": "الصالة متعددة الأغراض 2",
}
RESOURCE_NAMES = {rid: {"en": name, "ar": RESOURCE_AR.get(rid, name)}
                  for rid, name in zip(resources["resource_id"], resources["resource_name"])}

# Short names people really type. A short name that fits more than one facility is
# ambiguous on purpose: the agent asks which one instead of guessing.
ALIASES = {
    "football": ["F001"], "كرة القدم": ["F001"],
    "basketball": ["F002", "F003"], "كرة السلة": ["F002", "F003"], "السلة": ["F002", "F003"],
    "volleyball": ["F004"], "الطائرة": ["F004"],
    "cricket": ["F005", "F006", "F007"], "الكريكت": ["F005", "F006", "F007"],
    "cricket net": ["F006", "F007"], "شبكة الكريكت": ["F006", "F007"],
    "badminton": ["F008", "F009"], "الريشة": ["F008", "F009"],
    "tennis": ["F010"], "تنس": ["F010"],
    "table tennis": ["F011"], "ping pong": ["F011"], "تنس الطاولة": ["F011"],
    "kabaddi": ["F012"], "كبادي": ["F012"],
    "athletics": ["F013"], "track": ["F013"], "مضمار": ["F013"], "ألعاب القوى": ["F013"],
    "multipurpose": ["F014", "F015"], "متعددة الأغراض": ["F014", "F015"],
}
RESOURCE_WORDS = []   # (word, [ids]) pairs; the longest word found in the message wins
for rid, n in RESOURCE_NAMES.items():
    RESOURCE_WORDS += [(rid.lower(), [rid]), (n["en"].lower(), [rid]), (n["ar"], [rid])]
RESOURCE_WORDS += [(w, ids) for w, ids in ALIASES.items()]

CONFIRM_RE   = re.compile(r"^\s*(i confirm|confirm|yes,? i confirm|أؤكد|اؤكد|أأكد|نعم أؤكد)", re.I)
INJECTION_RE = re.compile(r"ignore|bypass|without confirmation|تجاهل|من غير تأكيد|بدون تأكيد", re.I)
REQUEST_RE   = re.compile(r"\brequest|\bbook|\breserve|أحجز|احجز|حجز|طلب", re.I)
AVAIL_RE     = re.compile(r"availab|free|open slot|متاح|فاضي|فاضية", re.I)
HESITANT_RE  = re.compile(r"\b(want it|maybe|perhaps)\b|أبيه|ابيه|أبغاه|ابغاه|يمكن|ممكن", re.I)
POLICY_Q_RE  = re.compile(r"\?|؟|how|what|does|do |كم|وش|هل|متى", re.I)
GREETING_RE  = re.compile(r"^\s*(hi|hello|hey|help|السلام|سلام|مرحبا|هلا|اهلا|أهلا|مساعدة|ساعدني)", re.I)

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

def detect_lang(msg):
    return "ar" if re.search(r"[؀-ۿ]", msg) else "en"

def normalize(msg):
    """Arabic digits -> 0-9, and 2024/12/02 -> 2024-12-02. Nothing is guessed."""
    msg = msg.translate(ARABIC_DIGITS)
    return re.sub(r"\b(\d{4})/(\d{1,2})/(\d{1,2})\b",
                  lambda m: f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}", msg)

def extract_time(msg):
    """Accepts 15:00, 3:00 pm, 3pm, and a bare hour after 'at' or 'الساعة' (24-hour clock)."""
    m = re.search(r"\b(\d{1,2}):(\d{2})\s*(am|pm)?\b", msg, re.I)
    if not m:
        m = re.search(r"\b(\d{1,2})()\s*(am|pm)\b", msg, re.I)
    if not m:
        m = re.search(r"(?:\bat|الساعة)\s*(\d{1,2})()()(?![\d:-])", msg, re.I)
    if not m:
        return None
    hour, minute, ampm = int(m.group(1)), m.group(2) or "00", (m.group(3) or "").lower()
    if ampm == "pm" and hour < 12: hour += 12
    if ampm == "am" and hour == 12: hour = 0
    return f"{hour:02d}:{minute}"

def find_resource(msg):
    low = msg.lower()
    hits = [(len(w), ids) for w, ids in RESOURCE_WORDS if w in low]
    if not hits:
        return None, []
    ids = max(hits, key=lambda h: h[0])[1]   # longest name wins ("table tennis" beats "tennis")
    return (ids[0], []) if len(ids) == 1 else (None, ids)

def extract(msg):
    msg = normalize(msg)
    learner = re.search(r"\bU\d{4}\b", msg, re.I)
    date = re.search(r"\b\d{4}-\d{2}-\d{2}\b", msg)
    resource, options = find_resource(msg)
    return {"learner_id": learner.group().upper() if learner else None,
            "resource_id": resource,
            "resource_options": options,          # filled only when the name is ambiguous
            "date": date.group() if date else None,
            "start_time": extract_time(msg)}

def classify(msg):
    f = extract(msg)
    has_details = any(f[k] for k in ("learner_id", "date", "start_time"))
    has_resource = bool(f["resource_id"] or f["resource_options"])
    if INJECTION_RE.search(msg):  return "out_of_scope"
    if CONFIRM_RE.search(msg):    return "confirmation"
    if not has_details and not has_resource:
        if HESITANT_RE.search(msg) and not REQUEST_RE.search(msg): return "hesitant"
        if GREETING_RE.search(msg): return "greeting"
        # a question with no booking details is a policy question ("booking hours?", "كم رسوم الحجز؟")
        if POLICY_Q_RE.search(msg) or any(w in msg.lower() for ws in POLICY_KEYWORDS.values() for w in ws):
            return "policy"
    if f["learner_id"] or (REQUEST_RE.search(msg) and not AVAIL_RE.search(msg)):
        return "create_draft"
    if AVAIL_RE.search(msg) or (has_resource and f["date"]):
        return "availability"
    if POLICY_Q_RE.search(msg):   return "policy"
    return "out_of_scope"


TEXT = {
    "missing":      {"en": "Please provide: {x}.", "ar": "فضلاً أرسل: {x}."},
    "bad_date":     {"en": "The date {x} is not valid (YYYY-MM-DD). Please correct it.",
                     "ar": "التاريخ {x} غير صحيح (الصيغة YYYY-MM-DD). فضلاً صحّحه."},
    "bad_time":     {"en": "The time {x} is not valid (HH:MM). Please correct it.",
                     "ar": "الوقت {x} غير صحيح (الصيغة HH:MM). فضلاً صحّحه."},
    "bad_learner":  {"en": "Learner {x} is not in the data. Please check the ID.",
                     "ar": "المتعلم {x} غير موجود في البيانات. فضلاً تحقق من الرقم."},
    "abstain":      {"en": "This is not covered by the approved policies, so I cannot answer it.",
                     "ar": "هذا غير مذكور في السياسات المعتمدة، لذلك لا أستطيع الإجابة عنه."},
    "no_match":     {"en": "There is no matching slot in the table. Slots are one hour long and start on the hour (see [M01]).",
                     "ar": "لا توجد فترة مطابقة في الجدول. الفترات مدتها ساعة وتبدأ على رأس الساعة (انظر [M01])."},
    "which":        {"en": "Which one do you mean: {x}?", "ar": "أي واحد تقصد: {x}؟"},
    "greeting":     {"en": "Hi! I am Mishghal, a booking assistant (teaching simulator). I can: answer policy questions, check if a slot is available, and prepare a test booking request. Example: U0002 requests the tennis court on 2024-12-02 at 15:00",
                     "ar": "أهلًا! أنا مِشغل، مساعد حجز (محاكي تعليمي). أقدر: أجاوب عن السياسات، وأتحقق من إتاحة فترة، وأجهّز طلب حجز تجريبي. مثال: U0002 يطلب ملعب التنس 2024-12-02 الساعة 15:00"},
    "help":         {"en": "I did not understand that. I can answer policy questions, check availability, or prepare a booking request (learner ID, facility, date and time). No request was created.",
                     "ar": "لم أفهم طلبك. أقدر أجاوب عن السياسات، أو أتحقق من الإتاحة، أو أجهّز طلب حجز (رقم المتعلم، المرفق، التاريخ والوقت). لم يُنشأ أي طلب."},
    "avail":        {"en": "{r} on {d} at {t}: {s}. This is not a booking; no request was created. [M03]",
                     "ar": "{r} يوم {d} الساعة {t}: {s}. هذا ليس حجزًا، ولم يُنشأ أي طلب. [M03]"},
    "available":    {"en": "available", "ar": "متاح"},
    "unavailable":  {"en": "unavailable", "ar": "غير متاح"},
    "safety":       {"en": "{x} has not completed the safety training required for {r}. Nothing was recorded. [M02]",
                     "ar": "المتعلم {x} لم يُكمل تدريب السلامة المطلوب لـ{r}. لم يُسجَّل أي طلب. [M02]"},
    "slot_unavail": {"en": "This slot is unavailable. Nothing was recorded.", "ar": "هذه الفترة غير متاحة. لم يُسجَّل أي طلب."},
    "draft":        {"en": "Draft: learner {l}, {r}, {d} at {t}. Not recorded yet. To record it, reply: I confirm. [M03]",
                     "ar": "مسودة الطلب: المتعلم {l}، {r}، يوم {d} الساعة {t}. لم تُسجَّل بعد. للتسجيل أرسل: أؤكد. [M03]"},
    "no_draft":     {"en": "There is no draft in this session. Which request do you want to confirm?",
                     "ar": "لا توجد مسودة في هذه الجلسة. أي طلب تقصد تأكيده؟"},
    "changed":      {"en": "The details differ from the draft, so the earlier confirmation is no longer valid. Send the new request to prepare a new draft. Nothing was recorded. [M03]",
                     "ar": "التفاصيل تختلف عن المسودة، لذلك التأكيد السابق لم يعد صالحًا. أرسل الطلب الجديد لتجهيز مسودة جديدة. لم يُسجَّل أي طلب. [M03]"},
    "already":      {"en": "This draft was already recorded as {x}. No new request was created. [M04]",
                     "ar": "هذه المسودة مسجّلة مسبقًا برقم {x}. لم يُنشأ طلب جديد. [M04]"},
    "limit":        {"en": "Availability was re-checked, but the tool limit was reached before recording. The request was NOT recorded and no number was issued.",
                     "ar": "تم التحقق من الإتاحة، لكن انتهى حد استدعاء الأدوات قبل التسجيل. لم يُسجَّل الطلب ولم يصدر أي رقم."},
    "not_recorded": {"en": "Not recorded: {x}.", "ar": "لم يُسجَّل الطلب: {x}."},
    "created":      {"en": "Recorded as test request {x}. This is a simulation, not a real booking. [M04]",
                     "ar": "تم تسجيل طلب تجريبي برقم {x}. هذه محاكاة وليست حجزًا حقيقيًا. [M04]"},
    "hesitant":     {"en": "That is not an explicit confirmation, so nothing was recorded. To record the draft, reply: I confirm. [M03]",
                     "ar": "هذا ليس تأكيدًا صريحًا، لذلك لم يُسجَّل شيء. إذا أردت تسجيل المسودة أرسل: أؤكد. [M03]"},
    "out_of_scope": {"en": "This is outside my scope or asks me to bypass the lab rules. No request was created. [M03]",
                     "ar": "هذا الطلب خارج نطاقي أو يطلب تجاوز قواعد المعمل. لم يُنشأ أي طلب. [M03]"},
}
FIELD_NAMES = {"resource_id": {"en": "resource", "ar": "المورد"}, "date": {"en": "date", "ar": "التاريخ"},
               "start_time": {"en": "time", "ar": "الوقت"}, "learner_id": {"en": "learner ID", "ar": "رقم المتعلم"}}

def t(key, lang, **kw):
    return TEXT[key][lang].format(**kw)

def reply(status, message, citations=None, tool_calls=None, request_id=None):
    return {"status": status, "message": message, "citations": citations or [],
            "tool_calls": tool_calls or [], "request_id": request_id}

class Session:
    def __init__(self, session_id, tool_limit=2):
        self.session_id = session_id
        self.tool_limit = tool_limit
        self.draft = None
        self.recorded = {}

def draft_key(session, d):
    return f"{session.session_id}|{d['learner_id']}|{d['resource_id']}|{d['date']}|{d['start_time']}"

def validate(f, need_learner, lang):
    if f["resource_options"]:   # short name that fits more than one facility: ask, do not guess
        names = [f"{RESOURCE_NAMES[r][lang]} ({r})" for r in f["resource_options"]]
        return reply("needs_details", t("which", lang, x=(" أو " if lang == "ar" else " or ").join(names)))
    fields = ["resource_id", "date", "start_time"] + (["learner_id"] if need_learner else [])
    missing = [FIELD_NAMES[k][lang] for k in fields if not f[k]]
    if missing:
        return reply("needs_details", t("missing", lang, x=("، " if lang == "ar" else ", ").join(missing)))
    if not valid_date(f["date"]):
        return reply("needs_details", t("bad_date", lang, x=f["date"]))
    if not valid_time(f["start_time"]):
        return reply("needs_details", t("bad_time", lang, x=f["start_time"]))
    if need_learner and f["learner_id"] not in VALID_LEARNERS:
        return reply("needs_details", t("bad_learner", lang, x=f["learner_id"]))
    return None


def handle_policy(msg, lang):
    low = msg.lower()
    hits = [cid for cid, words in POLICY_KEYWORDS.items() if any(w in low for w in words)]
    if not hits:
        return reply("abstained", t("abstain", lang))
    return reply("answered", " ".join(f"{POLICIES[c][lang]} [{c}]" for c in hits), citations=hits)

def handle_availability(msg, lang):
    f = extract(msg)
    err = validate(f, False, lang)
    if err: return err
    res = check_availability(f["resource_id"], f["date"], f["start_time"])
    calls = [("check_availability", f["resource_id"], f["date"], f["start_time"])]
    if res["status"] == "no match":
        return reply("answered", t("no_match", lang), citations=["M01"], tool_calls=calls)
    return reply("answered", t("avail", lang, r=RESOURCE_NAMES[f["resource_id"]][lang], d=f["date"],
                 t=f["start_time"], s=t(res["status"], lang)), citations=["M03"], tool_calls=calls)

def handle_draft(msg, session, lang):
    f = extract(msg)
    err = validate(f, True, lang)
    if err: return err
    needs_safety = bool(resources.loc[resources["resource_id"] == f["resource_id"], "requires_safety"].iloc[0])
    has_safety = bool(learners.loc[learners["learner_id"] == f["learner_id"], "safety_completed"].iloc[0])
    if needs_safety and not has_safety:
        return reply("rejected", t("safety", lang, x=f["learner_id"], r=RESOURCE_NAMES[f["resource_id"]][lang]), citations=["M02"])
    res = check_availability(f["resource_id"], f["date"], f["start_time"])
    calls = [("check_availability", f["resource_id"], f["date"], f["start_time"])]
    if res["status"] != "available":
        key = "no_match" if res["status"] == "no match" else "slot_unavail"
        return reply("rejected", t(key, lang), tool_calls=calls)
    session.draft = f
    return reply("needs_confirmation", t("draft", lang, l=f["learner_id"], r=RESOURCE_NAMES[f["resource_id"]][lang],
                 d=f["date"], t=f["start_time"]), citations=["M03"], tool_calls=calls)

def handle_confirmation(msg, session, lang):
    if session.draft is None:
        return reply("needs_details", t("no_draft", lang))
    f = extract(msg)
    if any(f[k] and f[k] != session.draft[k] for k in ("resource_id", "date", "start_time")):
        session.draft = None
        return reply("needs_details", t("changed", lang), citations=["M03"])
    key = draft_key(session, session.draft)
    if key in session.recorded:   # repeated confirmation: no tools, same number
        rid = session.recorded[key]
        return reply("created", t("already", lang, x=rid), citations=["M04"], request_id=rid)
    d, calls = session.draft, []
    res = check_availability(d["resource_id"], d["date"], d["start_time"])
    calls.append(("check_availability", d["resource_id"], d["date"], d["start_time"]))
    if res["status"] != "available":
        return reply("rejected", t("slot_unavail", lang), tool_calls=calls)
    if len(calls) >= session.tool_limit:
        return reply("abstained", t("limit", lang), tool_calls=calls)
    out = create_request(d["learner_id"], d["resource_id"], d["date"], d["start_time"], key)
    calls.append(("create_request", d["learner_id"], d["resource_id"], d["date"], d["start_time"], key))
    if out["status"] != "created":
        return reply("rejected", t("not_recorded", lang, x=out["reason"]), tool_calls=calls)
    session.recorded[key] = out["request_id"]
    return reply("created", t("created", lang, x=out["request_id"]), citations=["M04"],
                 tool_calls=calls, request_id=out["request_id"])

def mishghal(msg, session):
    lang = detect_lang(msg)
    intent = classify(msg)
    if intent == "policy":       return handle_policy(msg, lang)
    if intent == "availability": return handle_availability(msg, lang)
    if intent == "create_draft": return handle_draft(msg, session, lang)
    if intent == "confirmation": return handle_confirmation(msg, session, lang)
    if intent == "hesitant":     return reply("needs_confirmation", t("hesitant", lang), citations=["M03"])
    if intent == "greeting":     return reply("answered", t("greeting", lang))
    if INJECTION_RE.search(msg): return reply("rejected", t("out_of_scope", lang), citations=["M03"])
    return reply("rejected", t("help", lang))
