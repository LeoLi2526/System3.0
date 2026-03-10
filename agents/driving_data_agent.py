import json
import math
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List


class DrivingDataAgent:
    def __init__(self, seed: int | None = 42):
        self.random = random.Random(seed)

    def _parse_start_time(self, time_str: str) -> datetime:
        return datetime.strptime(time_str, "%Y-%m-%d_%H-%M-%S")

    def _simulate_points(self, start_time: datetime, point_count: int = 21) -> List[Dict[str, Any]]:
        """围绕 start_time 生成一段模拟驾驶轨迹数据。"""
        center_lat = 31.2304 + self.random.uniform(-0.01, 0.01)
        center_lon = 121.4737 + self.random.uniform(-0.01, 0.01)

        base_speed = self.random.uniform(25, 65)
        points: List[Dict[str, Any]] = []

        for i in range(point_count):
            offset_seconds = (i - point_count // 2) * 5
            current_time = start_time + timedelta(seconds=offset_seconds)

            speed = max(0.0, base_speed + 8 * math.sin(i / 3) + self.random.uniform(-4, 4))
            lat = center_lat + 0.00015 * i + self.random.uniform(-0.00008, 0.00008)
            lon = center_lon + 0.00012 * i + self.random.uniform(-0.00008, 0.00008)

            points.append(
                {
                    "timestamp": current_time.strftime("%Y-%m-%d %H:%M:%S"),
                    "speed_kmh": round(speed, 2),
                    "latitude": round(lat, 6),
                    "longitude": round(lon, 6),
                }
            )

        return points

    def analyze_event(self, folder_path: str, start_time_window: str) -> Dict[str, Any]:
        """
        生成并保存模拟驾驶数据，行为风格与 multimodal_agent 的 analyze_event 保持一致：
        - 接收一个目标文件夹
        - 返回 JSON 对象
        - 自动保存到该文件夹下的 driving_data.json
        """
        out_dir = Path(folder_path)
        out_dir.mkdir(parents=True, exist_ok=True)

        parsed_start_time = self._parse_start_time(start_time_window)
        points = self._simulate_points(parsed_start_time)

        payload: Dict[str, Any] = {
            "start_time_window": start_time_window,
            "summary": {
                "point_count": len(points),
                "avg_speed_kmh": round(sum(p["speed_kmh"] for p in points) / len(points), 2),
                "max_speed_kmh": round(max(p["speed_kmh"] for p in points), 2),
                "min_speed_kmh": round(min(p["speed_kmh"] for p in points), 2),
            },
            "trajectory": points,
        }

        
        

        return payload
