# Pehla Kadam Support Automation

Offline Python 3.10+ draft generator; no third-party packages, paid APIs or credentials.

## Run

```bash
python support.py input.csv output.csv
python -m unittest -v
```

Use another CSV with `message_id`, `received_at`, `message` to reuse the pipeline. Original columns, order and duplicate texts are preserved. Output adds intent, candidate intents, language, resolution status, review flag/reason, reply, validation flag and duplicate-text flag. Unknown or unresolved conflicting intents are left blank rather than inventing a ninth label.

## Approach

Unicode normalization, contextual phrase patterns, limited negation checks, unsubscribe priority, conflict resolution and English/Hinglish templates. Pending payments use the closest allowed payment label without promising reversal. Access problems with deduction remain access issues until payment status is clarified. Refund conditions are evaluated using explicit customer-reported information only. Policy rules and templates are in `support.py`; update them if `reply_policy.txt` changes (the policy file is a reference, not dynamically interpreted).

## Results

200 records processed: 98 ready drafts, 62 clarification required, 40 manual review. All 200 pass implemented structural checks. Eleven unittest methods pass, including 15 pilot intent assertions, refund boundaries, pending payments, unsubscribe priority, preservation and missing data. These are regression checks, not independent accuracy measurement or proof of universal policy compliance.

`needs_review` is true for both clarification and manual review. Ready means draft-ready, not sent or verified. Unsubscribe confirmations must only be sent after actual unsubscription; this tool does not perform account actions. No payment, refund or certificate status is independently verified. Pattern-based NLP can miss unseen wording; review unfamiliar inputs. No approved login/access troubleshooting is supplied, so drafts ask for details. No personal data is sent externally.

## QA review
Reviewed all 200 rows by normalized message family and reply. Refined clarification questions to avoid asking for already supplied details; added regression coverage for negation, unsubscribe variants, name corrections and combined pricing questions. Retained existing intent and review statuses where justified.
