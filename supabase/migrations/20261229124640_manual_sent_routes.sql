-- Independent history for Manual SAFRA; never touches automatic Fora Rota.
create table public.dominium_manual_sent_routes (
  profile text not null check (profile in ('natal','fortaleza','mossoro','recife')),
  contract text not null check (contract ~ '^[0-9]{4,15}$'),
  city text not null check (length(city) between 1 and 80),
  bairro text not null check (length(bairro)<=200),
  epo text not null check (length(epo) between 1 and 200),
  technician text not null check (length(technician) between 1 and 100),
  agenda text not null check (length(agenda) between 1 and 80),
  revision integer not null check (revision > 0),
  actor_id bigint not null references public.dominium_profiles(id),
  batch_id uuid not null,
  registered_at timestamptz not null default now(),
  primary key(profile,contract)
);
create index dominium_manual_sent_routes_batch_idx on public.dominium_manual_sent_routes(batch_id);
alter table public.dominium_manual_sent_routes enable row level security;
revoke all on public.dominium_manual_sent_routes from public, anon, authenticated;
grant select,insert on public.dominium_manual_sent_routes to service_role;

create function public.dominium_manual_sent_claim(p_revision integer,p_actor_id bigint,p_batch uuid,p_rows jsonb)
returns jsonb language plpgsql security invoker set search_path='' as $$
declare current_revision integer; n integer; existing integer;
begin
  if p_revision is null or p_revision < 1 or p_batch is null or p_rows is null
     or jsonb_typeof(p_rows) <> 'array' or jsonb_array_length(p_rows) not between 1 and 100 then
    return jsonb_build_object('ok',false,'error','invalid_batch');
  end if;
  if not exists(select 1 from public.dominium_profiles where id=p_actor_id and status='active' and role in ('admin','controller')) then
    return jsonb_build_object('ok',false,'error','access_denied');
  end if;
  n:=jsonb_array_length(p_rows);
  if (select count(distinct (r->>'profile',r->>'contract')) from jsonb_array_elements(p_rows) r) <> n then
    return jsonb_build_object('ok',false,'error','invalid_batch');
  end if;
  -- Serializes registrations only, across sessions and controllers.
  perform pg_catalog.pg_advisory_xact_lock(604392817);
  select count(*) into existing from public.dominium_manual_sent_routes where batch_id=p_batch;
  if existing>0 then
    if existing=n and (select count(*) from public.dominium_manual_sent_routes s join jsonb_to_recordset(p_rows) as r(profile text,contract text,city text,bairro text,epo text,technician text,agenda text)
        on s.profile=r.profile and s.contract=r.contract and s.city=r.city and s.bairro=r.bairro and s.epo=r.epo and s.technician=r.technician and s.agenda=r.agenda
        where s.batch_id=p_batch and s.actor_id=p_actor_id and s.revision=p_revision)=n then
      return jsonb_build_object('ok',true,'count',n,'replayed',true);
    end if;
    return jsonb_build_object('ok',false,'error','batch_conflict');
  end if;
  select revision into current_revision from public.dominium_manual_safra where id=true for share;
  if current_revision is distinct from p_revision then
    return jsonb_build_object('ok',false,'error','revision_conflict');
  end if;
  if exists(select 1 from public.dominium_manual_sent_routes s join jsonb_to_recordset(p_rows) as r(profile text,contract text)
    on s.profile=r.profile and s.contract=r.contract) then
    return jsonb_build_object('ok',false,'error','already_registered');
  end if;
  insert into public.dominium_manual_sent_routes(profile,contract,city,bairro,epo,technician,agenda,revision,actor_id,batch_id)
  select profile,contract,city,bairro,epo,technician,agenda,p_revision,p_actor_id,p_batch
  from jsonb_to_recordset(p_rows) as r(profile text,contract text,city text,bairro text,epo text,technician text,agenda text);
  return jsonb_build_object('ok',true,'count',n);
end $$;
revoke all on function public.dominium_manual_sent_claim(integer,bigint,uuid,jsonb) from public, anon, authenticated;
grant execute on function public.dominium_manual_sent_claim(integer,bigint,uuid,jsonb) to service_role;
