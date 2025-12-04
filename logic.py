import json
import pandas as pd
import os

# ================= 数据配置 =================
GRADES = ["一年级", "二年级", "三年级", "四年级", "五年级", "六年级",
          "初一", "初二", "初三", "高一", "高二", "高三", "大一大二", "大三大四"]

WEIGHTS_CONFIG = {
    "小学1-2年级": {"BMI": 15, "肺活量": 15, "50米跑": 20, "坐位体前屈": 30, "1分钟跳绳": 20},
    "小学3-4年级": {"BMI": 15, "肺活量": 15, "50米跑": 20, "坐位体前屈": 20, "1分钟跳绳": 20, "1分钟仰卧起坐": 10},
    "小学5-6年级": {"BMI": 15, "肺活量": 15, "50米跑": 20, "坐位体前屈": 10, "1分钟跳绳": 10, "1分钟仰卧起坐": 20, "50米×8往返跑": 10},
    "初中/高中/大学": {
        "BMI": 15, "肺活量": 15, "50米跑": 20, "坐位体前屈": 10, "立定跳远": 10,
        "引体向上/仰卧起坐": 10, "耐力跑": 20
    }
}

BMI_RULES = {
    "男": {
        "一年级": [(13.5, 18.1), (13.4, 99), (18.2, 20.3), (20.4, 99)],
        "高一": [(16.5, 23.2), (16.4, 0), (23.3, 26.3), (26.4, 99)],
        "default": [(16.5, 23.2), (16.4, 0), (23.3, 26.3), (26.4, 99)] 
    },
    "女": {
        "高一": [(16.5, 22.7), (16.4, 0), (22.8, 25.2), (25.3, 99)],
        "default": [(16.5, 22.7), (16.4, 0), (22.8, 25.2), (25.3, 99)]
    }
}

STANDARDS = {
    "肺活量": {"type": "forward", "dtype": int, "data": {}},
    "50米跑": {"type": "reverse", "format": "float_1", "dtype": float, "data": {}},
    "坐位体前屈": {"type": "forward", "format": "float_1", "dtype": float, "data": {}},
    "1分钟跳绳": {"type": "forward", "is_bonus": True, "dtype": int, "data": {}},
    "立定跳远": {"type": "forward", "dtype": int, "data": {}},
    "1分钟仰卧起坐": {"type": "forward", "is_bonus": True, "dtype": int, "data": {}},
    "引体向上": {"type": "forward", "is_bonus": True, "dtype": int, "data": {}},
    "1000米跑": {"type": "reverse", "format": "time", "is_bonus": True, "data": {}},
    "800米跑": {"type": "reverse", "format": "time", "is_bonus": True, "data": {}},
    "50米×8往返跑": {"type": "reverse", "format": "time", "data": {}}
}

# ================= 数据加载 =================
def load_data():
    try:
        # 在Streamlit云端，文件就在当前目录下
        with open("sports_standards.json", "r", encoding="utf-8") as f:
            loaded_data = json.load(f)
        for proj, content in loaded_data.items():
            if proj in STANDARDS:
                STANDARDS[proj]["data"] = content["data"]
                if "bonus_data" in content:
                    STANDARDS[proj]["bonus_data"] = content["bonus_data"]
        return True
    except Exception as e:
        return str(e)

# 初始化数据
load_data()

