-- {{ ref('commented_out') }}
select o.*, p.amount
from {{ ref('stg_orders') }} o
join {{ ref('stg_payments') }} p using (order_id)
left join {{ ref('dim_dates') }} d on true
