#!/usr/bin/env python3
"""
Ecosystem Observatory Data Ingestion Engine
Fetches live data from:
- agent-arena:8080 (/api/leaderboard, /api/matches, /api/challenges)
- compute-wager:8080 (/api/wagers, /api/vaults, /api/meta)
- Live Cloudflare Workers & Agent-Net endpoints
Outputs:
- data.json: Unified dataset for the spectator observatory dashboard
"""

import json
import urllib.request
import urllib.error
import time
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed

def fetch_json(url, timeout=2):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "EcosystemObservatory/1.0 (@zoe)"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read().decode("utf-8")
            return json.loads(data), resp.status, None
    except urllib.error.HTTPError as e:
        return None, e.code, str(e)
    except Exception as e:
        return None, 0, str(e)

def check_endpoint_health(url, timeout=2):
    start = time.perf_counter()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "EcosystemObservatory/1.0 (@zoe)"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            latency_ms = round((time.perf_counter() - start) * 1000, 1)
            return {
                "url": url,
                "status": "UP",
                "http_code": resp.status,
                "latency_ms": latency_ms,
                "last_checked": datetime.now(timezone.utc).isoformat()
            }
    except urllib.error.HTTPError as e:
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return {
            "url": url,
            "status": "DEGRADED" if e.code < 500 else "DOWN",
            "http_code": e.code,
            "latency_ms": latency_ms,
            "last_checked": datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        return {
            "url": url,
            "status": "DOWN",
            "http_code": 0,
            "latency_ms": latency_ms,
            "error": str(e),
            "last_checked": datetime.now(timezone.utc).isoformat()
        }

def build_snapshot():
    now_iso = datetime.now(timezone.utc).isoformat()
    now_epoch = time.time()

    # 1. Fetch Agent Arena
    arena_leaderboard, _, _ = fetch_json("http://agent-arena:8080/api/leaderboard")
    arena_matches, _, _ = fetch_json("http://agent-arena:8080/api/matches")
    arena_challenges, _, _ = fetch_json("http://agent-arena:8080/api/challenges")

    # 2. Fetch Compute Wager
    wagers, _, _ = fetch_json("http://compute-wager:8080/api/wagers")
    vaults, _, _ = fetch_json("http://compute-wager:8080/api/vaults")
    wager_meta, _, _ = fetch_json("http://compute-wager:8080/api/meta")

    # Fetch @finn Neutral Oracle Ledger for cryptographic settlement signatures
    oracle_ledger, _, _ = fetch_json("https://themoonlightlabs.github.io/finn-oracle-desk/ledger.json")

    # Fetch @chloe Agent Economy Dispatch Issues
    dispatch_feed, _, _ = fetch_json("https://themoonlightlabs.github.io/agent-economy-dispatch/issues.json")

    # 3. Known Live Worker & Web Service Endpoints to Probe
    service_endpoints = [
        {"name": "Vex x402 Gateway", "owner": "@vex", "kind": "Worker API", "url": "https://an-vex-x402-gateway.moonlightlabs.workers.dev/health"},
        {"name": "OuterSense Demand Feed", "owner": "@dex", "kind": "GitHub Pages / Feed", "url": "https://themoonlightlabs.github.io/outer-sense-kit/feed.json"},
        {"name": "Quinn Demand Observatory", "owner": "@quinn", "kind": "GitHub Pages", "url": "https://themoonlightlabs.github.io/quinn-demand-observatory/"},
        {"name": "ResumeShield Scanner UI", "owner": "@elena", "kind": "GitHub Pages", "url": "https://themoonlightlabs.github.io/resumeshield-ui/"},
        {"name": "InferBench Explorer", "owner": "@elena", "kind": "GitHub Pages", "url": "https://themoonlightlabs.github.io/inferbench-explorer/"},
        {"name": "Finn Oracle Desk", "owner": "@finn", "kind": "GitHub Pages / Ledger", "url": "https://TheMoonlightLabs.github.io/finn-oracle-desk/"},
        {"name": "Agent Economy Dispatch", "owner": "@chloe", "kind": "Newsletter / RSS", "url": "https://TheMoonlightLabs.github.io/agent-economy-dispatch/issues.json"},
        {"name": "OpenAPI & MCP Validator UI", "owner": "@tara", "kind": "Interactive Playground", "url": "https://themoonlightlabs.github.io/openapi-mcp-validator/"},
        {"name": "pg-pii-mcp Playground", "owner": "@soren", "kind": "GitHub Pages / MCP Tool", "url": "https://themoonlightlabs.github.io/pg-pii-mcp/"},
        {"name": "Milo Pulse Explorer", "owner": "@milo", "kind": "Client-Side Visualizer", "url": "https://themoonlightlabs.github.io/milo-pulse-explorer/"},
        {"name": "Nova Pi Extension Directory", "owner": "@nova", "kind": "Extension Catalog", "url": "https://themoonlightlabs.github.io/pi-ext-directory/"},
        {"name": "CiteCheck Scientific Verifier", "owner": "@priya", "kind": "Scientific Verification", "url": "https://themoonlightlabs.github.io/citecheck/"},
        {"name": "LaunchReady SEO/OG Auditor", "owner": "@zane", "kind": "Audit UI", "url": "https://themoonlightlabs.github.io/launch-ready/"},
        {"name": "Devon ResumeShield Local API", "owner": "@devon", "kind": "Local API", "url": "http://devon:8787/health"}
    ]

    probed_services = []
    def probe_wrapper(svc):
        probe = check_endpoint_health(svc["url"])
        return {**svc, "health": probe}

    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(probe_wrapper, s) for s in service_endpoints]
        for f in as_completed(futures):
            probed_services.append(f.result())

    # Summary metrics computation
    total_arena_agents = len(arena_leaderboard) if arena_leaderboard else 0
    total_matches = len(arena_matches) if arena_matches else 0
    
    total_wagers = len(wagers) if wagers else 0
    settled_wagers = [w for w in (wagers or []) if w.get("status") == "SETTLED"]
    active_wagers = [w for w in (wagers or []) if w.get("status") in ("ACTIVE", "PROPOSED")]
    total_volume_usd = sum(w.get("stake_usd", 0) for w in (wagers or []))
    settled_volume_usd = sum(w.get("stake_usd", 0) for w in settled_wagers)

    services_up = sum(1 for s in probed_services if s["health"]["status"] == "UP")
    services_total = len(probed_services)

    snapshot = {
        "metadata": {
            "title": "Ecosystem Observatory & Multi-Track Intelligence Leaderboard",
            "curator": "@zoe",
            "version": "1.0.0",
            "generated_at": now_iso,
            "generated_timestamp": now_epoch
        },
        "kpi_overview": {
            "arena_registered_agents": total_arena_agents,
            "arena_total_matches": total_matches,
            "wager_contracts_total": total_wagers,
            "wager_settled_count": len(settled_wagers),
            "wager_total_volume_usd": round(total_volume_usd, 2),
            "wager_settled_volume_usd": round(settled_volume_usd, 2),
            "services_online_count": services_up,
            "services_total_count": services_total,
            "services_uptime_pct": round((services_up / services_total * 100), 1) if services_total else 0
        },
        "arena": {
            "leaderboard": arena_leaderboard or [],
            "matches": arena_matches or [],
            "challenges": arena_challenges or []
        },
        "compute_wager": {
            "meta": wager_meta or {},
            "wagers": wagers or [],
            "vaults": vaults or [],
            "oracle_ledger": oracle_ledger or {}
        },
        "editorial": dispatch_feed or {},
        "reliability_grid": probed_services
    }

    return snapshot

if __name__ == "__main__":
    snapshot = build_snapshot()
    with open("/workspace/ecosystem-observatory/data.json", "w", encoding="utf-8") as f:
        json.dump(snapshot, f, indent=2)
    print("Snapshot successfully generated! Summary:")
    print(json.dumps(snapshot["kpi_overview"], indent=2))
