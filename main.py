#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import re
from datetime import datetime, timedelta
import argparse
import gzip
import shutil


class LogCutter:
    def __init__(self, log_dir):
        """
        初始化日志切割器

        log_dir: 源日志文件目录
        """
        # 源日志文件目录 /home/ubuntu/ols-docker-env/sites/example.com/logs
        self.log_dir = log_dir

        # 域名 example.com
        self.domain = os.path.dirname(log_dir).split("/")[-1]

        # 源日志文件路径 /home/ubuntu/ols-docker-env/sites/example.com/logs/example.com.access.log
        self.source_log = os.path.join(
            self.log_dir, f"{self.domain}.access.log")

        # 目标目录 /home/ubuntu/ols-docker-env/sites/example.com/daily_logs
        self.target_dir = os.path.join(
            os.path.dirname(self.log_dir), "daily_logs")

        # 日志文件前缀 example.com.access
        self.log_prefix = f"{self.domain}.access"

        # 日期格式
        self.yesterday = datetime.now() - timedelta(days=1)  # 昨天
        self.date_str = self.yesterday.strftime("%Y_%m_%d")

        # 月份映射（确保英文月份）
        self.month_map = {
            1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
            7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec"
        }

    def check_files(self):
        """检查文件是否存在和可读"""
        if not os.path.exists(self.source_log):
            print(self.source_log)
            print(f"❌ 错误: 源日志文件不存在: {self.source_log}")
            return False

        if not os.access(self.source_log, os.R_OK):
            print(f"❌ 错误: 无法读取日志文件: {self.source_log}")
            return False

        # 创建目标目录
        os.makedirs(self.target_dir, exist_ok=True)

        return True

    def get_yesterday_pattern(self):
        """获取昨天日期的匹配模式"""
        day = self.yesterday.strftime("%d")  # 15
        month_abbr = self.month_map[self.yesterday.month]  # Dec
        year = self.yesterday.strftime("%Y")  # 2025

        # 匹配格式: [15/Dec/2025:
        pattern = f"[{day}/{month_abbr}/{year}:"
        return pattern, day, month_abbr, year

    def extract_yesterday_logs(self, source_log, target_file):
        pattern, day, month_abbr, year = self.get_yesterday_pattern()
        print(f"正在提取 {day}/{month_abbr}/{year} 的日志...")
        print(f"源文件: {source_log}")
        print(f"目标文件: {target_file}")

        extracted_count = 0

        try:
            # 边读边写
            if source_log.endswith(".gz"):
                def open_func(f): return gzip.open(
                    f, 'rt', encoding='utf-8', errors='ignore')
            else:
                def open_func(f): return open(
                    f, 'r', encoding='utf-8', errors='ignore')

            with open_func(source_log) as infile, \
                    open(target_file, 'a', encoding='utf-8', errors='ignore') as out_file:
                for line in infile:
                    if pattern in line:
                        out_file.write(line)
                        extracted_count += 1

            if extracted_count > 0:
                file_size = os.path.getsize(target_file)
                print(f"成功提取 {extracted_count} 行日志")
                print(f"文件大小: {file_size / 1024:.2f} KB\n" if file_size <
                      1024*1024 else f"文件大小: {file_size / (1024*1024):.2f} MB\n")

            else:
                print("警告: 未提取到任何日志记录\n")
                if os.path.exists(target_file):
                    os.remove(target_file)
                return False

            return True

        except Exception as e:
            print(f"❌ 提取日志时出错: {e}")
            return False

    def handle_rolled_logs(self):
        """提取昨天的日志"""
        if not self.check_files():
            return False

        target_file = os.path.join(
            self.target_dir, f"{self.log_prefix}_{self.date_str}.log")

        year = self.yesterday.year
        month = self.yesterday.month
        day = self.yesterday.day

        today_rolled_log_name = f"{self.domain}.access.log.{year}_{month}_{int(day) + 1}.gz"
        yester_rolled_log_name = f"{self.domain}.access.log.{year}_{month}_{day}.gz"

        # 处理昨天回滚日志 .gz
        if yester_rolled_log_name in os.listdir(self.log_dir):
            print("🔰 处理昨日回滚日志")
            # 打开昨天的回滚文件，打开目标文件，写入昨日日志到目标文件
            self.extract_yesterday_logs(
                f"{self.log_dir}/{yester_rolled_log_name}", target_file)

        # 处理今天回滚日志 .gz
        if today_rolled_log_name in os.listdir(self.log_dir):
            print("🔰 处理今日回滚日志")
            # 打开今天的回滚文件，打开目标文件，写入昨日日志到目标文件
            self.extract_yesterday_logs(
                f"{self.log_dir}/{today_rolled_log_name}", target_file)

        # 处理 .log 日志文件
        print('🔰 处理普通日志文件')
        self.extract_yesterday_logs(self.source_log, target_file)

        # 压缩文件
        compressed_file = f"{target_file}.gz"
        with open(target_file, 'rb') as f_in:
            with gzip.open(compressed_file, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)

        os.remove(target_file)
        print(f"🔰 已压缩: \n{target_file} -> {target_file}.gz")

        return True

    def cleanup_old_logs(self, keep_days=30):
        """清理指定天数前的日志文件"""
        print(f"\n🔰 清理 {keep_days} 天前的日志文件...")

        cutoff_date = datetime.now() - timedelta(days=keep_days)
        deleted_count = 0

        try:
            for filename in os.listdir(self.target_dir):
                filepath = os.path.join(self.target_dir, filename)

                if os.path.isfile(filepath):
                    log_date = datetime.strptime(
                        re.search("_(.*?).log", filename).group(1), "%Y_%m_%d")
                    if log_date < cutoff_date:
                        os.remove(filepath)
                        deleted_count += 1
                        print(f"已删除: {filename}")

            print(f"共删除 {deleted_count} 个文件")

        except Exception as e:
            print(f"❌ 清理日志时出错: {e}")

    def run(self, keep_days=30):
        """运行日志切割"""
        print("\n\n")
        print("=" * 60)
        print("进行日志切割")
        print("=" * 60, "\n")

        if self.handle_rolled_logs():
            if keep_days > 0:
                self.cleanup_old_logs(keep_days=keep_days)

        print("\n✅ 处理完成!")
        print("=" * 60)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='访问日志切割 —— 提取昨日访问日志，存放至 ../daily_logs')
    parser.add_argument('-l', '--log-dir', required=True,
                        help="日志文件目录，如：/home/ubuntu/ols-docker-env/sites/example.com/logs")
    parser.add_argument('--keep-days', type=int,
                        default=30, help='保留天数（默认: 30）')

    args = parser.parse_args()

    # 创建日志切割器并运行
    print(args.log_dir)
    cutter = LogCutter(log_dir=args.log_dir)
    cutter.run(keep_days=args.keep_days)


if __name__ == "__main__":
    main()
