-- v0.35.4 candidate: authoritative base characteristics and equipment bonuses.
-- Alpha tuning, not a literal recreation of retail formulas.
-- Legacy clients cannot write to these tables; no automatic import of untrusted snapshots.
create table c3_private.c3_v0354_loadout(
 hero uuid primary key references c3_private.c3_v034_heroes(id) on delete cascade,
 weapon_kind text not null default 'melee' check(weapon_kind in ('melee','bow','staff')),
 weapon_grade text not null default 'NG' check(weapon_grade in ('NG','D','C')),
 weapon_rank integer not null default 0 check(weapon_rank between 0 and 10),
 armor_grade text not null default 'NG' check(armor_grade in ('NG','D','C')),
 armor_rank integer not null default 0 check(armor_rank between 0 and 10)
);
alter table c3_private.c3_v0354_loadout enable row level security;
revoke all on c3_private.c3_v0354_loadout from public,anon,authenticated;

create function c3_private.c3_v0354_stats(race text,discipline text,kind text,wgrade text,wrank int,agrade text,arank int)
returns jsonb language plpgsql immutable security invoker set search_path='' as $$
declare
 mage boolean:=discipline in ('Ученик чар','Ученик росы','Ученик сумерек','Ученик духов');
 v_str int; v_dex int; v_con int; v_int int; v_wit int; v_men int;
 wp int; armor int; physical int; magical int; pd int; md int;
begin
 -- Deliberately compact alpha values; fighter/mystic and race both matter.
 case race
 when 'Эльф' then v_str:=38;v_dex:=38;v_con:=36;v_int:=39;v_wit:=24;v_men:=40;
 when 'Тёмный эльф' then v_str:=44;v_dex:=34;v_con:=32;v_int:=44;v_wit:=20;v_men:=38;
 when 'Орк' then v_str:=46;v_dex:=26;v_con:=47;v_int:=36;v_wit:=18;v_men:=42;
 when 'Гном' then v_str:=40;v_dex:=29;v_con:=45;v_int:=30;v_wit:=17;v_men:=35;
 else v_str:=40;v_dex:=32;v_con:=43;v_int:=41;v_wit:=20;v_men:=39;
 end case;
 if mage then v_str:=v_str-12;v_con:=v_con-8;v_int:=v_int+5;v_wit:=v_wit+3; end if;
 wp:=case wgrade when 'C' then 24 when 'D' then 13 else 3 end+2*greatest(0,least(10,coalesce(wrank,0)));
 armor:=case agrade when 'C' then 11 when 'D' then 6 else 2 end+greatest(0,least(10,coalesce(arank,0)));
 physical:=v_str+wp;
 magical:=v_int+case when kind='staff' then wp else wp/3 end;
 pd:=v_con+2*armor;
 md:=v_men+armor;
 return jsonb_build_object('str',v_str,'dex',v_dex,'con',v_con,'int',v_int,'wit',v_wit,'men',v_men,
 'p_atk',physical,'m_atk',magical,'p_def',pd,'m_def',md,'accuracy',70+v_dex,'evasion',v_dex,
 'crit_pct',least(25,5+v_dex/4),'magic_crit_pct',least(20,3+v_wit/4),
 'attack_speed',round(1000.0/(case when kind='bow' then 2000 else 1800 end-v_dex*10),3),
 'cast_speed',round(1000.0/(1800-v_wit*15),3),
 'attack_ms',case when mage then 1800-v_wit*15 else (case when kind='bow' then 2000 else 1800 end-v_dex*10) end,
 'range',case when mage then 8.0 when kind='bow' then 10.0 else 3.2 end,
 'mage',mage,'weapon_kind',kind,'weapon_grade',wgrade,'weapon_rank',wrank,'armor_grade',agrade,'armor_rank',arank);
end $$;
revoke all on function c3_private.c3_v0354_stats(text,text,text,text,int,text,int) from public,anon,authenticated;

create function c3_private.c3_v0354_hero_stats(h c3_private.c3_v034_heroes) returns jsonb
language sql stable security invoker set search_path='' as $$
 select c3_private.c3_v0354_stats(h.race,h.discipline,
 coalesce(l.weapon_kind,case when h.discipline in ('Ученик чар','Ученик росы','Ученик сумерек','Ученик духов') then 'staff' else 'melee' end),
 coalesce(l.weapon_grade,'NG'),coalesce(l.weapon_rank,0),coalesce(l.armor_grade,'NG'),coalesce(l.armor_rank,0))
 from (select 1) anchor left join c3_private.c3_v0354_loadout l on l.hero=h.id
$$;
revoke all on function c3_private.c3_v0354_hero_stats(c3_private.c3_v034_heroes) from public,anon,authenticated;

-- Pure resolver, deterministic with supplied rolls for tests; the RPC itself generates rolls.
create function c3_private.c3_v0354_resolve(attacker jsonb,defender jsonb,skill boolean,hit_roll real,crit_roll real)
returns jsonb language plpgsql immutable security invoker set search_path='' as $$
declare
 magic boolean:=coalesce((attacker->>'mage')::boolean,false);
 atk numeric; def numeric; chance numeric; crit_chance numeric; amount int; critical boolean;
