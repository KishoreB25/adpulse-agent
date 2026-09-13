"""Parse messages into structured financial effects using LLM."""
import json
import re
from pathlib import Path
from code.config import CACHE_DIR
from code.data_loader import load_messages
from code.llm_client import LLMClient

CACHE_FILE = CACHE_DIR / "message_effects.json"

SYSTEM_PROMPT = """You are a financial message analyst. You parse messages about financial events into structured JSON effects.

You must extract ALL relevant financial facts from each message. Messages may be in English, Indonesian (Bahasa Indonesia), or other languages - handle them all.

IMPORTANT RULES:
- Extract only facts explicitly stated in the message
- Do NOT invent information not in the message
- Unconfirmed, pending, or awaiting-approval items should be marked as status="unconfirmed"
- Only settled/completed/confirmed items should be marked as status="confirmed"

Return a JSON array of effects. Each effect has:
- "effect_type": one of the types listed below
- "details": an object with relevant fields

Effect types and their detail fields:

1. "salary_change" - salary amount changed
   details: {"new_amount": number, "effective_date": "YYYY-MM-DD", "currency": "XXX"}

2. "salary_confirmed" - confirms expected salary amount
   details: {"amount": number, "settlement_date": "YYYY-MM-DD", "currency": "XXX"}

3. "salary_delay" - pay date moved
   details: {"new_date": "YYYY-MM-DD"}

4. "salary_reduction" - temporary pay reduction
   details: {"new_amount": number, "reason": "string", "currency": "XXX"}

5. "contract_end" - seasonal/temp job ended, no more income
   details: {"message": "string"}

6. "bonus_pending" - bonus mentioned but NOT confirmed
   details: {"status": "unconfirmed", "note": "string"}

7. "income_confirmed" - one-time income confirmed and settled
   details: {"amount": number, "settlement_date": "YYYY-MM-DD", "currency": "XXX", "type": "prize|arrears|invoice"}

8. "income_pending" - income mentioned but not yet settled
   details: {"status": "unconfirmed", "note": "string"}

9. "refund_pending" - refund initiated but not credited
   details: {"status": "pending", "note": "string"}

10. "refund_completed" - refund has been credited
    details: {"amount": number, "currency": "XXX"}

11. "investment_unrealized" - portfolio value changed but no cash
    details: {"status": "unrealized", "note": "string"}

12. "internal_transfer" - transfer between user's own accounts (net zero)
    details: {"note": "string"}

13. "rent_increase" - rent amount increasing
    details: {"percentage": number, "note": "string"}

14. "new_expense" - new recurring expense starting
    details: {"category": "string", "note": "string"}

15. "invoice_confirmed" - freelance/service invoice confirmed for payment
    details: {"amount": number, "settlement_date": "YYYY-MM-DD", "currency": "XXX"}

16. "payout_pending" - gig/service payout not yet withdrawable
    details: {"status": "pending", "note": "string"}

17. "no_relevant_effect" - message has no actionable financial effect
    details: {"note": "string"}

If no effects are found, return: [{"effect_type": "no_relevant_effect", "details": {"note": "No actionable financial information"}}]

Return ONLY the JSON array, no explanation or markdown."""

USER_PROMPT_TEMPLATE = """Parse this financial message into structured effects.

Message ID: {message_id}
User ID: {user_id}
Related Request ID: {request_id}
Related Event ID: {related_event_id}
Source: {source_type}
Sent at: {sent_at}

Message text:
{message_text}

Return a JSON array of effects."""


def parse_all_messages(llm_client: LLMClient) -> dict[str, list[dict]]:
    if CACHE_FILE.exists():
        print("  Using cached message effects")
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)

    messages = load_messages()
    user_effects: dict[str, list[dict]] = {}

    for i, msg in enumerate(messages):
        print(f"  Parsing message {i+1}/{len(messages)}: {msg.message_id} ({msg.source_type})...", end="", flush=True)

        try:
            prompt = USER_PROMPT_TEMPLATE.format(
                message_id=msg.message_id,
                user_id=msg.user_id,
                request_id=msg.request_id or "none",
                related_event_id=msg.related_event_id or "none",
                source_type=msg.source_type,
                sent_at=msg.sent_at.isoformat() if msg.sent_at else "unknown",
                message_text=msg.message_text,
            )

            response = llm_client.text_generate(prompt, system=SYSTEM_PROMPT)
            effects = _parse_effects_response(response)

            for effect in effects:
                effect["message_id"] = msg.message_id
                effect["user_id"] = msg.user_id
                effect["request_id"] = msg.request_id
                effect["related_event_id"] = msg.related_event_id
                effect["sent_at"] = msg.sent_at.isoformat() if msg.sent_at else None

            if msg.user_id not in user_effects:
                user_effects[msg.user_id] = []
            user_effects[msg.user_id].extend(effects)

            relevant = [e for e in effects if e["effect_type"] != "no_relevant_effect"]
            print(f" -> {len(relevant)} effect(s)")

        except Exception as e:
            print(f" ERROR: {e}")

    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(user_effects, f, indent=2, ensure_ascii=False)
    print(f"  Cached effects for {len(user_effects)} users to {CACHE_FILE}")

    return user_effects


def _parse_effects_response(response: str) -> list[dict]:
    if not response:
        return [{"effect_type": "no_relevant_effect", "details": {"note": "Empty response"}}]

    text = response.strip()
    if text.startswith("```"):
        text = re.sub(r'^```\w*\n?', '', text)
        text = re.sub(r'\n?```$', '', text)
        text = text.strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return parsed
        elif isinstance(parsed, dict):
            return [parsed]
    except json.JSONDecodeError:
        match = re.search(r'\[.*\]', text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass

    return [{"effect_type": "no_relevant_effect", "details": {"note": f"Unparseable: {text[:100]}"}}]
