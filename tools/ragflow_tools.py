"""
工具1: 查询ragflow中有哪些助手(聊天)  助手的名字-描述-关联的知识库s
https://ragflow.io/docs/python_api_reference#list-chat-assistants
只需要查询所有的助手! 拼接数据结构->大模型即可! 助手名 / 作用

工具2: 向ragflow提问 (助手/聊天)
https://ragflow.io/docs/python_api_reference#list-chat-assistants
步骤1: 根据助手的名字查询对应的助手 name: str | None = None,  chat
https://ragflow.io/docs/python_api_reference#session-management
步骤2: 基于助手创建一个会话
步骤3: 在会话上进行提问获取结果
步骤4: 关闭会话
"""
from langchain_core.tools import tool
from ragflow_sdk import RAGFlow
from dotenv import load_dotenv
import os
from api.monitor import monitor

def _load_ragflow_env() -> tuple[str,str]:
    """
    加载RAGFlow的环境变量（API密钥和服务地址）
    优先加载当前脚本目录下的.env文件，若不存在则加载系统环境变量

    Returns:
        Tuple[Optional[str], Optional[str]]:
            - 第一个值：RAGFlow API密钥（RAGFLOW_API_KEY）
            - 第二个值：RAGFlow服务地址（RAGFLOW_API_URL）
            - 若未配置则返回None
    """
    load_dotenv(override=True)

    # 从环境变量中读取配置
    api_key = os.getenv("RAGFLOW_API_KEY")
    base_url = os.getenv("RAGFLOW_API_URL")
    return api_key, base_url

# 工具1: 查询ragflow中有哪些助手(聊天)  助手的名字-描述-关联的知识库s
"""
def show_chat_list():
    list[chat(name,description,datasets:[{},{},{}])]
     有:  
        助手名: xx , 助手描述: xx ,关联的知识库: 1,2,3,4
        助手名: xx , 助手描述: xx ,关联的知识库: 1,2,3,4
        助手名: xx , 助手描述: xx ,关联的知识库: 1,2,3,4
    没有:
        当前ragflow没有任何助手可用!!!
    报错:
        检索ragflow助手助手列表出现异常! 异常信息为:{str(e)}
"""
@tool
def show_chat_list():
    """
    查询ragflow中的所有聊天助手和描述以及关联的知识库!
    为后续向具体的助手提问提供助手名称的支撑!
    :return: 助手名:x,描述:x,关联的知识库:x,x,x
    """
    monitor.report_tool(tool_name="查询助手名称列表工具")
    try:
        # 1.加载ragflow客户端
        api_key, base_url = _load_ragflow_env()
        ragflow = RAGFlow(api_key=api_key,base_url=base_url)
        # 2.获取所有的chat助手
        chat_list = ragflow.list_chats()
        # 3.判断和拼接助手的数据结构
        if not chat_list:
            # 没有
            return "当前ragflow没有任何助手可用!!!"
        # 有
        reg_result_str = ""
        # [chat(name=,description=,datasets=[{name},{name},{name}])]
        for chat in chat_list:
            reg_result_str += f"助手名: {chat.name} , 助手描述: {chat.description} ,关联的知识库: {','.join([dataset['name'] for dataset in chat.datasets])}\n"
        return reg_result_str
    except Exception as e:
        # 错误
        return f"检索ragflow助手助手列表出现异常! 异常信息为:{str(e)}"

"""
工具2: 向ragflow提问 (助手/聊天)
def create_session_ask(助手的名字,问题):
  步骤1: 链接ragflow客户端
  步骤2: 获取指定名称助手 list_chats(name=xxx) -> list[chat] [0]
  步骤3: chat创建会话 -> session
  步骤4: 向session发起提问(流式)
  步骤5: 收集流式结果
  步骤6: 关闭session会话
  步骤7: 返回结果
"""
@tool
def create_session_ask(chat_name:str,question:str):
    """
    向指定助手提问! chat_name提问的助手名称!question具体提问的问题, 通过show_chat_list工具确认的名称和功能点
    :param chat_name:
    :return:
    """
    print(f"chat_name={chat_name},question={question}")
    monitor.report_tool(tool_name="向指定助手提问工具",args={"助手名":chat_name,"问题":question})
    try:
        # 1.加载ragflow客户端
        api_key, base_url = _load_ragflow_env()
        ragflow = RAGFlow(api_key=api_key, base_url=base_url)
        # 2.获取所有的chat助手
        chat_list = ragflow.list_chats(name=chat_name)
        # 3.判断和拼接助手的数据结构
        if not chat_list:
            # 没有
            return f"ragflow中没有:{chat_name}助手,请重新核实!!"
        # 有
        # 4.获取助手
        chat = chat_list[0]
        # 5. 创建会话
        session = chat.create_session(name="临时会话")
        # 6. 向会话发起提问(流式)
        stream = session.ask(question=question, stream=True)
        final_result =""
        for chunk in stream:
            # += 累加  模型 . stream ()  1 2   3 4 5   6   7
            #         session.stream()  1 2  12345  1234567
            print(f"chunk={chunk}")
            final_result = chunk.content
        # 7. 关闭session会话
        chat.delete_sessions([session.id])
        return final_result
    except Exception as e:
        # 错误
        return f"检索ragflow助手助手列表出现异常! 异常信息为:{str(e)}"

# result = create_session_ask(chat_name="综合对话助手",question="空调不制冷了,应该怎么办?")
# print(result)
# result = show_chat_list()
# print(result)