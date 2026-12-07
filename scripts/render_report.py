#!/usr/bin/env python3
"""Render scalability-report.md and .html from findings.json.

Usage: python render_report.py <review-dir>
Reads in <review-dir>: findings.json (required), params.json, capacity.json,
inventory.json, infra-plan.json (greenfield hosting plan), notes.md (optional coverage notes). Stdlib only.
"""
import html
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "..", "assets", "report-template.html")
BUCKET_TITLES = {"fix_now": "Fix now", "plan_next": "Plan next", "watch": "Watch and measure"}
URG = {"now": 0, "before_3x": 1, "before_target": 2}
CONF = {"high": 0, "medium": 1, "low": 2}
PREFIX_LAYER = {"APP": "app", "DATA": "data", "INFRA": "infra", "RES": "resilience", "OBS": "observability", "FE": "frontend"}
DIAGRAM_NODES = [  # (label, layers)
    ("Client and CDN", ["frontend"]),
    ("Load balancer and scaling", ["infra"]),
    ("App servers", ["app", "resilience"]),
    ("Database and cache", ["data"]),
    ("Monitoring", ["observability"]),
]
SEV_FILL = {0: "#e9ecef", 1: "#e9ecef", 2: "#cfe2ff", 3: "#ffc107", 4: "#fd7e14", 5: "#dc3545"}


def load(d, name, default=None):
    p = os.path.join(d, name)
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def bucket(f):
    if f.get("bucket") in BUCKET_TITLES:
        return f["bucket"]
    if f["confidence"] == "low" or f["impact"] <= 2:
        return "watch"
    if f["urgency"] == "now" or (f["impact"] >= 4 and f["effort"] <= 2):
        return "fix_now"
    return "plan_next"


BUCKET_ORDER = {"fix_now": 0, "plan_next": 1, "watch": 2}


def score(f):
    """Bucket first (so watch items never outrank real fixes), then impact/effort, urgency, confidence."""
    return (BUCKET_ORDER[bucket(f)], -(f["impact"] / max(f["effort"], 1)), URG.get(f["urgency"], 2), CONF.get(f["confidence"], 2))


def e(x):
    return html.escape(str(x))


def evidence_text(f):
    return "; ".join(f"{v['file']}:{v['lines']}" + (f" ({v['note']})" if v.get("note") else "") for v in f["evidence"])


def md(findings, params, cap, notes, plan=None):
    out = ["# Scalability review", ""]
    if cap:
        t, i = cap["targets"], cap["inputs"]
        out += ["## Targets", "",
                f"- Target RPS: **{t['target_rps']}** (peak {i['peak_rps']} x {i['growth_multiplier']} growth, {int(i['headroom']*100)}% headroom{' (default, confirm with the user)' if i.get('headroom_source') == 'default' else ''})",
                f"- Requests in flight: {t['requests_in_flight']}",
                f"- Instances needed: {t['instances_needed']}" + (" (unverified, measure per-instance RPS)" if "instances_needed" in cap.get("unverified", []) else ""),
                *([f"- Today: {cap['current']['instances']} instance(s), gap to target {cap['current']['instances_gap']:+d}"
                   + ("" if cap["current"]["verified"] else " (unverified, measure per-instance RPS)")] if cap.get("current") else []),
                f"- DB connections: {t['db_connections']}" + (" (unverified)" if "db_connections" in cap.get("unverified", []) else ""),
                f"- Rows at horizon: {t['rows_at_horizon']}", ""]
        for n in cap.get("notes", []):
            out.append(f"- Note: {n}")
        shown = [(k, v) for k, v in cap.get("flags", {}).items() if v["status"] != "not_needed"]
        if shown:
            out += ["", "Capacity flags (advisory rules of thumb):", ""]
            out += [f"- {k}: {v['status']}. {v['reason']}" for k, v in shown]
        out.append("")
    ranked = sorted(findings, key=score)
    out += ["## Top findings", ""]
    for f in ranked[:5]:
        out.append(f"{f['id']}. **{f['title']}** (impact {f['impact']}, effort {f['effort']}): {f['recommendation']}")
    out.append("")
    for key, title in BUCKET_TITLES.items():
        items = [f for f in ranked if bucket(f) == key]
        out += [f"## {title}", ""]
        if not items:
            out += ["None.", ""]
        for f in items:
            out += [f"### {f['id']}: {f['title']}", "",
                    f"- Layer: {f['layer']} | Impact {f['impact']} | Effort {f['effort']} | Urgency {f['urgency']} | Confidence {f['confidence']}",
                    f"- Evidence: {evidence_text(f)}",
                    f"- Why it matters: {f['why_it_matters']}"]
            if f.get("breaks_at"):
                out.append(f"- Breaks at: {f['breaks_at']}")
            out += [f"- Recommendation: {f['recommendation']}"]
            if f.get("patch"):
                out.append(f"- Suggested patch: `{f['patch']}` (not applied)")
            out += [f"- Verify: {f['verify']}", ""]
    if plan:
        out += [plan_md(plan)]
    out += ["## Load-test plan", "",
            "1. Pick the 3-5 busiest or riskiest endpoints.",
            "2. Ramp to today's peak, then to the target RPS; hold 10+ minutes.",
            "3. Record p50/p95/p99, error rate, CPU, memory, DB connections, queue depth.",
            "4. Stress past target to find what breaks first.",
            "5. Put the measured per-instance RPS in params.json and re-run capacity.py.", ""]
    out += ["## Coverage and caveats", "", notes or "Coverage notes not provided. List what was read and skipped.",
            "", "Thresholds and capacity figures are rules of thumb, not measurements.", ""]
    return "\n".join(out)


