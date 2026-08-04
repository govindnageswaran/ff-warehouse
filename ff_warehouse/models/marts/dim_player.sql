{{ config(materialized='table') }}

-- Grain: one row per Sleeper player.
-- Resolves sleeper_id -> gsis_id in three tiers, most reliable first.
-- match_method is retained so consumers can exclude fuzzy matches.

with sleeper as (

    select * from {{ ref('stg_sleeper_players') }}

),

-- Tier 1: Sleeper's own payload already carries gsis_id for most players.
tier1 as (

    select
        sleeper_id,
        gsis_id,
        full_name,
        position,
        team_code,
        'direct' as match_method
    from sleeper
    where gsis_id is not null

),

-- Tier 2: the DynastyProcess crosswalk.
-- sleeper_id is BIGINT here but VARCHAR from the Sleeper API, so cast
-- or the join silently matches nothing.
crosswalk as (

    select
        cast(sleeper_id as varchar) as sleeper_id,
        gsis_id,
        name,
        position
    from {{ source('raw', 'ff_playerids') }}
    where sleeper_id is not null
      and gsis_id is not null

),

tier2 as (

    select
        s.sleeper_id,
        c.gsis_id,
        s.full_name,
        s.position,
        s.team_code,
        'crosswalk' as match_method
    from sleeper s
    inner join crosswalk c on s.sleeper_id = c.sleeper_id
    where s.gsis_id is null

),

-- Tier 3: normalized name + position. Fuzzy, and labelled as fuzzy.
tier3 as (

    select
        s.sleeper_id,
        c.gsis_id,
        s.full_name,
        s.position,
        s.team_code,
        'name_match' as match_method
    from sleeper s
    inner join crosswalk c
        on {{ normalize_name('s.full_name') }} = {{ normalize_name('c.name') }}
       and s.position = c.position
    where s.gsis_id is null
      and s.sleeper_id not in (select sleeper_id from tier2)

),

unioned as (

    select * from tier1
    union all
    select * from tier2
    union all
    select * from tier3

),

-- Tier 3 can match multiple crosswalk rows for common names. Without this,
-- duplicate keys silently fan out every downstream join.
deduped as (

    select
        *,
        row_number() over (
            partition by sleeper_id
            order by case match_method
                         when 'direct' then 1
                         when 'crosswalk' then 2
                         else 3
                     end
        ) as rn
    from unioned

)

select
    {{ dbt_utils.generate_surrogate_key(['sleeper_id']) }} as player_key,
    sleeper_id,
    gsis_id,
    full_name,
    position,
    team_code,
    match_method
from deduped
where rn = 1