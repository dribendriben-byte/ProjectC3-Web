\set ON_ERROR_STOP on
-- Disposable database only. Recreate the minimal Auth contract used by the real baseline.
create role anon nologin;
create role authenticated nologin;
create schema auth;
create schema c3_private;
grant usage on schema auth,c3_private to authenticated;
create table auth.users(id uuid primary key);
create function auth.uid() returns uuid language sql stable as
$$ select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid $$;
create function c3_private.c3_alpha_allowed() returns boolean language sql stable as $$ select auth.uid() is not null $$;
create function c3_private.c3_is_gm() returns boolean language sql stable as $$ select false $$;
\ir v034_backend.sql
\ir v0351_duel_candidate.sql
begin;
insert into auth.users(id) values
 ('00000000-0000-0000-0000-000000000001'),('00000000-0000-0000-0000-000000000002'),('00000000-0000-0000-0000-000000000003');
insert into c3_private.c3_v034_heroes(id,owner_id,slot,name,race,discipline,look,lease,seen_at,x,z)
values
 ('10000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000001',1,'DuelA','Человек','Ратник','{}','20000000-0000-0000-0000-000000000001',clock_timestamp(),250,0),
 ('10000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000002',1,'DuelB','Человек','Ратник','{}','20000000-0000-0000-0000-000000000002',clock_timestamp(),251,0),
 ('10000000-0000-0000-0000-000000000003','00000000-0000-0000-0000-000000000003',1,'DuelC','Человек','Ратник','{}','20000000-0000-0000-0000-000000000003',clock_timestamp(),252,0);
create function pg_temp.expect_duel_error(a text,p jsonb,expected text) returns void language plpgsql as $$
begin
 begin
  perform public.c3_v0351_duel(a,p);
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
 target jsonb:=jsonb_build_object('target',b->>'id');
 m jsonb; r jsonb;
begin
 if has_function_privilege('anon','public.c3_v0351_duel(text,jsonb)','EXECUTE') or
 has_table_privilege('authenticated','c3_private.c3_v0351_duels','SELECT') then
  raise exception 'Unsafe direct permissions';
 end if;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 set local role authenticated;
 perform pg_temp.expect_duel_error('status',b,'Session expired');
 perform pg_temp.expect_duel_error('status',a||jsonb_build_object('lease',b->>'lease'),'Session expired');
 reset role;
 update c3_private.c3_v034_heroes set x=180 where id=(b->>'id')::uuid;
 set local role authenticated;
 perform pg_temp.expect_duel_error('challenge',a||target,'Safe zone');
 reset role;
 update c3_private.c3_v034_heroes set x=270 where id=(b->>'id')::uuid;
 set local role authenticated;
 perform pg_temp.expect_duel_error('challenge',a||target,'Target too far');
 reset role;
 update c3_private.c3_v034_heroes set x=251 where id=(b->>'id')::uuid;
 set local role authenticated;
 r:=public.c3_v0351_duel('challenge',a||target);
 if r->>'phase'<>'pending' or (r->>'hp')::int<>100 then raise exception 'Bad challenge';end if;
 m:=jsonb_build_object('match',r->>'match');
 perform pg_temp.expect_duel_error('strike',a||m,'Duel not accepted');
 perform pg_temp.expect_duel_error('accept',a||m,'Only invited player may accept');
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000003',true);
 perform pg_temp.expect_duel_error('accept',c||m,'Duel unavailable');
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 r:=public.c3_v0351_duel('accept',b||m);
 if r->>'phase'<>'active' then raise exception 'Bad accept';end if;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 r:=public.c3_v0351_duel('strike',a||m||'{"damage":99999,"hp":99999}'::jsonb);
 if (r->>'opponent_hp')::int<>80 or (r->>'hp')::int<>100 then raise exception 'Client-controlled damage';end if;
 perform pg_temp.expect_duel_error('strike',a||m,'Attack cooldown');
 reset role;
 update c3_private.c3_v034_heroes set x=255 where id=(b->>'id')::uuid;
 set local role authenticated;
 perform pg_temp.expect_duel_error('strike',a||m,'Target too far');
 reset role;
 update c3_private.c3_v034_heroes set x=251 where id=(b->>'id')::uuid;
 for i in 1..4 loop
  update c3_private.c3_v0351_duels set challenger_hit_at=clock_timestamp()-interval '2 seconds' where id=(m->>'match')::uuid;
  set local role authenticated;
  r:=public.c3_v0351_duel('strike',a||m);
  reset role;
 end loop;
 if r->>'phase'<>'finished' or r->>'winner'<>a->>'id' or (r->>'opponent_hp')::int<>0 then raise exception 'Victory wrong';end if;
 if exists(select 1 from c3_private.c3_v034_heroes where state<>'{}'::jsonb or revision<>0) then raise exception 'PvE state changed';end if;
 raise notice 'C3 DUEL 0351 PASS: permissions, ownership, lease, consent, safe zone, range, fixed damage, cooldown, victory, unchanged PvE';
end $$;
rollback;
