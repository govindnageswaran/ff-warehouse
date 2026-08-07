{{ config(materialized='table') }}

-- Grain: one row per draftable player.
-- Source: FantasyPros ECR via DynastyProcess. ecr_type='ro' is redraft
-- overall — one ranking across all positions. Other types (rp, dp, dsf...)
-- would duplicate players.

with rankings as (

    select
        {{ normalize_name('player') }} as name_key,
        player as fp_name,
        pos as position,
        team,
        ecr as consensus_rank,
        sd as rank_stdev,
        best as best_rank,
        worst as worst_rank,
        bye as bye_week
    from {{ source('raw', 'ff_rankings') }}
    where ecr_type = 'ro'
      and pos in ('QB', 'RB', 'WR', 'TE')
      and ecr is not null

),

players as (

    select
        sleeper_id,
        gsis_id,
        full_name,
        position,
        team_code,
        {{ normalize_name('full_name') }} as name_key
    from {{ ref('dim_player') }}

),

joined as (

    select
        p.sleeper_id,
        p.gsis_id,
        coalesce(p.full_name, r.fp_name) as full_name,
        r.position,
        coalesce(p.team_code, r.team) as team_code,
        r.consensus_rank,
        r.rank_stdev,
        r.best_rank,
        r.worst_rank,
        r.bye_week
    from rankings r
    inner join players p
        on r.name_key = p.name_key
       and r.position = p.position

),

ranked as (

    select
        *,
        row_number() over (partition by position order by consensus_rank) as pos_rank
    from joined

),

-- Replacement level = the last starter drafted at each position.
replacement as (

    select position, max(pos_rank) as replacement_rank
    from ranked
    where (position = 'QB' and pos_rank <= {{ var('starters_qb') * var('league_teams') }})
       or (position = 'RB' and pos_rank <= {{ var('starters_rb') * var('league_teams') }})
       or (position = 'WR' and pos_rank <= {{ var('starters_wr') * var('league_teams') }})
       or (position = 'TE' and pos_rank <= {{ var('starters_te') * var('league_teams') }})
    group by 1

)

select
    r.sleeper_id,
    r.full_name,
    r.position,
    r.team_code,
    r.bye_week,
    r.consensus_rank,
    r.pos_rank,
    r.rank_stdev,
    r.best_rank,
    r.worst_rank,
    -- How far above the last startable player at this position.
    rep.replacement_rank - r.pos_rank as ranks_above_replacement,
    -- High stdev = experts disagree = the pick worth having a take on.
    r.worst_rank - r.best_rank as rank_range,
    r.sleeper_id in (select sleeper_id from {{ ref('stg_rosters') }}) as is_rostered
from ranked r
join replacement rep using (position)
order by r.consensus_rank