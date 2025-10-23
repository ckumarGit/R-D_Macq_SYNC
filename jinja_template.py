from jinja2 import Environment

raw_to_validated_failed_rows = "my_table"

env = Environment(
    variable_start_string='<<',
    variable_end_string='>>',
)
template = env.from_string(
    'SELECT "table" as table,schema,plat_filename,fraction_failed,'
    "REGEXP_REPLACE(rowdetails, '(,[^,]*){10}$', '') as row_details "
    'from << table >>'
)
query_control_data = template.render(table=raw_to_validated_failed_rows)

print(query_control_data)