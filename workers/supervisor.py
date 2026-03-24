
from utils.load_selector import load_config
from workers.action_extractor import ActionExtractorWorker
from workers.intelligent_classifier import IntelligentActionClassifier
from workers.route_execute import RouteExecuter
from typing import Optional, List, Dict, Any
import os
from workers.prompt_creator import PromptCreatorWorker
from dotenv import load_dotenv
load_dotenv()
config_path = os.getenv("CONFIG_PATH")

class SupervisorWorker:
    def __init__(self, auto_execute: bool | None = None):
        self.config = load_config(config_path) # 从文件加载配置
        self.auto_execute = auto_execute if auto_execute is not None else (str(os.getenv("AUTO_CONFIRM", "false")).strip().lower() in {"1", "true", "yes", "y"})

        #Worker Initialization
        self.action_extractor = ActionExtractorWorker()
        self.intelligent_classifier = IntelligentActionClassifier()
        self.route_executer = RouteExecuter(auto_confirm=self.auto_execute)

    #Action Extraction
    def extract_actions(self, text_input: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.action_extractor.extract_actions(text_input)
    
    def extract_and_classify(self, text_input: Optional[str] = None) -> tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """
        执行动作提取和初步分类
        返回: (以ID为键的动作提取结果字典, 包含分类信息的完整结果列表)
        """
        action_extractor_list = self.extract_actions(text_input)
        if not isinstance(action_extractor_list, list):
            action_extractor_list = []

        # 将列表转换为字典，以ID为键，方便后续查找
        action_extractor_results = {item['id']: item for item in action_extractor_list if 'id' in item}
        
        classified_results = []

        # 遍历字典的值进行分类
        for action_extractor_result in action_extractor_results.values():
            classifier_result = self.intelligent_classifier.classify_actions(action_extractor_result)
            # 组合基本信息和分类结果
            plus_information = {
                "id": action_extractor_result.get("id", ""),
                "source_request_maker": action_extractor_result.get("request_maker", []),
                "source_start_time": action_extractor_result.get("start_time", ""),
                # 保留原始描述以便查看
                "source_description": action_extractor_result.get("descriptions", {}) 
            }
            
            classifier_full_result = {**plus_information, **classifier_result}
            classified_results.append(classifier_full_result)
            
        return action_extractor_results, classified_results

    def execute_filtered_actions(self, filtered_classified_results: List[Dict[str, Any]], action_extractor_results: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        执行经过筛选的动作列表
        :param filtered_classified_results: 经过筛选的分类结果列表
        :param action_extractor_results: 原始动作提取结果字典 (ID -> Action)
        """
        worker_types = []
        unknown_results = []
        
        # 分离已知和未知类型的任务
        for result in filtered_classified_results:
            if result.get("worker_type") == "unknown":
                unknown_results.append(result)
            else:
                worker_types.append({result['worker_type']: result['id']})

        # 处理未知类型的任务 (Prompt Creation)
        if len(unknown_results) > 0:
            prompt_creator = PromptCreatorWorker()
            
            for unknown_result in unknown_results:
                # 传入单个 unknown_result 包装成列表，以及完整的动作字典
                new_prompt, worker_type = prompt_creator.prompt_creation([unknown_result], action_extractor_results, user_advice=None)
                
                # 确保目录存在
                os.makedirs("utils/templates/prompt_templates/workers_templates/", exist_ok=True)
                
                temporary_prompt_path = f"utils/templates/prompt_templates/workers_templates/{worker_type}.txt"
                with open(temporary_prompt_path, "w", encoding="utf-8") as f:
                    f.write(new_prompt)
                
                worker_types.append({worker_type: unknown_result['id']})

        # 执行路由
        final_responses = self.route_executer.execute(worker_types, action_extractor_results)
        return final_responses

    def complete_process(self) -> List[Dict[str, Any]]:
        # 保留此方法以兼容旧调用方式，或作为全自动流程的入口
        action_extractor_results, classified_results = self.extract_and_classify()
        return self.execute_filtered_actions(classified_results, action_extractor_results)

    def process_request(
        self,
        text_input: Optional[str] = None,
        selected_ids: Optional[List[str]] = None,
        auto_select_all: bool = True,
    ) -> Dict[str, Any]:
        action_results, classified_results = self.extract_and_classify(text_input=text_input)
        if not classified_results:
            return {
                "action_results": action_results,
                "classified_results": [],
                "selected_results": [],
                "final_responses": [],
            }

        selected_results = classified_results
        if selected_ids:
            selected_id_set = {str(item) for item in selected_ids}
            selected_results = [item for item in classified_results if str(item.get("id", "")) in selected_id_set]
        elif not auto_select_all:
            selected_results = []

        final_responses = self.execute_filtered_actions(selected_results, action_results) if selected_results else []
        return {
            "action_results": action_results,
            "classified_results": classified_results,
            "selected_results": selected_results,
            "final_responses": final_responses,
        }

if __name__ == "__main__":
    x = SupervisorWorker().complete_process()
    print(x)
