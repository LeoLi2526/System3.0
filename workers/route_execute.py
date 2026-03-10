from utils.load_selector import load_config, load_prompt_template, call_llm_dashscope
from agents.multimodel_agent import EventDescriptionAgent
from agents.driving_data_agent import DrivingDataAgent
from workers.conflict_reminder_worker import ConflictReminderWorker
from typing import Optional, List, Dict, Any
from pathlib import Path
import os
import json
import re
import sys
from dotenv import load_dotenv
load_dotenv()
config_path = os.getenv("CONFIG_PATH")
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

class RouteExecuter:
    def __init__(self):
        self.config = load_config(config_path)
        self.EventDescriptionAgent = EventDescriptionAgent(prompt_name="multimodal_snapshot")
        self.DrivingDataAgent = DrivingDataAgent()
        self.conflict_reminder_worker = ConflictReminderWorker()

    def _safe_filename(self, s: Any) -> str:
        """将任意值转换为适合作为文件/目录名的安全字符串。"""
        if s is None:
            return "unknown"
        text = str(s).strip() or "unknown"
        text = re.sub(r"\s+", "_", text)
        # 仅保留常见安全字符
        text = re.sub(r"[^0-9A-Za-z_\-\u4e00-\u9fff]", "-", text)
        # 避免过长路径
        return text[:80]

    def _persist_memo_output(self, action_id: Any, merged_response: Dict[str, Any]) -> None:
        """将 memo 最终输出按 source_request_maker/source_start_time 落盘到 output 目录。"""
        try:
            request_maker = merged_response.get("source_request_maker", "unknown")
            start_time = merged_response.get("source_start_time", "unknown")

            maker_part = self._safe_filename(request_maker)
            time_part = self._safe_filename(start_time)
            action_part = self._safe_filename(action_id)

            base_dir = os.path.join("output", "memo_extraction", maker_part, time_part)
            os.makedirs(base_dir, exist_ok=True)


            file_path = os.path.join(base_dir, f"{action_part}.json")
            agent = self.EventDescriptionAgent
            driving_agent = self.DrivingDataAgent
            default_inputs_dir = str(PROJECT_ROOT / "process_results" / "multidata" / time_part)

            conflict_result = self.conflict_reminder_worker.detect_conflicts(merged_response)
            conflict_out_path = Path(file_path).parent / "conflict_reminder.json"
            with conflict_out_path.open("w", encoding="utf-8") as f:
                json.dump(conflict_result, f, ensure_ascii=False, indent=2)

            result = agent.analyze_event(default_inputs_dir)
            driving_result = driving_agent.analyze_event(default_inputs_dir, time_part)
            out_path = Path(file_path).parent / "camera_data.json"
            with out_path.open("w", encoding="utf-8") as f:
                        json.dump(result, f, ensure_ascii=False, indent=2)
            driving_out_path = Path(file_path).parent / "driving_data.json"
            with driving_out_path.open("w", encoding="utf-8") as f:
                        json.dump(driving_result, f, ensure_ascii=False, indent=2)
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(merged_response, f, ensure_ascii=False, indent=2)
        except Exception as e:
            # 落盘失败不影响主流程
            print(f"[WARN] memo 输出保存失败: {e}")

    def _build_final_response(self, worker_type_name: str, action_id: Any, response: Any, action_extractor_result: Dict[str, Any]) -> Dict[str, Any]:
        if worker_type_name != "MemoExtractionWorker":
            return {action_id: response}

        metadata = {
            "source_request_maker": action_extractor_result.get("request_maker", []),
            "source_start_time": action_extractor_result.get("start_time", ""),
            "source_description": action_extractor_result.get("descriptions", {})
        }

        if isinstance(response, dict):
            merged_response = {**response, **metadata}
            self._persist_memo_output(action_id, merged_response)
        else:
            merged_response = {
                "worker_output": response,
                **metadata
            }

            # 非 dict 情况也落盘，便于排查（字段名保持一致）
            self._persist_memo_output(action_id, merged_response)

        return {action_id: merged_response}


    def execute(self, worker_types: List[Dict[str, List]], action_extractor_results: Dict[str, Any]) -> List[Dict[str, Any]]:
        final_responses = []
        for worker_type_dict in worker_types:
            # worker_types 实际上是 [{worker_type: id}, ...] 这种结构
            worker_type_name = list(worker_type_dict.keys())[0]
            id = worker_type_dict[worker_type_name]
            last_response = None
            user_advice = None
            prompt_template = load_prompt_template(worker_type_name, for_worker=True)
            
            # 直接通过字典查找
            action_extractor_result = action_extractor_results.get(id)
            
            if not action_extractor_result:
                print(f"警告：未找到 ID 为 {id} 的动作详情，跳过执行。")
                continue
            prompt = prompt_template.format_map({"descriptions":action_extractor_result})
            print(f"正在执行任务 [{worker_type_name}] (ID: {id})...")
            
            response = call_llm_dashscope(prompt, "worker_model")

            
            while True:  
                print("" + "="*20 + " 执行结果 " + "="*20)
                if isinstance(response, (dict, list)):
                    print(json.dumps(response, indent=2, ensure_ascii=False))
                else:
                    print(response)
                print("="*50)
                
                # 用户确认环节
                user_input = input("结果是否满意？(y/输入修改意见): ").strip()  
                if user_input.lower() in ['y', 'yes', '']:
                    final_responses.append(
                        self._build_final_response(worker_type_name, id, response, action_extractor_result)
                    )
                    print("结果已确认。")
                    break
                else:
                    user_advice = user_input
                    last_response = response
                    print("已收到修改意见，正在重新生成...")
           
                
                # 如果有修改意见，插入修正 Prompt 片段
                    if user_advice and last_response:
                        correction_part = f"【修正模式】\n上一次的输出结果："+"{"+"last_response"+"}\n用户的修改意见："+"{"+"user_advice"+"}\n请根据用户的修改意见，对上一次的输出结果进行修改和完善。"
                    
                    # 尝试插入到格式指令之前
                        anchor = "请严格按照以下JSON格式输出："
                        if anchor in prompt_template:
                        # 在锚点之前插入
                        # split一次以防多个锚点（虽然不太可能）
                            parts = prompt.split(anchor, 1)
                            correction_part = correction_part.format_map({"last_response":last_response, "user_advice":user_advice})
                            current_prompt = parts[0] + correction_part + "" + anchor + parts[1]
                        else:
                        # 未找到锚点，追加到末尾
                            current_prompt = prompt_template + "" + correction_part

                    try:
                        #cycle_prompt = current_prompt_template.format_map({"last_response":last_response, "user_advice":user_advice})
                        cycle_response = call_llm_dashscope(current_prompt, "worker_model")
                        response = cycle_response
                    except Exception as e:
                        print(f"Prompt 构造失败: {e}")
                        break

                
        return final_responses
                
