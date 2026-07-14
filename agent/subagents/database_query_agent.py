from tools.mysql_tools import show_table_data,list_table_names,execute_sql_data
from agent.prompts import sub_agents_config


database_query_agent = {
    "name":sub_agents_config['db']['name'],
    "description":sub_agents_config['db']['description'],
    "system_prompt":sub_agents_config['db']['system_prompt'],
    "tools":[show_table_data,list_table_names,execute_sql_data]
}