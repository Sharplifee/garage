-- Marauder's Map: one definition of a real visit, used by every number in the viewer (Dec 23 2026).
-- Real use means it was on someone's screen. Not counted: background wake-ups, launch duplicates (an "open" with nothing
-- after it), and the "still running" beats an app keeps sending after it was closed.
-- Apple apps: true time of an event = when the visit began + t_ms (events arrive late, in batches). Websites: arrival time.
create or replace view marauders_map_sessions as
with b as not materialized (
  select id, app, session, visitor, platform, version, device, os, ua, kind, name, at, t_ms, platform = 'web' as web,
    case when kind in ('open','beat','close') then data end as d,
    min(at - coalesce(t_ms,0) * interval '1 ms') over w as s0,
    max(t_ms) filter (where kind = 'close') over w as cl,
    bool_or(kind = 'frame') over w as has_frames,
    t_ms - lag(t_ms) over (partition by app, session order by t_ms, id) as gap,
    count(*) filter (where kind = 'open') over (partition by app, session order by at, id) as pg
  from marauders_map_events where session is not null and app <> 'mm-selftest'
  window w as (partition by app, session)
), c as (
  select *, sum(case when gap > 45000 then 1 else 0 end) over (partition by app, session order by t_ms, id) as isl,
    kind not in ('beat','bgevent','rr') and (cl is null or t_ms <= cl) as act
  from b
), e as (
  select *, max(isl) filter (where act) over (partition by app, session) as act_isl from c
), pages as (  -- websites: seconds the tab was in front, added up over every page of the visit
  select app, session, sum(m)::int as front_s from (
    select app, session, pg, max((d->>'active_s')::int) as m from b where web and kind in ('beat','close') group by 1,2,3) x group by 1,2
), g as (
  select app, session, min(visitor) visitor, min(platform) platform, max(version) version, min(device) device, min(os) os, min(ua) ua,
    bool_and(web) as web, max(cl) as cl, max(at) as heard_at,
    case when bool_and(web) then coalesce(min(at) filter (where kind <> 'rr'), min(at))
         else least(min(s0), max(to_timestamp((d->>'ts')::double precision)) filter (where kind = 'open' and d ? 'ts'
              and to_timestamp((d->>'ts')::double precision) > at - interval '14 days')) end as started_at,
    max(at) filter (where kind <> 'rr') as web_last,
    coalesce(max(cl), case when bool_or(has_frames) then max(t_ms) filter (where act) else max(t_ms) filter (where isl <= act_isl and kind <> 'bgevent') end, 0) as last_t,
    max(t_ms) filter (where act) as act_t, bool_or(act and kind <> 'open') as did_more,
    count(*) filter (where kind = 'screen') as screens,
    count(*) filter (where kind = 'tap' or (kind = 'event' and name = 'tap')) as taps,
    (array_agg(d->'area' order by at) filter (where kind = 'open'))[1] as area,
    (array_agg(kind order by at desc, id desc) filter (where kind <> 'rr'))[1] as last_kind,
    coalesce((array_agg(d->>'away' order by at desc, id desc) filter (where kind <> 'rr'))[1], '') as away,
    bool_or(kind in ('rr','frame')) as replay,
    array_agg(name order by at, id) filter (where kind in ('open','screen') and name is not null) as pages,
    array_agg(distinct (at at time zone 'America/Denver')::date) filter (where kind <> 'rr') as web_days
  from e group by app, session
), v as (
  select g.*, p.front_s,
    case when web then coalesce(web_last, heard_at) else started_at + last_t * interval '1 ms' end as last_use,
    case when web then web_last is not null
         else cl is not null
           or (platform in ('ios','ipados') and act_t > 3000)
           or (platform not in ('ios','ipados') and did_more)
           or (cl is null and started_at > now() - interval '40 seconds') end as counted
  from g left join pages p using (app, session)
)
select app, session, visitor, platform, version, device, started_at, last_use as last_at,
  (case when web then coalesce(front_s, 0) else round(last_t / 1000.0) end)::integer as seconds,
  screens, taps, area,
  counted and case when web then last_use > now() - interval '45 seconds' and last_kind <> 'close' and away = ''
                   else cl is null and last_use > now() - interval '60 seconds' end as live_now,
  os, ua,
  (case when web then coalesce(front_s, 0) else round(last_t / 1000.0) end)::integer as active_s,
  counted, replay, pages,
  case when web then web_days else (select array_agg(distinct x) from unnest(array[(started_at at time zone 'America/Denver')::date, (last_use at time zone 'America/Denver')::date]) x) end as days
from v;

-- every day a visit was in use counts for that day, so a visit that runs past midnight counts on both
create or replace view marauders_map_daily as
select s.app, d.day, count(*) as sessions, count(distinct s.visitor) as people, round(sum(s.seconds)::numeric / 60.0, 1) as minutes
from marauders_map_sessions s cross join lateral unnest(s.days) as d(day) where s.counted group by s.app, d.day;

create or replace function marauders_map_home() returns table(app text, platforms text[], today bigint, yesterday bigint, week bigint, live bigint, last_at timestamptz)
language sql stable security definer set search_path = public as $$
  with t as (select (now() at time zone 'America/Denver')::date as d)
  select s.app, array_agg(distinct s.platform), count(*) filter (where t.d = any(s.days)), count(*) filter (where t.d - 1 = any(s.days)),
    count(*) filter (where s.days && array[t.d, t.d-1, t.d-2, t.d-3, t.d-4, t.d-5, t.d-6]), count(*) filter (where s.live_now), max(s.last_at)
  from marauders_map_sessions s cross join t where s.counted group by s.app
  order by bool_or(s.live_now) desc, max(s.last_at) desc $$;
revoke all on function marauders_map_home() from public, anon, authenticated;
grant execute on function marauders_map_home() to service_role;
revoke all on marauders_map_sessions, marauders_map_daily from anon, authenticated;
