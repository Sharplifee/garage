import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import { createClient } from "jsr:@supabase/supabase-js@2";

// Marauder's Map viewer API (Dec 21 2026). Read-only, behind Connor's viewer passcode
// (credentials row labeled "Marauder's Map viewer passcode"). The viewer page sends it as x-map-key.
// POST {action: 'apps'|'overview'|'sessions'|'session'|'pages'|'heat'|'appheat', app?, session?, page?, size?: 'phone'|'desktop', limit?}
const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "POST, OPTIONS", "Access-Control-Allow-Headers": "content-type, x-map-key" };
const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
let pass: string | null = null;
const J = (b: unknown, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { ...cors, "content-type": "application/json" } });
// The database hands back at most 1,000 rows a time, so longer lists are read in pages (they used to be cut short silently).
async function all(q: () => any, max: number) {
  const out: any[] = [];
  for (let i = 0; i < max; i += 1000) {
    const { data, error } = await q().range(i, Math.min(i + 999, max - 1));
    if (error) throw new Error(error.message);
    out.push(...(data || [])); if ((data || []).length < 1000) break;
  }
  return out;
}
// Midnight in Utah, n days back (0 = this morning)
function midnight(back: number) {
  const day = new Date(Date.now() - back * 864e5).toLocaleDateString("en-CA", { timeZone: "America/Denver" });
  for (const off of ["06", "07"]) { const d = new Date(`${day}T${off}:00:00Z`); if (d.toLocaleTimeString("en-GB", { timeZone: "America/Denver" }).startsWith("00:00")) return d.toISOString(); }
  return new Date(`${day}T07:00:00Z`).toISOString();
}

Deno.serve(async (req: Request) => { try { return await handle(req); } catch (e) { return J({ ok: false, error: String((e as Error).message || e) }, 500); } });

async function handle(req: Request): Promise<Response> {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
  if (!pass) {
    const { data } = await db.from("master_credentials").select("value").eq("label", "Marauder's Map viewer passcode").eq("is_active", true).limit(1);
    pass = data?.[0]?.value || null;
  }
  if (!pass || req.headers.get("x-map-key") !== pass) return J({ ok: false, error: "wrong passcode" }, 401);
  const p = await req.json().catch(() => ({}));
  const lim = Math.min(Number(p.limit) || 100, 500);

  // Every number below comes from marauders_map_home / marauders_map_sessions (server/visits.sql), which hold the one
  // definition of a real visit: "today", "last used", "live" and run time can no longer disagree.
  if (p.action === "apps") {
    const { data, error } = await db.rpc("marauders_map_home");
    if (error) return J({ ok: false, error: error.message }, 500);
    return J({ ok: true, apps: (data || []).map((a: any) => ({ ...a, platform: a.platforms?.includes("web") ? "web" : a.platforms?.[0] })) });
  }

  if (p.action === "overview") {
    // visits in use during the last N calendar days, Utah time (1 = today since midnight)
    const days = Math.max(1, Math.min(Number(p.days) || 30, 365)), since = midnight(days - 1);
    const data = await all(() => db.from("marauders_map_sessions").select("session, started_at, last_at, seconds, active_s, device, os, ua, platform, visitor, area, live_now, days").eq("app", p.app).eq("counted", true).gte("last_at", since).order("started_at", { ascending: false }).order("session"), 20000);
    return J({ ok: true, days, since, visits: data });
  }

  if (p.action === "sessions") {
    const { data, error } = await db.from("marauders_map_sessions").select("*").eq("app", p.app).eq("counted", true).order("last_at", { ascending: false }).limit(lim);
    if (error) return J({ ok: false, error: error.message }, 500);
    return J({ ok: true, sessions: (data || []).map((s: any) => ({ ...s, pages: [...new Set(s.pages || [])] })) });
  }

  if (p.action === "session") {
    const [events, v] = await Promise.all([
      all(() => db.from("marauders_map_events").select("id, at, kind, name, t_ms, data, device, platform, version, ua").eq("session", p.session).gt("id", Number(p.after) || 0).order("id"), 10000),
      db.from("marauders_map_sessions").select("started_at, last_at, seconds, live_now, device, platform, ua, area, version").eq("session", p.session).limit(1),
    ]);
    return J({ ok: true, events, visit: v.data?.[0] || null });
  }

  if (p.action === "pages") {
    const data = await all(() => db.from("marauders_map_events").select("name, kind").eq("app", p.app).in("kind", ["open", "screen", "frame"]).order("id", { ascending: false }), 10000);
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
        if (d.source === 2 && d.type === 2 && d.x != null) taps.push([d.x / w, d.y + off]);
        if (d.source === 1 && Array.isArray(d.positions)) for (const pos of d.positions) moves.push([pos.x / w, pos.y + off]);
      }
    }
    return J({ ok: true, taps, moves: moves.slice(-20000), sessions: sessions.size, sample, width: sample ? vw[sample] : null });
  }

  if (p.action === "appheat") {
    // Apple apps: every tap on one screen (as fractions of the screen) plus the latest screenshot of it
    const t = await all(() => db.from("marauders_map_events").select("data").eq("app", p.app).eq("kind", "event").eq("name", "tap").order("id", { ascending: false }), 10000);
    const taps = (t || []).filter((r: any) => !p.page || r.data?.screen === p.page).map((r: any) => [r.data.x, r.data.y]);
    let f = db.from("marauders_map_events").select("data, name").eq("app", p.app).eq("kind", "frame").order("id", { ascending: false }).limit(1);
    if (p.page) f = f.eq("name", p.page);
    const { data: fr } = await f;
    return J({ ok: true, taps, frame: fr?.[0]?.data || null });
  }

  return J({ ok: false, error: "unknown action" }, 400);
}
