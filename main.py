import os
import sys
from datetime import datetime

import matplotlib
matplotlib.use("Qt5Agg") # chi dinh backend Qt5 cho Matplotlib
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas # nhap FigureCanvasQTAgg de nhúng biểu đồ Matplotlib vào PyQt5
from matplotlib.figure import Figure

from PyQt5.QtCore import Qt, QThread, QTimer, pyqtSignal # nhap Qt, QThread, QTimer, pyqtSignal de su dung trong PyQt5
from PyQt5.QtGui import QPixmap # nhap QPixmap de hien thi anh trong PyQt5
from PyQt5.QtWidgets import QApplication, QMainWindow # nhap QApplication, QMainWindow de tao cua so chinh trong PyQt5

from ui_smart_home import Ui_MainWindow
from weather_ml import get_weather_and_forecast

# Cấu hình font hỗ trợ hiển thị tiếng Việt rõ nét trên đồ thị Matplotlib
plt.rcParams["font.sans-serif"] = ["Segoe UI", "DejaVu Sans", "Arial"]
plt.rcParams["axes.unicode_minus"] = False


class MplCanvas(FigureCanvas):
    """Lớp nhúng biểu đồ Matplotlib vào giao diện PyQt5."""

    def __init__(self, width=5.6, height=1.9, dpi=96):
        self.fig = Figure(figsize=(width, height), dpi=dpi, facecolor="#ffffff")
        self.ax = self.fig.add_subplot(111)
        super().__init__(self.fig)


class WeatherWorker(QThread):
    """Luồng chạy nền để tải dữ liệu thời tiết không gây đơ giao diện."""

    data_ready = pyqtSignal(dict)

    def run(self):
        result = get_weather_and_forecast()
        self.data_ready.emit(result)