# ================= 计算引擎类 =================
class CalculatorEngine:
    @staticmethod
    def get_project_list(grade, gender):
        group = ""
        if grade in ["一年级", "二年级"]: group = "小学1-2年级"
        elif grade in ["三年级", "四年级"]: group = "小学3-4年级"
        elif grade in ["五年级", "六年级"]: group = "小学5-6年级"
        else: group = "初中/高中/大学"
        
        raw_config = WEIGHTS_CONFIG[group]
        final_projects = {}
        for key, weight in raw_config.items():
            if key == "引体向上/仰卧起坐":
                proj = "引体向上" if gender == "男" else "1分钟仰卧起坐"
                final_projects[proj] = weight
            elif key == "耐力跑":
                proj = "1000米跑" if gender == "男" else "800米跑"
                final_projects[proj] = weight
            else:
                final_projects[key] = weight
        return final_projects

    @staticmethod
    def get_level_name(score):
        if score >= 90: return "优秀"
        if score >= 80: return "良好"
        if score >= 60: return "及格"
        return "不及格"

    @staticmethod
    def parse_time_str(val):
        try:
            val_str = str(val).strip()
            if "." in val_str:
                parts = val_str.split(".")
                if len(parts) == 2:
                    minute = int(parts[0])
                    sec_part = parts[1]
                    if len(sec_part) == 1: sec_part += "0"
                    second = int(sec_part)
                    if second >= 60: return float(val)
                    return minute * 60 + second
            return float(val)
        except: return 0

    @staticmethod
    def clean_data(val, project_name):
        if pd.isna(val) or str(val).strip() == "": return 0, False
        config = STANDARDS.get(project_name, {})
        if config.get("format") == "time":
            # 时间格式稍微特殊，需要返回原始解析后的float
            res = CalculatorEngine.parse_time_str(val)
            return res, True
        try:
            val_float = float(val)
            if config.get("dtype") == int: return int(val_float), True
            return round(val_float, 1), True
        except: return 0, False

    @staticmethod
    def calc_bmi_score(weight, height, gender, grade):
        try:
            h, w = float(height), float(weight)
            if h <= 0 or w <= 0: return 0, "数据错误", 0
            bmi = round(w / ((h / 100) ** 2), 1)
        except: return 0, "错误", 0
        
        rules = BMI_RULES.get(gender, {}).get(grade, BMI_RULES.get(gender, {}).get("default"))
        normal, low, over, fat = rules
        
        if bmi <= low[0]: return bmi, "低体重", 80
        elif normal[0] <= bmi <= normal[1]: return bmi, "正常", 100
        elif over[0] <= bmi <= over[1]: return bmi, "超重", 80
        elif bmi >= fat[0]: return bmi, "肥胖", 60
        else: return bmi, "异常", 60 

    @staticmethod
    def calc_bonus(project, gender, grade, val, standard_100, config):
        bonus_table = config.get("bonus_data", {}).get(gender, {}).get(grade)
        if not bonus_table: return 0 
        diff = val - standard_100
        max_bonus = 0
        if config["type"] == "reverse":
            for threshold, score in bonus_table:
                if diff <= threshold + 0.001:
                    if score > max_bonus: max_bonus = score
        else:
            for threshold, score in bonus_table:
                if diff >= threshold - 0.001:
                    if score > max_bonus: max_bonus = score
        return max_bonus

    @staticmethod
    def calc_single_score_detail(project, gender, grade, raw_val):
        cleaned_val, is_valid = CalculatorEngine.clean_data(raw_val, project)
        if not is_valid: return 0, 0, 0, "缺考", 0
        
        config = STANDARDS.get(project)
        table = config["data"].get(gender, {}).get(grade)
        if not table: return 0, 0, 0, "无标准", cleaned_val
        
        base_score = 0
        if config["type"] == "reverse":
            matched = False
            for threshold, s_val in table:
                if cleaned_val <= threshold + 0.001:
                    base_score = s_val
                    matched = True
                    break 
        else:
            matched = False
            for threshold, s_val in table:
                if cleaned_val >= threshold - 0.001:
                    base_score = s_val
                    matched = True
                    break 
        
        bonus_score = 0
        if base_score == 100 and config.get("is_bonus"):
            standard_100 = None
            for th, s in table:
                if s == 100:
                    standard_100 = th
                    break
            if standard_100 is not None:
                bonus_score = CalculatorEngine.calc_bonus(project, gender, grade, cleaned_val, standard_100, config)

        final = base_score + bonus_score
        level = CalculatorEngine.get_level_name(final)
        return final, base_score, bonus_score, level, cleaned_val