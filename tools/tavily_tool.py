from tavily import TavilyClient
from dotenv import load_dotenv
import  os
from langchain.tools import tool
from api.monitor import monitor

# 定义一个tavily客户端对象 -> api_key
load_dotenv(override=True)
tavily = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))

# 定义联网搜索工具
@tool
def network_search(query:str,max_results:int=10):
    """
      专门进行联网信息检索工具! 需要开源信息使用此工具即可!
       query: 搜索的问题 max_results: 搜索的条数 默认10条
    :param query:
    :param max_results:
    :return:
    """

    # todo 每次调用工具 | 子智能体 | 模型 ! 信息都要推送给前端!
    # todo monitor函数 -> websocket -> 前端
    # todo 正常实现推送的位置  for chunk in  deep_agent . stream ()   chunk => 调用工具 -> monitor  调用子智能体 调用了模型给与答案
    # todo 可以直接在工具内触发!!!
    # monitor . 函数 (调用network_search,query )
    """
      tool_name调用工具的名字: 可以是英文 可以是中文(建议) 前端显示
      args本次调用传入的参数: dict 
    """
    monitor.report_tool(tool_name="联网搜索工具",args={"检索问题":query,"最大查询数量":max_results})

    return tavily.search(query=query,max_results=max_results)