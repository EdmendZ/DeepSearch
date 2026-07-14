import shutil
import uuid
from pathlib import Path

from deepagents import create_deep_agent

from agent.prompts import main_agent_config
from agent.subagents.database_query_agent import database_query_agent
from agent.subagents.knowledge_base_agent import knowledge_base_agent
from agent.subagents.network_search_agent import network_search_agent
from api.context import set_thread_context, set_session_context, reset_session_context
from api.monitor import monitor
from tools.upload_file_read_tool import read_file_content
from tools.markdown_tools import generate_markdown
from tools.pdf_tools import convert_md_to_pdf
from agent.llm import model
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

# todo 构建一个主智能体
# todo 很单纯的主智能体(模型/提示词/tools/subagents)
checkpointer = InMemorySaver()
main_agent = create_deep_agent(
    model=model,
    system_prompt=main_agent_config['system_prompt'],
    tools=[
        read_file_content,
        generate_markdown,
        convert_md_to_pdf
    ],
    subagents=[
        database_query_agent,
        knowledge_base_agent,
        network_search_agent
    ],
    checkpointer=checkpointer,
    # store=,
    # backend=,
    # permissions=,
    # interrupt_on=,
    # memory=,
    # context_schema=,
    # skills=,
)

# todo 扩展的配置 memory -> 规则和风格 AGENTS.md preferences.md
# todo 扩展的配置 skills -> 转md / 转pdf
# todo 扩展的配置 checkpointer -> 存储 + 同一个thread_id实现连续提问 [同一个会话]


# todo 提供主智能体执行的方法
project_root = Path(__file__).parents[1].resolve()  # 核心：自动识别项目根目录
print(f"----------------project_root-----------------: {project_root}")


def _prepare_session_environment(thread_id: str):
    """
    初始化会话运行环境（会话文件夹,以及相对路径，上传文件的信息！）。
    目标：
    1. 创建独立的物理工作空间。
    2. 处理用户上传的文件。
    3. 生成供 Agent 和前端使用的路径上下文（提示词）。

    执行步骤：
    1. 创建绝对路径：`project_root/output/session_{uuid}`。
    2. 标准化路径：转换为 POSIX 风格 (`/`) 以兼容 LLM 和跨平台。
    3. 文件迁移：将 `updated/session_{uuid}` 中的文件复制到工作目录。
    4. 构造提示词：生成包含已上传文件列表的 Context 文本。

    Returns:
        tuple: (
            session_dir_str (str): 物理工作目录的绝对路径 (当前会话对应文件存储位置)。
            relative_session_dir (str): 相对于项目根目录的路径 (用于提示词)。
            uploaded_info (str): 注入到 Prompt 中的文件列表描述。
        )
    """
    # 1. [创建] 定义并创建会话的绝对输出路径
    session_dir = project_root / "output" / f"session_{thread_id}"
    session_dir.mkdir(parents=True, exist_ok=True)

    # 2. [标准化] 路径转为 POSIX 风格 (防止大模型因反斜杠产生幻觉)
    # c://项目/output/session_dir -> 前端需要的真实地址
    session_dir_str = str(session_dir).replace("\\", "/")

    # 3. [相对化] 获取相对路径 (用于提示词展示，如 "output/session_123")
    # 项目下的地址  /output/session_dir -> 相对地址
    # 相对地址是给模型看的!
    relative_session_dir = str(session_dir.relative_to(project_root)).replace("\\", "/")

    # 4. [迁移] 检查并处理上传文件
    upload_dir = project_root / "updated" / f"session_{thread_id}"
    uploaded_info = ""

    """
      session_dir_str -> 给前端 -> 查询当前会话的所有文件!  生成的文件存储到这! 前端就可以看的到! 绝对地址
      relative_session_dir -> 给模型看的 -> 生成文件,给文件起名字! 在这个文件夹下叫啥! 
      upload_dir -> 上传的文件 -> 模型运行的时候转存到 session_dir_str 1. 模型只知道有relative_session_dir
                                                                  2. 直接放的话分不清生成的还是本次上传的!
    """



    if upload_dir.exists():
        files = [f.name for f in upload_dir.iterdir() if f.is_file()]

        if files:
            for f in files:
                # 核心动作：将文件从临时上传区复制到正式工作区
                shutil.copy2(upload_dir / f, session_dir / f)

            # 5. [构造] 生成文件列表提示词
            # deepagent / read...
            uploaded_info = (f"\n    [已上传文件] 已加载到工作目录:\n" +
                             "\n".join([f"    - {f}" for f in files]) +
                             "\n    请优先使用工具读取并参考这些文件。")

    return session_dir_str, relative_session_dir, uploaded_info


