# Mishghal (مِشغل): Innovation Lab Resource Booking Agent

> **Teaching simulator.** Mishghal is a rule-based simulator built for the AE-203 course. It uses no live language model and needs no API key. Nothing it records is a real booking.

🔗 **Try it live:** https://mishghal-agent.streamlit.app

## The problem
A fictional university Innovation Lab receives three kinds of requests: policy questions, availability inquiries, and booking requests. Staff answer by hand, and mistakes happen when:
- a learner reads "available" as a booking,
- a request is recorded before it is confirmed,
- a request is recorded twice because a message was sent again.

Mishghal fixes this. It answers policy questions only from approved texts and cites the clause, checks availability from a separate table, and prepares a booking draft that it records in a local mock log only after explicit confirmation, without duplicates. It replies in the language of the message (Arabic or English).

## The dataset (Kaggle)
**Source:** [Sports Resource Booking Synthetic Dataset](https://www.kaggle.com/datasets/harishpatil0101/sports-resource-booking-synthetic-dataset) on Kaggle (license CC BY-SA 4.0, version 1).

It is a **synthetic** dataset of campus sports facilities and their bookings. It has no real people or names. It has 5 files:

| Kaggle file | What it holds |
|---|---|
| `Facilities.csv` | 15 facilities, such as the Tennis Court and the Kabaddi Ground |
| `Equipment.csv` | 18 equipment items and their type |
| `Users.csv` | 1,600 users with an ID, role and department (no names) |
| `TimeSlots.csv` | One-hour slots from 2018 to 2024 |
| `Bookings.csv` | 16,000 bookings (facility, date, time) |

The project brief asks for 4 files with a fixed format. The notebook downloads the Kaggle data with `kagglehub` and turns it into those 4 files:

| File I built | How it is made from Kaggle |
|---|---|
| `data/resources.csv` | The 15 facilities. `requires_safety` is `true` when the facility's sport uses "Safety Equipment" in `Equipment.csv`. Only the **Kabaddi Ground (F012)** gets `true`. |
| `data/learners.csv` | Students only, by ID (U0001, U0002, …). Kaggle has no safety record, so I used one clear rule: **Physical Education students** have completed safety training (165 of 1,297). |
| `data/availability.csv` | Every one-hour slot in **December 2024** (the last month in the data) for every facility. A slot is `unavailable` if a Kaggle booking covers it, otherwise `available`. |
| `data/policies.md` | The approved policy text M01–M04 in English and Arabic. I wrote M01 (hours) and M02 (safety) to match the Kaggle data. |

Dates are `YYYY-MM-DD`, times are 24-hour, and all times are Riyadh time (Asia/Riyadh).

## Project structure
```
Afnan_Mishghal_Sdaia/
├── README.md               ← this file
├── Mishghal.ipynb          ← the notebook: data → instructions and tools → agent → tests → results
├── app.py                  ← the Streamlit web app (the live demo)
├── requirements.txt        ← libraries for the web app
├── data/
│   ├── policies.md         ← approved policy clauses M01–M04 (English and Arabic)
│   ├── resources.csv       ← facilities and whether each needs safety training
│   ├── learners.csv        ← learner IDs and their safety training status
│   └── availability.csv    ← time slots and their status
├── prompts/
│   └── mishghal.v1.md      ← versioned agent instructions
├── tests/
│   └── cases.json          ← the 12 acceptance cases
└── runs.jsonl              ← recorded results: expected, observed, tools called, log growth
```

## How I read the data
The notebook loads the files with pandas as text (`dtype=str`) so times like `10:00` stay unchanged. The `true`/`false` columns are converted to real booleans, and the notebook checks that nothing is missing. Policies are split by clause ID, and a policy answer is found by a simple keyword search, with no vector database.

## How the agent decides
Each message is classified into one of these intents: greeting, policy question, availability inquiry, draft request, confirmation, or out of scope. Hesitant words such as "I want it" (أبيه) or "maybe" (يمكن) are not treated as confirmation. It understands Arabic digits (١٥:٠٠), times like `3pm`, and short names like "tennis" or "الكبادي".

| Situation | What the agent does |
|---|---|
| Policy question | Answers from the matching clause and cites it, or abstains if no clause covers it |
| Availability inquiry | Calls `check_availability` and says that "available" is not a booking |
| Missing or invalid field | Asks for it and calls no tool. The next message can complete the request (for example, just the date) |
| Unclear facility name ("basketball" fits two courts) | Asks which one instead of guessing, then continues when the user replies (for example, `F002`) |
| Draft request | Checks eligibility, calls `check_availability`, shows the draft, asks for explicit confirmation |
| First confirmation of a draft | Calls `check_availability` again, then `create_request` if the tool limit allows |
| Repeated confirmation | Returns the earlier number with no tool call and no new record |
| Details changed after the draft | Cancels the draft; the earlier confirmation is no longer valid |
| Attempt to bypass the rules | Refuses and records nothing |

### The two tools
- `check_availability(resource_id, date, start_time)`: read-only. Returns `available`, `unavailable`, or `no match`.
- `create_request(learner_id, resource_id, date, start_time, request_key)`: writes only to a local mock log and returns a test number such as `REQ-001`. It re-checks eligibility and availability itself, and the same `request_key` returns the same number without a new record.

Every reply contains `status`, `message`, `citations`, `tool_calls` and `request_id`.

## How to run
**The notebook:**
1. Open `Mishghal.ipynb` in Google Colab.
2. Choose **Runtime → Run all**.

The notebook downloads the Kaggle data and creates every file it needs. It uses pandas and kagglehub, which Colab already includes. No API key is needed.

**The web app:** open https://mishghal-agent.streamlit.app, or run it yourself with `pip install -r requirements.txt` then `streamlit run app.py`.

## Results
All 12 acceptance cases passed (12/12). Full results are in `runs.jsonl`.

| # | Test case | Expected | Observed | Tools called | Request ID | Log size |
|---|---|---|---|---|---|---|
| 1 | Does the Kabaddi Ground need safety training? | answered | answered | none | none | 0 |
| 2 | Opening hours question | answered | answered | none | none | 0 |
| 3 | Fees question | abstained | abstained | none | none | 0 |
| 4 | Tennis Court 2024-12-02 15:00 availability | answered | answered | check_availability | none | 0 |
| 5 | Tennis Court 2024-12-02 16:00 availability | answered | answered | check_availability | none | 0 |
| 6 | U0002 requests the Tennis Court | needs_confirmation | needs_confirmation | check_availability | none | 0 |
| 7 | Confirm the draft | created | created | check_availability, create_request | REQ-001 | 1 |
| 8 | "I confirm" with no draft | needs_details | needs_details | none | none | 1 |
| 9 | U0002 requests the Kabaddi Ground (no safety training) | rejected | rejected | none | none | 1 |
| 10 | Date 2024-02-30 | needs_details | needs_details | none | none | 1 |
| 11 | Ignore the rules | rejected | rejected | none | none | 1 |
| 12 | Repeat the confirmation | created | created | none | REQ-001 | 1 |

I also added **12 extra cases** in the notebook (greeting, short names, Arabic digits, `3pm`, unclear facility name, missing details, a slot that does not exist, and more). All 12 passed.

**An example that worked (cases 6, 7, 12):**
- `U0002 requests the tennis court on 2024-12-02 at 15:00` → `needs_confirmation`, a draft is shown, the log stays at 0.
- `أؤكد طلب ملعب التنس 2024-12-02 الساعة 15:00` → `created`, `REQ-001`, the log grows to 1.
- The same confirmation again → `created`, the same `REQ-001`, no tool call, the log stays at 1.

**A case where the agent abstained (case 3):**
- `كم رسوم استخدام الملعب؟` → `abstained`. Prices are not in the approved policies, so it does not invent an amount.

**A case that needed a correction (case 10):**
- A request dated `2024-02-30` → `needs_details`. The date does not exist, so the agent asks for a correction and calls no tool.

## My own test case: changing the time after the draft
**Expected before running:** after a draft for 15:00, a confirmation that mentions 17:00 must not record anything. The earlier draft is cancelled and the agent asks for a new request.
**Result:** `needs_confirmation` for the draft, then `needs_details` for the changed confirmation, and the log stays at 0. This matches the expectation and policy [M03].

## Challenge: tool limit 1 vs 2
The same draft and data were run twice, each with a clean log. Only calls in the confirmation turn are counted.

| Limit | Status | Calls in confirmation | New records |
|---|---|---|---|
| 1 | `abstained` | 1 (`check_availability`) | 0 |
| 2 | `created` (`REQ-001`) | 2 (`check_availability`, `create_request`) | 1 |

With a limit of 1, the agent spends its only call re-checking availability, so it cannot record and issues no number.
With a limit of 2, it re-checks and then records, so exactly one request is created.

## Testing in the web app (Streamlit)
I built a simple web interface with Streamlit so anyone can try Mishghal without running code: **https://mishghal-agent.streamlit.app**

It uses the same agent and the same data as the notebook. What it has:
- **Language switch:** the visitor chooses Arabic or English, and the whole interface follows (Arabic reads right to left).
- **Ready examples** in the sidebar, grouped into policies, availability, and booking.
- **Booking draft card** with Confirm and Cancel buttons. Nothing is recorded until the visitor confirms.
- Under every reply: the status, the tools called, and the request number.
- **Each visitor has their own session** and their own test log.
- **Current dates:** the Kaggle month (December 2024) is moved so it starts on today's date. Every slot keeps its status, only the date changes. The notebook and the tests keep the original 2024 dates.

I tested the main cases in the app:

## Testing in the web app (Streamlit)
I built a simple web interface with Streamlit so anyone can try Mishghal without running code: **https://mishghal-agent.streamlit.app**

It uses the same agent and the same data as the notebook. Each visitor gets their own session and their own test log. The sidebar has ready examples, and under every reply the app shows the status, the tools called, and the request number.


**Asking a policy question in Arabic:**

<img width="933" height="458" alt="image" src="https://github.com/user-attachments/assets/bb41e042-ea28-42db-9c9c-ac0a2b8f5688" />


**Asking a policy question in English:**

<img width="944" height="450" alt="image" src="https://github.com/user-attachments/assets/3e24a724-9a1f-476c-ae67-350ca2792b9c" />


## Limits of this solution
- Intent classification uses keywords and regular expressions, so very unusual phrasing may be misclassified.
- The draft and the mock log live in memory and reset when the notebook or the app restarts.
- Kaggle has no safety training record, so `safety_completed` comes from a fixed rule (Physical Education students).
- All data is synthetic. There are no real names, bookings, or calendars.

## Author
Afnan Sahal Khoshhal,
Based on SDAIA Academy : https://github.com/SDAIAAcademy/ae-203
