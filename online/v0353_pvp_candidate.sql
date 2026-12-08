-- v0.35.3 candidate: class combat, shared global cooldown and karma recovery.
-- Apply only after v0.35.2. No client-provided equipment/level/damage trusted.
-- Preserves existing PvP statistics and all legacy RPCs. Do not deploy before integration tests.
alter table c3_private.c3_v0352_pvp add column if not exists skill_at timestamptz;
create function c3_private.c3_v0353_pvp_rpc(p_action text,p_payload jsonb) returns jsonb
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
 mage:=me.discipline in ('Ученик чар','Ученик росы','Ученик сумерек','Ученик духов');
 reach:=case when mage then 8.0 else 3.2 end;
 skill:=p_action='skill';
 if p_action='enable' then
  if c3_private.c3_v0351_safe_zone(me.x,me.z) then raise exception 'Safe zone';end if;
  if exists(select 1 from c3_private.c3_v0351_duels d where d.phase in ('pending','active') and d.expires_at>t and (d.challenger=cid and d.challenger_lease=lid or d.opponent=cid and d.opponent_lease=lid)) then raise exception 'Duel in progress';end if;
  if not a.enabled then update c3_private.c3_v0352_pvp set enabled=true,updated_at=t where hero=cid;end if;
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
  select * into b from c3_private.c3_v0352_pvp where hero=tid and lease=foe.lease for update;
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
  where h.id<>cid and h.owner_id<>uid and not h.banned and h.retired_at is null and h.seen_at>t-interval '10 seconds'
   and (s.enabled or s.karma>0 or s.flag_until>t) and (h.x-me.x)^2+(h.z-me.z)^2<=2500
  order by distance limit 48) q;
 return jsonb_build_object('enabled',a.enabled,'hp',a.hp,'pvp',a.pvp,'pk',a.pk,'karma',a.karma,
  'color',c3_private.c3_v0352_color(a.karma,a.flag_until,t),
  'combat_locked',coalesce(a.combat_until>t,false),'can_recover',coalesce(a.hp=0 and a.recover_at<=t,false),
  'immune',coalesce(a.immune_until>t,false),'safe',c3_private.c3_v0351_safe_zone(me.x,me.z),
  'nearby',near_rows,'outcome',outcome,'damage',damage,'attack_range',reach,
  'skill_name',case when mage then 'Arcane Bolt' else 'Power Strike' end,
  'skill_ready',not coalesce(a.skill_at>t-interval '6 seconds',false));
end $$;
revoke all on function c3_private.c3_v0353_pvp_rpc(text,jsonb) from public,anon,authenticated;
grant execute on function c3_private.c3_v0353_pvp_rpc(text,jsonb) to authenticated;
create function public.c3_v0353_pvp(p_action text,p_payload jsonb) returns jsonb
language sql security invoker set search_path='' as $$
 select c3_private.c3_v0353_pvp_rpc(p_action,p_payload)
$$;
revoke all on function public.c3_v0353_pvp(text,jsonb) from public,anon,authenticated;
grant execute on function public.c3_v0353_pvp(text,jsonb) to authenticated;
