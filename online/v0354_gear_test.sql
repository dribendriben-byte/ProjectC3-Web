\set ON_ERROR_STOP on
\ir v0354_core_test.sql
\ir v0354_gear_candidate.sql
begin;
insert into auth.users(id) values ('00000000-0000-0000-0000-000000000001'),('00000000-0000-0000-0000-000000000002');
insert into c3_private.c3_v034_heroes(id,owner_id,slot,name,race,discipline,look,lease,seen_at,x,z,state)
values
 ('10000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000001',1,'GearA','Человек','Ратник','{}','20000000-0000-0000-0000-000000000001',clock_timestamp(),180,0,'{"equipment":{"Оружие":"c_bow"},"equipped_enchants":{"Оружие":999}}'),
 ('10000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000002',1,'GearB','Эльф','Ученик росы','{}','20000000-0000-0000-0000-000000000002',clock_timestamp(),180,0,'{}');
create function pg_temp.expect_gear_error(action text,p jsonb,expected text) returns void language plpgsql as $$
begin
 begin
  perform public.c3_v0354_gear(action,p);
  raise exception 'Unexpected success: %',expected;
 exception when others then if sqlerrm<>expected then raise;end if;end;
end $$;
do $$
declare
 a jsonb:='{"id":"10000000-0000-0000-0000-000000000001","lease":"20000000-0000-0000-0000-000000000001"}';
 b jsonb:='{"id":"10000000-0000-0000-0000-000000000002","lease":"20000000-0000-0000-0000-000000000002"}';
 r jsonb; bow uuid; sword uuid; staff uuid; armor uuid; orig int; request_id uuid:='30000000-0000-0000-0000-000000000001'; p jsonb;
begin
 if has_function_privilege('anon','public.c3_v0354_gear(text,jsonb)','EXECUTE') or has_table_privilege('authenticated','c3_private.c3_v0354_items','UPDATE') or has_table_privilege('authenticated','c3_private.c3_v0354_scrolls','INSERT') then raise exception 'Permission invalid';end if;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 set local role authenticated;
 perform pg_temp.expect_gear_error('status',b,'Session expired');
 r:=public.c3_v0354_gear('status',a);
 if jsonb_array_length(r->'items')<>3 or (r->'stats'->>'weapon_rank')::int<>0 then raise exception 'Starter kit invalid';end if;
 select (i->>'id')::uuid into bow from jsonb_array_elements(r->'items') i where i->>'kind'='bow';
 select (i->>'id')::uuid into sword from jsonb_array_elements(r->'items') i where i->>'kind'='melee';
 select (i->>'id')::uuid into armor from jsonb_array_elements(r->'items') i where i->>'kind'='armor';
 r:=public.c3_v0354_gear('status',a);
 if jsonb_array_length(r->'items')<>3 then raise exception 'Duplicate starter gear';end if;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 r:=public.c3_v0354_gear('status',b);
 select (i->>'id')::uuid into staff from jsonb_array_elements(r->'items') i where i->>'kind'='staff';
 if jsonb_array_length(r->'items')<>2 then raise exception 'Mage kit invalid';end if;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 perform pg_temp.expect_gear_error('equip',a||jsonb_build_object('item',staff),'Item not owned');
 r:=public.c3_v0354_gear('equip',a||jsonb_build_object('item',bow,'grade','C','rank',999));
 if r->'stats'->>'weapon_kind'<>'bow' or r->'stats'->>'weapon_grade'<>'NG' or (r->'stats'->>'range')::numeric<>10 then raise exception 'Equip projection invalid';end if;
 orig:=(r->'stats'->>'p_atk')::int;
 p:=a||jsonb_build_object('item',bow,'request',request_id,'rank',999,'roll',0);
 r:=public.c3_v0354_gear('enchant',p);
 if not (r->'result'->>'success')::boolean or (r->'stats'->>'p_atk')::int<>orig+2 then raise exception 'Enchant invalid';end if;
 r:=public.c3_v0354_gear('enchant',p);
 if not (r->'result'->>'replayed')::boolean or (r->'stats'->>'weapon_rank')::int<>1 then raise exception 'Replay invalid';end if;
 perform pg_temp.expect_gear_error('enchant',a||jsonb_build_object('item',armor,'request',request_id),'Request already used');
 perform public.c3_v0354_gear('enchant',a||jsonb_build_object('item',bow,'request','30000000-0000-0000-0000-000000000002'));
 r:=public.c3_v0354_gear('enchant',a||jsonb_build_object('item',bow,'request','30000000-0000-0000-0000-000000000003'));
 if (r->'stats'->>'weapon_rank')::int<>3 then raise exception 'Safe enchants invalid';end if;
 perform pg_temp.expect_gear_error('enchant',a||jsonb_build_object('item',bow,'request','30000000-0000-0000-0000-000000000004'),'No matching scroll');
 r:=public.c3_v0354_gear('equip',a||jsonb_build_object('item',sword));
 if (r->'stats'->>'weapon_rank')::int<>0 then raise exception 'Rank copied between items';end if;
 r:=public.c3_v0354_gear('equip',a||jsonb_build_object('item',bow));
 if (r->'stats'->>'weapon_rank')::int<>3 then raise exception 'Rank lost';end if;
 r:=public.c3_v0354_pvp('status',a);
 if (r->'stats'->>'weapon_rank')::int<>3 then raise exception 'PvP gear not synchronized';end if;
 reset role;
 update c3_private.c3_v034_heroes set x=250 where id=(a->>'id')::uuid;
 set local role authenticated;
 perform pg_temp.expect_gear_error('equip',a||jsonb_build_object('item',sword),'Town only');
 perform public.c3_v0354_pvp('enable',a);
 reset role;
 update c3_private.c3_v034_heroes set x=180 where id=(a->>'id')::uuid;
 set local role authenticated;
 perform pg_temp.expect_gear_error('equip',a||jsonb_build_object('item',sword),'Combat lock');
 reset role;
 if (select amount from c3_private.c3_v0354_scrolls where hero=(a->>'id')::uuid and grade='NG' and slot='weapon')<>0 then raise exception 'Scroll balance invalid';end if;
 if (select state->'equipped_enchants'->>'Оружие' from c3_private.c3_v034_heroes where id=(a->>'id')::uuid)<>'999' then raise exception 'Legacy state changed';end if;
 raise notice 'C3 GEAR 0354 PASS: once-only kit, ownership, equip, per-copy rank, scroll consumption, replay, town and combat locks, PvP stats, legacy state';
end $$;
rollback;
