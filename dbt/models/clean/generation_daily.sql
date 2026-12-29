select
    cast(g.ts as date) as local_date,
    g.technology_id,
    t.technology,
    t.source_group,
    t.is_renewable,
    g.value_mwh as generation_mwh
from {{ source('raw', 'generation') }} as g
left join {{ ref('technology') }} as t on t.technology_id = g.technology_id
where g.technology_id <> '10296' -- the operator's own total, used only as a cross-check
