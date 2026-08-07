{{ config(materialized='view', enabled=var('has_league')) }}
-- Available players whose usage is trending up. Sorted by trend, not points:
-- the market chases points, which is why usage is where the edge is.

with latest as (

    select max(season * 100 + week) as sw
    from {{ ref('fct_player_form') }}

),

form as (

    select f.*
    from {{ ref('fct_player_form') }} f
    cross join latest l
    where f.season * 100 + f.week = l.sw

),

trending as (

    select sleeper_id, max(add_count) as adds_24h
    from {{ source('raw', 'trending_adds') }}
    group by 1

)

select
    p.full_name,
    p.position,
    p.team_code,
    round(f.opp_share_l4, 3)    as opp_share_l4,
    round(f.opp_share_trend, 3) as trend,
    round(f.ppr_l4, 1)          as ppr_l4,
    coalesce(t.adds_24h, 0)     as adds_24h,
    sp.injury_status
from form f
join {{ ref('dim_player') }} p using (gsis_id)
left join {{ ref('stg_sleeper_players') }} sp using (sleeper_id)
left join trending t using (sleeper_id)
where f.opp_share_trend > 0.02
  and p.position in ('RB', 'WR', 'TE')

{% if var('has_league') %}
  and p.sleeper_id not in (select sleeper_id from {{ ref('stg_rosters') }})
{% endif %}

order by f.opp_share_trend desc
limit 30