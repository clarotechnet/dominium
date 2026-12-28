-- Singleton, independent of the 106 and sent-route tables. Server-only data.
create table public.dominium_manual_safra (
  id boolean primary key default true check (id),
  revision integer not null check (revision > 0),
  data jsonb not null check (jsonb_typeof(data) = 'object' and octet_length(data::text) <= 12582912),
  source_name text not null check (char_length(source_name) between 1 and 200),
  actor_id bigint not null check (actor_id > 0),
  created_at timestamptz not null default now()
);
alter table public.dominium_manual_safra enable row level security;
revoke all on public.dominium_manual_safra from public, anon, authenticated, service_role;
grant select, insert, update on public.dominium_manual_safra to service_role;

create function public.dominium_manual_safra_put(
  p_expected_revision integer, p_data jsonb, p_source_name text, p_actor_id bigint
) returns jsonb
language plpgsql security invoker set search_path = pg_catalog, public
as $$
declare current_rev integer; saved_at timestamptz;
begin
  if p_expected_revision is null or p_expected_revision < 0 then
    raise exception 'invalid revision';
  end if;
  -- Serialize both initial creation and later replacement.
  perform pg_advisory_xact_lock(448771, 20261228);
  select revision into current_rev from public.dominium_manual_safra where id;
  current_rev := coalesce(current_rev,0);
  if p_expected_revision <> current_rev then
    return jsonb_build_object('ok',false,'revision',current_rev);
  end if;
  saved_at := now();
  insert into public.dominium_manual_safra(id, revision, data, source_name, actor_id, created_at)
    values (true,current_rev+1,p_data,p_source_name,p_actor_id,saved_at)
    on conflict (id) do update set revision=excluded.revision, data=excluded.data,
      source_name=excluded.source_name, actor_id=excluded.actor_id, created_at=excluded.created_at;
  return jsonb_build_object('ok',true,'revision',current_rev+1,'created_at',saved_at);
end
$$;
revoke all on function public.dominium_manual_safra_put(integer,jsonb,text,bigint) from public, anon, authenticated, service_role;
grant execute on function public.dominium_manual_safra_put(integer,jsonb,text,bigint) to service_role;