STATUS_LABEL = {"include": "include", "consider": "consider", "not_yet": "not yet"}


def option_text(choice):
    """One cell for a provider: the primary pick, or the closest option with a warning when nothing fits."""
    if choice["primary"]:
        p = choice["primary"]
        return f"{p['service']} (ops {p['ops']})"
    c = choice.get("closest")
    return f"nothing fits your operations capacity; closest: {c['service']} (ops {c['ops']})" if c else "none listed"


def plan_md(plan):
    i = plan["inputs"]
    out = ["## Hosting plan (new app, no hosting yet)", "",
           f"Operations capacity: **{i['ops_capacity']}** ({i['ops_capacity_source']}). Vendor preference: {i['vendor_preference'] or 'none'}. "
           f"Region: {i['region'] or 'not given'}. Compliance: {i['compliance'] or 'not given'}.", "",
           "### Stages", "", "| Stage | Growth | Target RPS | Instances | DB connections | Move up when |", "| --- | --- | --- | --- | --- | --- |"]
    for s in plan["stages"]:
        out.append(f"| {s['name']} | x{s['growth_multiplier']:g} | {s['target_rps']} | {s['instances']}{'' if s['verified'] else ' (unverified)'} | "
                   f"{s['db_connections']}{'' if s['verified'] else ' (unverified)'} | {s['move_up_when']} |")
    out += ["", "### Components by stage", ""]
    for s in plan["stages"]:
        out.append(f"**{s['name']}:** " + "; ".join(f"{c['component'].replace('_', ' ')} {STATUS_LABEL[c['status']]}" for c in s["components"]))
        out.append("")
    out += ["### Options by provider (no prices; check cost drivers against current pricing)", "",
            "| Component | Azure | AWS | Self-hosted |", "| --- | --- | --- | --- |"]
    for comp in plan["components"].values():
        out.append(f"| {comp['label']} | " + " | ".join(option_text(comp["clouds"][c]) for c in ("azure", "aws", "selfhosted")) + " |")
    out.append("")
    for comp in plan["components"].values():
        for cloud, choice in comp["clouds"].items():
            p = choice["primary"] or choice.get("closest")
            if p:
                also = f" Also: {', '.join(o['service'] for o in choice['also'])}." if choice["also"] else ""
                avoid = f" Avoid at your capacity: {'; '.join(a['service'] + ' (' + a['why'] + ')' for a in choice['avoid'])}." if choice["avoid"] else ""
                out.append(f"- {comp['label']}, {plan['providers'][cloud]['label']}: {p['notes']} Cost drivers: {', '.join(p['cost_drivers'])}.{also}{avoid}")
        if comp.get("note"):
            out.append(f"- {comp['label']}: {comp['note']}")
    out += ["", "### Providers at a glance", ""]
    for c, v in plan["providers"].items():
        out.append(f"- **{v['label']}**{' (your preference)' if v['preferred'] else ''}: {v['fit']} Watch: {v['watch']}")
    if plan.get("excluded"):
        out += ["", "### Left out on purpose (retired, retiring or closed to new customers)", ""]
        out += [f"- {x['service']}: {x['why']} (checked {x['checked']})" for x in plan["excluded"]]
    out += ["", "### First-deploy checklist", ""] + [f"- [ ] {x}" for x in plan["checklist"]]
    out += ["", "### Notes", ""] + [f"- {n}" for n in plan["notes"]] + [""]
    return "\n".join(out)


