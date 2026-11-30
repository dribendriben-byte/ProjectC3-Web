-- Project C3 0.20.5: staged migration. Apply as a single transaction after testing.
-- No existing character IDs, progress, equipment, raids, chat or owner IDs are replaced.
alter table c3_private.c3_characters add column slot smallint not null default 1 check(slot between 1 and 3);
alter table c3_private.c3_characters add column legacy_primary boolean not null default true;
alter table c3_private.c3_characters add column deleted_at timestamptz;
alter table c3_private.c3_characters add column revision bigint not null default 0;
alter table c3_private.c3_characters alter column legacy_primary set default false;
alter table c3_private.c3_characters drop constraint c3_characters_owner_id_key;
create unique index c3_live_owner_slot on c3_private.c3_characters(owner_id,slot) where deleted_at is null;
create unique index c3_legacy_owner on c3_private.c3_characters(owner_id) where legacy_primary;
-- Names remain reserved even after deletion, for restoration and chat history.
create function c3_private.c3_selected_id() returns uuid
language sql stable security definer set search_path='' as $$
 select c.id from c3_private.c3_characters c
 where c.owner_id=auth.uid() and c.deleted_at is null and not c.banned
 and exists(select 1 from c3_private.c3_alpha_access a where a.user_id=c.owner_id)
 and case when nullif(current_setting('c3.selected_character',true),'') is null
 then c.legacy_primary else c.id=nullif(current_setting('c3.selected_character',true),'')::uuid end
$$;
revoke all on function c3_private.c3_selected_id() from public,anon,authenticated;
-- Keep old RPCs pointing ONLY at original legacy character. New calls select a UUID
-- inside their own transaction, never through account-wide mutable session state.
do $$
declare spec record; def text; changed text;
begin
 for spec in select * from (values
 ('c3_my_character','c3_private.c3_my_character()','c.owner_id=auth.uid()','c.id=c3_private.c3_selected_id()'),
 ('c3_save','c3_private.c3_save(jsonb,text,real,real)','owner_id=auth.uid() and not banned','id=c3_private.c3_selected_id() and not banned and deleted_at is null'),
 ('c3_world_tick','c3_private.c3_world_tick(text,real,real,real)','owner_id=auth.uid() and not banned','id=c3_private.c3_selected_id() and not banned and deleted_at is null'),
 ('c3_social','c3_private.c3_social(text,jsonb)','c.owner_id=auth.uid() and not c.banned','c.id=c3_private.c3_selected_id() and not c.banned and c.deleted_at is null'),
 ('c3_raid','c3_private.c3_raid(text,integer)','c.owner_id=auth.uid() and not c.banned','c.id=c3_private.c3_selected_id() and not c.banned and c.deleted_at is null'),
 ('c3_leave','c3_private.c3_leave()','character_id in (select id from c3_private.c3_characters where owner_id=auth.uid())','character_id=c3_private.c3_selected_id()')
 ) as t(name,signature,oldpart,newpart)
 loop
  def:=pg_get_functiondef(spec.signature::regprocedure);
  changed:=replace(def,spec.oldpart,spec.newpart);
  if changed=def then raise exception 'Unexpected definition: %',spec.name; end if;
  if spec.name='c3_save' then
    changed:=replace(changed,'updated_at=now()','updated_at=now(),revision=revision+1');
  end if;
  execute changed;
 end loop;
 -- Legacy signup clients may still create an initial character, not another slot.
 def:=pg_get_functiondef('c3_private.c3_create_character(text,text,text,text,smallint)'::regprocedure);
 changed:=replace(def,'insert into c3_private.c3_characters(owner_id,name,race,discipline,gender,appearance)',
 'if exists(select 1 from c3_private.c3_characters where owner_id=auth.uid()) then raise exception ''Use the new character menu''; end if; insert into c3_private.c3_characters(owner_id,name,race,discipline,gender,appearance,legacy_primary)');
 changed:=replace(changed,'values(auth.uid(),trim(p_name),p_race,p_discipline,p_gender,p_appearance)','values(auth.uid(),trim(p_name),p_race,p_discipline,p_gender,p_appearance,true)');
 if changed=def or position('legacy_primary' in changed)=0 then raise exception 'Legacy create anchor mismatch'; end if;
 execute changed;
end $$;

