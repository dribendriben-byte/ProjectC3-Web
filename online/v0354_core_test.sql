\set ON_ERROR_STOP on
\ir v0353_pvp_test.sql
\ir v0354_core_candidate.sql
begin;
do $$
declare
 a jsonb; b jsonb; c jsonb; mage jsonb; hit jsonb; crit jsonb; miss jsonb;
begin
 a:=c3_private.c3_v0354_stats('Человек','Ратник','melee','NG',0,'NG',0);
 b:=c3_private.c3_v0354_stats('Человек','Ратник','melee','NG',6,'NG',0);
 c:=c3_private.c3_v0354_stats('Человек','Ратник','melee','NG',0,'C',6);
 mage:=c3_private.c3_v0354_stats('Эльф','Ученик росы','staff','D',0,'NG',0);
 hit:=c3_private.c3_v0354_resolve(a,a,false,0,0.99);
 crit:=c3_private.c3_v0354_resolve(a,a,false,0,0);
 miss:=c3_private.c3_v0354_resolve(a,a,false,0.999,0.99);
 if not (a ?& array['str','dex','con','int','wit','men','p_atk','m_atk','p_def','m_def','accuracy','evasion','attack_speed','cast_speed']) then raise exception 'Missing core stats';end if;
 if (b->>'p_atk')::int<>(a->>'p_atk')::int+12 then raise exception 'Enchant formula invalid';end if;
 if (c->>'p_def')::int<=(a->>'p_def')::int or (c->>'m_def')::int<=(a->>'m_def')::int then raise exception 'Armor invalid';end if;
 if (c3_private.c3_v0354_resolve(b,a,false,0,0.99)->>'damage')::int<=(hit->>'damage')::int then raise exception 'Weapon damage invalid';end if;
 if (c3_private.c3_v0354_resolve(a,c,false,0,0.99)->>'damage')::int>=(hit->>'damage')::int then raise exception 'Armor damage invalid';end if;
 if (crit->>'damage')::int<=(hit->>'damage')::int or not (crit->>'critical')::boolean then raise exception 'Critical invalid';end if;
 if (miss->>'damage')::int<>0 or not (miss->>'miss')::boolean then raise exception 'Miss invalid';end if;
 if (c3_private.c3_v0354_resolve(a,a,true,0,0.99)->>'damage')::int<=(hit->>'damage')::int then raise exception 'Skill invalid';end if;
 if (mage->>'range')::numeric<>8 or not (mage->>'mage')::boolean then raise exception 'Mage invalid';end if;
 if (c3_private.c3_v0354_stats('Человек','Ратник','bow','NG',0,'NG',0)->>'range')::numeric<>10 then raise exception 'Bow invalid';end if;
 if has_table_privilege('authenticated','c3_private.c3_v0354_loadout','INSERT') or has_table_privilege('authenticated','c3_private.c3_v0354_loadout','UPDATE') or has_function_privilege('anon','public.c3_v0354_pvp(text,jsonb)','EXECUTE') or has_function_privilege('authenticated','c3_private.c3_v0354_resolve(jsonb,jsonb,boolean,real,real)','EXECUTE') then raise exception 'Permission invalid';end if;
end $$;
insert into auth.users(id) values ('00000000-0000-0000-0000-000000000001'),('00000000-0000-0000-0000-000000000002');
insert into c3_private.c3_v034_heroes(id,owner_id,slot,name,race,discipline,look,lease,seen_at,x,z,state)
values
 ('10000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000001',1,'CoreA','Человек','Ратник','{}','20000000-0000-0000-0000-000000000001',clock_timestamp(),250,0,'{"equipment":{"Оружие":"c_bow"},"equipped_enchants":{"Оружие":999},"level":999}'),
 ('10000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000002',1,'CoreB','Эльф','Ученик росы','{}','20000000-0000-0000-0000-000000000002',clock_timestamp(),251,0,'{}');
do $$
declare
 a jsonb:='{"id":"10000000-0000-0000-0000-000000000001","lease":"20000000-0000-0000-0000-000000000001"}';
 b jsonb:='{"id":"10000000-0000-0000-0000-000000000002","lease":"20000000-0000-0000-0000-000000000002"}';
 r jsonb; before_stats jsonb; after_stats jsonb;
begin
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 set local role authenticated;
 r:=public.c3_v0354_pvp('enable',a||'{"p_atk":99999,"weapon_rank":999,"damage":99999}'::jsonb);
 before_stats:=r->'stats';
 if before_stats->>'weapon_kind'<>'melee' or (before_stats->>'weapon_rank')::int<>0 then raise exception 'Untrusted equipment accepted';end if;
 begin
  perform public.c3_v0354_pvp('status',b);
  raise exception 'Unauthorized access succeeded';
 exception when others then if sqlerrm<>'Session expired' then raise;end if;end;
 reset role;
 insert into c3_private.c3_v0354_loadout(hero,weapon_kind,weapon_grade,weapon_rank) values((a->>'id')::uuid,'bow','D',6);
 set local role authenticated;
 r:=public.c3_v0354_pvp('status',a);
 after_stats:=r->'stats';
 if (r->>'attack_range')::numeric<>10 or (after_stats->>'p_atk')::int<=(before_stats->>'p_atk')::int then raise exception 'Trusted loadout not applied';end if;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 perform public.c3_v0354_pvp('enable',b);
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 r:=public.c3_v0354_pvp('strike',a||jsonb_build_object('target',b->>'id','damage',99999,'critical',true));
 if (r->>'damage')::int<0 or (r->>'damage')::int>100 or r->>'outcome' not in ('hit','miss','pvp','pk') then raise exception 'Bad attack response';end if;
 begin
  perform public.c3_v0354_pvp('strike',a||jsonb_build_object('target',b->>'id'));
  raise exception 'Cooldown bypass';
 exception when others then if sqlerrm<>'Attack cooldown' then raise;end if;end;
 reset role;
 if (select revision from c3_private.c3_v034_heroes where id=(a->>'id')::uuid)<>0 then raise exception 'PvE revision changed';end if;
 if (select state->'equipped_enchants'->>'Оружие' from c3_private.c3_v034_heroes where id=(a->>'id')::uuid)<>'999' then raise exception 'PvE snapshot changed';end if;
 raise notice 'C3 CORE 0354 PASS: characteristics, gear, critical, miss, class, trusted loadout, permission, live combat, cooldown, preserved PvE';
end $$;
rollback;
