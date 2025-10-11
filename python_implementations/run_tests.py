#!/usr/bin/env python3
"""
测试运行脚本

提供便捷的测试运行接口。
"""

import sys
import subprocess
from pathlib import Path


def run_command(cmd, description):
    """运行命令并显示结果"""
    print(f"\n{'='*60}")
    print(f"🔍 {description}")
    print(f"{'='*60}")
    
    result = subprocess.run(cmd, shell=True)
    
    if result.returncode == 0:
        print(f"✅ {description} - 成功")
    else:
        print(f"❌ {description} - 失败")
        return False
    
    return True


def main():
    """主函数"""
    print("""
    ╔══════════════════════════════════════════════════════════╗
    ║      OTLP Python 测试套件运行器                           ║
    ╚══════════════════════════════════════════════════════════╝
    """)
    
    # 改变到项目目录
    project_root = Path(__file__).parent
    print(f"📁 项目目录: {project_root}")
    
    # 检查pytest是否安装
    try:
        import pytest
        print(f"✅ pytest版本: {pytest.__version__}")
    except ImportError:
        print("❌ pytest未安装,请运行: pip install -r tests/requirements.txt")
        return 1
    
    # 运行测试选项
    options = {
        "1": ("所有测试", "pytest -v"),
        "2": ("单元测试", "pytest tests/unit/ -v"),
        "3": ("集成测试", "pytest tests/integration/ -v -m integration"),
        "4": ("冒烟测试", "pytest -m smoke -v"),
        "5": ("带覆盖率报告", "pytest --cov=. --cov-report=html --cov-report=term"),
        "6": ("快速测试 (排除slow)", "pytest -m 'not slow' -v"),
        "7": ("性能测试", "pytest --benchmark-only -v"),
    }
    
    print("\n请选择测试类型:")
    for key, (desc, _) in options.items():
        print(f"  {key}. {desc}")
    print("  q. 退出")
    
    choice = input("\n请输入选择 (1-7 或 q): ").strip()
    
    if choice == 'q':
        print("👋 退出")
        return 0
    
    if choice not in options:
        print(f"❌ 无效选择: {choice}")
        return 1
    
    description, command = options[choice]
    
    # 运行选择的测试
    success = run_command(command, description)
    
    if success:
        print(f"\n🎉 测试完成!")
        if choice == "5":
            print(f"📊 覆盖率报告已生成: {project_root}/htmlcov/index.html")
        return 0
    else:
        print(f"\n❌ 测试失败,请检查输出")
        return 1


if __name__ == "__main__":
    sys.exit(main())

