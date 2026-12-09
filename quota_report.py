"""One read-only quota lookup; API provider credentials stay on StudentBot."""
from datetime import datetime, timedelta, timezone
import json
import os
from urllib.request import Request, build_opener, HTTPRedirectHandler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def get_status():
    secret = os.getenv("AI_QUOTA_READER_SECRET", "").strip()
    if not secret:
        return {}
    request = Request("https://student-bot-nine.vercel.app/api/ai_quota",
                      headers={"Authorization": "Bearer " + secret})
    try:
        with build_opener(NoRedirect).open(request, timeout=10) as response:
            result = json.loads(response.read(8192))
        return result if isinstance(result, dict) else {}
    except (OSError, ValueError):
        return {}


def numbers(d):
    if not isinstance(d, dict):
        return None
    left, total = d.get("remaining"), d.get("limit")
    if type(left) is int and type(total) is int and 0 <= left <= total:
        return f"{left:,}/{total:,}"
    return None


def quota_lines():
    data = get_status()
    direct = numbers(data.get("openrouter"))
    snapshot = data.get("groq")
    groq = numbers(snapshot)
    stamp = None
    if groq:
        try:
            now = datetime.now(timezone.utc)
            observed = datetime.fromisoformat(snapshot["observed_at"])
            if timedelta(0) <= now - observed <= timedelta(hours=26):
                stamp = observed.astimezone(timezone(timedelta(hours=8))).strftime("%d/%m %H:%M MYT")
        except (KeyError, ValueError, TypeError):
            pass
    lines = ["🤖 <b>KUOTA AI</b>"]
    if direct:
        lines.append(f"• OpenRouter · StudentBot: <b>{direct}</b> request free berbaki (bacaan semasa).")
    else:
        lines.append("• OpenRouter · StudentBot: baki request free tak dapat disahkan.")
    if stamp:
        lines.append(f"• Groq · StudentBot HQ: <b>{groq}</b> request berbaki pada {stamp} (bacaan terakhir, bukan live).")
    else:
        lines.append("• Groq · StudentBot HQ: belum ada bacaan terkini daripada post HQ.")
    lines.extend(("", "<b>Alternatif API dengan kuota percuma</b>",
      '• <a href="https://ai.google.dev/gemini-api/docs/pricing">Google Gemini API</a>: model terpilih; had ikut model dan projek.',
      '• <a href="https://developers.cloudflare.com/workers-ai/platform/pricing/">Cloudflare Workers AI</a>: 10,000 Neurons sehari; penggunaan ikut model, bukan bilangan request.',
      "<i>Pilihan sahaja. Tiada provider baharu dipasang.</i>"))
    return lines
