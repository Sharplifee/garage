import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import { createClient } from "jsr:@supabase/supabase-js@2";

// Marauder's Map viewer API (Dec 21 2026). Read-only, behind Connor's viewer passcode
// (credentials row labeled "Marauder's Map viewer passcode"). The viewer page sends it as x-map-key.
// POST {action: 'apps'|'overview'|'sessions'|'session'|'pages'|'heat'|'appheat', app?, session?, page?, size?: 'phone'|'desktop', limit?}
const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "POST, OPTIONS", "Access-Control-Allow-Headers": "content-type, x-map-key" };
const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
let pass: string | null = null;
const J = (b: unknown, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { ...cors, "content-type": "application/json" } });
const today = () => new Date().toLocaleDateString("en-US", { timeZone: "America/Denver" });

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
  if (!pass) {
    const { data } = await db.from("master_credentials").select("value").eq("label", "Marauder's Map viewer passcode").eq("is_active", true).limit(1);
    pass = data?.[0]?.value || null;
  }
  if (!pass || req.headers.get("x-map-key") !== pass) return J({ ok: false, error: "wrong passcode" }, 401);
  const p = await req.json().catch(() => ({}));
  const lim = Math.min(Number(p.limit) || 100, 500);

  if (p.action === "apps") {
    const { data, error } = await db.from("marauders_map_sessions").select("app, platform, started_at, last_at, live_now").order("last_at", { ascending: false }).limit(5000);
    if (error) return J({ ok: false, error: error.message }, 500);
    const by: Record<string, any> = {};
    for (const s of data || []) {
      const a = by[s.app] ||= { app: s.app, platform: s.platform, sessions: 0, live: 0, today: 0, last_at: s.last_at };
      a.sessions++; if (s.live_now) a.live++;
      if (new Date(s.started_at).toLocaleDateString("en-US", { timeZone: "America/Denver" }) === today()) a.today++;
    }
    return J({ ok: true, apps: Object.values(by) });
  }

  if (p.action === "overview") {
    // every visit in the last N days (default 30): when it started, how long it ran, and the device, for the Overview tab
    const days = Math.min(Number(p.days) || 30, 365), since = new Date(Date.now() - days * 864e5).toISOString();
    const { data, error } = await db.from("marauders_map_sessions").select("started_at, seconds, active_s, device, os, ua, platform, visitor, area, live_now").eq("app", p.app).gte("started_at", since).order("started_at", { ascending: false }).limit(5000);
    if (error) return J({ ok: false, error: error.message }, 500);
    return J({ ok: true, days, visits: data });
  }

  if (p.action === "sessions") {
    const { data, error } = await db.from("marauders_map_sessions").select("*").eq("app", p.app).order("last_at", { ascending: false }).limit(lim);
    if (error) return J({ ok: false, error: error.message }, 500);
    const ids = (data || []).map((s: any) => s.session);
    const { data: ev } = await db.from("marauders_map_events").select("session, kind, name").in("session", ids.length ? ids : ["-"]).in("kind", ["rr", "frame", "open", "screen"]).limit(20000);
    const extra: Record<string, any> = {};
    for (const e of ev || []) {
      const x = extra[e.session] ||= { replay: false, pages: [] as string[] };
      if (e.kind === "rr" || e.kind === "frame") x.replay = true;
      if ((e.kind === "open" || e.kind === "screen") && e.name && !x.pages.includes(e.name)) x.pages.push(e.name);
    }
    return J({ ok: true, sessions: (data || []).map((s: any) => ({ ...s, ...(extra[s.session] || { replay: false, pages: [] }) })) });
  }

  if (p.action === "session") {
    const { data, error } = await db.from("marauders_map_events").select("at, kind, name, t_ms, data, device, platform, version").eq("session", p.session).order("id").limit(5000);
    if (error) return J({ ok: false, error: error.message }, 500);
    return J({ ok: true, events: data });
  }

  if (p.action === "pages") {
    const { data, error } = await db.from("marauders_map_events").select("name, kind").eq("app", p.app).in("kind", ["open", "screen", "frame"]).order("id", { ascending: false }).limit(5000);
    if (error) return J({ ok: false, error: error.message }, 500);
    const count: Record<string, number> = {};
    for (const r of data || []) if (r.name && r.kind !== "frame") count[r.name] = (count[r.name] || 0) + 1;
    for (const r of data || []) if (r.name && r.kind === "frame" && !(r.name in count)) count[r.name] = 0;
    return J({ ok: true, pages: Object.entries(count).sort((a, b) => b[1] - a[1]).map(([name, visits]) => ({ name, visits })) });
  }

  if (p.action === "heat") {
    // Websites: taps and pointer paths across recent visits to one page, split by screen size
    // (phone = under 700 px wide), plus one recent visit of that size to draw the page from.
    const wantPhone = p.size === "phone";
    let q = db.from("marauders_map_events").select("session, data").eq("app", p.app).eq("kind", "rr").order("id", { ascending: false }).limit(600);
    if (p.page) q = q.eq("name", p.page);
    const { data, error } = await q;
    if (error) return J({ ok: false, error: error.message }, 500);
    const rows = (data || []).reverse();
    const vw: Record<string, number> = {}, snap: Record<string, boolean> = {}, sy: Record<string, number> = {};
    for (const row of rows) for (const ev of row.data?.e || []) {
      if (ev.type === 4 && ev.data?.width && !vw[row.session]) vw[row.session] = ev.data.width;
      if (ev.type === 2) snap[row.session] = true;
    }
    const taps: number[][] = [], moves: number[][] = []; const sessions = new Set<string>(); let sample: string | null = null;
    for (const row of rows) {
      const w = vw[row.session];
      if (!w || (w < 700) !== wantPhone) continue;
      sessions.add(row.session);
      if (snap[row.session]) sample = row.session;
      for (const ev of row.data?.e || []) {
        if (ev.type !== 3) continue;
        const d = ev.data || {};
        if (d.source === 3 && d.id === 1) sy[row.session] = d.y || 0;
        const off = sy[row.session] || 0;
        if (d.source === 2 && (d.type === 2 || d.type === 7) && d.x != null) taps.push([d.x / w, d.y + off]);
        if (d.source === 1 && Array.isArray(d.positions)) for (const pos of d.positions) moves.push([pos.x / w, pos.y + off]);
      }
    }
    return J({ ok: true, taps, moves: moves.slice(-20000), sessions: sessions.size, sample, width: sample ? vw[sample] : null });
  }

  if (p.action === "appheat") {
    // Apple apps: every tap on one screen (as fractions of the screen) plus the latest screenshot of it
    const { data: t, error } = await db.from("marauders_map_events").select("data").eq("app", p.app).eq("kind", "event").eq("name", "tap").order("id", { ascending: false }).limit(5000);
    if (error) return J({ ok: false, error: error.message }, 500);
    const taps = (t || []).filter((r: any) => !p.page || r.data?.screen === p.page).map((r: any) => [r.data.x, r.data.y]);
    let f = db.from("marauders_map_events").select("data, name").eq("app", p.app).eq("kind", "frame").order("id", { ascending: false }).limit(1);
    if (p.page) f = f.eq("name", p.page);
    const { data: fr } = await f;
    return J({ ok: true, taps, frame: fr?.[0]?.data || null });
  }

  return J({ ok: false, error: "unknown action" }, 400);
});
