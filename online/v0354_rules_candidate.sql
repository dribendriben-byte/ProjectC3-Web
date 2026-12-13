-- Isolate legacy and core field PvP without deleting characters or counters.
-- Apply after core/gear candidates. Both public AND private entry points are protected.
alter table c3_private.c3_v0352_pvp add column if not exists ruleset smallint not null default 0 check(ruleset in (0,1));

create or replace function c3_private.c3_v0352_pvp_rpc(p_action text,p_payload jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare
 uid uuid:=auth.uid(); me c3_private.c3_v034_heroes; foe c3_private.c3_v034_heroes;
 a c3_private.c3_v0352_pvp; b c3_private.c3_v0352_pvp;
 cid uuid; lid uuid; tid uuid; t timestamptz;
 hp_next int; hostile boolean; near_rows jsonb; outcome text:='';
begin
 if uid is null or not coalesce(c3_private.c3_alpha_allowed(),false) then raise exception 'Account access unavailable';end if;
 if jsonb_typeof(p_payload) is distinct from 'object' or octet_length(p_payload::text)>2048 then raise exception 'Invalid request';end if;
 if p_action is null or p_action not in ('status','enable','disable','strike','recover') then raise exception 'Unknown PvP action';end if;
 cid:=(p_payload->>'id')::uuid;lid:=(p_payload->>'lease')::uuid;
 -- Alpha only: serialize state transitions with duels; no client-controlled damage.
 perform pg_advisory_xact_lock(351001);
 t:=clock_timestamp();
 select * into me from c3_private.c3_v034_heroes where id=cid and owner_id=uid and not banned and retired_at is null;
 if not found or lid is null or me.lease is distinct from lid or me.seen_at is null or me.seen_at<=t-interval '10 seconds' then raise exception 'Session expired';end if;
 insert into c3_private.c3_v0352_pvp(hero,lease) values(cid,lid)
 on conflict(hero) do update set lease=excluded.lease,enabled=false,
 updated_at=t where c3_v0352_pvp.lease<>excluded.lease;
 select * into a from c3_private.c3_v0352_pvp where hero=cid for update;
 if a.ruleset<>0 and p_action not in ('status','enable') then raise exception 'PvP ruleset mismatch';end if;
 if p_action='enable' then
  if c3_private.c3_v0351_safe_zone(me.x,me.z) then raise exception 'Safe zone';end if;
  if exists(select 1 from c3_private.c3_v0351_duels d where d.phase in ('pending','active') and d.expires_at>t and (d.challenger=cid and d.challenger_lease=lid or d.opponent=cid and d.opponent_lease=lid)) then raise exception 'Duel in progress';end if;
  if a.ruleset<>0 and (a.enabled or a.hp=0 or a.combat_until>t or a.flag_until>t) then raise exception 'PvP ruleset mismatch';end if;
  if not a.enabled then update c3_private.c3_v0352_pvp set enabled=true,ruleset=0,updated_at=t where hero=cid;end if;
 elsif p_action='disable' then
  if a.combat_until>t then raise exception 'Combat lock';end if;
  update c3_private.c3_v0352_pvp set enabled=false,updated_at=t where hero=cid;
 elsif p_action='recover' then
  if a.hp<>0 or a.recover_at is null or a.recover_at>t then raise exception 'Recovery unavailable';end if;
  update c3_private.c3_v0352_pvp set hp=100,recover_at=null,immune_until=t+interval '10 seconds',updated_at=t where hero=cid;
 elsif p_action='strike' then
  if not a.enabled or a.hp=0 then raise exception 'PvP disabled or defeated';end if;
  tid:=(p_payload->>'target')::uuid;
  select * into foe from c3_private.c3_v034_heroes where id=tid and owner_id<>uid and not banned and retired_at is null;
  if not found or foe.lease is null or foe.seen_at is null or foe.seen_at<=t-interval '10 seconds' then raise exception 'Target unavailable';end if;
  if c3_private.c3_v0351_safe_zone(me.x,me.z) or c3_private.c3_v0351_safe_zone(foe.x,foe.z) then raise exception 'Safe zone';end if;
  if me.party is not null and me.party=foe.party then raise exception 'Party member';end if;
  if (me.x-foe.x)^2+(me.z-foe.z)^2>10.24 then raise exception 'Target too far';end if;
  if exists(select 1 from c3_private.c3_v0351_duels d where d.phase in ('pending','active') and d.expires_at>t and
  (d.challenger=cid and d.challenger_lease=lid or d.opponent=cid and d.opponent_lease=lid or d.challenger=tid and d.challenger_lease=foe.lease or d.opponent=tid and d.opponent_lease=foe.lease)) then raise exception 'Duel in progress';end if;
  select * into b from c3_private.c3_v0352_pvp where hero=tid and lease=foe.lease and ruleset=0 for update;
  if not found or not b.enabled or b.hp=0 then raise exception 'Target not participating';end if;
  if a.immune_until>t or b.immune_until>t then raise exception 'Recovery protection';end if;
  if a.hit_at>t-interval '1.5 seconds' then raise exception 'Attack cooldown';end if;
  hostile:=c3_private.c3_v0352_color(b.karma,b.flag_until,t)<>'white';
  hp_next:=greatest(0,b.hp-20);
  update c3_private.c3_v0352_pvp set hit_at=t,flag_until=t+interval '60 seconds',
    combat_until=t+interval '15 seconds',updated_at=t,
    pvp=pvp+case when hp_next=0 and hostile then 1 else 0 end,
    pk=pk+case when hp_next=0 and not hostile then 1 else 0 end,
    karma=karma+case when hp_next=0 and not hostile then 100 else 0 end where hero=cid;
  update c3_private.c3_v0352_pvp set hp=hp_next,combat_until=t+interval '15 seconds',
    recover_at=case when hp_next=0 then t+interval '15 seconds' else null end,updated_at=t where hero=tid;
  outcome:=case when hp_next>0 then 'hit' when hostile then 'pvp' else 'pk' end;
 end if;
 select * into a from c3_private.c3_v0352_pvp where hero=cid;
 select coalesce(jsonb_agg(q),'[]'::jsonb) into near_rows from (
  select h.id,h.name,s.hp,c3_private.c3_v0352_color(s.karma,s.flag_until,t) as color,
   (s.enabled and s.hp>0 and not coalesce(s.immune_until>t,false)
    and not c3_private.c3_v0351_safe_zone(h.x,h.z)
    and (me.party is null or me.party is distinct from h.party)) as attackable,
   sqrt((h.x-me.x)^2+(h.z-me.z)^2) as distance
  from c3_private.c3_v0352_pvp s join c3_private.c3_v034_heroes h on h.id=s.hero and h.lease=s.lease
  where s.ruleset=0 and h.id<>cid and h.owner_id<>uid and not h.banned and h.retired_at is null and h.seen_at>t-interval '10 seconds'
   and (s.enabled or s.karma>0 or s.flag_until>t) and (h.x-me.x)^2+(h.z-me.z)^2<=2500
  order by distance limit 48) q;
 return jsonb_build_object('enabled',(a.enabled and a.ruleset=0),'hp',a.hp,'pvp',a.pvp,'pk',a.pk,'karma',a.karma,
  'color',c3_private.c3_v0352_color(a.karma,a.flag_until,t),
  'combat_locked',coalesce(a.combat_until>t,false),'can_recover',coalesce(a.ruleset=0 and a.hp=0 and a.recover_at<=t,false),
  'immune',coalesce(a.immune_until>t,false),'safe',c3_private.c3_v0351_safe_zone(me.x,me.z),
  'ruleset',a.ruleset,'ruleset_matches',a.ruleset=0,'nearby',near_rows,'outcome',outcome);
end $$;

create or replace function c3_private.c3_v0353_pvp_rpc(p_action text,p_payload jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare
 uid uuid:=auth.uid(); me c3_private.c3_v034_heroes; foe c3_private.c3_v034_heroes;
 a c3_private.c3_v0352_pvp; b c3_private.c3_v0352_pvp;
 cid uuid; lid uuid; tid uuid; t timestamptz;
 hp_next int; hostile boolean; near_rows jsonb; outcome text:='';
 mage boolean; reach real; damage int:=0; power int; skill boolean;
begin
 if uid is null or not coalesce(c3_private.c3_alpha_allowed(),false) then raise exception 'Account access unavailable';end if;
 if jsonb_typeof(p_payload) is distinct from 'object' or octet_length(p_payload::text)>2048 then raise exception 'Invalid request';end if;
 if p_action is null or p_action not in ('status','enable','disable','strike','skill','recover') then raise exception 'Unknown PvP action';end if;
 cid:=(p_payload->>'id')::uuid;lid:=(p_payload->>'lease')::uuid;
 -- Alpha only: serialize state transitions with duels; no client-controlled damage.
 perform pg_advisory_xact_lock(351001);
 t:=clock_timestamp();
 select * into me from c3_private.c3_v034_heroes where id=cid and owner_id=uid and not banned and retired_at is null;
 if not found or lid is null or me.lease is distinct from lid or me.seen_at is null or me.seen_at<=t-interval '10 seconds' then raise exception 'Session expired';end if;
 insert into c3_private.c3_v0352_pvp(hero,lease) values(cid,lid)
 on conflict(hero) do update set lease=excluded.lease,enabled=false,
 updated_at=t where c3_v0352_pvp.lease<>excluded.lease;
 select * into a from c3_private.c3_v0352_pvp where hero=cid for update;
 if a.ruleset<>0 and p_action not in ('status','enable') then raise exception 'PvP ruleset mismatch';end if;
 mage:=me.discipline in ('Ученик чар','Ученик росы','Ученик сумерек','Ученик духов');
 reach:=case when mage then 8.0 else 3.2 end;
 skill:=p_action='skill';
 if p_action='enable' then
  if c3_private.c3_v0351_safe_zone(me.x,me.z) then raise exception 'Safe zone';end if;
  if exists(select 1 from c3_private.c3_v0351_duels d where d.phase in ('pending','active') and d.expires_at>t and (d.challenger=cid and d.challenger_lease=lid or d.opponent=cid and d.opponent_lease=lid)) then raise exception 'Duel in progress';end if;
  if a.ruleset<>0 and (a.enabled or a.hp=0 or a.combat_until>t or a.flag_until>t) then raise exception 'PvP ruleset mismatch';end if;
  if not a.enabled then update c3_private.c3_v0352_pvp set enabled=true,ruleset=0,updated_at=t where hero=cid;end if;
 elsif p_action='disable' then
  if a.combat_until>t then raise exception 'Combat lock';end if;
  update c3_private.c3_v0352_pvp set enabled=false,updated_at=t where hero=cid;
 elsif p_action='recover' then
  if a.hp<>0 or a.recover_at is null or a.recover_at>t then raise exception 'Recovery unavailable';end if;
  update c3_private.c3_v0352_pvp set hp=100,recover_at=null,immune_until=t+interval '10 seconds',karma=greatest(0,karma-25),updated_at=t where hero=cid;
 elsif p_action in ('strike','skill') then
  if not a.enabled or a.hp=0 then raise exception 'PvP disabled or defeated';end if;
  tid:=(p_payload->>'target')::uuid;
  select * into foe from c3_private.c3_v034_heroes where id=tid and owner_id<>uid and not banned and retired_at is null;
  if not found or foe.lease is null or foe.seen_at is null or foe.seen_at<=t-interval '10 seconds' then raise exception 'Target unavailable';end if;
  if c3_private.c3_v0351_safe_zone(me.x,me.z) or c3_private.c3_v0351_safe_zone(foe.x,foe.z) then raise exception 'Safe zone';end if;
  if me.party is not null and me.party=foe.party then raise exception 'Party member';end if;
  if (me.x-foe.x)^2+(me.z-foe.z)^2 >reach*reach then raise exception 'Target too far';end if;
  if exists(select 1 from c3_private.c3_v0351_duels d where d.phase in ('pending','active') and d.expires_at>t and
  (d.challenger=cid and d.challenger_lease=lid or d.opponent=cid and d.opponent_lease=lid or d.challenger=tid and d.challenger_lease=foe.lease or d.opponent=tid and d.opponent_lease=foe.lease)) then raise exception 'Duel in progress';end if;
  select * into b from c3_private.c3_v0352_pvp where hero=tid and lease=foe.lease and ruleset=0 for update;
  if not found or not b.enabled or b.hp=0 then raise exception 'Target not participating';end if;
  if a.immune_until>t or b.immune_until>t then raise exception 'Recovery protection';end if;
  if a.hit_at>t-interval '1.5 seconds' then raise exception 'Attack cooldown';end if;
  hostile:=c3_private.c3_v0352_color(b.karma,b.flag_until,t)<>'white';
  if skill and a.skill_at>t-interval '6 seconds' then raise exception 'Skill cooldown';end if;
  power:=case when mage and skill then 26 when mage then 14 when skill then 30 else 20 end;
  hp_next:=greatest(0,b.hp-power);
  damage:=b.hp-hp_next;
  update c3_private.c3_v0352_pvp set hit_at=t,skill_at=case when skill then t else skill_at end,flag_until=t+interval '60 seconds',
    combat_until=t+interval '15 seconds',updated_at=t,
    pvp=pvp+case when hp_next=0 and hostile then 1 else 0 end,
    pk=pk+case when hp_next=0 and not hostile then 1 else 0 end,
    karma=karma+case when hp_next=0 and not hostile then 100 else 0 end where hero=cid;
  update c3_private.c3_v0352_pvp set hp=hp_next,combat_until=t+interval '15 seconds',
    recover_at=case when hp_next=0 then t+interval '15 seconds' else null end,updated_at=t where hero=tid;
  outcome:=case when hp_next>0 then 'hit' when hostile then 'pvp' else 'pk' end;
 end if;
 select * into a from c3_private.c3_v0352_pvp where hero=cid;
 select coalesce(jsonb_agg(q),'[]'::jsonb) into near_rows from (
  select h.id,h.name,s.hp,c3_private.c3_v0352_color(s.karma,s.flag_until,t) as color,
   (s.enabled and s.hp>0 and not coalesce(s.immune_until>t,false)
    and not c3_private.c3_v0351_safe_zone(h.x,h.z)
    and (me.party is null or me.party is distinct from h.party)) as attackable,
   sqrt((h.x-me.x)^2+(h.z-me.z)^2) as distance
  from c3_private.c3_v0352_pvp s join c3_private.c3_v034_heroes h on h.id=s.hero and h.lease=s.lease
  where s.ruleset=0 and h.id<>cid and h.owner_id<>uid and not h.banned and h.retired_at is null and h.seen_at>t-interval '10 seconds'
   and (s.enabled or s.karma>0 or s.flag_until>t) and (h.x-me.x)^2+(h.z-me.z)^2<=2500
  order by distance limit 48) q;
 return jsonb_build_object('enabled',(a.enabled and a.ruleset=0),'hp',a.hp,'pvp',a.pvp,'pk',a.pk,'karma',a.karma,
  'color',c3_private.c3_v0352_color(a.karma,a.flag_until,t),
  'combat_locked',coalesce(a.combat_until>t,false),'can_recover',coalesce(a.ruleset=0 and a.hp=0 and a.recover_at<=t,false),
  'immune',coalesce(a.immune_until>t,false),'safe',c3_private.c3_v0351_safe_zone(me.x,me.z),
  'ruleset',a.ruleset,'ruleset_matches',a.ruleset=0,'nearby',near_rows,'outcome',outcome,'damage',damage,'attack_range',reach,
  'skill_name',case when mage then 'Arcane Bolt' else 'Power Strike' end,
  'skill_ready',not coalesce(a.skill_at>t-interval '6 seconds',false));
end $$;

create or replace function c3_private.c3_v0354_pvp_rpc(p_action text,p_payload jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare
 uid uuid:=auth.uid(); me c3_private.c3_v034_heroes; foe c3_private.c3_v034_heroes;
 a c3_private.c3_v0352_pvp; b c3_private.c3_v0352_pvp;
 cid uuid; lid uuid; tid uuid; t timestamptz;
 hp_next int; hostile boolean; near_rows jsonb; outcome text:='';
 mage boolean; reach real; damage int:=0; power int; skill boolean;
 own_stats jsonb; enemy_stats jsonb; result_hit jsonb:='{}'::jsonb; attack_ms integer;
begin
 if uid is null or not coalesce(c3_private.c3_alpha_allowed(),false) then raise exception 'Account access unavailable';end if;
 if jsonb_typeof(p_payload) is distinct from 'object' or octet_length(p_payload::text)>2048 then raise exception 'Invalid request';end if;
 if p_action is null or p_action not in ('status','enable','disable','strike','skill','recover') then raise exception 'Unknown PvP action';end if;
 cid:=(p_payload->>'id')::uuid;lid:=(p_payload->>'lease')::uuid;
 -- Alpha only: serialize state transitions with duels; no client-controlled damage.
 perform pg_advisory_xact_lock(351001);
 t:=clock_timestamp();
 select * into me from c3_private.c3_v034_heroes where id=cid and owner_id=uid and not banned and retired_at is null;
 if not found or lid is null or me.lease is distinct from lid or me.seen_at is null or me.seen_at<=t-interval '10 seconds' then raise exception 'Session expired';end if;
 insert into c3_private.c3_v0352_pvp(hero,lease) values(cid,lid)
 on conflict(hero) do update set lease=excluded.lease,enabled=false,
 updated_at=t where c3_v0352_pvp.lease<>excluded.lease;
 select * into a from c3_private.c3_v0352_pvp where hero=cid for update;
 if a.ruleset<>1 and p_action not in ('status','enable') then raise exception 'PvP ruleset mismatch';end if;
 mage:=me.discipline in ('Ученик чар','Ученик росы','Ученик сумерек','Ученик духов');
 own_stats:=c3_private.c3_v0354_hero_stats(me);
 reach:=(own_stats->>'range')::real;
 attack_ms:=(own_stats->>'attack_ms')::int;
 skill:=p_action='skill';
 if p_action='enable' then
  if c3_private.c3_v0351_safe_zone(me.x,me.z) then raise exception 'Safe zone';end if;
  if exists(select 1 from c3_private.c3_v0351_duels d where d.phase in ('pending','active') and d.expires_at>t and (d.challenger=cid and d.challenger_lease=lid or d.opponent=cid and d.opponent_lease=lid)) then raise exception 'Duel in progress';end if;
  if a.ruleset<>1 and (a.enabled or a.hp=0 or a.combat_until>t or a.flag_until>t) then raise exception 'PvP ruleset mismatch';end if;
  if not a.enabled then update c3_private.c3_v0352_pvp set enabled=true,ruleset=1,updated_at=t where hero=cid;end if;
 elsif p_action='disable' then
  if a.combat_until>t then raise exception 'Combat lock';end if;
  update c3_private.c3_v0352_pvp set enabled=false,updated_at=t where hero=cid;
 elsif p_action='recover' then
  if a.hp<>0 or a.recover_at is null or a.recover_at>t then raise exception 'Recovery unavailable';end if;
  update c3_private.c3_v0352_pvp set hp=100,recover_at=null,immune_until=t+interval '10 seconds',karma=greatest(0,karma-25),updated_at=t where hero=cid;
 elsif p_action in ('strike','skill') then
  if not a.enabled or a.hp=0 then raise exception 'PvP disabled or defeated';end if;
  tid:=(p_payload->>'target')::uuid;
  select * into foe from c3_private.c3_v034_heroes where id=tid and owner_id<>uid and not banned and retired_at is null;
  if not found or foe.lease is null or foe.seen_at is null or foe.seen_at<=t-interval '10 seconds' then raise exception 'Target unavailable';end if;
  if c3_private.c3_v0351_safe_zone(me.x,me.z) or c3_private.c3_v0351_safe_zone(foe.x,foe.z) then raise exception 'Safe zone';end if;
  if me.party is not null and me.party=foe.party then raise exception 'Party member';end if;
  if (me.x-foe.x)^2+(me.z-foe.z)^2 >reach*reach then raise exception 'Target too far';end if;
  if exists(select 1 from c3_private.c3_v0351_duels d where d.phase in ('pending','active') and d.expires_at>t and
  (d.challenger=cid and d.challenger_lease=lid or d.opponent=cid and d.opponent_lease=lid or d.challenger=tid and d.challenger_lease=foe.lease or d.opponent=tid and d.opponent_lease=foe.lease)) then raise exception 'Duel in progress';end if;
  select * into b from c3_private.c3_v0352_pvp where hero=tid and lease=foe.lease and ruleset=1 for update;
  if not found or not b.enabled or b.hp=0 then raise exception 'Target not participating';end if;
  if a.immune_until>t or b.immune_until>t then raise exception 'Recovery protection';end if;
  if a.hit_at>t-attack_ms*interval '1 millisecond' then raise exception 'Attack cooldown';end if;
  hostile:=c3_private.c3_v0352_color(b.karma,b.flag_until,t)<>'white';
  if skill and a.skill_at>t-interval '6 seconds' then raise exception 'Skill cooldown';end if;
  enemy_stats:=c3_private.c3_v0354_hero_stats(foe);
  result_hit:=c3_private.c3_v0354_resolve(own_stats,enemy_stats,skill,random()::real,random()::real);
  power:=(result_hit->>'damage')::int;
  hp_next:=greatest(0,b.hp-power);
  damage:=b.hp-hp_next;
  update c3_private.c3_v0352_pvp set hit_at=t,skill_at=case when skill then t else skill_at end,flag_until=t+interval '60 seconds',
    combat_until=t+interval '15 seconds',updated_at=t,
    pvp=pvp+case when hp_next=0 and hostile then 1 else 0 end,
    pk=pk+case when hp_next=0 and not hostile then 1 else 0 end,
    karma=karma+case when hp_next=0 and not hostile then 100 else 0 end where hero=cid;
  update c3_private.c3_v0352_pvp set hp=hp_next,combat_until=t+interval '15 seconds',
    recover_at=case when hp_next=0 then t+interval '15 seconds' else null end,updated_at=t where hero=tid;
  outcome:=case when power=0 then 'miss' when hp_next>0 then 'hit' when hostile then 'pvp' else 'pk' end;
 end if;
 select * into a from c3_private.c3_v0352_pvp where hero=cid;
 select coalesce(jsonb_agg(q),'[]'::jsonb) into near_rows from (
  select h.id,h.name,s.hp,c3_private.c3_v0352_color(s.karma,s.flag_until,t) as color,
   (s.enabled and s.hp>0 and not coalesce(s.immune_until>t,false)
    and not c3_private.c3_v0351_safe_zone(h.x,h.z)
    and (me.party is null or me.party is distinct from h.party)) as attackable,
   sqrt((h.x-me.x)^2+(h.z-me.z)^2) as distance
  from c3_private.c3_v0352_pvp s join c3_private.c3_v034_heroes h on h.id=s.hero and h.lease=s.lease
  where s.ruleset=1 and h.id<>cid and h.owner_id<>uid and not h.banned and h.retired_at is null and h.seen_at>t-interval '10 seconds'
   and (s.enabled or s.karma>0 or s.flag_until>t) and (h.x-me.x)^2+(h.z-me.z)^2<=2500
  order by distance limit 48) q;
 return jsonb_build_object('enabled',(a.enabled and a.ruleset=1),'hp',a.hp,'pvp',a.pvp,'pk',a.pk,'karma',a.karma,
  'color',c3_private.c3_v0352_color(a.karma,a.flag_until,t),
  'combat_locked',coalesce(a.combat_until>t,false),'can_recover',coalesce(a.ruleset=1 and a.hp=0 and a.recover_at<=t,false),
  'immune',coalesce(a.immune_until>t,false),'safe',c3_private.c3_v0351_safe_zone(me.x,me.z),
  'ruleset',a.ruleset,'ruleset_matches',a.ruleset=1,'nearby',near_rows,'outcome',outcome,'damage',damage,'attack_range',reach,
  'skill_name',case when mage then 'Arcane Bolt' else 'Power Strike' end,
  'skill_ready',not coalesce(a.skill_at>t-interval '6 seconds',false),
  'stats',own_stats,'critical',coalesce((result_hit->>'critical')::boolean,false),'attack_ms',attack_ms);
end $$;

create or replace function c3_private.c3_v0351_duel(p_action text,p_payload jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare
 uid uuid:=auth.uid(); me c3_private.c3_v034_heroes; foe c3_private.c3_v034_heroes;
 d c3_private.c3_v0351_duels; cid uuid; tid uuid; lid uuid; mid uuid;
 t timestamptz:=clock_timestamp(); mine boolean; hp int; dist2 real;
begin
 if uid is null or not coalesce(c3_private.c3_alpha_allowed(),false) then raise exception 'Account access unavailable'; end if;
 if jsonb_typeof(p_payload) is distinct from 'object' or octet_length(p_payload::text)>2048 then raise exception 'Invalid request'; end if;
 if p_action not in ('status','challenge','accept','strike','decline','forfeit') then raise exception 'Unknown duel action';end if;
 cid:=(p_payload->>'id')::uuid; lid:=(p_payload->>'lease')::uuid;
 -- Serialize duel mutations and participant allocation during this closed alpha.
 perform pg_advisory_xact_lock(351001);
 select * into me from c3_private.c3_v034_heroes where id=cid and owner_id=uid and retired_at is null and not banned;
 if not found or lid is null or me.lease is distinct from lid or me.seen_at is null or me.seen_at<t-interval '10 seconds' then raise exception 'Session expired'; end if;
 -- Expired, replaced or disconnected participants cannot continue an old match.
 update c3_private.c3_v0351_duels q set phase='cancelled', expires_at=t
 where q.phase in ('pending','active') and (q.challenger=cid or q.opponent=cid)
 and (q.expires_at<=t or not exists(
 select 1 from c3_private.c3_v034_heroes a join c3_private.c3_v034_heroes b on b.id=q.opponent
 where a.id=q.challenger and a.lease=q.challenger_lease and b.lease=q.opponent_lease
 and not a.banned and not b.banned and a.retired_at is null and b.retired_at is null
 and a.seen_at>t-interval '10 seconds' and b.seen_at>t-interval '10 seconds'));
 if p_action='status' then
  select * into d from c3_private.c3_v0351_duels q
  where (q.challenger=cid and q.challenger_lease=lid or q.opponent=cid and q.opponent_lease=lid)
  and (q.phase in ('pending','active') or q.expires_at>t-interval '15 seconds')
  order by q.created_at desc limit 1;
  if not found then return jsonb_build_object('phase','none');end if;
 elsif p_action='challenge' then
  tid:=(p_payload->>'target')::uuid;
  select * into foe from c3_private.c3_v034_heroes where id=tid and owner_id<>uid and not banned and retired_at is null;
  if not found or foe.lease is null or foe.seen_at is null or foe.seen_at<=t-interval '10 seconds' then raise exception 'Target unavailable';end if;
  if c3_private.c3_v0351_safe_zone(me.x,me.z) or c3_private.c3_v0351_safe_zone(foe.x,foe.z) then raise exception 'Safe zone';end if;
  if exists(select 1 from c3_private.c3_v0352_pvp p join c3_private.c3_v034_heroes h on h.id=p.hero
   where p.hero in (cid,tid) and ((p.enabled and p.lease=h.lease) or p.combat_until>t)) then raise exception 'Field PvP in progress';end if;
  if (me.x-foe.x)^2+(me.z-foe.z)^2>100 then raise exception 'Target too far';end if;
  if exists(select 1 from c3_private.c3_v0351_duels q where q.challenger=cid and q.created_at>t-interval '10 seconds') then raise exception 'Challenge cooldown';end if;
  if exists(select 1 from c3_private.c3_v0351_duels q
   join c3_private.c3_v034_heroes a on a.id=q.challenger and a.lease=q.challenger_lease
   join c3_private.c3_v034_heroes b on b.id=q.opponent and b.lease=q.opponent_lease
   where q.phase in ('pending','active') and q.expires_at>t and (q.challenger in (cid,tid) or q.opponent in (cid,tid))
   and not a.banned and not b.banned and a.retired_at is null and b.retired_at is null
   and a.seen_at>t-interval '10 seconds' and b.seen_at>t-interval '10 seconds') then raise exception 'Already in duel';end if;
  insert into c3_private.c3_v0351_duels(challenger,opponent,challenger_lease,opponent_lease,expires_at)
  values(cid,tid,lid,foe.lease,t+interval '30 seconds') returning * into d;
 else
  mid:=(p_payload->>'match')::uuid;
  select * into d from c3_private.c3_v0351_duels q where q.id=mid
   and (q.challenger=cid and q.challenger_lease=lid or q.opponent=cid and q.opponent_lease=lid) for update;
  if not found then raise exception 'Duel unavailable';end if;
  mine:=d.challenger=cid;
  tid:=case when mine then d.opponent else d.challenger end;
  if d.phase not in ('pending','active') or d.expires_at<=t then raise exception 'Duel expired';end if;
  if p_action='decline' or p_action='forfeit' then
   if p_action='decline' and d.phase<>'pending' or p_action='forfeit' and d.phase<>'active' then raise exception 'Invalid phase';end if;
   update c3_private.c3_v0351_duels set phase=case when p_action='forfeit' then 'finished' else 'cancelled' end,
    winner=case when p_action='forfeit' then tid else null end,expires_at=t where id=mid returning * into d;
  else
   select * into foe from c3_private.c3_v034_heroes where id=tid and not banned and retired_at is null;
   if not found or foe.lease is distinct from (case when mine then d.opponent_lease else d.challenger_lease end) or foe.seen_at is null or foe.seen_at<=t-interval '10 seconds' then raise exception 'Target unavailable';end if;
   if c3_private.c3_v0351_safe_zone(me.x,me.z) or c3_private.c3_v0351_safe_zone(foe.x,foe.z) then raise exception 'Safe zone';end if;
   dist2:=(me.x-foe.x)^2+(me.z-foe.z)^2;
   if p_action='accept' then
    if exists(select 1 from c3_private.c3_v0352_pvp p join c3_private.c3_v034_heroes h on h.id=p.hero
   where p.hero in (cid,tid) and ((p.enabled and p.lease=h.lease) or p.combat_until>t)) then raise exception 'Field PvP in progress';end if;
    if mine or d.phase<>'pending' then raise exception 'Only invited player may accept';end if;
    if dist2>100 then raise exception 'Target too far';end if;
    update c3_private.c3_v0351_duels set phase='active',expires_at=t+interval '180 seconds' where id=mid returning * into d;
   elsif p_action='strike' then
    if d.phase<>'active' then raise exception 'Duel not accepted';end if;
    if dist2>10.24 then raise exception 'Target too far';end if;
    if (case when mine then d.challenger_hit_at else d.opponent_hit_at end)>t-interval '1.5 seconds' then raise exception 'Attack cooldown';end if;
    -- Closed-alpha fixed damage: NEVER read a damage/HP/karma value supplied by the client.
    hp:=greatest(0,(case when mine then d.opponent_hp else d.challenger_hp end)-20);
    update c3_private.c3_v0351_duels set
     challenger_hp=case when mine then challenger_hp else hp end,
     opponent_hp=case when mine then hp else opponent_hp end,
     challenger_hit_at=case when mine then t else challenger_hit_at end,
     opponent_hit_at=case when mine then opponent_hit_at else t end,
     phase=case when hp=0 then 'finished' else phase end,
     winner=case when hp=0 then cid else winner end,
     expires_at=case when hp=0 then t else expires_at end
     where id=mid returning * into d;
   end if;
  end if;
 end if;
 mine:=d.challenger=cid;
 tid:=case when mine then d.opponent else d.challenger end;
 return jsonb_build_object('match',d.id,'phase',d.phase,'initiator',mine,
 'opponent_id',tid,'opponent_name',(select name from c3_private.c3_v034_heroes where id=tid),
 'hp',case when mine then d.challenger_hp else d.opponent_hp end,
 'opponent_hp',case when mine then d.opponent_hp else d.challenger_hp end,
 'winner',d.winner,'expires_at',d.expires_at);
end $$;
