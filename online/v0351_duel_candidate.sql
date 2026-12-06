-- v0.35.1 stage 1: isolated, opt-in sparring. No live economy or PvE mutations.
-- Deployment is deliberately separate from this candidate.
create table c3_private.c3_v0351_duels(
 id uuid primary key default gen_random_uuid(),
 challenger uuid not null references c3_private.c3_v034_heroes(id) on delete cascade,
 opponent uuid not null references c3_private.c3_v034_heroes(id) on delete cascade,
 challenger_lease uuid not null, opponent_lease uuid not null,
 challenger_hp int not null default 100 check(challenger_hp between 0 and 100),
 opponent_hp int not null default 100 check(opponent_hp between 0 and 100),
 challenger_hit_at timestamptz, opponent_hit_at timestamptz,
 phase text not null default 'pending' check(phase in ('pending','active','finished','cancelled')),
 winner uuid, created_at timestamptz not null default clock_timestamp(),
 expires_at timestamptz not null,
 check(challenger<>opponent)
);
alter table c3_private.c3_v0351_duels enable row level security;
revoke all on c3_private.c3_v0351_duels from public,anon,authenticated;
create index c3_v0351_duels_challenger on c3_private.c3_v0351_duels(challenger,created_at desc);
create index c3_v0351_duels_opponent on c3_private.c3_v0351_duels(opponent,created_at desc);

-- Exact village footprint from Ground.within_walls; inclusive edge for safety.
create function c3_private.c3_v0351_safe_zone(px real,pz real) returns boolean
language sql immutable strict security invoker set search_path='' as $$
 select abs(px-180)<=46 and abs(pz)<=40
$$;
revoke all on function c3_private.c3_v0351_safe_zone(real,real) from public,anon,authenticated;

create function c3_private.c3_v0351_duel(p_action text,p_payload jsonb) returns jsonb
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
revoke all on function c3_private.c3_v0351_duel(text,jsonb) from public,anon,authenticated;
grant execute on function c3_private.c3_v0351_duel(text,jsonb) to authenticated;
create function public.c3_v0351_duel(p_action text,p_payload jsonb) returns jsonb
language sql security invoker set search_path='' as $$
 select c3_private.c3_v0351_duel(p_action,p_payload)
$$;
revoke all on function public.c3_v0351_duel(text,jsonb) from public,anon,authenticated;
grant execute on function public.c3_v0351_duel(text,jsonb) to authenticated;
