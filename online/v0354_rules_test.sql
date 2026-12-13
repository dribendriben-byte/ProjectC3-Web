\set ON_ERROR_STOP on
\ir v0354_gear_test.sql
\ir v0354_rules_candidate.sql
begin;
insert into auth.users(id) values ('00000000-0000-0000-0000-000000000001'),('00000000-0000-0000-0000-000000000002'),('00000000-0000-0000-0000-000000000003');
insert into c3_private.c3_v034_heroes(id,owner_id,slot,name,race,discipline,look,lease,seen_at,x,z)
values
 ('10000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000001',1,'RuleA','Человек','Ратник','{}','20000000-0000-0000-0000-000000000001',clock_timestamp(),250,0),
 ('10000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000002',1,'RuleB','Эльф','Страж','{}','20000000-0000-0000-0000-000000000002',clock_timestamp(),251,0),
 ('10000000-0000-0000-0000-000000000003','00000000-0000-0000-0000-000000000003',1,'RuleC','Человек','Ратник','{}','20000000-0000-0000-0000-000000000003',clock_timestamp(),252,0);
create function pg_temp.expect_rules_error(version int,action text,p jsonb,expected text) returns void language plpgsql as $$
begin
 begin
  case version
   when 352 then perform public.c3_v0352_pvp(action,p);
   when 353 then perform public.c3_v0353_pvp(action,p);
   when 354 then perform public.c3_v0354_pvp(action,p);
   when 351 then perform public.c3_v0351_duel(action,p);
   when 1353 then perform c3_private.c3_v0353_pvp_rpc(action,p);
   else raise exception 'Unexpected version';
  end case;
  raise exception 'Unexpected success: %',expected;
 exception when others then if sqlerrm<>expected then raise;end if;end;
end $$;
do $$
declare
 a jsonb:='{"id":"10000000-0000-0000-0000-000000000001","lease":"20000000-0000-0000-0000-000000000001"}';
 b jsonb:='{"id":"10000000-0000-0000-0000-000000000002","lease":"20000000-0000-0000-0000-000000000002"}';
 c jsonb:='{"id":"10000000-0000-0000-0000-000000000003","lease":"20000000-0000-0000-0000-000000000003"}';
 r jsonb; match_id text;
begin
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 set local role authenticated;
 r:=public.c3_v0354_pvp('enable',a);
 if (r->>'ruleset')::int<>1 or not (r->>'enabled')::boolean then raise exception 'Core enable invalid';end if;
 r:=public.c3_v0353_pvp('status',a);
 if (r->>'enabled')::boolean or (r->>'ruleset_matches')::boolean then raise exception 'Legacy status invalid';end if;
 perform pg_temp.expect_rules_error(352,'disable',a,'PvP ruleset mismatch');
 perform pg_temp.expect_rules_error(353,'enable',a,'PvP ruleset mismatch');
 perform pg_temp.expect_rules_error(1353,'strike',a||jsonb_build_object('target',b->>'id'),'PvP ruleset mismatch');
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 r:=public.c3_v0353_pvp('enable',b);
 if jsonb_array_length(r->'nearby')<>0 then raise exception 'Core visible to legacy pool';end if;
 perform pg_temp.expect_rules_error(353,'strike',b||jsonb_build_object('target',a->>'id'),'Target not participating');
 perform pg_temp.expect_rules_error(354,'skill',b||jsonb_build_object('target',a->>'id'),'PvP ruleset mismatch');
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 perform pg_temp.expect_rules_error(354,'strike',a||jsonb_build_object('target',b->>'id'),'Target not participating');
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000003',true);
 perform pg_temp.expect_rules_error(351,'challenge',c||jsonb_build_object('target',a->>'id'),'Field PvP in progress');
 perform public.c3_v0354_pvp('enable',c);
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 r:=public.c3_v0354_pvp('strike',a||jsonb_build_object('target',c->>'id'));
 if r->>'outcome' not in ('hit','miss','pvp','pk') then raise exception 'Same-pool attack failed';end if;
 perform pg_temp.expect_rules_error(354,'disable',a,'Combat lock');
 reset role;
 -- Relog cannot bypass the combat lock or use another RPC on the defeated character.
 update c3_private.c3_v034_heroes set lease='20000000-0000-0000-0000-000000000004' where id=(a->>'id')::uuid;
 a:=a||'{"lease":"20000000-0000-0000-0000-000000000004"}'::jsonb;
 set local role authenticated;
 perform pg_temp.expect_rules_error(353,'enable',a,'PvP ruleset mismatch');
 reset role;
 update c3_private.c3_v0352_pvp set enabled=false,combat_until=clock_timestamp()-interval '1 second',flag_until=clock_timestamp()-interval '1 second',hp=0,recover_at=clock_timestamp()-interval '1 second',karma=100,pk=2 where hero=(a->>'id')::uuid;
 set local role authenticated;
 perform pg_temp.expect_rules_error(353,'enable',a,'PvP ruleset mismatch');
 perform pg_temp.expect_rules_error(352,'recover',a,'PvP ruleset mismatch');
 r:=public.c3_v0354_pvp('recover',a);
 if (r->>'karma')::int<>75 or (r->>'pk')::int<>2 then raise exception 'Recovery or counters invalid';end if;
 r:=public.c3_v0353_pvp('enable',a);
 if (r->>'ruleset')::int<>0 or (r->>'karma')::int<>75 or (r->>'pk')::int<>2 then raise exception 'Safe transition invalid';end if;
 reset role;
 if exists(select 1 from c3_private.c3_v034_heroes where state<>'{}'::jsonb or revision<>0) then raise exception 'PvE state changed';end if;
 raise notice 'C3 RULES 0354 PASS: legacy isolation, direct RPC guard, cross-pool attack, duel lock, reconnect, recovery, counters';
end $$;
rollback;
