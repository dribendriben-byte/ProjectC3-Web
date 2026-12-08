\set ON_ERROR_STOP on
\ir v0352_pvp_test.sql
\ir v0353_pvp_candidate.sql
begin;
insert into auth.users(id) values
 ('00000000-0000-0000-0000-000000000001'),('00000000-0000-0000-0000-000000000002');
insert into c3_private.c3_v034_heroes(id,owner_id,slot,name,race,discipline,look,lease,seen_at,x,z)
values
 ('10000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000001',1,'Mage','Человек','Ученик чар','{}','20000000-0000-0000-0000-000000000001',clock_timestamp(),250,0),
 ('10000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000002',1,'Fighter','Человек','Ратник','{}','20000000-0000-0000-0000-000000000002',clock_timestamp(),257,0);
create function pg_temp.expect_353_error(a text,p jsonb,expected text) returns void language plpgsql as $$
begin
 begin
  perform public.c3_v0353_pvp(a,p);
  raise exception 'Unexpected success: %',expected;
 exception when others then
  if sqlerrm<>expected then raise;end if;
 end;
end $$;
do $$
declare
 a jsonb:='{"id":"10000000-0000-0000-0000-000000000001","lease":"20000000-0000-0000-0000-000000000001"}';
 b jsonb:='{"id":"10000000-0000-0000-0000-000000000002","lease":"20000000-0000-0000-0000-000000000002"}';
 atob jsonb:=a||jsonb_build_object('target',b->>'id');
 btoa jsonb:=b||jsonb_build_object('target',a->>'id');
 r jsonb;
begin
 if has_function_privilege('anon','public.c3_v0353_pvp(text,jsonb)','EXECUTE') or has_table_privilege('authenticated','c3_private.c3_v0352_pvp','UPDATE') then raise exception 'Permissions invalid';end if;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 set local role authenticated;
 perform pg_temp.expect_353_error('status',b,'Session expired');
 r:=public.c3_v0353_pvp('enable',a);
 if (r->>'attack_range')::real<>8 or r->>'skill_name'<>'Arcane Bolt' then raise exception 'Mage profile invalid';end if;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 r:=public.c3_v0353_pvp('enable',b);
 if (r->>'attack_range')::real<>3.2::real then raise exception 'Melee profile invalid';end if;
 perform pg_temp.expect_353_error('strike',btoa,'Target too far');
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 r:=public.c3_v0353_pvp('skill',atob||'{"damage":99999,"range":999,"skill_name":"fake"}'::jsonb);
 if (r->>'damage')::int<>26 or (r->'nearby'->0->>'hp')::int<>74 or (r->>'skill_ready')::boolean then raise exception 'Skill validation invalid';end if;
 perform pg_temp.expect_353_error('strike',atob,'Attack cooldown');
 reset role;
 update c3_private.c3_v0352_pvp set hit_at=clock_timestamp()-interval '2 seconds' where hero=(a->>'id')::uuid;
 set local role authenticated;
 perform pg_temp.expect_353_error('skill',atob,'Skill cooldown');
 r:=public.c3_v0353_pvp('strike',atob);
 if (r->>'damage')::int<>14 then raise exception 'Mage attack invalid';end if;
 reset role;
 update c3_private.c3_v034_heroes set x=251 where id=(b->>'id')::uuid;
 update c3_private.c3_v0352_pvp set karma=100,pk=1,hp=20,hit_at=null where hero=(a->>'id')::uuid;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 set local role authenticated;
 r:=public.c3_v0353_pvp('skill',btoa);
 if r->>'outcome'<>'pvp' or (r->>'damage')::int<>20 then raise exception 'Melee defeat invalid';end if;
 reset role;
 update c3_private.c3_v0352_pvp set recover_at=clock_timestamp()-interval '1 second' where hero=(a->>'id')::uuid;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 set local role authenticated;
 r:=public.c3_v0353_pvp('recover',a);
 if (r->>'karma')::int<>75 or (r->>'pk')::int<>1 or (r->>'hp')::int<>100 then raise exception 'Karma recovery invalid';end if;
 perform pg_temp.expect_353_error('recover',a,'Recovery unavailable');
 reset role;
 if exists(select 1 from c3_private.c3_v034_heroes where state<>'{}'::jsonb or revision<>0) then raise exception 'PvE state changed';end if;
 raise notice 'C3 PVP 0353 PASS: regression, class range, skill cooldown, shared cooldown, forged damage, karma, unchanged PvE';
end $$;
rollback;
