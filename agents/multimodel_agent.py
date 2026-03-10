import os
import sys
import base64
import json
import logging
from pathlib import Path
from openai import OpenAI
import dotenv

# Ensure project root is on sys.path so we can import utils.* when running this file directly
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.load_selector import load_prompt_template

# Load environment variables
dotenv.load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class EventDescriptionAgent:
    def __init__(self, prompt_name: str = "multimodal_snapshot", examples_path: str | None = None):
        """
        初始化多模态事件描述代理。
        - prompt_name: 位于 utils/templates/prompt_templates 下的提示词文件名（不含扩展名）
        - examples_path: 可选的示例JSON文件路径（当前不强制使用，仅保留兼容）
        """
        # Initialize OpenAI client compatible with DashScope
        self.client = OpenAI(
            api_key=os.getenv("DASHSCOPE_API_KEY"),
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        )
        self.model = "qwen3-omni-flash"
        self.examples = self._load_examples(examples_path) if examples_path else []
        # Load system prompt template from file
        self.system_prompt = load_prompt_template(prompt_name) 

    def _load_examples(self, examples_path):
        try:
            with open(examples_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logging.error(f"Failed to load examples: {e}")
            return []

    def _encode_image(self, image_path):
        """Encodes an image to a base64 string."""
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode("utf-8")

    def _load_data(self, folder_path):
        """Loads text and images from the specified folder."""
        texts = []
        images = []
        
        if not os.path.exists(folder_path):
            raise FileNotFoundError(f"Folder not found: {folder_path}")

        files = sorted(os.listdir(folder_path))
        
        for file in files:
            file_path = os.path.join(folder_path, file)
            if file.lower().endswith(('.png', '.jpg', '.jpeg')):
                logging.info(f"Loading image: {file}")
                base64_image = self._encode_image(file_path)
                images.append(base64_image)
            elif file.lower().endswith('.txt'):
                logging.info(f"Loading text: {file}")
                with open(file_path, 'r', encoding='utf-8') as f:
                    texts.append(f.read())
        
        return "".join(texts), images

    def analyze_event(self, folder_path: str) -> dict:
        """
        分析指定文件夹中的多模态数据（图片 + 可选文本），严格返回JSON对象：
        {"description": str, "reason": str, "confidence": float}
        """
        logging.info(f"Processing event folder: {folder_path}")
        text_context, images = self._load_data(folder_path)

        system_content = self.system_prompt

        messages = [
            {
                "role": "system",
                "content": system_content
            },
            {
                "role": "user",
                "content": []
            }
        ]

        # Add images to the message
        for img_b64 in images:
            messages[1]["content"].append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{img_b64}"
                },
            })

        # Add text context to the message
        if text_context:
            messages[1]["content"].append({
                "type": "text",
                "text": f"以下是关于该突发事件的文字描述信息：{text_context}请结合图片和文字，生成该突发事件的概括性描述。"
            })
        else:
            messages[1]["content"].append({
                "type": "text",
                "text": "请根据提供的图片，生成该突发事件的概括性描述。"
            })

        try:
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                modalities=["text"],
                stream=False,
                response_format={"type": "json_object"}
            )
            content = (completion.choices[0].message.content or "").strip()
            # Clean up possible markdown code fences
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            content = content.strip()

            # Expect strict JSON per prompt
            try:
                parsed = json.loads(content)
            except Exception:
                logging.error(f"JSON parsing failed. Raw content: {content}")
                return {"error": "JSONDecodeError", "raw_content": content}

            # Normalize fields
            if isinstance(parsed, dict):
                if "confidence" in parsed:
                    try:
                        parsed["confidence"] = float(parsed["confidence"])
                    except Exception:
                        pass
                # Save to camera_data.json in the same folder
                try:
                    out_dir = Path(folder_path)
                    out_dir.mkdir(parents=True, exist_ok=True)
                    out_file = out_dir / "camera_data.json"
                    with out_file.open("w", encoding="utf-8") as f:
                        json.dump(parsed, f, ensure_ascii=False, indent=2)
                    logging.info(f"Saved camera data to {out_file}")
                except Exception as se:
                    logging.error(f"Failed to save camera_data.json: {se}")
                return parsed
            else:
                return {"error": "InvalidFormat", "raw_content": content}

        except Exception as e:
            logging.error(f"Error during generation: {str(e)}")
            return {"error": str(e)}

if __name__ == "__main__":
    # Default input folder for multimodal snapshot
    default_inputs_dir = str(PROJECT_ROOT / "process_results" / "multidata" / "2026-02-09_17-52-09")
    agent = EventDescriptionAgent(prompt_name="multimodal_snapshot")

    if os.path.exists(default_inputs_dir):
        print("-" * 50)
        result = agent.analyze_event(default_inputs_dir)
        print("多模态快照JSON：")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        out_path = Path(default_inputs_dir) / "camera_data.json"
        if out_path.exists():
            print(f"已保存：{out_path}")
    else:
        print(f"Input directory not found: {default_inputs_dir}")
