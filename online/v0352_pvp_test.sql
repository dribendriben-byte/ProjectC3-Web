\set ON_ERROR_STOP on
\ir v0351_duel_test.sql
\ir v0352_pvp_candidate.sql
begin;
insert into auth.users(id) values
 ('00000000-0000-0000-0000-000000000001'),('00000000-0000-0000-0000-000000000002'),('00000000-0000-0000-0000-000000000003');
insert into c3_private.c3_v034_heroes(id,owner_id,slot,name,race,discipline,look,lease,seen_at,x,z)
values
 ('10000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000001',1,'PvPA','Человек','Ратник','{}','20000000-0000-0000-0000-000000000001',clock_timestamp(),250,0),
 ('10000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000002',1,'PvPB','Человек','Ратник','{}','20000000-0000-0000-0000-000000000002',clock_timestamp(),251,0),
 ('10000000-0000-0000-0000-000000000003','00000000-0000-0000-0000-000000000003',1,'PvPC','Человек','Ратник','{}','20000000-0000-0000-0000-000000000003',clock_timestamp(),252,0);
create function pg_temp.expect_pvp_error(a text,p jsonb,expected text) returns void language plpgsql as $$
begin
 begin
  perform public.c3_v0352_pvp(a,p);
  raise exception 'Test unexpectedly succeeded: %',expected;
 exception when others then
  if sqlerrm<>expected then raise;end if;
 end;
end $$;
do $$
declare
 a jsonb:='{"id":"10000000-0000-0000-0000-000000000001","lease":"20000000-0000-0000-0000-000000000001"}';
 b jsonb:='{"id":"10000000-0000-0000-0000-000000000002","lease":"20000000-0000-0000-0000-000000000002"}';
 c jsonb:='{"id":"10000000-0000-0000-0000-000000000003","lease":"20000000-0000-0000-0000-000000000003"}';
 atob jsonb:=a||jsonb_build_object('target',b->>'id');
 btoa jsonb:=b||jsonb_build_object('target',a->>'id');
 r jsonb;
begin
 if has_function_privilege('anon','public.c3_v0352_pvp(text,jsonb)','EXECUTE') or
 has_table_privilege('authenticated','c3_private.c3_v0352_pvp','SELECT') or
 has_table_privilege('authenticated','c3_private.c3_v0352_pvp','UPDATE') then raise exception 'Direct access';end if;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 set local role authenticated;
 perform pg_temp.expect_pvp_error('status',b,'Session expired');
 perform pg_temp.expect_pvp_error('status',a||jsonb_build_object('lease',b->>'lease'),'Session expired');
 perform pg_temp.expect_pvp_error('strike',atob,'PvP disabled or defeated');
 reset role;
 update c3_private.c3_v034_heroes set x=180 where id=(a->>'id')::uuid;
 set local role authenticated;
 perform pg_temp.expect_pvp_error('enable',a,'Safe zone');
 reset role;
 update c3_private.c3_v034_heroes set x=250 where id=(a->>'id')::uuid;
 set local role authenticated;
 r:=public.c3_v0352_pvp('enable',a);
 if not (r->>'enabled')::boolean or r->>'color'<>'white' then raise exception 'Bad enable';end if;
 perform pg_temp.expect_pvp_error('strike',atob,'Target not participating');
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 perform public.c3_v0352_pvp('enable',b);
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 reset role;
 update c3_private.c3_v034_heroes set party='30000000-0000-0000-0000-000000000001' where id in ((a->>'id')::uuid,(b->>'id')::uuid);
 set local role authenticated;
 perform pg_temp.expect_pvp_error('strike',atob,'Party member');
 reset role;
 update c3_private.c3_v034_heroes set party=null where id in ((a->>'id')::uuid,(b->>'id')::uuid);
 update c3_private.c3_v034_heroes set x=260 where id=(b->>'id')::uuid;
 set local role authenticated;
 perform pg_temp.expect_pvp_error('strike',atob,'Target too far');
 reset role;
 update c3_private.c3_v034_heroes set x=251 where id=(b->>'id')::uuid;
 set local role authenticated;
 r:=public.c3_v0352_pvp('strike',atob||'{"damage":9999,"karma":0}'::jsonb);
 if r->>'color'<>'purple' or r->>'outcome'<>'hit' or (r->'nearby'->0->>'hp')::int<>80 then raise exception 'Damage or flag invalid';end if;
 perform pg_temp.expect_pvp_error('strike',atob,'Attack cooldown');
 perform pg_temp.expect_pvp_error('disable',a,'Combat lock');
 reset role;
 for i in 1..4 loop
  update c3_private.c3_v0352_pvp set hit_at=clock_timestamp()-interval '2 seconds' where hero=(a->>'id')::uuid;
  set local role authenticated;
  r:=public.c3_v0352_pvp('strike',atob);
  reset role;
 end loop;
 if r->>'outcome'<>'pk' or r->>'color'<>'red' or (r->>'pk')::int<>1 or (r->>'karma')::int<>100 or (r->>'pvp')::int<>0 then raise exception 'PK classification invalid';end if;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 set local role authenticated;
 perform pg_temp.expect_pvp_error('strike',btoa,'PvP disabled or defeated');
 perform pg_temp.expect_pvp_error('recover',b,'Recovery unavailable');
 reset role;
 update c3_private.c3_v0352_pvp set recover_at=clock_timestamp()-interval '1 second' where hero=(b->>'id')::uuid;
 set local role authenticated;
 r:=public.c3_v0352_pvp('recover',b);
 if (r->>'hp')::int<>100 or not (r->>'immune')::boolean then raise exception 'Recovery invalid';end if;
 perform pg_temp.expect_pvp_error('strike',btoa,'Recovery protection');
 reset role;
 update c3_private.c3_v0352_pvp set immune_until=clock_timestamp()-interval '1 second' where hero=(b->>'id')::uuid;
 for i in 1..5 loop
  update c3_private.c3_v0352_pvp set hit_at=clock_timestamp()-interval '2 seconds' where hero=(b->>'id')::uuid;
  set local role authenticated;
  r:=public.c3_v0352_pvp('strike',btoa);
  reset role;
 end loop;
 if r->>'outcome'<>'pvp' or (r->>'pvp')::int<>1 or (r->>'pk')::int<>0 or (r->>'karma')::int<>0 then raise exception 'PvP classification invalid';end if;
 -- A fresh session cannot reuse the prior opt-in, but keeps the server's counters.
 update c3_private.c3_v034_heroes set lease='20000000-0000-0000-0000-000000000004' where id=(a->>'id')::uuid;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 set local role authenticated;
 perform pg_temp.expect_pvp_error('status',a,'Session expired');
 r:=public.c3_v0352_pvp('status',a||'{"lease":"20000000-0000-0000-0000-000000000004"}'::jsonb);
 reset role;
 if (r->>'enabled')::boolean or r->>'color'<>'red' or (r->>'pk')::int<>1 or (r->>'karma')::int<>100 then raise exception 'Persistence invalid';end if;
 if exists(select 1 from c3_private.c3_v034_heroes where state<>'{}'::jsonb or revision<>0) then raise exception 'PvE state changed';end if;
 if c3_private.c3_v0352_color(0,clock_timestamp()-interval '1 second',clock_timestamp())<>'white' then raise exception 'Flag expiry invalid';end if;
 raise notice 'C3 FIELD PVP 0352 PASS: auth, consent, party, safe zone, range, damage, cooldown, flag expiry, PK, PvP, recovery, persistent karma, unchanged PvE';
end $$;
rollback;
