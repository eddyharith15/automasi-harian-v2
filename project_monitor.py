"""Read-only project checks. Never print credentials or private results in CI."""
import json
import os
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from html import escape

def github(path, token):
    url = "https://api.github.com" + path
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "User-Agent": "DailyProjectMonitor",
        "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=12) as response:
        return json.load(response)

def workflow_status(repo, token):
    base = "/repos/" + urllib.parse.quote(repo, safe="/") + "/actions"
    try:
        data = github(base + "/workflows?per_page=100", token)
        active = [w for w in data["workflows"] if w.get("state") == "active"]
        if not active:
            return "⚪ Tiada workflow aktif"
        results = []
        for workflow in active[:10]:
            runs = github(base + f"/workflows/{int(workflow['id'])}/runs?status=completed&per_page=1", token)["workflow_runs"]
            if not runs:
                results.append("unknown")
            else:
                results.append(runs[0].get("conclusion") or "unknown")
        failures = sum(x in ("failure", "timed_out", "action_required", "startup_failure") for x in results)
        if failures:
            return f"🔴 {failures} workflow gagal"
        if any(x != "success" for x in results) or len(active) > 10:
            return "🟡 Semak workflow"
        return f"🟢 {len(results)} workflow lulus"
    except (OSError, ValueError, KeyError, TypeError):
        return "⚪ Status tidak dapat disemak"

def check_health(label, url):
    try:
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            return f"⚪ {escape(label)}: URL tidak sah"
        req = urllib.request.Request(url, headers={"User-Agent":"DailyProjectMonitor"})
        with urllib.request.urlopen(req, timeout=25) as response:
            ok = 200 <= response.status < 300
        return f"{'🟢' if ok else '🔴'} {escape(label)}: {'Respons OK' if ok else 'Respons bermasalah'}"
    except (OSError, ValueError):
        return f"🟡 {escape(label)}: Tiada respons (mungkin cold start)"

def project_lines():
    lines = ["📊 <b>PROJECT MONITOR</b>"]
    repo = os.getenv("GITHUB_REPOSITORY", "").strip()
    monitor_token = os.getenv("PROJECT_MONITOR_TOKEN", "").strip()
    token = monitor_token or os.getenv("GITHUB_TOKEN", "").strip()
    repos = [repo] if repo else []
    if monitor_token:
        try:
            owner = repo.split("/")[0].lower()
            owned = github("/user/repos?affiliation=owner&per_page=100&sort=updated", monitor_token)
            repos = [r["full_name"] for r in owned if not r.get("archived") and
                     r["full_name"].split("/")[0].lower() == owner][:15]
        except (OSError, ValueError, KeyError, TypeError):
            lines.append("⚠️ Senarai repo tidak dapat disemak.")
    if token and repos:
        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(lambda r: workflow_status(r, token), repos))
        lines.append("<b>GitHub Actions · run terakhir siap</b>")
        for r, result in zip(repos, results):
            lines.append(f"• {escape(r.split('/')[-1])}: {result}")
    else:
        lines.append("⚪ Status GitHub belum tersedia.")
    if not monitor_token:
        lines.append("🔒 Repo lain: akses bacaan belum disambungkan.")
    try:
        health = json.loads(os.getenv("PROJECT_HEALTH_CHECKS", "{}"))
        if isinstance(health, dict):
            checks = [(str(k)[:80], v) for k, v in health.items() if isinstance(v, str)][:10]
            if checks:
                lines.append("<b>Hosting · semakan HTTP</b>")
                with ThreadPoolExecutor(max_workers=5) as pool:
                    lines.extend(pool.map(lambda item: check_health(*item), checks))
    except (ValueError, TypeError):
        lines.append("⚠️ Konfigurasi health check tidak sah.")
    return lines
