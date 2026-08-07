select
    player_id                       as gsis_id,
    player_display_name             as full_name,
    position,
    team                     as team_code,
    season,
    week,
    season_type,
    targets,
    receptions,
    receiving_yards,
    receiving_tds,
    carries,
    rushing_yards,
    rushing_tds,
    fantasy_points,
    fantasy_points_ppr
from {{ source('raw', 'player_stats') }}
where season_type = 'REG'
  and player_id is not null