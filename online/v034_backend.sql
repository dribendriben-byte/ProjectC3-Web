-- Separate v0.34 world. Existing auth/approval/GM roles are reused; old tables never written.
create table c3_private.c3_v034_heroes(
 id uuid primary key default gen_random_uuid(), owner_id uuid not null references auth.users(id) on delete cascade,
 slot smallint not null check(slot between 1 and 3), name text not null, race text not null, discipline text not null, look jsonb not null,
 state jsonb not null default '{}'::jsonb, revision bigint not null default 0, banned boolean not null default false,
 retired_at timestamptz, lease uuid, seen_at timestamptz, x real not null default 180, z real not null default 25.8,
 heading real not null default 0, gear jsonb not null default '{}'::jsonb, party uuid,
 updated_at timestamptz not null default now()
);
create unique index c3_v034_slot on c3_private.c3_v034_heroes(owner_id,slot) where retired_at is null;
create unique index c3_v034_name on c3_private.c3_v034_heroes(lower(name)) where retired_at is null;
create index c3_v034_online on c3_private.c3_v034_heroes(seen_at) where retired_at is null;
create table c3_private.c3_v034_chat(id bigint generated always as identity primary key, sender uuid not null references c3_private.c3_v034_heroes(id) on delete cascade, sender_name text not null, body text not null check(char_length(body) between 1 and 240), party uuid, sent_at timestamptz not null default now());
create index c3_v034_chat_sender on c3_private.c3_v034_chat(sender,sent_at desc);
create table c3_private.c3_v034_invites(target uuid primary key references c3_private.c3_v034_heroes(id) on delete cascade, inviter uuid not null references c3_private.c3_v034_heroes(id) on delete cascade, party uuid not null, until_at timestamptz not null);
create table c3_private.c3_v034_audit(id bigint generated always as identity primary key, actor uuid not null, target uuid, action text not null, at timestamptz not null default now(), detail jsonb not null);
alter table c3_private.c3_v034_heroes enable row level security;
alter table c3_private.c3_v034_chat enable row level security;
alter table c3_private.c3_v034_invites enable row level security;
alter table c3_private.c3_v034_audit enable row level security;
revoke all on c3_private.c3_v034_heroes,c3_private.c3_v034_chat,c3_private.c3_v034_invites,c3_private.c3_v034_audit from public,anon,authenticated;
create function c3_private.c3_v034(p_action text,p_payload jsonb default '{}'::jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare
 uid uuid:=auth.uid(); c c3_private.c3_v034_heroes; other c3_private.c3_v034_heroes;
 cid uuid; target uuid; n text; r text; d text; appearance jsonb; sl int; st jsonb; k text; val int;
 lease_id uuid; grp uuid; result jsonb; px real; pz real; ph real; amt bigint;
begin
 if uid is null or not coalesce(c3_private.c3_alpha_allowed(),false) then raise exception 'Account access unavailable'; end if;
 if jsonb_typeof(p_payload) is distinct from 'object' or octet_length(p_payload::text)>240000 then raise exception 'Invalid request';end if;
 if p_action='list' then
  return coalesce((select jsonb_agg(to_jsonb(h)-'owner_id'-'lease' order by h.slot) from c3_private.c3_v034_heroes h where h.owner_id=uid and h.retired_at is null),'[]'::jsonb);
 end if;
 if p_action='gm_list' then
  if not coalesce(c3_private.c3_is_gm(),false) then raise exception 'Forbidden';end if;
  return coalesce((select jsonb_agg(to_jsonb(h)-'owner_id'-'lease'-'state') from (select * from c3_private.c3_v034_heroes order by updated_at desc limit 200) h),'[]'::jsonb);
 end if;
 if p_action='gm_audit' then
  if not coalesce(c3_private.c3_is_gm(),false) then raise exception 'Forbidden';end if;
  return coalesce((select jsonb_agg(to_jsonb(a)) from (select * from c3_private.c3_v034_audit order by id desc limit 100) a),'[]'::jsonb);
 end if;
 if p_action='create' or p_action='edit' then
  n:=trim(p_payload->>'name');appearance:=p_payload->'look';
  if n is null or n !~ '^[[:alnum:]_-]{3,20}$' or jsonb_typeof(appearance) is distinct from 'object' then raise exception 'Invalid name or appearance';end if;
  foreach k in array array['sex','face','hair','color','skin'] loop
   val:=(appearance->>k)::int;
   if val is null or val<0 or val>(case when k='sex' then 1 else 3 end) then raise exception 'Invalid appearance';end if;
  end loop;
  if p_action='create' then
   r:=p_payload->>'race';d:=p_payload->>'discipline';sl:=(p_payload->>'slot')::int;
   if not coalesce((r='Человек' and d in ('Ратник','Ученик чар')) or (r='Эльф' and d in ('Страж','Ученик росы')) or (r='Тёмный эльф' and d in ('Воин тени','Ученик сумерек')) or (r='Орк' and d in ('Боец','Ученик духов')) or (r='Гном' and d='Подгорный боец'),false) or sl is null or sl not between 1 and 3 then raise exception 'Invalid class or slot';end if;
   perform pg_advisory_xact_lock(hashtextextended(uid::text,340));
   insert into c3_private.c3_v034_heroes(owner_id,slot,name,race,discipline,look) values(uid,sl,n,r,d,appearance) returning * into c;
   return to_jsonb(c)-'owner_id'-'lease';
  end if;
 end if;
 cid:=(p_payload->>'id')::uuid;
 if left(p_action,3)='gm_' then
  if not coalesce(c3_private.c3_is_gm(),false) then raise exception 'Forbidden';end if;
  select * into c from c3_private.c3_v034_heroes where id=cid for update;
  if not found then raise exception 'Unknown hero';end if;
  if p_action='gm_ban' then
   update c3_private.c3_v034_heroes set banned=(p_payload->>'banned')::boolean,lease=null,seen_at=null,party=null,revision=revision+1 where id=cid;
  elsif p_action='gm_restore' then
   if c.retired_at is null then raise exception 'Not deleted';end if;
   perform pg_advisory_xact_lock(hashtextextended(c.owner_id::text,340));
   select min(s) into sl from generate_series(1,3) s where not exists(select 1 from c3_private.c3_v034_heroes h where h.owner_id=c.owner_id and h.slot=s and h.retired_at is null);
   if sl is null then raise exception 'No free slot';end if;
   update c3_private.c3_v034_heroes set retired_at=null,slot=sl,revision=revision+1 where id=cid;
  elsif p_action in ('gm_grant_xp','gm_grant_adena','gm_home','gm_rename') then
   if c.retired_at is not null or (c.lease is not null and c.seen_at>now()-interval '30 seconds') then raise exception 'Hero must be offline';end if;
   if p_action='gm_home' then
    update c3_private.c3_v034_heroes set x=180,z=25.8,state=state-'journey',revision=revision+1 where id=cid;
   elsif p_action='gm_rename' then
    n:=trim(p_payload->>'name');
    if n is null or n !~ '^[[:alnum:]_-]{3,20}$' then raise exception 'Invalid name';end if;
    update c3_private.c3_v034_heroes set name=n,revision=revision+1 where id=cid;
   else
    amt:=(p_payload->>'amount')::bigint;
    if amt is null or amt not between 1 and 1000000 then raise exception 'Invalid amount';end if;
    k:=case when p_action='gm_grant_xp' then 'total_xp' else 'adena' end;
    update c3_private.c3_v034_heroes set state=jsonb_set(state,array[k],to_jsonb(least(2000000000,coalesce((state->>k)::bigint,0)+amt)),true),revision=revision+1 where id=cid;
   end if;
  else raise exception 'Unknown GM action';end if;
  insert into c3_private.c3_v034_audit(actor,target,action,detail) values(uid,cid,p_action,p_payload-'id');
  return jsonb_build_object('ok',true);
 end if;
 select * into c from c3_private.c3_v034_heroes where id=cid and owner_id=uid and retired_at is null for update;
 if not found or c.banned then raise exception 'Character unavailable';end if;
 if p_action in ('edit','delete','enter') then
  if c.lease is not null and c.seen_at>now()-interval '30 seconds' then raise exception 'Character already online';end if;
  if p_action='edit' then
   update c3_private.c3_v034_heroes set name=n,look=appearance,revision=revision+1,updated_at=now() where id=cid returning * into c;
   return to_jsonb(c)-'owner_id'-'lease';
  elsif p_action='delete' then
   if p_payload->>'confirm' is distinct from c.name then raise exception 'Type exact character name';end if;
   update c3_private.c3_v034_heroes set retired_at=now(),lease=null,seen_at=null,party=null,revision=revision+1 where id=cid;
   return jsonb_build_object('ok',true);
  else
   update c3_private.c3_v034_heroes set lease=gen_random_uuid(),seen_at=now(),party=null where id=cid returning * into c;
   return to_jsonb(c)-'owner_id';
  end if;
 end if;
 lease_id:=(p_payload->>'lease')::uuid;
 if lease_id is null or c.lease is distinct from lease_id then raise exception 'Session expired';end if;
 if p_action='leave' then
  update c3_private.c3_v034_heroes set lease=null,seen_at=null,party=null where id=cid;
  delete from c3_private.c3_v034_invites i where i.target=cid or i.inviter=cid;
  return jsonb_build_object('ok',true);
 elsif p_action='save' then
  if (p_payload->>'revision')::bigint is distinct from c.revision then raise exception 'Save conflict';end if;
  st:=p_payload->'state';
  if jsonb_typeof(st) is distinct from 'object' or (st->>'schema')::int is distinct from 9 then raise exception 'Invalid snapshot';end if;
  if jsonb_typeof(st->'inventory') is distinct from 'object' or jsonb_typeof(st->'equipment') is distinct from 'object' or jsonb_typeof(st->'learned') is distinct from 'object' or jsonb_typeof(st->'hotbar') is distinct from 'array' then raise exception 'Invalid state';end if;
  update c3_private.c3_v034_heroes set state=st,revision=revision+1,updated_at=now() where id=cid returning revision into amt;
  return jsonb_build_object('revision',amt);
 elsif p_action='tick' then
  px:=(p_payload->>'x')::real;pz:=(p_payload->>'z')::real;ph:=(p_payload->>'heading')::real;
  if px is null or pz is null or ph is null or not(px between 106 and 458 and pz between -128 and 128 and ph between -3.142 and 3.142) then raise exception 'Invalid position';end if;
  if jsonb_typeof(p_payload->'gear') is distinct from 'object' or octet_length((p_payload->'gear')::text)>4096 then raise exception 'Invalid equipment';end if;
  update c3_private.c3_v034_heroes set x=px,z=pz,heading=ph,gear=p_payload->'gear',seen_at=now() where id=cid;
  return coalesce((select jsonb_agg(to_jsonb(h)) from (select id,name,race,discipline,look,x,z,heading,gear,party from c3_private.c3_v034_heroes where id<>cid and retired_at is null and not banned and lease is not null and seen_at>now()-interval '15 seconds' and abs(x-px)<50 and abs(z-pz)<50 order by (x-px)^2+(z-pz)^2 limit 48) h),'[]'::jsonb);
 elsif p_action='chat_send' then
  n:=trim(p_payload->>'message');
  if n is null or char_length(n) not between 1 and 240 then raise exception 'Message length 1–240';end if;
  if exists(select 1 from c3_private.c3_v034_chat where sender=cid and sent_at>now()-interval '2 seconds') then raise exception 'Wait before sending';end if;
  grp:=null;
  if p_payload->>'channel'='party' then
   grp:=c.party;if grp is null then raise exception 'Not in party';end if;
  end if;
  insert into c3_private.c3_v034_chat(sender,sender_name,body,party) values(cid,c.name,n,grp);
  return jsonb_build_object('ok',true);
 elsif p_action='social' then
  return jsonb_build_object(
   'messages',coalesce((select jsonb_agg(to_jsonb(m) order by m.id) from (select id,sender_name,body,party,sent_at from c3_private.c3_v034_chat where sent_at>now()-interval '1 day' and (party is null or party=c.party) order by id desc limit 60)m),'[]'::jsonb),
   'party',coalesce((select jsonb_agg(jsonb_build_object('id',h.id,'name',h.name)) from c3_private.c3_v034_heroes h where h.party=c.party and h.retired_at is null and not h.banned and h.seen_at>now()-interval '30 seconds'),'[]'::jsonb),
   'invite',(select jsonb_build_object('name',h.name,'id',i.inviter) from c3_private.c3_v034_invites i join c3_private.c3_v034_heroes h on h.id=i.inviter where i.target=cid and i.until_at>now() and h.seen_at>now()-interval '30 seconds' and not h.banned));
 elsif p_action='party_invite' then
  target:=(p_payload->>'target')::uuid;
  if target is null or target=cid then raise exception 'Cannot invite yourself';end if;
  -- Serialize group writes globally (small closed alpha).
  if not pg_try_advisory_xact_lock(34001) then raise exception 'Retry party action';end if;
  select * into other from c3_private.c3_v034_heroes where id=target and retired_at is null and not banned and seen_at>now()-interval '15 seconds';
  if not found or other.party is not null then raise exception 'Player unavailable';end if;
  grp:=coalesce(c.party,gen_random_uuid());
  update c3_private.c3_v034_heroes set party=grp where id=cid;
  insert into c3_private.c3_v034_invites(target,inviter,party,until_at) values(target,cid,grp,now()+interval '60 seconds') on conflict on constraint c3_v034_invites_pkey do update set inviter=excluded.inviter,party=excluded.party,until_at=excluded.until_at;
  return jsonb_build_object('ok',true);
 elsif p_action='party_accept' then
  if not pg_try_advisory_xact_lock(34001) then raise exception 'Retry party action';end if;
  if c.party is not null then raise exception 'Already in party';end if;
  select i.party into grp from c3_private.c3_v034_invites i join c3_private.c3_v034_heroes h on h.id=i.inviter where i.target=cid and i.until_at>now() and h.party=i.party and h.seen_at>now()-interval '30 seconds' and not h.banned;
  if grp is null then raise exception 'Invite expired';end if;
  if (select count(*) from c3_private.c3_v034_heroes where party=grp and seen_at>now()-interval '30 seconds')>=5 then raise exception 'Party full';end if;
  update c3_private.c3_v034_heroes set party=grp where id=cid;
  delete from c3_private.c3_v034_invites i where i.target=cid;
  return jsonb_build_object('ok',true);
 elsif p_action='party_leave' then
  update c3_private.c3_v034_heroes set party=null where id=cid;
  delete from c3_private.c3_v034_invites i where i.target=cid or i.inviter=cid;
  return jsonb_build_object('ok',true);
 else raise exception 'Unknown action';end if;
end $$;
revoke all on function c3_private.c3_v034(text,jsonb) from public,anon,authenticated;
grant execute on function c3_private.c3_v034(text,jsonb) to authenticated;
create function public.c3_v034(p_action text,p_payload jsonb default '{}'::jsonb) returns jsonb language sql security invoker set search_path='' as $$ select c3_private.c3_v034(p_action,p_payload) $$;
revoke all on function public.c3_v034(text,jsonb) from public,anon,authenticated;
grant execute on function public.c3_v034(text,jsonb) to authenticated;
