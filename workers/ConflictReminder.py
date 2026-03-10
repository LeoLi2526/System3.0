from utils.load_selector import load_prompt_template, load_config, call_llm_dashscope
from dotenv import load_dotenv
import os
import json

load_dotenv()
config_path = os.getenv("CONFIG_PATH")
result_path = os.getenv("RESULT_PATH")

class ConflictReminderWorker:
    def __init__(self):
        self.prompt_template = load_prompt_template("conflict_reminder") # 从文件加载提示模板
        self.config = load_config(config_path) # 从文件加载配置

    def check_conflicts(self, text_input: str) -> str:
        prompt = self.prompt_template.replace("{full_text}", text_input)
        
        response = call_llm_dashscope(prompt, 'conflict_reminder_model').get("conflicts", "No conflicts detected.")
        
        return response