def _process_stream_chunk(chunk):
    """
    处理 LangGraph 流式输出的增量状态 (Stream Processing)。
    目标：
    1. 解析 Agent 的每一步思考和行动。
    2. 识别关键事件（工具调用、子 Agent 委派、最终回复）。
    3. 通过 Monitor 实时上报状态给前端。
    核心逻辑：
    - 监听 `tool_calls` -> 记录日志，若是 'task' 则上报子 Agent 状态。
    - 监听 `content` -> 若无工具调用，则视为 Agent 的最终回复。
    Args:
        chunk (dict): 增量状态字典，如 {"node_name": {"messages": [AIMessage(...)]}}
    """
    # 1. [记录] 记录原始数据便于回溯
    # logger.log_main_chunk(chunk)

    # 2. [遍历] 解析每个节点的输出 (通常是 'agent' 或 'tools' 节点)
    #  {"model/tools":{"messages":[AI / Tool]}}
    for node_name, state in chunk.items():
        if not state or "messages" not in state: continue
        # 3. [提取] 获取最新一条消息 (Latest Message)
        messages = state["messages"]
        if isinstance(messages, list) and messages:
            last_msg = messages[-1]
            # 4. [分支] 处理 AI 消息 (AIMessage)
            if node_name == "model":
                # Case 1: Agent 决定调用工具 (Tool Call)
                if last_msg.tool_calls:
                    for tool in last_msg.tool_calls:
                        # 特殊处理：如果是 'task' 工具，说明正在委派给子 Agent
                        if tool['name'] == 'task':
                            # 往前端推送消息
                            monitor.report_assistant(
                                tool['args'].get('subagent_type', 'Agent'),
                                {"desc": tool['args'].get('description')}
                            )
                        # name != task调用了工具  todo  # 埋在tool工具中!
                # Case 2: Agent 生成最终回复 (Final Answer)
                elif last_msg.content:
                    monitor.report_task_result(last_msg.content)
            # elif node_name == 'tools':
            #     调用工具返回结果


# todo 执行主智能体
# stream =  deep_agent.stream(input={},config={},context..)
# for chunk in stream -> print(过程) -> _process_stream_chunk(推动前端)
# todo封装一个执行方法!    前端 -> 提问 -> fastapi server.py -> 执行方法  async xxx(question:str,thread_id:str)  async for  astream

# ====================== 核心执行逻辑 ======================
async def run_deep_agent(task_query: str, thread_id: str = None):
    """
    DeepAgents 核心执行入口 (Agent Execution Runtime)。

    目标：
    1. 接收用户的自然语言任务。
    2. 准备独立的运行环境 (Workspace)。
    3. 启动 LangGraph 智能体，并通过流式 (Stream) 实时处理每一步。
    4. 确保上下文隔离和异常安全。

    执行步骤：
    1. ID 初始化：确保每个任务有唯一的 `thread_id`。
    2. 环境准备：创建目录、迁移文件、生成路径信息。
    3. 上下文绑定：将 `thread_id` 和 `session_dir` 绑定到当前线程 (ContextVar)。
    4. 提示词构建：将环境信息注入到 Prompt。
    5. 流式执行：驱动 LangGraph 运行，并实时解析/上报每一个 Chunk。
    6. 资源清理：任务结束后（无论成功失败）重置上下文。
    """
    # 2. [环境准备] 创建目录、处理上传文件
    # 真实地址 -> 前端
    # relative_session_dir -> 相对地址 -> 给模型看 -> 放在提示词中
    # uploaded_info -> 上传了哪些文件告诉模型 让模型去读
    session_dir_str, relative_session_dir, uploaded_info = _prepare_session_environment(thread_id)

    # 3. [上下文绑定] 初始化 ContextVars (关键：隔离并发请求)
    # 协程共享同一个线程id
    thread_token = set_thread_context(thread_id)





    session_token = set_session_context(session_dir_str)

    # 给前端推送文件夹，方便后续查询当前会话对应文件夹下的所有文件
    # 给前端传递真实存储数据的文件夹
    monitor.report_session_dir(session_dir_str)

    # 4. [运行时配置] LangChain Config (注入记忆 key)
    config = {
        "configurable": {"thread_id": thread_id},  # 用于 MemorySaver 记忆上下文
    }
    # 5. [提示词构建] 动态注入环境约束
    path_instruction = f"""
    【工作环境指令】
    工作目录: {relative_session_dir}
    {uploaded_info}

    规则：
    1. 新生成文件必须保存到工作目录：'{relative_session_dir}/filename'
    2. 读取已上传的文件时，请直接将文件名（例如：'开篇.txt'）作为 filename 参数传入（read_file_content）读取工具，不要带上任何目录前缀。
    3. 使用相对路径，禁止使用绝对路径
    4. 若存在上传文件，请先分析内容
    """

    # 6. [流式执行] 启动 Agent 循环
    try:
        # astream: 异步生成器，像流水线一样逐个吐出 Agent 的思考片段
        async for chunk in main_agent.astream(
                {"messages": [{"role": "user", "content": task_query + path_instruction}]},
                config=config
        ):
            # 实时处理每一个片段 (上报前端)
            _process_stream_chunk(chunk)
        return "Done"
    except Exception as e:
        # 7. [异常处理] 兜底捕获
        print(f"Error: {e}")
        monitor._emit("error", f"Execution failed: {e}")
        return f"Error: {e}"

    finally:
        # 8. [资源清理] 必须重置 ContextVars，防止线程池复用导致的上下文污染
        if 'session_token' in locals():
            reset_session_context(session_token, thread_token)