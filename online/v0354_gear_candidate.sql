-- Candidate only. Separate PvP equipment, never imports legacy client-authored inventory.
-- A trusted future loot/shop service may grant rows; no public grant operation exists.
create table c3_private.c3_v0354_gear_init(
 hero uuid primary key references c3_private.c3_v034_heroes(id) on delete cascade
);
create table c3_private.c3_v0354_items(
 id uuid primary key default gen_random_uuid(),
 hero uuid not null references c3_private.c3_v034_heroes(id) on delete cascade,
 kind text not null check(kind in ('melee','bow','staff','armor')),
 grade text not null check(grade in ('NG','D','C')),
 rank integer not null default 0 check(rank between 0 and 10),
 equipped boolean not null default false
);
create unique index c3_v0354_one_weapon on c3_private.c3_v0354_items(hero) where equipped and kind<>'armor';
create unique index c3_v0354_one_armor on c3_private.c3_v0354_items(hero) where equipped and kind='armor';
create index c3_v0354_item_owner on c3_private.c3_v0354_items(hero);
create table c3_private.c3_v0354_scrolls(
 hero uuid not null references c3_private.c3_v034_heroes(id) on delete cascade,
 grade text not null check(grade in ('NG','D','C')),
 slot text not null check(slot in ('weapon','armor')),
 amount integer not null default 0 check(amount>=0),
 primary key(hero,grade,slot)
);
create table c3_private.c3_v0354_enchant_receipts(
 hero uuid not null references c3_private.c3_v034_heroes(id) on delete cascade,
 request uuid not null,
 item uuid not null,
 success boolean not null,
 rank integer not null check(rank between 0 and 10),
 primary key(hero,request)
);
alter table c3_private.c3_v0354_gear_init enable row level security;
alter table c3_private.c3_v0354_items enable row level security;
alter table c3_private.c3_v0354_scrolls enable row level security;
alter table c3_private.c3_v0354_enchant_receipts enable row level security;
revoke all on c3_private.c3_v0354_gear_init,c3_private.c3_v0354_items,c3_private.c3_v0354_scrolls,c3_private.c3_v0354_enchant_receipts from public,anon,authenticated;

-- Once per character. Never reset or duplicate equipment on relog.
create function c3_private.c3_v0354_init_gear(h c3_private.c3_v034_heroes) returns void
language plpgsql security invoker set search_path='' as $$
declare mage boolean:=h.discipline in ('Ученик чар','Ученик росы','Ученик сумерек','Ученик духов');
begin
 insert into c3_private.c3_v0354_gear_init(hero) values(h.id) on conflict do nothing;
 if not found then return;end if;
 insert into c3_private.c3_v0354_items(hero,kind,grade,equipped) values
 (h.id,case when mage then 'staff' else 'melee' end,'NG',true),(h.id,'armor','NG',true);
 if not mage then
  insert into c3_private.c3_v0354_items(hero,kind,grade) values(h.id,'bow','NG');
 end if;
 insert into c3_private.c3_v0354_scrolls(hero,grade,slot,amount) values(h.id,'NG','weapon',3),(h.id,'NG','armor',3);
end $$;
revoke all on function c3_private.c3_v0354_init_gear(c3_private.c3_v034_heroes) from public,anon,authenticated;

create function c3_private.c3_v0354_sync_gear(cid uuid) returns void
language plpgsql security invoker set search_path='' as $$
declare w c3_private.c3_v0354_items; a c3_private.c3_v0354_items;
begin
 select * into strict w from c3_private.c3_v0354_items where hero=cid and equipped and kind<>'armor';
 select * into strict a from c3_private.c3_v0354_items where hero=cid and equipped and kind='armor';
 insert into c3_private.c3_v0354_loadout(hero,weapon_kind,weapon_grade,weapon_rank,armor_grade,armor_rank)
 values(cid,w.kind,w.grade,w.rank,a.grade,a.rank)
 on conflict(hero) do update set weapon_kind=excluded.weapon_kind,weapon_grade=excluded.weapon_grade,
 weapon_rank=excluded.weapon_rank,armor_grade=excluded.armor_grade,armor_rank=excluded.armor_rank;
end $$;
revoke all on function c3_private.c3_v0354_sync_gear(uuid) from public,anon,authenticated;

