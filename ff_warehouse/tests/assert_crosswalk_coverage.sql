-- Fail if more than 5% of established skill-position players are unresolved.
-- "Established" = 2+ years experience. Rookies and practice-squad churn are
-- legitimately hard to match and are excluded on purpose.

with population as (

    select
        p.sleeper_id,
        p.gsis_id
    from {{ ref('dim_player') }} p
    inner join {{ ref('stg_sleeper_players') }} s
        on p.sleeper_id = s.sleeper_id
    where p.position in ('QB', 'RB', 'WR', 'TE')
      and coalesce(s.years_exp, 0) >= 2

),

coverage as (

    select
        count(*) as total,
        sum(case when gsis_id is null then 1 else 0 end) as unresolved
    from population

)

select
    total,
    unresolved,
    round(100.0 * unresolved / nullif(total, 0), 2) as pct_unresolved
from coverage
where unresolved * 1.0 / nullif(total, 0) > 0.05