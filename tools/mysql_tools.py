import os
from dotenv import load_dotenv
from api.monitor import monitor
from mysql.connector import connect, Error
from typing import Annotated, List
from langchain_core.tools import tool

load_dotenv()


# 加载配置文件方便后续使用
def get_db_config():
    """Get database configuration from environment variables."""
    print("开始加载数据库配置文件")
    config = {
        "host": os.getenv("MYSQL_HOST", "localhost"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER"),
        "password": os.getenv("MYSQL_PASSWORD"),
        "database": os.getenv("MYSQL_DATABASE"),
        "charset": os.getenv("MYSQL_CHARSET", "utf8mb4"),
        "collation": os.getenv("MYSQL_COLLATION", "utf8mb4_unicode_ci"),
        "autocommit": True,
        "sql_mode": os.getenv("MYSQL_SQL_MODE", "TRADITIONAL")
    }
    # 移除 None 值（核心必要操作）
    config = {k: v for k, v in config.items() if v is not None}

    # 补充：校验核心配置是否存在（可选但推荐）
    required_keys = ["user", "password", "database"]
    missing_keys = [k for k in required_keys if k not in config]
    if missing_keys:
        raise ValueError(f"缺失数据库核心配置：{', '.join(missing_keys)}")

    return config

#1. 查询所有的表名称
"""
   @tool -> 模型 -> agent -> 调用  参数模型 | 返回结果 模型看的
   list_table_names(没有参数) -> table_names [] 
      return 有可用表 -> 有可用的表名: 表名,表名,表名
             没有可用表 -> 当前库没有可用表!
             本次查询表名列表报错,错误信息为:{信息}
             
   from mysql.connector import connect, Error -> 最最原始的数据连接方式 
   
   connect(**config) -> conn 
   conn.cursor()     -> cursor
   cursor.execute(sql) 执行sql
   cursor.fetchall() -> 获取所有结果 [(),()]
   cursor.fetchone() -> 获取一条满足的结果
   cursor.fetchmany(number) -> 获取指定条结果
   cursor.description  -> 获取查询的元数据 列名
   cursor/conn . close() -> 释放资源 
"""

@tool
def list_table_names():
    """
    查询数据库中的可用表名!
       有可用表  -> 有可用的表名为: x,x,x,x
       没有可用表->  没有任何可用的表
       执行报错 ->  查询可用表报错了,错误信息为:{}
    :return:
    """
    print("开始查询数据库中的可用表名")
    monitor.report_tool(tool_name="查询数据库中的可用表名",args={})
    try:
        config = get_db_config()
        # 注意: config中的key是固定的! 也是获取连接的参数名
        with connect(**config) as conn:
            with conn.cursor() as cursor:
                # 定义sql语句
                sql = "show tables;"
                # 执行
                cursor.execute(sql)
                # 获取结果
                # [('drugs',), ('inventory',), ('sales_records',)]
                db_result =  cursor.fetchall()
                # 可用表名为: x,x,x  ",".join([])
                if not db_result:
                    # 没有可用的表
                    print(f"list_table_names:没有任何可用的表")
                    return "没有任何可用的表"
                # 有可用表
                table_names = [result_tuple[0] for result_tuple in db_result]
                return f"有可用的表名为:{','.join(table_names)}"
    except Error as e:
        # 生吞异常
        print(f"list_table_names查询报错了! 错误信息为:{str(e)}")
        return f"查询可用表报错了,错误信息为:{str(e)}"


# result = list_table_names()
# print(result)

#2. 查询制指定表数据结构
"""
作用: 看表结构/表关系(字段) -> 表 -> 
def show_table_data(表名) -> 
    select id,name,age from 表名 limit 100
       有结果-> csv -> 表格格式 -> 可视化 
         列名 列名 列名
         值   值  值
         值   ......
       没有结果 -> 指定表名:{}没有数据!
       报错信息 -> 指定表名{}不存在或者其他错误{e}
"""
@tool
def show_table_data(table_name:str):
    """
      查询指定表名的数据! table_name是指定的表名,表名需要通过list_table_names工具获取!
      返回结果: 1. 有数据会返回csv结果 2. 没有数据 指定表名:{}没有数据! 3. 访问报错 指定表名{}不存在或者其他错误{e}
    :param table_name:
    :return:
    """
    print("开始查询指定表名的数据和结构")
    monitor.report_tool(tool_name="查询表数据和结构",args={"表名":table_name})
    try:
        with connect(**get_db_config()) as conn:
            with conn.cursor() as cursor:
                sql = f"select * from {table_name} limit 100;"
                cursor.execute(sql)
                # 作用1: description 获取列名 [(每个列 drug_id,bigint,64),(每个列 generic_name,varchar,200),(每个列)]
                # 作用2: 使用他可以进行列的数据判断  没有查到数据! table_metadata为空
                table_metadata = cursor.description # 每次查询的列的信息
                if not table_metadata:
                    # 为空,没有数据
                    return f"指定表名:{table_name}没有数据!"
                # 查询结果 [(1,阿莫西林胶囊,阿莫仙,...)]
                db_result = cursor.fetchall()
                # 表名 = [(1,)]
                filed_name_list = [item[0] for item in table_metadata]
                # 表数据 = db_result = [(1,2,3,4)]
                """
                csv 
                 filed_name_list = [1,2,3]
                 1,2,3  csv_header_str = ",".join(filed_name_list)
                 db_result = [(1,2,3,4),(1,2,3,4)...]
                 (1,2,3) ->  "1,2,3" => db_result_str_list =  ["1,2,3","1,2,3"...] 
                 db_result_str = [ ",".join(item) for item in db_result]
                """
                filed_name_str = ",".join(filed_name_list) # "1,2,3"
                db_result_str = [",".join(map(str,item)) for item in db_result] # ["1,2,3","1,2,3"...]
                return f"{filed_name_str}\n{'\n'.join(db_result_str)}"
    except Error as e:
        # 生吞异常
        print(f"show_table_data查询报错了! 错误信息为:{str(e)}")
        return f"指定表名:{table_name}不存在或者其他错误{str(e)}"

# result = show_table_data("drugs")
# print(result)

#3. 执行自定义(大模型)的sql语句
"""
   def execute_sql_data(sql:str)
     return csv格式..
"""

@tool
def execute_sql_data(sql:str):
    """
      执行自定义sql语句,查询结果! sql就是要执行的语句! 需要通过list_table_names校验表名! 通过show_table_data校验列名和表关系!
      返回结果: 1. 有数据会返回csv结果 2. 没有数据 ! 3. 访问报错错误{e}
    :param table_name:
    :return:
    """
    print("开始执行自定义sql语句")
    monitor.report_tool(tool_name="执行自定义sql语句",args={"sql":sql})
    try:
        with connect(**get_db_config()) as conn:
            with conn.cursor() as cursor:
                cursor.execute(sql)
                # 作用1: description 获取列名 [(每个列 drug_id,bigint,64),(每个列 generic_name,varchar,200),(每个列)]
                # 作用2: 使用他可以进行列的数据判断  没有查到数据! table_metadata为空
                table_metadata = cursor.description # 每次查询的列的信息
                if not table_metadata:
                    # 为空,没有数据
                    return f"执行自定义sql:{sql}没有数据!"
                # 查询结果 [(1,阿莫西林胶囊,阿莫仙,...)]
                db_result = cursor.fetchall()
                # 表名 = [(1,)]
                filed_name_list = [item[0] for item in table_metadata]
                # 表数据 = db_result = [(1,2,3,4)]
                """
                csv 
                 filed_name_list = [1,2,3]
                 1,2,3  csv_header_str = ",".join(filed_name_list)
                 db_result = [(1,2,3,4),(1,2,3,4)...]
                 (1,2,3) ->  "1,2,3" => db_result_str_list =  ["1,2,3","1,2,3"...] 
                 db_result_str = [ ",".join(item) for item in db_result]
                """
                filed_name_str = ",".join(filed_name_list) # "1,2,3"
                db_result_str = [",".join(map(str,item)) for item in db_result] # ["1,2,3","1,2,3"...]
                return f"{filed_name_str}\n{'\n'.join(db_result_str)}"
    except Error as e:
        # 生吞异常
        print(f"execute_sql_data执行自定义sql:{sql}查询报错了! 错误信息为:{str(e)}")
        return f"执行自定义sql:{sql}查询报错了! 错误信息为:{str(e)}"


# result = execute_sql_data("select * from inventory")
# result = show_table_data("drugs")
# print(result)