create function c3_private.c3_v0354_gear_rpc(p_action text,p_payload jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare
 uid uuid:=auth.uid(); h c3_private.c3_v034_heroes; it c3_private.c3_v0354_items;
 receipt c3_private.c3_v0354_enchant_receipts;
 cid uuid; lid uuid; iid uuid; req uuid; t timestamptz; item_slot text;
 chance numeric; next_rank int; ok boolean; result jsonb:='{}'::jsonb;
begin
 if uid is null or not coalesce(c3_private.c3_alpha_allowed(),false) then raise exception 'Account access unavailable';end if;
 if jsonb_typeof(p_payload) is distinct from 'object' or octet_length(p_payload::text)>2048 then raise exception 'Invalid request';end if;
 if p_action is null or p_action not in ('status','equip','enchant') then raise exception 'Unknown gear action';end if;
 cid:=(p_payload->>'id')::uuid;lid:=(p_payload->>'lease')::uuid;
 perform pg_advisory_xact_lock(351001);
 t:=clock_timestamp();
 select * into h from c3_private.c3_v034_heroes where id=cid and owner_id=uid and not banned and retired_at is null for update;
 if not found or lid is null or h.lease is distinct from lid or h.seen_at is null or h.seen_at<=t-interval '10 seconds' then raise exception 'Session expired';end if;
 -- Read-only status initializes the one-time kit and its projection atomically.
 perform c3_private.c3_v0354_init_gear(h);
 perform c3_private.c3_v0354_sync_gear(cid);
 if p_action<>'status' then
  iid:=(p_payload->>'item')::uuid;
  select * into it from c3_private.c3_v0354_items where id=iid and hero=cid for update;
  if not found then raise exception 'Item not owned';end if;
  item_slot:=case when it.kind='armor' then 'armor' else 'weapon' end;
  if p_action='enchant' then
   req:=(p_payload->>'request')::uuid;
   if req is null then raise exception 'Request ID required';end if;
   select * into receipt from c3_private.c3_v0354_enchant_receipts where hero=cid and request=req;
   if found then
    if receipt.item<>iid then raise exception 'Request already used';end if;
    result:=jsonb_build_object('success',receipt.success,'rank',receipt.rank,'replayed',true);
   end if;
  end if;
  if result='{}'::jsonb then
   if not c3_private.c3_v0351_safe_zone(h.x,h.z) then raise exception 'Town only';end if;
   if exists(select 1 from c3_private.c3_v0352_pvp p where p.hero=cid and (p.enabled or p.combat_until>t)) then raise exception 'Combat lock';end if;
   if exists(select 1 from c3_private.c3_v0351_duels d where d.phase in ('pending','active') and d.expires_at>t and
   (d.challenger=cid and d.challenger_lease=lid or d.opponent=cid and d.opponent_lease=lid)) then raise exception 'Duel in progress';end if;
   if p_action='equip' then
    if (h.discipline in ('Ученик чар','Ученик росы','Ученик сумерек','Ученик духов') and it.kind in ('bow','melee'))
     or (h.discipline not in ('Ученик чар','Ученик росы','Ученик сумерек','Ученик духов') and it.kind='staff') then raise exception 'Class restriction';end if;
    update c3_private.c3_v0354_items set equipped=false where hero=cid and equipped and (kind='armor')=(it.kind='armor');
    update c3_private.c3_v0354_items set equipped=true where id=iid and hero=cid;
   elsif p_action='enchant' then
    if it.rank>=10 then raise exception 'Maximum enchant';end if;
    update c3_private.c3_v0354_scrolls set amount=amount-1 where hero=cid and grade=it.grade and slot=item_slot and amount>0;
    if not found then raise exception 'No matching scroll';end if;
    chance:=(array[1.0,1.0,1.0,0.75,0.65,0.55,0.45,0.35,0.25,0.15])[it.rank+1];
    ok:=random()<chance;
    next_rank:=case when ok then it.rank+1 else greatest(0,it.rank-1) end;
    update c3_private.c3_v0354_items set rank=next_rank where id=iid and hero=cid;
    insert into c3_private.c3_v0354_enchant_receipts(hero,request,item,success,rank) values(cid,req,iid,ok,next_rank);
    result:=jsonb_build_object('success',ok,'rank',next_rank,'replayed',false);
   end if;
   perform c3_private.c3_v0354_sync_gear(cid);
  end if;
 end if;
 return jsonb_build_object('items',coalesce((select jsonb_agg(jsonb_build_object('id',i.id,'kind',i.kind,'grade',i.grade,'rank',i.rank,'equipped',i.equipped) order by i.kind,i.id)
 from c3_private.c3_v0354_items i where i.hero=cid),'[]'::jsonb),
 'scrolls',coalesce((select jsonb_agg(jsonb_build_object('grade',s.grade,'slot',s.slot,'amount',s.amount) order by s.grade,s.slot)
 from c3_private.c3_v0354_scrolls s where s.hero=cid),'[]'::jsonb),
 'stats',c3_private.c3_v0354_hero_stats(h),'result',result);
end $$;
revoke all on function c3_private.c3_v0354_gear_rpc(text,jsonb) from public,anon,authenticated;
grant execute on function c3_private.c3_v0354_gear_rpc(text,jsonb) to authenticated;
create function public.c3_v0354_gear(p_action text,p_payload jsonb) returns jsonb
language sql security invoker set search_path='' as $$ select c3_private.c3_v0354_gear_rpc(p_action,p_payload) $$;
revoke all on function public.c3_v0354_gear(text,jsonb) from public,anon,authenticated;
grant execute on function public.c3_v0354_gear(text,jsonb) to authenticated;