begin
 if hit_roll is null or crit_roll is null or hit_roll<0 or hit_roll>=1 or crit_roll<0 or crit_roll>=1 then raise exception 'Invalid combat roll';end if;
 atk:=(attacker->>case when magic then 'm_atk' else 'p_atk' end)::numeric;
 def:=(defender->>case when magic then 'm_def' else 'p_def' end)::numeric;
 chance:=greatest(0.65,least(0.98,0.90+((attacker->>'accuracy')::numeric-70-(defender->>'evasion')::numeric)/200));
 crit_chance:=(attacker->>case when magic then 'magic_crit_pct' else 'crit_pct' end)::numeric/100;
 if hit_roll>=chance then return jsonb_build_object('damage',0,'miss',true,'critical',false);end if;
 critical:=crit_roll<crit_chance;
 amount:=greatest(1,round((case when magic then 16 else 20 end)*atk/greatest(1,def)*
 (case when skill then 1.5 else 1 end)*(case when critical then 1.6 else 1 end))::int);
 return jsonb_build_object('damage',amount,'miss',false,'critical',critical);
end $$;
revoke all on function c3_private.c3_v0354_resolve(jsonb,jsonb,boolean,real,real) from public,anon,authenticated;

create function c3_private.c3_v0354_pvp_rpc(p_action text,p_payload jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare
 uid uuid:=auth.uid(); me c3_private.c3_v034_heroes; foe c3_private.c3_v034_heroes;
 a c3_private.c3_v0352_pvp; b c3_private.c3_v0352_pvp;
 cid uuid; lid uuid; tid uuid; t timestamptz;
 hp_next int; hostile boolean; near_rows jsonb; outcome text:='';
 mage boolean; reach real; damage int:=0; power int; skill boolean;
 own_stats jsonb; enemy_stats jsonb; result_hit jsonb:='{}'::jsonb; attack_ms integer;
begin
 if uid is null or not coalesce(c3_private.c3_alpha_allowed(),false) then raise exception 'Account access unavailable';end if;
 if jsonb_typeof(p_payload) is distinct from 'object' or octet_length(p_payload::text)>2048 then raise exception 'Invalid request';end if;
 if p_action is null or p_action not in ('status','enable','disable','strike','skill','recover') then raise exception 'Unknown PvP action';end if;
 cid:=(p_payload->>'id')::uuid;lid:=(p_payload->>'lease')::uuid;
 -- Alpha only: serialize state transitions with duels; no client-controlled damage.
 perform pg_advisory_xact_lock(351001);
 t:=clock_timestamp();
 select * into me from c3_private.c3_v034_heroes where id=cid and owner_id=uid and not banned and retired_at is null;
 if not found or lid is null or me.lease is distinct from lid or me.seen_at is null or me.seen_at<=t-interval '10 seconds' then raise exception 'Session expired';end if;
 insert into c3_private.c3_v0352_pvp(hero,lease) values(cid,lid)
 on conflict(hero) do update set lease=excluded.lease,enabled=false,
 updated_at=t where c3_v0352_pvp.lease<>excluded.lease;
 select * into a from c3_private.c3_v0352_pvp where hero=cid for update;
 mage:=me.discipline in ('Ученик чар','Ученик росы','Ученик сумерек','Ученик духов');
 own_stats:=c3_private.c3_v0354_hero_stats(me);
 reach:=(own_stats->>'range')::real;
 attack_ms:=(own_stats->>'attack_ms')::int;
 skill:=p_action='skill';
 if p_action='enable' then
  if c3_private.c3_v0351_safe_zone(me.x,me.z) then raise exception 'Safe zone';end if;
  if exists(select 1 from c3_private.c3_v0351_duels d where d.phase in ('pending','active') and d.expires_at>t and (d.challenger=cid and d.challenger_lease=lid or d.opponent=cid and d.opponent_lease=lid)) then raise exception 'Duel in progress';end if;
  if not a.enabled then update c3_private.c3_v0352_pvp set enabled=true,updated_at=t where hero=cid;end if;
 elsif p_action='disable' then
  if a.combat_until>t then raise exception 'Combat lock';end if;
  update c3_private.c3_v0352_pvp set enabled=false,updated_at=t where hero=cid;
 elsif p_action='recover' then
  if a.hp<>0 or a.recover_at is null or a.recover_at>t then raise exception 'Recovery unavailable';end if;
  update c3_private.c3_v0352_pvp set hp=100,recover_at=null,immune_until=t+interval '10 seconds',karma=greatest(0,karma-25),updated_at=t where hero=cid;
 elsif p_action in ('strike','skill') then
  if not a.enabled or a.hp=0 then raise exception 'PvP disabled or defeated';end if;
  tid:=(p_payload->>'target')::uuid;
  select * into foe from c3_private.c3_v034_heroes where id=tid and owner_id<>uid and not banned and retired_at is null;
  if not found or foe.lease is null or foe.seen_at is null or foe.seen_at<=t-interval '10 seconds' then raise exception 'Target unavailable';end if;
  if c3_private.c3_v0351_safe_zone(me.x,me.z) or c3_private.c3_v0351_safe_zone(foe.x,foe.z) then raise exception 'Safe zone';end if;
  if me.party is not null and me.party=foe.party then raise exception 'Party member';end if;
  if (me.x-foe.x)^2+(me.z-foe.z)^2 >reach*reach then raise exception 'Target too far';end if;
  if exists(select 1 from c3_private.c3_v0351_duels d where d.phase in ('pending','active') and d.expires_at>t and
  (d.challenger=cid and d.challenger_lease=lid or d.opponent=cid and d.opponent_lease=lid or d.challenger=tid and d.challenger_lease=foe.lease or d.opponent=tid and d.opponent_lease=foe.lease)) then raise exception 'Duel in progress';end if;
  select * into b from c3_private.c3_v0352_pvp where hero=tid and lease=foe.lease for update;
  if not found or not b.enabled or b.hp=0 then raise exception 'Target not participating';end if;
  if a.immune_until>t or b.immune_until>t then raise exception 'Recovery protection';end if;
  if a.hit_at>t-attack_ms*interval '1 millisecond' then raise exception 'Attack cooldown';end if;
  hostile:=c3_private.c3_v0352_color(b.karma,b.flag_until,t)<>'white';
  if skill and a.skill_at>t-interval '6 seconds' then raise exception 'Skill cooldown';end if;
  enemy_stats:=c3_private.c3_v0354_hero_stats(foe);
  result_hit:=c3_private.c3_v0354_resolve(own_stats,enemy_stats,skill,random()::real,random()::real);
  power:=(result_hit->>'damage')::int;
  hp_next:=greatest(0,b.hp-power);
  damage:=b.hp-hp_next;
  update c3_private.c3_v0352_pvp set hit_at=t,skill_at=case when skill then t else skill_at end,flag_until=t+interval '60 seconds',
    combat_until=t+interval '15 seconds',updated_at=t,
    pvp=pvp+case when hp_next=0 and hostile then 1 else 0 end,
    pk=pk+case when hp_next=0 and not hostile then 1 else 0 end,
    karma=karma+case when hp_next=0 and not hostile then 100 else 0 end where hero=cid;
  update c3_private.c3_v0352_pvp set hp=hp_next,combat_until=t+interval '15 seconds',
    recover_at=case when hp_next=0 then t+interval '15 seconds' else null end,updated_at=t where hero=tid;
  outcome:=case when power=0 then 'miss' when hp_next>0 then 'hit' when hostile then 'pvp' else 'pk' end;
 end if;
 select * into a from c3_private.c3_v0352_pvp where hero=cid;
 select coalesce(jsonb_agg(q),'[]'::jsonb) into near_rows from (
  select h.id,h.name,s.hp,c3_private.c3_v0352_color(s.karma,s.flag_until,t) as color,
   (s.enabled and s.hp>0 and not coalesce(s.immune_until>t,false)
    and not c3_private.c3_v0351_safe_zone(h.x,h.z)
    and (me.party is null or me.party is distinct from h.party)) as attackable,
   sqrt((h.x-me.x)^2+(h.z-me.z)^2) as distance
  from c3_private.c3_v0352_pvp s join c3_private.c3_v034_heroes h on h.id=s.hero and h.lease=s.lease
  where h.id<>cid and h.owner_id<>uid and not h.banned and h.retired_at is null and h.seen_at>t-interval '10 seconds'
   and (s.enabled or s.karma>0 or s.flag_until>t) and (h.x-me.x)^2+(h.z-me.z)^2<=2500
  order by distance limit 48) q;
 return jsonb_build_object('enabled',a.enabled,'hp',a.hp,'pvp',a.pvp,'pk',a.pk,'karma',a.karma,
  'color',c3_private.c3_v0352_color(a.karma,a.flag_until,t),
  'combat_locked',coalesce(a.combat_until>t,false),'can_recover',coalesce(a.hp=0 and a.recover_at<=t,false),
  'immune',coalesce(a.immune_until>t,false),'safe',c3_private.c3_v0351_safe_zone(me.x,me.z),
  'nearby',near_rows,'outcome',outcome,'damage',damage,'attack_range',reach,
  'skill_name',case when mage then 'Arcane Bolt' else 'Power Strike' end,
  'skill_ready',not coalesce(a.skill_at>t-interval '6 seconds',false),
  'stats',own_stats,'critical',coalesce((result_hit->>'critical')::boolean,false),'attack_ms',attack_ms);
end $$;
revoke all on function c3_private.c3_v0354_pvp_rpc(text,jsonb) from public,anon,authenticated;
grant execute on function c3_private.c3_v0354_pvp_rpc(text,jsonb) to authenticated;
create function public.c3_v0354_pvp(p_action text,p_payload jsonb) returns jsonb
language sql security invoker set search_path='' as $$
 select c3_private.c3_v0354_pvp_rpc(p_action,p_payload)
$$;
revoke all on function public.c3_v0354_pvp(text,jsonb) from public,anon,authenticated;
grant execute on function public.c3_v0354_pvp(text,jsonb) to authenticated;
