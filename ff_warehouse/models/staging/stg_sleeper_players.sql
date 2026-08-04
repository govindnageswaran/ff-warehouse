SELECT 
    sleeper_id ,
    nullif(trim(full_name), '') as full_name,
    position,
    team as team_code,
    status,
    injury_status,
    depth_chart_order,
    years_exp,
    age,
    nullif(trim(gsis_id), '') as gsis_id,
    espn_id
FROM {{ source('raw', 'sleeper_players') }}
where position in ('QB', 'RB', 'WR', 'TE', 'K', 'DEF')