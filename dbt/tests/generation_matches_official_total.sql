-- Our technologies must add up to the operator's own total within 0.5%.
select g.local_date, sum(g.generation_mwh) as ours, max(r.value_mwh) as official
from {{ ref('generation_daily') }} as g
join {{ source('raw', 'generation') }} as r
    on cast(r.ts as date) = g.local_date and r.technology_id = '10296'
group by g.local_date
having abs(sum(g.generation_mwh) - max(r.value_mwh)) > 0.005 * max(r.value_mwh)
