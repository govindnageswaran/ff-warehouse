{{ config( 
    materialized='incremental',
    unique_key='player_week_key',
    incremental_strategy='delete+insert'

)}}

select 
    {{ dbt_utils.generate_surrogate_key(['gsis_id', 'season', 'week'])}} as player_week_key,
    gsis_id,
    season,
    week,
    team_code,
    position,
    targets,
    receptions,
    carries,
    rushing_yards,
    rushing_tds,
    fantasy_points_ppr,
    current_timestamp as loaded_at
from {{ ref('stg_player_stats')}}

{% if is_incremental() %}

where (season * 100 + week ) >= (
    select max(season * 100 + week) - 3 from {{ this }}
)

{% endif %}