class SmartHomeApp(QMainWindow):
    """Cửa sổ chính điều khiển 4 thiết bị IoT và theo dõi thời tiết TP. HCM."""

    def __init__(self):
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.worker = None

        self._setup_logo()
        self._setup_devices()
        self._setup_charts()
        self._connect_signals()
        self._setup_timers()

        self.update_clock()
        self.load_weather_async()

    def _setup_logo(self):
        """Tải logo trường từ cùng thư mục với file main.py."""
        base_dir = os.path.dirname(os.path.abspath(__file__))
        logo_path = os.path.join(base_dir, "logo_hcmute.png")
        if os.path.exists(logo_path):
            pixmap = QPixmap(logo_path)
            self.ui.lblLogo.setPixmap(pixmap)

    def _setup_devices(self):
        """Khai báo ánh xạ 4 thiết bị điều khiển tới nút bấm, nhãn trạng thái và icon BẬT/TẮT."""
        base_dir = os.path.dirname(os.path.abspath(__file__))
        icons_dir = os.path.join(base_dir, "icons")
        self.devices = {
            "fan": {
                "name": "Quạt",
                "button": self.ui.btnFan,
                "status_label": self.ui.lblFanStatus,
                "icon_label": self.ui.lblFanIcon,
                "icon_off": QPixmap(os.path.join(icons_dir, "fan_off.png")),
                "icon_on": QPixmap(os.path.join(icons_dir, "fan_on.png")),
                "on_bg": "#e0f2fe",
            },
            "ac": {
                "name": "Máy lạnh",
                "button": self.ui.btnAC,
                "status_label": self.ui.lblACStatus,
                "icon_label": self.ui.lblACIcon,
                "icon_off": QPixmap(os.path.join(icons_dir, "ac_off.png")),
                "icon_on": QPixmap(os.path.join(icons_dir, "ac_on.png")),
                "on_bg": "#e0f2fe",
            },
            "light": {
                "name": "Đèn",
                "button": self.ui.btnLight,
                "status_label": self.ui.lblLightStatus,
                "icon_label": self.ui.lblLightIcon,
                "icon_off": QPixmap(os.path.join(icons_dir, "light_off.png")),
                "icon_on": QPixmap(os.path.join(icons_dir, "light_on.png")),
                "on_bg": "#fef9c3",
            },
            "purifier": {
                "name": "Máy lọc không khí",
                "button": self.ui.btnPurifier,
                "status_label": self.ui.lblPurifierStatus,
                "icon_label": self.ui.lblPurifierIcon,
                "icon_off": QPixmap(os.path.join(icons_dir, "purifier_off.png")),
                "icon_on": QPixmap(os.path.join(icons_dir, "purifier_on.png")),
                "on_bg": "#dcfce7",
            },
        }
        for info in self.devices.values():
            self._set_device_icon(info, False)

    def _set_device_icon(self, info, is_on):
        """Đổi icon và màu nền khung icon theo trạng thái BẬT/TẮT của thiết bị."""
        if is_on:
            info["icon_label"].setPixmap(info["icon_on"])
            bg_color = info["on_bg"]
        else:
            info["icon_label"].setPixmap(info["icon_off"])
            bg_color = "#e2e8f0"
        info["icon_label"].setStyleSheet(
            f"background-color: {bg_color}; border-radius: 10px; padding: 6px;"
        )

    def _setup_charts(self):
        """Tạo và gắn 3 đồ thị (Nhiệt độ, Độ ẩm, Tốc độ gió) song song với 3 thẻ chỉ số."""
        self.canvas_temp = MplCanvas(width=5.6, height=1.9, dpi=96)
        self.canvas_hum = MplCanvas(width=5.6, height=1.9, dpi=96)
        self.canvas_wind = MplCanvas(width=5.6, height=1.9, dpi=96)
        self.ui.layoutChartTemp.addWidget(self.canvas_temp)
        self.ui.layoutChartHum.addWidget(self.canvas_hum)
        self.ui.layoutChartWind.addWidget(self.canvas_wind)

    def _connect_signals(self):
        """Kết nối sự kiện (Signal) từ nút bấm đến hàm xử lý (Slot)."""
        for key, info in self.devices.items():
            info["button"].toggled.connect(lambda checked, k=key: self.on_device_toggled(k, checked))

        self.ui.btnAllOn.clicked.connect(lambda: self.set_all_devices(True))
        self.ui.btnAllOff.clicked.connect(lambda: self.set_all_devices(False))

    def _setup_timers(self):
        """Thiết lập bộ đếm thời gian cập nhật đồng hồ (1s) và thời tiết (5 phút)."""
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_clock)
        self.clock_timer.start(1000)

        self.weather_timer = QTimer(self)
        self.weather_timer.timeout.connect(self.load_weather_async)
        self.weather_timer.start(300000)

    def update_clock(self):
        """Cập nhật giờ và ngày hiện tại lên góc phải tiêu đề."""
        now_text = datetime.now().strftime("%H:%M:%S | %d/%m/%Y")
        self.ui.lblClock.setText(now_text)

    def on_device_toggled(self, key, checked):
        """Xử lý khi người dùng nhấn bật hoặc tắt một thiết bị."""
        info = self.devices[key]
        if checked:
            info["button"].setText("ĐANG BẬT")
            info["status_label"].setText("Trạng thái: ĐANG BẬT")
            info["status_label"].setStyleSheet("font-size: 13px; font-weight: bold; color: #16a34a;")
            state_text = "BẬT"
        else:
            info["button"].setText("BẬT")
            info["status_label"].setText("Trạng thái: ĐÃ TẮT")
            info["status_label"].setStyleSheet("font-size: 13px; font-weight: bold; color: #64748b;")
            state_text = "TẮT"

        self._set_device_icon(info, checked)
        self.ui.statusbar.showMessage(f"Đã {state_text} thiết bị: {info['name']}", 4000)

    def set_all_devices(self, turn_on):
        """Bật hoặc tắt đồng loạt cả 4 thiết bị."""
        for info in self.devices.values():
            info["button"].setChecked(turn_on)
        action = "BẬT" if turn_on else "TẮT"
        self.ui.statusbar.showMessage(f"Đã {action} toàn bộ 4 thiết bị.", 4000)

    def load_weather_async(self):
        """Khởi động luồng nền để lấy dữ liệu thời tiết mới mà không treo giao diện."""
        if self.worker is not None and self.worker.isRunning():
            return
        self.ui.statusbar.showMessage("Đang cập nhật dữ liệu thời tiết TP. Hồ Chí Minh...")

        self.worker = WeatherWorker()
        self.worker.data_ready.connect(self.update_weather_ui)
        self.worker.start()

    def update_weather_ui(self, data):
        """Cập nhật 3 thẻ chỉ số thời tiết và 3 đồ thị song song."""
        current = data["current"]
        self.ui.lblTempValue.setText(f"{current['temp']:.1f} °C")
        self.ui.lblWeatherDesc.setText(current["desc"])
        self.ui.lblHumValue.setText(f"{current['humidity']:.0f} %")
        self.ui.lblWindValue.setText(f"{current['wind']:.1f} km/h")
        self.ui.lblSubtitle.setText(
            f"TP. Hồ Chí Minh  •  {current['desc']}  •  Cập nhật: {current['time']}"
        )

        self.draw_charts(data)
        self.ui.statusbar.showMessage(f"Đã cập nhật thời tiết TP. Hồ Chí Minh ({data['source']}).", 5000)

    def _plot_series(self, canvas, hist_times, pred_times, hist_vals, pred_vals, title, ylabel, hist_color, pred_color):
        """Vẽ biểu đồ theo mốc giờ thực tế (4 giờ trước, hiện tại và 10 giờ tới)."""
        ax = canvas.ax
        ax.clear()

        past_n = 5
        future_n = 10
        h_times = hist_times[-past_n:]
        h_vals = hist_vals[-past_n:]
        p_times = pred_times[:future_n]
        p_vals = pred_vals[:future_n]

        all_labels = [f"{int(t[11:13]):02d}h" for t in h_times + p_times]
        now_idx = len(h_vals) - 1
        now_label = all_labels[now_idx]

        x_hist = list(range(len(h_vals)))
        x_pred = list(range(now_idx, now_idx + len(p_vals) + 1))
        y_pred = [h_vals[-1]] + p_vals

        ax.plot(x_hist, h_vals, color=hist_color, linewidth=2.0, marker="o", markersize=3.5, label="Thực tế")
        ax.plot(x_pred, y_pred, color=pred_color, linestyle="--", linewidth=2.0, marker="o", markersize=3.5, label="Dự báo")
        ax.axvline(x=now_idx, color="#64748b", linestyle=":", linewidth=1.2)

        y_min, y_max = ax.get_ylim()
        span = max(y_max - y_min, 1.0)
        ax.set_ylim(y_min, y_max + 0.18 * span)
        ax.text(now_idx + 0.15, ax.get_ylim()[1] - 0.03 * span, f"Hiện tại ({now_label})", fontsize=7.5, color="#475569", va="top")

        ax.set_title(title, fontsize=9.2, fontweight="bold", color="#0f172a", pad=4)
        ax.set_ylabel(ylabel, fontsize=8.0, color="#334155")
        ax.set_xticks(list(range(len(all_labels))))
        ax.set_xticklabels(all_labels, fontsize=7.5)
        ax.tick_params(axis="y", labelsize=7.2)
        ax.grid(True, linestyle="--", alpha=0.45)
        ax.legend(loc="best", fontsize=7.2, frameon=True)
        canvas.fig.tight_layout(pad=0.55)
        canvas.draw()

    def draw_charts(self, data):
        """Cập nhật đồng thời 3 đồ thị Nhiệt độ, Độ ẩm và Tốc độ gió theo giờ thực tế."""
        self._plot_series(
            self.canvas_temp,
            data["history_times"],
            data["pred_times"],
            data["history_temps"],
            data["pred_temps"],
            "Nhiệt độ (°C)",
            "°C",
            "#ea580c",
            "#dc2626",
        )
        self._plot_series(
            self.canvas_hum,
            data["history_times"],
            data["pred_times"],
            data["history_hums"],
            data["pred_hums"],
            "Độ ẩm (%)",
            "%",
            "#0284c7",
            "#1d4ed8",
        )
        self._plot_series(
            self.canvas_wind,
            data["history_times"],
            data["pred_times"],
            data["history_winds"],
            data["pred_winds"],
            "Tốc độ gió (km/h)",
            "km/h",
            "#0f766e",
            "#047857",
        )


def main():
    """Hàm khởi chạy ứng dụng PyQt5 (bật HiDPI để cửa sổ to, sắc nét trên màn hình độ phân giải cao)."""
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    app = QApplication(sys.argv)
    window = SmartHomeApp()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