def plan_html(plan):
    rows = "".join(f"<tr><td>{e(s['name'])}</td><td>x{s['growth_multiplier']:g}</td><td>{s['target_rps']}</td><td>{s['instances']}</td>"
                   f"<td>{s['db_connections']}</td><td>{e(s['move_up_when'])}</td></tr>" for s in plan["stages"])
    comp_rows = "".join(f"<tr><td>{e(c['label'])}</td>" + "".join(f"<td>{e(option_text(c['clouds'][k]))}</td>" for k in ("azure", "aws", "selfhosted")) + "</tr>"
                        for c in plan["components"].values())
    prov = "".join(f"<li><strong>{e(v['label'])}</strong>{' (your preference)' if v['preferred'] else ''}: {e(v['fit'])} <em>Watch:</em> {e(v['watch'])}</li>"
                   for v in plan["providers"].values())
    checks = "".join(f"<li>{e(x)}</li>" for x in plan["checklist"])
    left_out = "".join(f"<li>{e(x['service'])}: {e(x['why'])} (checked {e(x['checked'])})</li>" for x in plan.get("excluded", []))
    notes = "".join(f"<li>{e(n)}</li>" for n in plan["notes"])
    return ('<div class="card mb-4"><div class="card-body"><h2 class="h5">Hosting plan (new app, no hosting yet)</h2>'
            f'<p class="small text-muted">Operations capacity: {e(plan["inputs"]["ops_capacity"])} ({e(plan["inputs"]["ops_capacity_source"])}). No prices: check cost drivers against current provider pricing.</p>'
            '<div class="table-responsive"><table class="table table-sm"><thead><tr><th>Stage</th><th>Growth</th><th>Target RPS</th><th>Instances</th><th>DB connections</th><th>Move up when</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>'
            '<div class="table-responsive"><table class="table table-sm"><thead><tr><th>Component</th><th>Azure</th><th>AWS</th><th>Self-hosted</th></tr></thead>'
            f'<tbody>{comp_rows}</tbody></table></div><ul class="small">{prov}</ul>'
            f'<h3 class="h6">Left out on purpose</h3><ul class="small">{left_out}</ul><h3 class="h6">First-deploy checklist</h3><ul class="small">{checks}</ul><h3 class="h6">Notes</h3><ul class="small">{notes}</ul></div></div>')


def diagram(findings):
    sev = {}
    for f in findings:
        sev[f["layer"]] = max(sev.get(f["layer"], 0), f["impact"])
    w, h, gap = 150, 70, 22
    total = len(DIAGRAM_NODES) * w + (len(DIAGRAM_NODES) - 1) * gap + 20
    parts = [f'<svg viewBox="0 0 {total} 120" width="100%" role="img" aria-label="Request path with bottleneck severity">']
    x = 10
    for idx, (label, layers) in enumerate(DIAGRAM_NODES):
        s = max([sev.get(l, 0) for l in layers] or [0])
        count = sum(1 for f in findings if f["layer"] in layers)
        fill = SEV_FILL[s]
        txt = "#fff" if s >= 4 else "#212529"
        parts.append(f'<rect x="{x}" y="20" width="{w}" height="{h}" rx="8" fill="{fill}" stroke="#6c757d"/>')
        parts.append(f'<text x="{x + w/2}" y="52" text-anchor="middle" font-size="13" font-weight="600" fill="{txt}">{e(label)}</text>')
        parts.append(f'<text x="{x + w/2}" y="72" text-anchor="middle" font-size="11" fill="{txt}">{count} finding(s), max impact {s}</text>')
        if idx < len(DIAGRAM_NODES) - 1:
            ax = x + w
            parts.append(f'<line x1="{ax}" y1="55" x2="{ax + gap - 2}" y2="55" stroke="#6c757d" stroke-width="1.5"/>')
        x += w + gap
    parts.append("</svg>")
    return "".join(parts)


