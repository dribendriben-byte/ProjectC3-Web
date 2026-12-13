\set ON_ERROR_STOP on
\ir v0354_rules_test.sql
\ir v0354_motion_candidate.sql
begin;
do $$
begin
 if not (c3_private.c3_v0354_motion_step(3,1,8)->>'valid')::boolean then raise exception 'Walking rejected';end if;
 if (c3_private.c3_v0354_motion_step(14,99,15)->>'valid')::boolean then raise exception 'Burst cap bypass';end if;
 if (c3_private.c3_v0354_motion_step(0,0.1,3)->>'valid')::boolean then raise exception 'Rapid tick bypass';end if;
 if not c3_private.c3_v0354_segment_rect(0,0,10,0,4,6,-1,1) or c3_private.c3_v0354_segment_rect(0,2,10,2,4,6,-1,1) then raise exception 'Horizontal LOS invalid';end if;
 if not c3_private.c3_v0354_segment_rect(5,-5,5,5,4,6,-1,1) or c3_private.c3_v0354_segment_rect(8,-5,8,5,4,6,-1,1) then raise exception 'Vertical LOS invalid';end if;
 if not c3_private.c3_v0354_segment_rect(0,0,4,1,4,6,-1,1) or c3_private.c3_v0354_segment_rect(0,0,3,0,4,6,-1,1) then raise exception 'Edge LOS invalid';end if;
 if c3_private.c3_v0354_clear_shot(224,41,227,38) then raise exception 'Town corner bypass';end if;
 if has_table_privilege('authenticated','c3_private.c3_v0354_motion','UPDATE') or has_table_privilege('authenticated','c3_private.c3_v0354_blockers','INSERT') then raise exception 'Direct geometry/motion access';end if;
end $$;
insert into auth.users(id) values ('00000000-0000-0000-0000-000000000001'),('00000000-0000-0000-0000-000000000002');
insert into c3_private.c3_v034_heroes(id,owner_id,slot,name,race,discipline,look,lease,seen_at,x,z)
values
 ('10000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000001',1,'MotionA','Человек','Ратник','{}','20000000-0000-0000-0000-000000000001',clock_timestamp(),250,0),
 ('10000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000002',1,'MotionB','Эльф','Страж','{}','20000000-0000-0000-0000-000000000002',clock_timestamp(),252,0);
create function pg_temp.expect_motion_error(action text,p jsonb,expected text) returns void language plpgsql as $$
begin
 begin
  perform public.c3_v0354_pvp(action,p);
  raise exception 'Unexpected success: %',expected;
 exception when others then if sqlerrm<>expected then raise;end if;end;
end $$;
do $$
declare
 a jsonb:='{"id":"10000000-0000-0000-0000-000000000001","lease":"20000000-0000-0000-0000-000000000001"}';
 b jsonb:='{"id":"10000000-0000-0000-0000-000000000002","lease":"20000000-0000-0000-0000-000000000002"}';
 r jsonb;
begin
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 set local role authenticated;
 perform public.c3_v0354_pvp('enable',a);
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 perform public.c3_v0354_pvp('enable',b);
 reset role;
 -- Exercise actual legacy tick endpoint with a forged jump; it remains compatible.
 set local role authenticated;
 perform public.c3_v034('tick',b||'{"x":290,"z":0,"heading":0,"gear":{}}'::jsonb);
 perform public.c3_v034('tick',b||'{"x":252,"z":0,"heading":0,"gear":{}}'::jsonb);
 r:=public.c3_v0354_pvp('status',b);
 if not (r->>'motion_blocked')::boolean then raise exception 'Jump not detected';end if;
 perform pg_temp.expect_motion_error('strike',b||jsonb_build_object('target',a->>'id'),'Movement verification');
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 perform pg_temp.expect_motion_error('strike',a||jsonb_build_object('target',b->>'id'),'Movement verification');
 reset role;
 update c3_private.c3_v034_heroes set lease='20000000-0000-0000-0000-000000000003' where id=(b->>'id')::uuid;
 b:=b||'{"lease":"20000000-0000-0000-0000-000000000003"}'::jsonb;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 set local role authenticated;
 perform pg_temp.expect_motion_error('enable',b,'Movement verification');
 reset role;
 update c3_private.c3_v0354_motion set blocked_until=clock_timestamp()-interval '1 second' where hero=(b->>'id')::uuid;
 insert into c3_private.c3_v0354_blockers values('test wall',251,251.2,-1,1);
 set local role authenticated;
 perform public.c3_v0354_pvp('enable',b);
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 perform pg_temp.expect_motion_error('strike',a||jsonb_build_object('target',b->>'id'),'Line of sight blocked');
 r:=public.c3_v0354_pvp('status',a);
 if coalesce((r->'nearby'->0->>'attackable')::boolean,true) then raise exception 'Blocked target advertised';end if;
 reset role;
 delete from c3_private.c3_v0354_blockers where name='test wall';
 set local role authenticated;
 r:=public.c3_v0354_pvp('strike',a||jsonb_build_object('target',b->>'id'));
 if r->>'outcome' not in ('hit','miss','pvp','pk') then raise exception 'Clear attack rejected';end if;
 reset role;
 if exists(select 1 from c3_private.c3_v034_heroes where state<>'{}'::jsonb or revision<>0) then raise exception 'PvE state changed';end if;
 raise notice 'C3 MOTION 0354 PASS: movement budget, burst, legacy tick, reconnect, protected corner, wall LOS, clear shot, PvE unchanged';
end $$;
rollback;