create function c3_private.c3_slots_0205(p_action text,p_payload jsonb default '{}'::jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare uid uuid:=auth.uid(); cid uuid; c c3_private.c3_characters; n text; g text; a smallint; sl smallint; r text; d text; result jsonb; rev bigint;
begin
 if uid is null or not exists(select 1 from c3_private.c3_alpha_access x where x.user_id=uid) then raise exception 'Character access unavailable';end if;
 if jsonb_typeof(p_payload) is distinct from 'object' or octet_length(p_payload::text)>140000 then raise exception 'Invalid request';end if;
 if p_action='list' then
  return coalesce((select jsonb_agg(to_jsonb(v)-'owner_id' order by v.slot) from c3_private.c3_characters v where v.owner_id=uid and v.deleted_at is null),'[]'::jsonb);
 end if;
 if p_action='create' then
  perform pg_advisory_xact_lock(hashtextextended(uid::text,205));
  n:=trim(p_payload->>'name');r:=p_payload->>'race';d:=p_payload->>'discipline';g:=p_payload->>'gender';a:=(p_payload->>'appearance')::smallint;sl:=(p_payload->>'slot')::smallint;
  if n is null or n !~ '^[[:alnum:]_-]{3,24}$' or g is null or g not in ('male','female') or a is null or a not between 0 and 3 or sl is null or sl not between 1 and 3 then raise exception 'Invalid character';end if;
  if not coalesce(((r='Человек' and d in ('Ратник','Ученик чар')) or (r='Эльф' and d in ('Страж','Ученик росы')) or (r='Тёмный эльф' and d in ('Воин тени','Ученик сумерек')) or (r='Орк' and d in ('Боец','Ученик духов')) or (r='Гном' and d='Подгорный боец')),false) then raise exception 'Invalid race/class';end if;
  insert into c3_private.c3_characters(owner_id,slot,name,race,discipline,gender,appearance,legacy_primary) values(uid,sl,n,r,d,g,a,false) returning * into c;
  return to_jsonb(c)-'owner_id';
 end if;
 cid:=(p_payload->>'id')::uuid;
 select * into c from c3_private.c3_characters x where x.id=cid and x.owner_id=uid and x.deleted_at is null for update;
 if not found or c.banned then raise exception 'Character unavailable';end if;
 if p_action in ('edit','delete') then
  if exists(select 1 from c3_private.c3_presence p where p.character_id=cid and p.seen_at>now()-interval '20 seconds') then raise exception 'Exit the game before changing your character';end if;
  if p_action='edit' then
   n:=trim(p_payload->>'name');g:=p_payload->>'gender';a:=(p_payload->>'appearance')::smallint;
   if n is null or n !~ '^[[:alnum:]_-]{3,24}$' or g is null or g not in ('male','female') or a is null or a not between 0 and 3 then raise exception 'Invalid appearance';end if;
   update c3_private.c3_characters set name=n,gender=g,appearance=a,updated_at=now(),revision=revision+1 where id=cid returning * into c;
   return to_jsonb(c)-'owner_id';
  end if;
  if p_payload->>'confirm' is distinct from c.name then raise exception 'Type character name to confirm deletion';end if;
  update c3_private.c3_characters set deleted_at=now(),revision=revision+1,updated_at=now() where id=cid;
  delete from c3_private.c3_presence where character_id=cid;
  return jsonb_build_object('deleted',true);
 end if;
 perform set_config('c3.selected_character',cid::text,true);
 case p_action
 when 'save' then
  rev:=(p_payload->>'revision')::bigint;
  if rev is distinct from c.revision then raise exception 'Save conflict: reload your character';end if;
  perform c3_private.c3_save(p_payload->'p_progress',p_payload->>'p_region',(p_payload->>'p_x')::real,(p_payload->>'p_z')::real);
  select revision into rev from c3_private.c3_characters where id=cid;
  result:=jsonb_build_object('revision',rev);
 when 'tick' then result:=c3_private.c3_world_tick(p_payload->>'p_region',(p_payload->>'p_x')::real,(p_payload->>'p_z')::real,(p_payload->>'p_heading')::real);
 when 'social' then result:=c3_private.c3_social(p_payload->>'p_action',p_payload->'p_payload');
 when 'raid' then result:=c3_private.c3_raid(p_payload->>'p_action',(p_payload->>'p_mob')::integer);
 when 'leave' then perform c3_private.c3_leave();result:='null'::jsonb;
 else raise exception 'Unknown action';
 end case;
 perform set_config('c3.selected_character','',true);
 return result;
end $$;
revoke all on function c3_private.c3_slots_0205(text,jsonb) from public,anon,authenticated;
grant execute on function c3_private.c3_slots_0205(text,jsonb) to authenticated;
create function public.c3_slots_0205(p_action text,p_payload jsonb default '{}'::jsonb) returns jsonb
language sql security invoker set search_path='' as $$select c3_private.c3_slots_0205(p_action,p_payload)$$;
revoke all on function public.c3_slots_0205(text,jsonb) from public,anon,authenticated;
grant execute on function public.c3_slots_0205(text,jsonb) to authenticated;

-- GM operations are server authorized; all changes are audited, only on offline heroes.
create function c3_private.c3_gm_0205(p_action text,p_payload jsonb default '{}'::jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare c c3_private.c3_characters; cid uuid; amount bigint; free_slot smallint; n text; key text;
begin
 if auth.uid() is null or not c3_private.c3_is_gm() then raise exception 'Forbidden';end if;
 if jsonb_typeof(p_payload) is distinct from 'object' or octet_length(p_payload::text)>8192 then raise exception 'Invalid request';end if;
 if p_action='list' then
  return coalesce((select jsonb_agg(to_jsonb(v)) from (select x.id,x.name,x.race,x.discipline,x.gender,x.slot,x.banned,x.deleted_at,x.updated_at,x.progress,x.region,x.x,x.z,coalesce(p.seen_at>now()-interval '20 seconds',false) online from c3_private.c3_characters x left join c3_private.c3_presence p on p.character_id=x.id order by x.updated_at desc limit 200) v),'[]'::jsonb);
 elsif p_action='audit' then
  return coalesce((select jsonb_agg(to_jsonb(v)) from (select id,character_id,action,detail,created_at from c3_private.c3_gm_audit order by id desc limit 100) v),'[]'::jsonb);
 end if;
 cid:=(p_payload->>'id')::uuid;
 select * into c from c3_private.c3_characters where id=cid for update;
 if not found then raise exception 'Character unavailable';end if;
 if p_action='ban' then
  if (p_payload->>'banned') is null then raise exception 'Invalid ban';end if;
  perform c3_private.c3_gm_ban(cid,(p_payload->>'banned')::boolean);
  return jsonb_build_object('ok',true);
 end if;
 if exists(select 1 from c3_private.c3_presence where character_id=cid and seen_at>now()-interval '20 seconds') then raise exception 'Character online; disconnect first';end if;
 if p_action='restore' then
  if c.deleted_at is null then raise exception 'Not deleted';end if;
  perform pg_advisory_xact_lock(hashtextextended(c.owner_id::text,205));
  select i::smallint into free_slot from generate_series(1,3) i where not exists(select 1 from c3_private.c3_characters x where x.owner_id=c.owner_id and x.slot=i and x.deleted_at is null) order by i limit 1;
  if free_slot is null then raise exception 'All slots occupied';end if;
  update c3_private.c3_characters set deleted_at=null,slot=free_slot,updated_at=now(),revision=revision+1 where id=cid;
 elsif c.deleted_at is not null then raise exception 'Restore character first';
 elsif p_action='rename' then
  n:=trim(p_payload->>'name');
  if n is null or n !~ '^[[:alnum:]_-]{3,24}$' then raise exception 'Invalid name';end if;
  update c3_private.c3_characters set name=n,updated_at=now(),revision=revision+1 where id=cid;
 elsif p_action='home' then
  update c3_private.c3_characters set region='field',x=-5,z=1.7,updated_at=now(),revision=revision+1 where id=cid;
 elsif p_action in ('grant_xp','grant_adena') then
  amount:=(p_payload->>'amount')::bigint;
  if amount is null or amount not between 1 and 1000000 then raise exception 'Amount must be 1–1000000';end if;
  key:=case when p_action='grant_xp' then 'total_xp' else 'adena' end;
  update c3_private.c3_characters set progress=jsonb_set(coalesce(progress,'{}'::jsonb),array[key],to_jsonb(least(2000000000,greatest(0,coalesce((progress->>key)::bigint,0))+amount)),true),updated_at=now(),revision=revision+1 where id=cid;
 else raise exception 'Unknown GM action';
 end if;
 insert into c3_private.c3_gm_audit(gm_id,character_id,action,detail) values(auth.uid(),cid,p_action,p_payload-'id');
 return jsonb_build_object('ok',true);
end $$;
revoke all on function c3_private.c3_gm_0205(text,jsonb) from public,anon,authenticated;
grant execute on function c3_private.c3_gm_0205(text,jsonb) to authenticated;
create function public.c3_gm_0205(p_action text,p_payload jsonb default '{}'::jsonb) returns jsonb
language sql security invoker set search_path='' as $$select c3_private.c3_gm_0205(p_action,p_payload)$$;
revoke all on function public.c3_gm_0205(text,jsonb) from public,anon,authenticated;
grant execute on function public.c3_gm_0205(text,jsonb) to authenticated;
notify pgrst,'reload schema';
