-- Access profiles extend the existing identities and sessions.
begin;

create table public.dominium_access_profiles (
  id bigint generated always as identity primary key,
  name text not null check (length(btrim(name)) between 2 and 64),
  permissions text[] not null check (cardinality(permissions) between 1 and 30),
  revision bigint not null default 1
);

create unique index dominium_access_profile_names
  on public.dominium_access_profiles (lower(btrim(name)));

create table public.dominium_access_assignments (
  user_id bigint primary key references public.dominium_profiles(id) on delete cascade,
  profile_id bigint not null references public.dominium_access_profiles(id)
);

alter table public.dominium_access_profiles enable row level security;
alter table public.dominium_access_assignments enable row level security;
revoke all on public.dominium_access_profiles, public.dominium_access_assignments
  from public, anon, authenticated;

insert into public.dominium_access_profiles (name, permissions) values
  ('Estoque', array['stock.inventory.view','stock.serials.view','stock.quality.view',
                    'stock.daily.view','stock.analyses.view','stock.atlas.view']);

create function public.dominium_web_access_session(
  p_token_hash text, p_user_agent_hash text, p_touch boolean, p_bridge_token text
) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  session_data jsonb;
  access_profile public.dominium_access_profiles%rowtype;
begin
  if public.dominium_web_bridge_ok(p_bridge_token) is distinct from true then
    raise exception 'Dominium bridge not authorized' using errcode = '42501';
  end if;
  session_data := public.dominium_web_session_get(
    p_token_hash, p_user_agent_hash, p_touch, p_bridge_token
  )::jsonb;
  if session_data is null or jsonb_typeof(session_data->'user') is distinct from 'object' then
    return null;
  end if;

  select profile.* into access_profile
  from public.dominium_access_assignments assignment
  join public.dominium_access_profiles profile on profile.id = assignment.profile_id
  where assignment.user_id = (session_data #>> '{user,id}')::bigint;

  if found then
    session_data := jsonb_set(session_data, '{user}', (session_data->'user') || jsonb_build_object(
      'role', 'viewer',
      'access_profile', jsonb_build_object('id', access_profile.id, 'name', access_profile.name),
      'permissions', to_jsonb(access_profile.permissions)
    ));
  end if;
  return session_data;
end;
$$;

create function public.dominium_web_manage_access(
  p_token_hash text, p_user_agent_hash text, p_bridge_token text, p_action text, p_payload jsonb
) returns jsonb
language plpgsql security definer set search_path = ''
as $$
declare
  session_data jsonb;
  actor_id bigint;
  actor_name text;
  next_name text;
  profile_id bigint;
  next_revision bigint;
  next_permissions text[];
  target_id bigint;
  target_role text;
  previous_profile bigint;
  next_role text;
  next_profile bigint;
  saved public.dominium_access_profiles%rowtype;
  audit_target text;
begin
  session_data := public.dominium_web_access_session(
    p_token_hash, p_user_agent_hash, false, p_bridge_token
  );
  if session_data #>> '{user,role}' is distinct from 'admin' then
    return jsonb_build_object('ok',false,'status',403,'error','Esta ação exige um administrador.');
  end if;
  actor_id := (session_data #>> '{user,id}')::bigint;

  if p_action <> 'list' then
    perform pg_advisory_xact_lock(hashtext('dominium:access-management'));
  end if;
  select username into actor_name
  from public.dominium_profiles
  where id = actor_id and status = 'active' and role = 'admin';
  if not found then
    return jsonb_build_object('ok',false,'status',403,'error','Esta ação exige um administrador.');
  end if;

  if p_action = 'list' then
    return jsonb_build_object('ok',true,
      'profiles', coalesce((select jsonb_agg(to_jsonb(profile) order by lower(name))
        from public.dominium_access_profiles profile), '[]'::jsonb),
      'assignments', coalesce((select jsonb_object_agg(user_id, assignment.profile_id)
        from public.dominium_access_assignments assignment), '{}'::jsonb)
    );
  end if;

  if p_action = 'save' then
    next_name := btrim(p_payload->>'name');
    profile_id := (p_payload->>'id')::bigint;
    next_revision := (p_payload->>'revision')::bigint;
    next_permissions := array(select jsonb_array_elements_text(p_payload->'permissions'));
    if next_name is null or length(next_name) not between 2 and 64
        or lower(next_name) in ('admin','administrador','controlador','visualizador')
        or cardinality(next_permissions) not between 1 and 30
        or exists (select 1 from unnest(next_permissions) entry
                   where entry is null or entry !~ '^[a-z]+(\.[a-z]+){1,3}$') then
      return jsonb_build_object('ok',false,'status',400,'error','Informe um nome e permissões válidas.');
    end if;
    if profile_id is null then
      insert into public.dominium_access_profiles (name,permissions)
      values (next_name,next_permissions) returning * into saved;
    else
      update public.dominium_access_profiles
      set name = next_name, permissions = next_permissions, revision = revision + 1
      where id = profile_id and revision = next_revision returning * into saved;
      if not found then
        return jsonb_build_object('ok',false,'status',409,'error','O perfil mudou. Atualize a lista e confira as permissões.');
      end if;
    end if;
    audit_target := 'profile:' || saved.id;
  elsif p_action = 'assign' then
    target_id := (p_payload->>'userId')::bigint;
    next_role := p_payload->>'role';
    next_profile := (p_payload->>'profileId')::bigint;
    select role into target_role from public.dominium_profiles
      where id = target_id and status = 'active' for update;
    if not found then
      return jsonb_build_object('ok',false,'status',404,'error','Usuário ativo não encontrado.');
    end if;
    select assignment.profile_id into previous_profile
      from public.dominium_access_assignments assignment where user_id = target_id;
    if target_role is distinct from p_payload->>'expectedRole'
        or previous_profile is distinct from (p_payload->>'expectedProfileId')::bigint then
      return jsonb_build_object('ok',false,'status',409,'error','O usuário mudou. Atualize a lista e revise a atribuição.');
    end if;
    if next_role is null or next_role not in ('admin','controller','viewer') or (next_profile is not null and next_role <> 'viewer') then
      return jsonb_build_object('ok',false,'status',400,'error','Selecione um perfil válido.');
    end if;
    if next_profile is not null and not exists (
      select 1 from public.dominium_access_profiles where id = next_profile
    ) then
      return jsonb_build_object('ok',false,'status',404,'error','Perfil não encontrado.');
    end if;
    if actor_id = target_id and next_role <> 'admin' then
      return jsonb_build_object('ok',false,'status',409,'error','Outro administrador deve alterar o seu perfil.');
    end if;
    update public.dominium_profiles set role = next_role where id = target_id;
    if next_profile is null then
      delete from public.dominium_access_assignments where user_id = target_id;
    else
      insert into public.dominium_access_assignments (user_id,profile_id) values (target_id,next_profile)
      on conflict (user_id) do update set profile_id = excluded.profile_id;
    end if;
    audit_target := 'user:' || target_id;
  else
    return jsonb_build_object('ok',false,'status',400,'error','Ação inválida.');
  end if;

  insert into public.dominium_operator_audit (user_id,username,action,result,target,metadata_json)
    values (actor_id,actor_name,'access.' || p_action,'success',audit_target,
      case when p_action = 'assign' then (p_payload || jsonb_build_object(
        'previousRole',target_role,'previousProfileId',previous_profile))::text
      else to_jsonb(saved)::text end);

  return jsonb_build_object('ok',true,'profile',to_jsonb(saved));
exception when unique_violation then
  return jsonb_build_object('ok',false,'status',409,'error','Já existe um perfil com este nome.');
end;
$$;

revoke all on function public.dominium_web_access_session(text,text,boolean,text) from public, anon, authenticated;
revoke all on function public.dominium_web_manage_access(text,text,text,text,jsonb) from public, anon, authenticated;
-- Compatibility with the server's publishable-key + private bridge-token protocol.
-- Both functions reject a missing/invalid server token. Management also validates the live admin session.
grant execute on function public.dominium_web_access_session(text,text,boolean,text) to anon;
grant execute on function public.dominium_web_manage_access(text,text,text,text,jsonb) to anon;

commit;
