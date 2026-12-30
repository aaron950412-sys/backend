"""建議熱量的計算 (Mifflin-St Jeor 公式)。"""
from datetime import date

ACTIVITY_FACTORS = {
    "sedentary": 1.2,     # 久坐，幾乎不運動
    "light": 1.375,       # 每週運動 1-3 天
    "moderate": 1.55,     # 每週運動 3-5 天
    "active": 1.725,      # 每週運動 6-7 天
    "very_active": 1.9,   # 勞力工作或高強度訓練
}
GOAL_ADJUSTMENTS = {"lose": -500, "maintain": 0, "gain": 300}  # 大卡
MIN_KCAL = {"female": 1200, "male": 1500}
# 三大營養素占熱量的比例，以及每公克的大卡數
MACROS = {"protein": (0.2, 4), "fat": (0.3, 9), "carbs": (0.5, 4)}


def macro_targets(kcal: int) -> dict:
    """依每日建議熱量換算三大營養素的目標公克數。"""
    return {name: round(kcal * share / per_gram) for name, (share, per_gram) in MACROS.items()}


def age_on(birth_date: date, day: date) -> int:
    return day.year - birth_date.year - ((day.month, day.day) < (birth_date.month, birth_date.day))


def estimate(gender: str, age: int, height: float, weight: float, activity_level: str, goal_type: str) -> dict:
    bmr = 10 * weight + 6.25 * height - 5 * age + (5 if gender == "male" else -161)
    tdee = bmr * ACTIVITY_FACTORS[activity_level]
    target = tdee + GOAL_ADJUSTMENTS[goal_type]
    return {
        "bmr": round(bmr),
        "tdee": round(tdee),
        "suggested_kcal": round(max(target, MIN_KCAL[gender])),
        "floor_applied": target < MIN_KCAL[gender],
    }
