import os
import re
from typing import List, Dict, Optional

class CodeSlicer:
    """高信噪比代码切片提取器 (精准提取关键方法与生命周期上下文)"""

    @staticmethod
    def slice_ad_related_code(file_path: str, max_lines: int = 180) -> str:
        if not os.path.exists(file_path):
            return ""

        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
        except Exception:
            return ""

        if len(lines) <= max_lines:
            return "".join(lines)

        # 针对超长文件，提取关键业务与生命周期方法上下文
        keywords = ["onCreate", "onDestroy", "onResume", "onPause", "callback", "listener", "password", "secret", "token", "Thread.sleep"]
        relevant_ranges = []

        for i, line in enumerate(lines):
            if any(k in line for k in keywords):
                start = max(0, i - 15)
                end = min(len(lines), i + 25)
                relevant_ranges.append((start, end))

        if not relevant_ranges:
            # 默认提取前部代码
            return "".join(lines[:max_lines])

        # 合并重叠区间
        merged = []
        for start, end in sorted(relevant_ranges):
            if not merged:
                merged.append([start, end])
            else:
                prev_start, prev_end = merged[-1]
                if start <= prev_end + 5:
                    merged[-1][1] = max(prev_end, end)
                else:
                    merged.append([start, end])

        result_chunks = []
        for start, end in merged[:4]:  # 最多取 4 个高相关区块
            chunk = f"// --- [Lines {start+1} - {end}] ---\n" + "".join(lines[start:end])
            result_chunks.append(chunk)

        return "\n\n".join(result_chunks)
