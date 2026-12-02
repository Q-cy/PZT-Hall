"""
触觉传感器采集数据CSV分析
功能：对每个Hall传感器的磁场值(bx/by/bz/mag)求平均值、相对均值的RMS和最大绝对偏差，结果存为新CSV
用法：修改下方 INPUT_CSV 变量为要分析的CSV，然后运行 python analysis.py
输出：analysis_<与输入相同时间戳>.csv，如 tactile_data_20261119_145244.csv
      -> analysis_20261119_145244.csv

平均值  = mean(x)
RMS     = sqrt(mean((x - mean)^2))，即噪声/波动水平
最大误差 = max|x - mean|，每个Hall每个轴各一个
"""

import csv
import math
import os
import re


# ==================== Config ====================

# 要分析的CSV：填写data目录下的文件名，或完整路径
INPUT_CSV = "tactile_data_20261130_2.csv"

# 与tactile_sensor.py保持一致的输出目录：Hall_R/data
DATA_DIR = os.path.normpath(
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "..",
        "data",
    )
)

HALL_SENSOR_COUNT = 4
HALL_FIELD_KEYS = ["bx", "by", "bz", "mag"]

MEAN_PRECISION = 6
RMS_PRECISION = 6
MAX_ERROR_PRECISION = 6


# ==================== Input ====================

def resolve_input_path(argument):
    """INPUT_CSV可以是完整路径，也可以是data目录下的文件名"""

    if os.path.isabs(argument) or os.path.sep in argument:
        return argument

    return os.path.join(DATA_DIR, argument)


def locate_hall_columns(header):
    """在表头中定位16个Hall磁场列的索引，返回{(hall, field): index}"""

    column_indices = {}

    for hall_index in range(1, HALL_SENSOR_COUNT + 1):
        for field in HALL_FIELD_KEYS:
            column_name = f"h{hall_index}_{field}"

            if column_name not in header:
                raise ValueError(
                    f"column not found: {column_name}"
                )

            column_indices[(hall_index, field)] = header.index(
                column_name
            )

    return column_indices


def read_hall_columns(input_path):
    """读取CSV，返回{(hall, field): [float, ...]}的磁场数据列"""

    with open(input_path, "r", newline="") as csv_file:
        reader = csv.reader(csv_file)

        # 去除列名两端空格，兼容手工编辑过的CSV
        header = [
            column_name.strip()
            for column_name in next(reader)
        ]
        column_indices = locate_hall_columns(header)

        field_data = {
            key: []
            for key in column_indices
        }

        row_count = 0

        for row in reader:
            if not row:
                continue

            row_count += 1

            for (hall_index, field), column_index in (
                column_indices.items()
            ):
                field_data[(hall_index, field)].append(
                    float(row[column_index])
                )

    if row_count <= 0:
        raise ValueError(
            f"no data rows in: {input_path}"
        )

    return field_data, row_count


# ==================== Analysis ====================

def calc_mean(values):
    """平均值：mean(x)"""

    return sum(values) / len(values)


def calc_rms_about_mean(values):
    """相对均值的RMS：sqrt(mean((x - mean)^2))"""

    mean = sum(values) / len(values)

    return math.sqrt(
        sum((value - mean) ** 2 for value in values)
        / len(values)
    )


def calc_max_error(values):
    """最大绝对偏差：max|x - mean|"""

    mean = sum(values) / len(values)

    return max(
        abs(value - mean)
        for value in values
    )


def analyze_hall(field_data, row_count):
    """对每个Hall的每个磁场轴计算平均值、RMS和最大误差，返回统计结果"""

    statistics = {}

    for hall_index in range(1, HALL_SENSOR_COUNT + 1):
        for field in HALL_FIELD_KEYS:
            values = field_data[(hall_index, field)]

            if len(values) != row_count:
                raise ValueError(
                    f"h{hall_index}_{field} column has "
                    f"{len(values)} values, should be {row_count}"
                )

            statistics[(hall_index, field)] = {
                "mean": calc_mean(values),
                "rms": calc_rms_about_mean(values),
                "max_error": calc_max_error(values),
            }

    return statistics


# ==================== Output ====================

def build_output_path(input_path):
    """输出文件名与输入CSV的日期和序号一致：

    tactile_data_20261119_1.csv -> analysis_20261119_1.csv
    tactile_data_20261119_145244.csv -> analysis_20261119_145244.csv（兼容旧格式）
    输入文件名中没有日期序号时，用输入文件名主体命名
    """

    stem = os.path.splitext(os.path.basename(input_path))[0]

    match = re.search(r"(\d{8}_\d+)", stem)
    timestamp = match.group(1) if match else stem

    return os.path.join(DATA_DIR, f"analysis_{timestamp}.csv")


def save_statistics_csv(statistics, input_path):
    """统计结果按每个Hall一行存入data目录，时间戳与输入CSV一致"""

    output_path = build_output_path(input_path)

    with open(output_path, "w", newline="") as csv_file:
        writer = csv.writer(csv_file)

        writer.writerow(
            ["hall"]
            + [f"mean_{field}" for field in HALL_FIELD_KEYS]
            + [f"rms_{field}" for field in HALL_FIELD_KEYS]
            + [f"max_error_{field}" for field in HALL_FIELD_KEYS]
        )

        for hall_index in range(1, HALL_SENSOR_COUNT + 1):
            writer.writerow(
                [hall_index]
                + [
                    f"{statistics[(hall_index, field)]['mean']:.{MEAN_PRECISION}f}"
                    for field in HALL_FIELD_KEYS
                ]
                + [
                    f"{statistics[(hall_index, field)]['rms']:.{RMS_PRECISION}f}"
                    for field in HALL_FIELD_KEYS
                ]
                + [
                    f"{statistics[(hall_index, field)]['max_error']:.{MAX_ERROR_PRECISION}f}"
                    for field in HALL_FIELD_KEYS
                ]
            )

    return output_path


def print_statistics(statistics, row_count):
    """在终端打印统计摘要"""

    print(f"rows: {row_count}")
    print(
        "hall  "
        + "  ".join(f"Mean_{field: <8}" for field in HALL_FIELD_KEYS)
        + "  "
        + "  ".join(f"RMS_{field: <8}" for field in HALL_FIELD_KEYS)
        + "  "
        + "  ".join(f"MaxErr_{field: <6}" for field in HALL_FIELD_KEYS)
    )

    for hall_index in range(1, HALL_SENSOR_COUNT + 1):
        print(
            f"{hall_index:4d}  "
            + "  ".join(
                f"{statistics[(hall_index, field)]['mean']:<11.4f}"
                for field in HALL_FIELD_KEYS
            )
            + "  "
            + "  ".join(
                f"{statistics[(hall_index, field)]['rms']:<11.4f}"
                for field in HALL_FIELD_KEYS
            )
            + "  "
            + "  ".join(
                f"{statistics[(hall_index, field)]['max_error']:<12.4f}"
                for field in HALL_FIELD_KEYS
            )
        )


# ==================== Main ====================

def main():
    if not INPUT_CSV:
        print(
            "please set INPUT_CSV at the top of analysis.py"
        )
        return

    input_path = resolve_input_path(INPUT_CSV)

    if not os.path.isfile(input_path):
        print(f"input file not found: {input_path}")
        return

    field_data, row_count = read_hall_columns(input_path)
    statistics = analyze_hall(field_data, row_count)

    print_statistics(statistics, row_count)

    output_path = save_statistics_csv(statistics, input_path)
    print(f"analysis csv: {output_path}")


if __name__ == "__main__":
    main()
