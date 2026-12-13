-- Candidate: conservative motion anomaly detection and server line-of-sight geometry.
-- Presence remains client-reported. Do not describe this as authoritative movement.
-- Preserve legacy movement/teleports; quarantine only core PvP when a jump is detected.
create table c3_private.c3_v0354_motion(
 hero uuid primary key references c3_private.c3_v034_heroes(id) on delete cascade,
 sampled_at timestamptz not null,
 credit double precision not null check(credit between 0 and 14),
 blocked_until timestamptz
);
alter table c3_private.c3_v0354_motion enable row level security;
revoke all on c3_private.c3_v0354_motion from public,anon,authenticated;

-- Provisional allowance: 8 m/s, burst cap 14 m, eight-second quarantine.
create function c3_private.c3_v0354_motion_step(credit double precision,seconds double precision,distance double precision)
returns jsonb language sql immutable strict security invoker set search_path='' as $$
 select jsonb_build_object('valid',distance>=0 and distance<=least(14.0,greatest(0.0,credit)+8.0*greatest(0.0,seconds)),
 'credit',greatest(0.0,least(14.0,greatest(0.0,credit)+8.0*greatest(0.0,seconds))-greatest(0.0,distance)))
$$;
revoke all on function c3_private.c3_v0354_motion_step(double precision,double precision,double precision) from public,anon,authenticated;

create function c3_private.c3_v0354_track_motion() returns trigger
language plpgsql security invoker set search_path='' as $$
declare
 m c3_private.c3_v0354_motion; t timestamptz:=clock_timestamp(); delta double precision;
 elapsed double precision; calc jsonb; credit_next double precision; block_until timestamptz;
begin
 if new.lease is null then return new;end if;
 select * into m from c3_private.c3_v0354_motion where hero=new.id for update;
 delta:=sqrt((new.x::double precision-old.x::double precision)^2+(new.z::double precision-old.z::double precision)^2);
 if not found then
  elapsed:=coalesce(extract(epoch from (t-old.seen_at)),0);
  calc:=c3_private.c3_v0354_motion_step(3.0,elapsed,delta);
 else
  elapsed:=extract(epoch from (t-m.sampled_at));
  calc:=c3_private.c3_v0354_motion_step(m.credit,elapsed,delta);
  block_until:=m.blocked_until;
 end if;
 credit_next:=(calc->>'credit')::double precision;
 if not (calc->>'valid')::boolean then block_until:=greatest(block_until,t+interval '8 seconds');end if;
 -- Changing lease never replenishes credit or clears an existing quarantine.
 insert into c3_private.c3_v0354_motion(hero,sampled_at,credit,blocked_until)
 values(new.id,t,credit_next,block_until) on conflict(hero) do update
 set sampled_at=excluded.sampled_at,credit=excluded.credit,blocked_until=excluded.blocked_until;
 return new;
end $$;
revoke all on function c3_private.c3_v0354_track_motion() from public,anon,authenticated;
create trigger c3_v0354_track_motion after update of x,z,lease,seen_at on c3_private.c3_v034_heroes
for each row execute function c3_private.c3_v0354_track_motion();

create function c3_private.c3_v0354_motion_blocked(cid uuid,t timestamptz) returns boolean
language sql stable security invoker set search_path='' as $$
 select exists(select 1 from c3_private.c3_v0354_motion m where m.hero=cid and m.blocked_until>t)
$$;
revoke all on function c3_private.c3_v0354_motion_blocked(uuid,timestamptz) from public,anon,authenticated;

-- Server-owned rectangular blockers. Seed only the verified protected town footprint.
-- Other terrain must be exported from the current map, not guessed from an older build.
create table c3_private.c3_v0354_blockers(
 name text primary key,
 min_x double precision not null,max_x double precision not null,
 min_z double precision not null,max_z double precision not null,
 check(min_x<=max_x and min_z<=max_z)
);
alter table c3_private.c3_v0354_blockers enable row level security;
revoke all on c3_private.c3_v0354_blockers from public,anon,authenticated;
insert into c3_private.c3_v0354_blockers values('protected town footprint',134,226,-40,40);

-- Exact segment/axis-aligned rectangle intersection, inclusive edges.
create function c3_private.c3_v0354_segment_rect(ax double precision,az double precision,bx double precision,bz double precision,
 lx double precision,hx double precision,lz double precision,hz double precision)
returns boolean language plpgsql immutable strict security invoker set search_path='' as $$
declare dx double precision:=bx-ax; dz double precision:=bz-az;
 enter_t double precision:=0; exit_t double precision:=1;
begin
 if dx=0 then
  if ax<lx or ax>hx then return false;end if;
 else
  enter_t:=greatest(enter_t,least((lx-ax)/dx,(hx-ax)/dx));
  exit_t:=least(exit_t,greatest((lx-ax)/dx,(hx-ax)/dx));
 end if;
 if dz=0 then
  if az<lz or az>hz then return false;end if;
 else
  enter_t:=greatest(enter_t,least((lz-az)/dz,(hz-az)/dz));
  exit_t:=least(exit_t,greatest((lz-az)/dz,(hz-az)/dz));
 end if;
 return enter_t<=exit_t;
end $$;
revoke all on function c3_private.c3_v0354_segment_rect(double precision,double precision,double precision,double precision,double precision,double precision,double precision,double precision) from public,anon,authenticated;
create function c3_private.c3_v0354_clear_shot(ax real,az real,bx real,bz real) returns boolean
language sql stable strict security invoker set search_path='' as $$
 select not exists(select 1 from c3_private.c3_v0354_blockers b
 where c3_private.c3_v0354_segment_rect(ax,az,bx,bz,b.min_x,b.max_x,b.min_z,b.max_z))
$$;
revoke all on function c3_private.c3_v0354_clear_shot(real,real,real,real) from public,anon,authenticated;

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
  if c3_private.c3_v0354_motion_blocked(cid,t) then raise exception 'Movement verification';end if;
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
  if c3_private.c3_v0354_motion_blocked(cid,t) then raise exception 'Movement verification';end if;
  tid:=(p_payload->>'target')::uuid;
  select * into foe from c3_private.c3_v034_heroes where id=tid and owner_id<>uid and not banned and retired_at is null;
  if not found or foe.lease is null or foe.seen_at is null or foe.seen_at<=t-interval '10 seconds' then raise exception 'Target unavailable';end if;
  if c3_private.c3_v0351_safe_zone(me.x,me.z) or c3_private.c3_v0351_safe_zone(foe.x,foe.z) then raise exception 'Safe zone';end if;
  if me.party is not null and me.party=foe.party then raise exception 'Party member';end if;
  if (me.x-foe.x)^2+(me.z-foe.z)^2 >reach*reach then raise exception 'Target too far';end if;
  if c3_private.c3_v0354_motion_blocked(tid,t) then raise exception 'Movement verification';end if;
  if not c3_private.c3_v0354_clear_shot(me.x,me.z,foe.x,foe.z) then raise exception 'Line of sight blocked';end if;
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
    and not c3_private.c3_v0354_motion_blocked(h.id,t)
    and not c3_private.c3_v0354_motion_blocked(cid,t)
    and c3_private.c3_v0354_clear_shot(me.x,me.z,h.x,h.z)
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
  'stats',own_stats,'critical',coalesce((result_hit->>'critical')::boolean,false),'attack_ms',attack_ms,'motion_blocked',c3_private.c3_v0354_motion_blocked(cid,t));
end $$;
