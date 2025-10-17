# CLI 缓存清空功能说明

## 新增命令

添加了 `cache clear` 命令用于清空所有缓存数据。

## 使用方法

### 1. 清空缓存（带确认）

```bash
python cli.py cache clear
```

执行此命令会：
- 显示缓存目录中的所有文件及其大小
- 提示用户确认删除
- 删除所有缓存文件

**输出示例：**
```
清空缓存数据...

找到 10 个缓存文件:
  - 159755.SZ.csv (178.1KB)
  - 159851.SZ.csv (207.9KB)
  - 159928.SZ.csv (242.2KB)
  - ... 和 7 个其他文件

确认删除所有 10 个缓存文件? (yes/no): yes

✓ 缓存已清空
  已删除 10 个文件
  缓存目录: sector_etf_rotation_strategy/data/.cache
```

### 2. 强制清空缓存（无需确认）

```bash
python cli.py cache clear --force
```

**优势：**
- 跳过确认步骤
- 适合脚本自动化
- 立即清空缓存

## 使用场景

### 场景1：重新获取完整历史数据

```bash
# 清空旧缓存
python cli.py cache clear --force

# 重新获取完整的历史数据（使用最新的缓存逻辑）
python cli.py cache etf-pool
```

### 场景2：修复损坏的缓存

如果缓存文件损坏或不完整，可以清空后重新生成：

```bash
python cli.py cache clear --force
python cli.py cache etf-pool
```

### 场景3：释放磁盘空间

```bash
python cli.py cache clear --force
```

## 其他缓存命令

```bash
# 缓存单个ETF
python cli.py cache etf --code 159934.SZ

# 缓存整个ETF池
python cli.py cache etf-pool

# 强制重新缓存
python cli.py cache etf-pool --force

# 缓存Benchmark
python cli.py cache benchmark

# 清空缓存
python cli.py cache clear

# 强制清空缓存
python cli.py cache clear --force
```

## 注意事项

- 清空缓存会删除所有已缓存的数据
- 默认需要用户确认（输入 yes），使用 `--force` 可跳过
- 清空后缓存目录仍会保留，只是变为空目录
- 重新生成缓存可能需要花费较长时间（取决于数据量和API速度）
