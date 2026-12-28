from datetime import datetime, timedelta
import math
import numpy as np
import requests

# Tọa độ mặc định tại TP. Hồ Chí Minh (khu vực Thủ Đức / HCMUTE)
CITY_NAME = "TP. Hồ Chí Minh"
HCM_LAT = 10.8505
HCM_LON = 106.7719

# Bảng ánh xạ mã thời tiết chuẩn WMO từ Open-Meteo sang tiếng Việt
WMO_WEATHER_MAP = {
    0: "Trời quang",
    1: "Ít mây",
    2: "Có mây",
    3: "Nhiều mây",
    45: "Sương mù",
    48: "Sương mù dày",
    51: "Mưa phùn nhẹ",
    53: "Mưa phùn",
    55: "Mưa phùn dày",
    61: "Mưa nhẹ",
    63: "Mưa vừa",
    65: "Mưa to",
    80: "Mưa rào nhẹ",
    81: "Mưa rào",
    82: "Mưa rào lớn",
    95: "Giông bão",
    96: "Giông kèm mưa đá",
    99: "Giông bão mạnh",
}


def decode_weather_code(code):
    """Chuyển đổi mã thời tiết WMO sang mô tả tiếng Việt ngắn gọn."""
    return WMO_WEATHER_MAP.get(int(code), "Có mây")


def _generate_fallback_weather():
    """Tạo dữ liệu mô phỏng thực tế khi mất kết nối Internet (Offline mode)."""
    now = datetime.now().replace(minute=0, second=0, microsecond=0)
    history_times, history_temps, history_hums, history_winds = [], [], [], []

    for offset in range(-71, 1):
        dt = now + timedelta(hours=offset)
        phase = 2.0 * math.pi * (dt.hour - 9) / 24.0
        temp = round(28.5 + 4.0 * math.sin(phase), 1)
        hum = round(min(98.0, max(40.0, 72.0 - 12.0 * math.sin(phase))), 1)
        wind = round(max(1.0, 6.5 + 2.8 * math.sin(phase + 0.5)), 1)
        history_times.append(dt.strftime("%Y-%m-%dT%H:00"))
        history_temps.append(temp)
        history_hums.append(hum)
        history_winds.append(wind)

    return {
        "city": CITY_NAME,
        "source": "Dữ liệu mô phỏng (Offline)",
        "current": {
            "temp": history_temps[-1],
            "humidity": history_hums[-1],
            "wind": history_winds[-1],
            "desc": "Có mây",
            "time": now.strftime("%d/%m/%Y %H:%M"),
        },
        "history_times": history_times,
        "history_temps": history_temps,
        "history_hums": history_hums,
        "history_winds": history_winds,
    }


def fetch_realtime_weather():
    """Gọi REST API Open-Meteo để lấy dữ liệu thời tiết TP. HCM theo thời gian thực."""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": HCM_LAT,
        "longitude": HCM_LON,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m",
        "past_days": 3,
        "forecast_days": 2,
        "timezone": "Asia/Ho_Chi_Minh",
    }
    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        payload = response.json()
    except Exception:
        return _generate_fallback_weather()

    current = payload["current"]
    hourly = payload["hourly"]

    current_hour_key = current["time"][:13]
    cutoff_idx = len(hourly["time"])
    for idx, t_str in enumerate(hourly["time"]):
        if t_str[:13] > current_hour_key:
            cutoff_idx = idx
            break

    history_times = hourly["time"][:cutoff_idx][-72:]
    history_temps = [float(x) for x in hourly["temperature_2m"][:cutoff_idx][-72:]]
    history_hums = [float(x) for x in hourly["relative_humidity_2m"][:cutoff_idx][-72:]]
    history_winds = [float(x) for x in hourly["wind_speed_10m"][:cutoff_idx][-72:]]

    current_dt = datetime.strptime(current["time"], "%Y-%m-%dT%H:%M")
    return {
        "city": CITY_NAME,
        "source": "Open-Meteo (Thời gian thực)",
        "current": {
            "temp": float(current["temperature_2m"]),
            "humidity": float(current["relative_humidity_2m"]),
            "wind": float(current["wind_speed_10m"]),
            "desc": decode_weather_code(current["weather_code"]),
            "time": current_dt.strftime("%d/%m/%Y %H:%M"),
        },
        "history_times": history_times,
        "history_temps": history_temps,
        "history_hums": history_hums,
        "history_winds": history_winds,
    }


