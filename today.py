# -*- coding: utf-8 -*-
import csv
import os
import re
import time
from datetime import datetime

import serial

try:
    import msvcrt
except ImportError:
    msvcrt = None


def _default_output_path():
    date_str = datetime.now().strftime("%Y%m%d")
    filename = f"{date_str}.csv"
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)


def _save_records(records, output_path):
    if not records:
        print("No records to save.")
        return

    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    write_header = not os.path.exists(output_path)
    with open(output_path, "a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["sample_index", "timestamp", "weight", "raw_line"],
        )
        if write_header:
            writer.writeheader()
        writer.writerows(records)
    print(f"Saved {len(records)} records to {output_path}")


def stream_scale_data(port_name, baud_rate, output_path):
    """
    Connects to an electronic scale, reads the data stream line by line,
    and saves the current weight when the user presses a key.
    """
    if msvcrt is None:
        print("Error: This script requires Windows (msvcrt) for key input.")
        return 1
    if not hasattr(serial, "Serial") or not hasattr(serial, "SerialException"):
        print("Error: pyserial not found or a module name conflict with 'serial'.")
        print("Try: pip install pyserial, and ensure no local serial.py exists.")
        return 1

    # 初始化串口，timeout 设置确保读取不会永久阻塞
    try:
        scale_conn = serial.Serial(port_name, baud_rate, timeout=1)
    except serial.SerialException as exc:
        print(f"Error: Could not open serial port {port_name}: {exc}")
        return 1

    # 预编译正则表达式以提高循环内的执行效率
    # 匹配模式：可选的正负号 + 数字 + 可选的小数部分
    number_pattern = re.compile(r"[-+]?\d*\.\d+|\d+")

    records = []
    sample_index = 0
    latest_weight = None
    latest_raw = None
    last_live_print = 0.0

    print(f"Listening to scale on {port_name}...")
    print("Press S/Space/Enter to save current weight, Q to quit.")

    try:
        while True:
            if scale_conn.in_waiting:
                # 读取一行数据并解码，去除首尾空白符
                raw_line = scale_conn.readline().decode("utf-8", errors="ignore").strip()
                if raw_line:
                    # 在原始字符串中搜索符合数字格式的片段
                    match = number_pattern.search(raw_line)
                    if match:
                        latest_weight = float(match.group())
                        latest_raw = raw_line
                        now = time.monotonic()
                        if now - last_live_print >= 0.2:
                            print(f"Live weight: {latest_weight}", end="\r", flush=True)
                            last_live_print = now

            if msvcrt.kbhit():
                key = msvcrt.getch()
                if key in (b"s", b"S", b" ", b"\r"):
                    if latest_weight is None:
                        print("\nNo valid weight read yet.")
                        continue
                    sample_index += 1
                    records.append(
                        {
                            "sample_index": sample_index,
                            "timestamp": datetime.now().isoformat(timespec="seconds"),
                            "weight": latest_weight,
                            "raw_line": latest_raw or "",
                        }
                    )
                    print(f"\nSaved #{sample_index}: {latest_weight}")
                elif key in (b"q", b"Q"):
                    print("\nStopping data stream.")
                    break

            time.sleep(0.01)

    except serial.SerialException as exc:
        print(f"\nSerial error on {port_name}: {exc}")
    except KeyboardInterrupt:
        print("\nStopping data stream.")
    finally:
        try:
            scale_conn.close()
        except Exception:
            pass
        _save_records(records, output_path)

    return 0


if __name__ == "__main__":
    # 根据实际情况修改端口号（如 COM3）和波特率（常见为 9600）
    default_output = _default_output_path()
    raise SystemExit(stream_scale_data("COM3", 9600, default_output))
