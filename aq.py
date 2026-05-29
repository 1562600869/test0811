#!/usr/bin/env python3
import argparse
import json
import os
import sys
from datetime import datetime, date, timedelta
from collections import defaultdict

DATA_FILE = os.path.expanduser("~/.aquarium.json")

TANK_TYPES = ["淡水", "海水", "汽水"]

NORMAL_RANGES = {
    "ph": (6.5, 7.5),
    "ammonia": (None, 0.5),
    "nitrite": (None, 0.1),
    "nitrate": (None, 40),
}

PARAM_VALID_RANGES = {
    "ph": (0, 14),
    "ammonia": (0, None),
    "nitrite": (0, None),
    "nitrate": (0, None),
    "temp": (0, 40),
}

PARAM_LABELS = {
    "ph": "pH",
    "ammonia": "氨氮",
    "nitrite": "亚硝酸盐",
    "nitrate": "硝酸盐",
    "temp": "温度(°C)",
}


def load_data():
    if not os.path.exists(DATA_FILE):
        return {"tanks": {}}
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {"tanks": {}}


def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def cmd_add_tank(args):
    data = load_data()
    name = args.name
    if name in data["tanks"]:
        print(f"错误：鱼缸 '{name}' 已存在。")
        sys.exit(1)
    if args.type not in TANK_TYPES:
        print(f"错误：鱼缸类型 '{args.type}' 不支持。支持的类型: {', '.join(TANK_TYPES)}")
        sys.exit(1)
    data["tanks"][name] = {
        "liters": args.liters,
        "type": args.type,
        "records": [],
    }
    save_data(data)
    print(f"已添加鱼缸：{name} ({args.type}, {args.liters}L)")


def cmd_record(args):
    data = load_data()
    name = args.name
    if name not in data["tanks"]:
        print(f"错误：鱼缸 '{name}' 不存在。请先使用 add-tank 添加。")
        sys.exit(1)

    record_date = args.date or date.today().isoformat()

    record = {}
    for param, (min_val, max_val) in PARAM_VALID_RANGES.items():
        val = getattr(args, param, None)
        if val is not None:
            label = PARAM_LABELS.get(param, param)
            if min_val is not None and val < min_val:
                print(f"错误：{label} 不能小于 {min_val}")
                sys.exit(1)
            if max_val is not None and val > max_val:
                print(f"错误：{label} 不能大于 {max_val}")
                sys.exit(1)
            record[param] = val

    if not record:
        print("错误：至少需要记录一项水质指标。")
        sys.exit(1)

    record["date"] = record_date

    existing_idx = None
    for i, r in enumerate(data["tanks"][name]["records"]):
        if r["date"] == record_date:
            existing_idx = i
            break

    if existing_idx is not None:
        data["tanks"][name]["records"][existing_idx].update(record)
        print(f"已更新 {name} 在 {record_date} 的水质记录。")
    else:
        data["tanks"][name]["records"].append(record)
        data["tanks"][name]["records"].sort(key=lambda x: x["date"])
        print(f"已添加 {name} 在 {record_date} 的水质记录。")

    save_data(data)


def cmd_alert(args):
    data = load_data()
    name = args.name
    if name not in data["tanks"]:
        print(f"错误：鱼缸 '{name}' 不存在。")
        sys.exit(1)

    records = data["tanks"][name]["records"]
    if not records:
        print(f"鱼缸 '{name}' 暂无水质记录。")
        return

    latest = records[-1]
    print(f"=== 鱼缸 '{name}' 最近一次记录 ({latest['date']}) ===")
    has_alert = False

    for param, (min_val, max_val) in NORMAL_RANGES.items():
        if param in latest:
            val = latest[param]
            label = PARAM_LABELS.get(param, param)
            normal = True
            if min_val is not None and val < min_val:
                normal = False
            if max_val is not None and val >= max_val:
                normal = False

            if normal:
                print(f"  ✓ {label}: {val} (正常)")
            else:
                has_alert = True
                range_str = []
                if min_val is not None:
                    range_str.append(f">={min_val}")
                if max_val is not None:
                    range_str.append(f"<{max_val}")
                range_desc = ", ".join(range_str)
                print(f"  ✗ {label}: {val} (超标! 正常范围: {range_desc})")

    if "temp" in latest:
        print(f"  ℹ 温度: {latest['temp']}°C")

    if has_alert:
        print("\n⚠️  警告：存在超标指标，请及时处理！")
        sys.exit(1)
    else:
        print("\n✓ 所有指标正常。")