def _build_features(series, hour, window):
    """Tạo vector đặc trưng gồm cửa sổ trượt + chu kỳ giờ (sin/cos) + hệ số chặn."""
    angle = 2.0 * math.pi * hour / 24.0
    return list(series[-window:]) + [math.sin(angle), math.cos(angle), 1.0]


def train_and_predict_ml(values, hours, window=6, future_steps=24, alpha=1.0, bounds=None):
    """Huấn luyện mô hình Ridge Regression (NumPy) và dự báo chuỗi thời gian 24 giờ."""
    X_rows, y_rows = [], []
    for idx in range(window, len(values)):
        prev_window = values[idx - window : idx]
        X_rows.append(_build_features(prev_window, hours[idx], window))
        y_rows.append(values[idx])

    X = np.array(X_rows, dtype=float)
    y = np.array(y_rows, dtype=float)
    split = max(1, int(len(X) * 0.8))

    reg = alpha * np.eye(X.shape[1])
    reg[-1, -1] = 0.0

    # Đánh giá sai số MAE trên tập kiểm tra (20% cuối)
    w_eval = np.linalg.solve(X[:split].T @ X[:split] + reg, X[:split].T @ y[:split])
    y_test_pred = X[split:] @ w_eval
    mae = float(np.mean(np.abs(y[split:] - y_test_pred)))

    # Huấn luyện lại trên toàn bộ dữ liệu lịch sử để dự báo tương lai
    weights = np.linalg.solve(X.T @ X + reg, X.T @ y)

    rolling = list(values[-window:])
    last_hour = hours[-1]
    predictions = []
    for step in range(1, future_steps + 1):
        next_hour = (last_hour + step) % 24
        feat = np.array(_build_features(rolling, next_hour, window), dtype=float)
        pred_val = float(feat @ weights)
        if bounds is not None:
            pred_val = max(bounds[0], min(bounds[1], pred_val))
        predictions.append(round(pred_val, 1))
        rolling.append(pred_val)

    return predictions, round(mae, 2)


def get_weather_and_forecast():
    """Tổng hợp dữ liệu thời tiết hiện tại và dự báo ML cho cả 3 thông số."""
    data = fetch_realtime_weather()
    hours = [datetime.strptime(t, "%Y-%m-%dT%H:%M").hour for t in data["history_times"]]
    last_dt = datetime.strptime(data["history_times"][-1], "%Y-%m-%dT%H:%M")

    pred_temps, mae_temp = train_and_predict_ml(
        data["history_temps"], hours, window=6, future_steps=24, alpha=1.0, bounds=(5.0, 50.0)
    )
    pred_hums, mae_hum = train_and_predict_ml(
        data["history_hums"], hours, window=6, future_steps=24, alpha=1.0, bounds=(15.0, 100.0)
    )
    pred_winds, mae_wind = train_and_predict_ml(
        data["history_winds"], hours, window=6, future_steps=24, alpha=1.0, bounds=(0.0, 60.0)
    )
    future_times = [(last_dt + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(1, 25)]

    data["pred_times"] = future_times
    data["pred_temps"] = pred_temps
    data["pred_hums"] = pred_hums
    data["pred_winds"] = pred_winds
    data["mae_temp"] = mae_temp
    data["mae_hum"] = mae_hum
    data["mae_wind"] = mae_wind
    return data