def render_html(findings, params, cap, notes, plan=None):
    ranked = sorted(findings, key=score)
    with open(TEMPLATE, encoding="utf-8") as f:
        tpl = f.read()
    tiles = []
    def tile(label, value, extra=""):
        tiles.append(f'<div class="col-6 col-md-3"><div class="card tile"><div class="card-body"><div class="text-muted small">{e(label)}</div><div class="num">{e(value)}</div>{extra}</div></div></div>')
    n_fix = sum(1 for f in findings if bucket(f) == "fix_now")
    tile("Findings", len(findings), f'<div class="small">{n_fix} to fix now</div>')
    if cap:
        t = cap["targets"]
        unv = '<div class="small unverified">unverified</div>'
        tile("Target RPS", t["target_rps"])
        tile("Instances needed", t["instances_needed"], unv if "instances_needed" in cap.get("unverified", []) else "")
        if cap.get("current"):
            tile("Instances today", cap["current"]["instances"], f'<div class="small">gap {cap["current"]["instances_gap"]:+d}</div>')
        tile("Rows at horizon", f'{t["rows_at_horizon"]:,}' if t["rows_at_horizon"] else "unknown")
    buckets = []
    for key, title in BUCKET_TITLES.items():
        items = [f for f in ranked if bucket(f) == key]
        cards = "".join(
            f'<div class="border rounded p-3 mb-2 bg-white"><div class="d-flex justify-content-between"><strong>{e(f["id"])}: {e(f["title"])}</strong>'
            f'<span class="badge sev-{f["impact"]}">impact {f["impact"]}</span></div>'
            f'<div class="small text-muted">{e(f["layer"])} | effort {f["effort"]} | {e(f["urgency"])} | confidence {e(f["confidence"])}</div>'
            f'<div class="small mt-1"><code>{e(evidence_text(f))}</code></div>'
            f'<p class="mb-1 mt-2">{e(f["why_it_matters"])}</p><p class="mb-1"><strong>Fix:</strong> {e(f["recommendation"])}</p>'
            f'<p class="mb-0 small"><strong>Verify:</strong> {e(f["verify"])}</p></div>' for f in items) or '<p class="text-muted">None.</p>'
        buckets.append(f'<div class="card mb-4"><div class="card-body"><h2 class="h5">{title}</h2>{cards}</div></div>')
    rows = "".join(
        f'<tr><td>{e(f["id"])}</td><td>{e(f["title"])}</td><td>{e(f["layer"])}</td><td>{f["impact"]}</td><td>{f["effort"]}</td>'
        f'<td>{e(f["urgency"])}</td><td>{e(f["confidence"])}</td><td>{e(BUCKET_TITLES[bucket(f)])}</td></tr>' for f in ranked)
    table = ('<div class="table-responsive"><table class="table table-sm" id="ftable"><thead><tr><th>ID</th><th>Finding</th><th>Layer</th>'
             '<th>Impact</th><th>Effort</th><th>Urgency</th><th>Confidence</th><th>Bucket</th></tr></thead><tbody>' + rows + '</tbody></table></div>')
    notes_html = f"<pre class='mb-0' style='white-space:pre-wrap'>{e(notes)}</pre>" if notes else "<p>List what was read and skipped.</p>"
    notes_html += "<p class='small text-muted mt-2'>Thresholds and capacity figures are rules of thumb, not measurements.</p>"
    sub = f"Cloud: {params.get('cloud', '?')} | growth x{params.get('growth_multiplier', '?')} over {params.get('horizon_months', '?')} months" if params else ""
    repl = {"TITLE": "Scalability review", "SUBTITLE": e(sub), "TILES": "".join(tiles), "DIAGRAM": diagram(findings),
            "BUCKETS": "".join(buckets), "PLAN": plan_html(plan) if plan else "", "TABLE": table, "NOTES": notes_html}
    for k, v in repl.items():
        tpl = tpl.replace("{{" + k + "}}", v)
    return tpl


def main(d):
    findings = load(d, "findings.json")
    if findings is None:
        sys.exit("findings.json not found in " + d)
    required = ["id", "title", "layer", "evidence", "why_it_matters", "impact", "effort", "urgency", "confidence", "recommendation", "verify"]
    for f in findings:
        missing = [k for k in required if k not in f]
        if missing:
            sys.exit(f"finding {f.get('id', '?')} missing fields: {missing}")
        want = PREFIX_LAYER.get(f["id"].split("-")[0])
        if want and want != f["layer"]:
            sys.exit(f"finding {f['id']} has layer '{f['layer']}' but its prefix means '{want}': rename the id or fix the layer")
        if not f["evidence"]:
            sys.exit(f"finding {f['id']} has no evidence (no evidence, no finding)")
    params, cap, plan = load(d, "params.json", {}), load(d, "capacity.json"), load(d, "infra-plan.json")
    notes_path = os.path.join(d, "notes.md")
    notes = open(notes_path, encoding="utf-8").read() if os.path.exists(notes_path) else ""
    with open(os.path.join(d, "scalability-report.md"), "w", encoding="utf-8") as f:
        f.write(md(findings, params, cap, notes, plan))
    with open(os.path.join(d, "scalability-report.html"), "w", encoding="utf-8") as f:
        f.write(render_html(findings, params, cap, notes, plan))
    print("wrote scalability-report.md and scalability-report.html in", d)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
