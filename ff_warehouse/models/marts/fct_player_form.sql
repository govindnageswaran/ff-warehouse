{{ config(materialized='table') }}

-- Grain: one row per player per week — trailing form ENTERING that week.

with base as (
    select * from {{ ref('fct_player_week') }}
),

team_totals as (
    select
        season, week, team_code,
        sum(targets)  as team_targets,
        sum(carries)  as team_carries
    from base
    group by 1, 2, 3
),

shares as (
    select
        b.*,
        b.targets::double / nullif(t.team_targets, 0)  as target_share,
        b.carries::double / nullif(t.team_carries, 0)  as carry_share,
        (b.targets + b.carries)::double
            / nullif(t.team_targets + t.team_carries, 0) as opportunity_share
    from base b
    join team_totals t using (season, week, team_code)
)

select
    *,
    -- `1 preceding` is the leakage defence: never include the current week.
    avg(opportunity_share) over (
        partition by gsis_id order by season, week
        rows between 4 preceding and 1 preceding
    ) as opp_share_l4,

    avg(fantasy_points_ppr) over (
        partition by gsis_id order by season, week
        rows between 4 preceding and 1 preceding
    ) as ppr_l4,

    -- Trend: recent 2 games vs the 4 before them.
    avg(opportunity_share) over (
        partition by gsis_id order by season, week
        rows between 2 preceding and 1 preceding
    ) - avg(opportunity_share) over (
        partition by gsis_id order by season, week
        rows between 6 preceding and 3 preceding
    ) as opp_share_trend
from shares