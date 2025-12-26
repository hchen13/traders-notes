---
name: 修复 Binance Orderbook 维护逻辑
overview: 根据 Binance 官方文档，修复 orderbook 维护中的初始化验证、更新连续性检查、缓冲区过滤、运行时完整性检查等多个关键问题，确保 orderbook 数据始终保持完整和准确。
todos:
  - id: fix-snapshot-validation
    content: 修复快照初始化验证，确保 bids 和 asks 都非空
    status: pending
  - id: fix-update-continuity
    content: 修复更新连续性验证，添加 U <= lastUpdateId 检查
    status: pending
    dependencies:
      - fix-snapshot-validation
  - id: fix-buffer-filtering
    content: 修复缓冲区过滤逻辑，严格验证更新条件
    status: pending
    dependencies:
      - fix-update-continuity
  - id: add-integrity-check
    content: 添加运行时完整性检查，自动检测数据不完整
    status: pending
    dependencies:
      - fix-buffer-filtering
  - id: improve-reinitialization
    content: 改进重新初始化机制，防止竞态条件
    status: pending
    dependencies:
      - add-integrity-check
  - id: add-timeout-retry
    content: 添加超时和重试机制，提高鲁棒性
    status: pending
    dependencies:
      - improve-reinitialization
  - id: test-fixes
    content: 运行测试验证修复效果
    status: pending
    dependencies:
      - add-timeout-retry
---

# 修复 Binance Orderbook 维护逻辑

## 问题概述

当前 Binance orderbook 维护代码存在多个关键缺陷，可能导致 bids 或 asks 变空，进而引发 "orderbook数据不完整" 异常。

## 修复内容

### 1. 修复快照初始化验证 (`_fetch_orderbook_snapshot`)

- **文件**: `bitfinex_arbi/sdk/binance/__init__.py`
- **位置**: 第380-385行
- **修改**: 在设置 orderbook 前，验证快照中的 bids 和 asks 是否都非空且至少包含1档数据
- **逻辑**: 如果任一方的数据为空，重试获取快照（最多3次），失败后抛出异常

### 2. 修复更新连续性验证 (`_apply_depth_update`)

- **文件**: `bitfinex_arbi/sdk/binance/__init__.py`
- **位置**: 第508-526行
- **修改**: 
- 对第一个更新，验证 `U <= lastUpdateId` 条件
- 如果不满足条件，记录警告并触发重新初始化
- 对后续更新，验证 `pu == last_update_id` 条件（已存在，但加强日志）

### 3. 修复缓冲区过滤逻辑 (`_fetch_orderbook_snapshot`)

- **文件**: `bitfinex_arbi/sdk/binance/__init__.py`
- **位置**: 第397-409行
- **修改**: 
- 严格验证 `U <= lastUpdateId` **且** `u >= lastUpdateId`
- 丢弃所有不满足条件的更新
- 记录被丢弃的更新数量

### 4. 添加运行时完整性检查

- **文件**: `bitfinex_arbi/sdk/binance/__init__.py`
- **位置**: 在 `_update_price_level` 方法后添加新方法 `_validate_orderbook_integrity`
- **功能**: 
- 在每次更新后检查 bids 和 asks 是否都非空
- 如果发现数据不完整，立即触发重新初始化
- 记录详细日志便于调试

### 5. 改进重新初始化机制

- **文件**: `bitfinex_arbi/sdk/binance/__init__.py`
- **位置**: `_reinitialize_orderbook` 方法
- **修改**:
- 使用锁机制防止竞态条件
- 在重新初始化期间，明确标记所有更新应被跳过
- 确保新快照验证通过后才替换旧数据

### 6. 添加超时和重试机制

- **文件**: `bitfinex_arbi/sdk/binance/__init__.py`
- **位置**: 新增超时配置
- **功能**:
- 为快照获取添加超时（默认5秒）
- 为第一个有效更新添加超时（默认30秒）
- 超时后触发重新初始化并记录警告

## 实施顺序

1. 首先修复快照初始化验证（最关键）
2. 修复更新连续性验证
3. 修复缓冲区过滤逻辑