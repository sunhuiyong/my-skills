#!/bin/bash

# 功能：查找指定文件特定行的最近提交作者
# 用法：./anchor.sh <文件路径> <行号>
# 示例：./anchor.sh router.go 100

# 参数检查
if [ $# -ne 2 ]; then
    echo "用法: $0 <文件路径> <行号>"
    echo "示例: $0 router.go 100"
    exit 1
fi

# 定义变量
FILE_PATH=$1  # 文件路径
LINE_NUM=$2   # 行号

# 检查文件是否存在
if [ ! -f "$FILE_PATH" ]; then
    echo "错误: 文件 '$FILE_PATH' 不存在"
    exit 1
fi

# 使用 git blame 查找指定行的作者信息
# --line-porcelain: 输出详细的提交信息
# grep '^author ': 过滤出作者行
# sed 's/author //': 去除 'author ' 前缀，只保留作者名
git blame -L "${LINE_NUM},${LINE_NUM}:${FILE_PATH}" --line-porcelain | grep '^author ' | sed 's/author //'