{# canary-dbt-jinja-comment-11 #}
select * from {{ source('stripe', 'payments') }} where note <> 'canary-dbt-model-literal-d2'
