{% if var('has_league') %}

select
    roster_id,
    owner_id,
    sleeper_id,
    is_starter
from {{ source('raw', 'sleeper_rosters') }}

{% else %}

-- No league configured: return an empty, correctly-typed result so
-- downstream refs still compile and every "not in rosters" filter is a no-op.
select
    cast(null as integer) as roster_id,
    cast(null as varchar) as owner_id,
    cast(null as varchar) as sleeper_id,
    cast(null as boolean) as is_starter
where false

{% endif %}