def cmd_trend(args):
    data = load_data()
    name = args.name
    param = args.param

    if name not in data["tanks"]:
        print(f"错误：鱼缸 '{name}' 不存在。")
        sys.exit(1)

    if param not in PARAM_LABELS:
        print(f"错误：不支持的参数 '{param}'。支持的参数: {', '.join(PARAM_LABELS.keys())}")
        sys.exit(1)

    records = data["tanks"][name]["records"]
    values = []
    for r in records:
        if param in r:
            values.append((r["date"], r[param]))

    if not values:
        print(f"鱼缸 '{name}' 暂无 {PARAM_LABELS[param]} 的记录。")
        return

    values = values[-10:]
    n = len(values)
    nums = [v for _, v in values]
    min_val = min(nums)
    max_val = max(nums)

    if min_val == max_val:
        min_val -= 1
        max_val += 1

    height = 10
    step = (max_val - min_val) / (height - 1) if height > 1 else 1

    point_rows = []
    for v in nums:
        normalized = (v - min_val) / (max_val - min_val) if max_val != min_val else 0.5
        row_from_bottom = round(normalized * (height - 1))
        row_from_top = (height - 1) - row_from_bottom
        point_rows.append(row_from_top)

    rows = []
    for i in range(height):
        y_val = max_val - step * i
        row = []
        for j in range(n):
            if point_rows[j] == i:
                row.append("●")
            else:
                row.append(" ")
        label = f"{y_val:5.2f} │"
        rows.append(label + " ".join(row))

    x_axis = "      └" + "─" * (n * 2 - 1)
    date_labels = []
    for d, _ in values:
        parts = d.split("-")
        short = parts[1] + "/" + parts[2]
        date_labels.append(short)
    date_row = "        " + " ".join(f"{d:>2}" for d in date_labels)

    print(f"=== 鱼缸 '{name}' - {PARAM_LABELS[param]} 最近{n}次趋势 ===")
    for row in rows:
        print(row)
    print(x_axis)
    print(date_row)
    print()
    print(f"最小值: {min_val:.2f}  最大值: {max_val:.2f}")


def cmd_remind(args):
    data = load_data()
    today = date.today()
    remind_list = []

    for name, tank in data["tanks"].items():
        records = tank["records"]
        if not records:
            remind_list.append((name, None, "无记录"))
            continue

        latest_date = records[-1]["date"]
        last_date = datetime.strptime(latest_date, "%Y-%m-%d").date()
        days_passed = (today - last_date).days

        if days_passed > 7:
            remind_list.append((name, latest_date, days_passed))

    if not remind_list:
        print("✓ 所有鱼缸都在7天内有记录。")
        return

    print("⚠️  需要关注的鱼缸：")
    print("-" * 50)
    for name, last_date, info in remind_list:
        if info == "无记录":
            print(f"  • {name}: 从未记录")
        else:
            print(f"  • {name}: 最近记录 {last_date}, 已过去 {info} 天")


def main():
    parser = argparse.ArgumentParser(description="鱼缸水质记录工具")
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_add = subparsers.add_parser("add-tank", help="添加鱼缸")
    p_add.add_argument("name", help="鱼缸名称")
    p_add.add_argument("--liters", type=int, required=True, help="容量(升)")
    p_add.add_argument("--type", required=True, help="类型(淡水/海水等)")

    p_rec = subparsers.add_parser("record", help="记录水质")
    p_rec.add_argument("name", help="鱼缸名称")
    p_rec.add_argument("--ph", type=float, help="pH值")
    p_rec.add_argument("--ammonia", type=float, help="氨氮")
    p_rec.add_argument("--nitrite", type=float, help="亚硝酸盐")
    p_rec.add_argument("--nitrate", type=float, help="硝酸盐")
    p_rec.add_argument("--temp", type=float, help="温度(°C)")
    p_rec.add_argument("--date", help="日期(YYYY-MM-DD), 默认为今天")

    p_alert = subparsers.add_parser("alert", help="检查超标")
    p_alert.add_argument("name", help="鱼缸名称")

    p_trend = subparsers.add_parser("trend", help="趋势图")
    p_trend.add_argument("name", help="鱼缸名称")
    p_trend.add_argument("--param", required=True, help="参数: ph, ammonia, nitrite, nitrate, temp")

    p_remind = subparsers.add_parser("remind", help="提醒超期未记录")

    args = parser.parse_args()

    if args.command == "add-tank":
        cmd_add_tank(args)
    elif args.command == "record":
        cmd_record(args)
    elif args.command == "alert":
        cmd_alert(args)
    elif args.command == "trend":
        cmd_trend(args)
    elif args.command == "remind":
        cmd_remind(args)


if __name__ == "__main__":
    main()
