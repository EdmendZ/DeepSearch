from ragflow_sdk import RAGFlow
from pathlib import Path

def create_data_set():
    """
      演示使用代码进行知识库的创建
    :return:
    """
    # 1.登录ragflow -> 认证
    # ragflow
    ragflow = RAGFlow(api_key="ragflow-FkYjZiZThlN2I3NjExZjFhYjc0NDZlNj",base_url="http://175.27.250.54")
    # 2. 创建知识库(知识库名称 / 知识库嵌入式模型)
    # embedding_model = "模型的名称 @ 模型的供应商"
    created_data_set = ragflow.create_dataset(name="驴蛋蛋的知识库",embedding_model="text-embedding-v3@Tongyi-Qianwen")
    print(f"{created_data_set}")

def upload_file_to_data_set():

    # 1. 登录ragflow -> 认证
    ragflow = RAGFlow(api_key="ragflow-FkYjZiZThlN2I3NjExZjFhYjc0NDZlNj", base_url="http://175.27.250.54")
    # 2. 获取指定的知识库
    dataset_list = ragflow.list_datasets(id="c7c8243a7dc811f1b2c946e697c47246")
    current_dataset = dataset_list[0]
    # 3.向地址上传文件
    document_list = []
    xlsx_path = Path() / "1020企业面试真题.xlsx"
    blob = xlsx_path.read_bytes()
    document_list.append({
        "display_name": xlsx_path.stem,  # 展示名称  .stem 没有后缀的名称 .name 带后缀的名称 .suffix 后缀
        "name": xlsx_path.stem,  # 文件名
        "blob": blob  # 文件二进制内容
    })
    current_dataset.upload_documents(document_list)

upload_file_to_data_set()