"""
ETF池配置管理模块

负责ETF池的加载、保存、查询和管理
支持双向查询（代码/名称）和交互式选择
"""

import os
import csv
import pandas as pd
from typing import List, Dict, Optional
import sys


class EtfPoolManager:
    """
    ETF池管理器
    
    核心功能：
    - 从CSV文件加载/保存ETF池配置
    - 根据代码或名称查询ETF信息
    - 支持模糊匹配和交互式选择
    - 验证ETF代码有效性
    - 显示ETF完整信息
    
    使用示例：
        >>> from sector_etf_rotation_strategy.data import TushareLoader
        >>> loader = TushareLoader()
        >>> manager = EtfPoolManager(loader)
        >>> pool = manager.load_pool()
        >>> info = manager.search_etf_by_code('159819.SZ')
    """
    
    def __init__(self, tushare_loader, config_file: str = "etf_pool.csv"):
        """
        初始化ETF池管理器
        
        Args:
            tushare_loader: TushareLoader实例
            config_file: ETF池配置文件路径（相对于项目根目录）
        """
        self.loader = tushare_loader
        self.config_file = config_file
        self.pool = []  # 当前ETF池
        
        # 如果配置文件存在，自动加载
        if os.path.exists(config_file):
            self.pool = self.load_pool()
    
    def load_pool(self) -> List[Dict]:
        """
        从CSV加载ETF池配置

        Returns:
            List[Dict]: ETF列表，每个ETF包含 code, name, index_name, list_date, notes

        Raises:
            FileNotFoundError: 配置文件不存在
        """
        if not os.path.exists(self.config_file):
            raise FileNotFoundError(f"配置文件不存在: {self.config_file}")

        pool = []
        with open(self.config_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                pool.append({
                    'etf_code': row['etf_code'],
                    'etf_name': row['etf_name'],
                    'index_code': row.get('index_code', ''),  # 新增index_code字段
                    'index_name': row.get('index_name', ''),
                    'list_date': row.get('list_date', ''),
                    'notes': row.get('notes', '')
                })

        self.pool = pool
        print(f"✅ 已加载 {len(pool)} 个ETF")
        return pool
    
    def save_pool(self, pool: Optional[List[Dict]] = None) -> None:
        """
        保存ETF池配置到CSV
        
        Args:
            pool: ETF列表，如果为None则保存当前self.pool
        """
        if pool is None:
            pool = self.pool
        
        with open(self.config_file, 'w', encoding='utf-8', newline='') as f:
            fieldnames = ['etf_code', 'etf_name', 'index_code', 'index_name', 'list_date', 'notes']
            writer = csv.DictWriter(f, fieldnames=fieldnames)

            writer.writeheader()
            for etf in pool:
                writer.writerow({
                    'etf_code': etf.get('etf_code', ''),
                    'etf_name': etf.get('etf_name', ''),
                    'index_code': etf.get('index_code', ''),  # 新增index_code字段
                    'index_name': etf.get('index_name', ''),
                    'list_date': etf.get('list_date', ''),
                    'notes': etf.get('notes', '')
                })
        
        print(f"✅ 已保存 {len(pool)} 个ETF到 {self.config_file}")
    
    def search_etf_by_name(self, name: str, exact: bool = False) -> List[Dict]:
        """
        根据名称模糊查询ETF（从Tushare）
        
        Args:
            name: ETF名称关键词
            exact: 是否精确匹配
            
        Returns:
            List[Dict]: 匹配的ETF列表
        """
        try:
            # 使用Tushare查询ETF基础信息
            df = self.loader.pro.fund_basic(market='E')  # E=ETF
            
            if df is None or df.empty:
                print("⚠️ 未查询到任何ETF数据")
                return []
            
            # 筛选匹配的ETF
            if exact:
                matched = df[df['name'] == name]
            else:
                matched = df[df['name'].str.contains(name, na=False)]
            
            results = []
            for _, row in matched.iterrows():
                results.append({
                    'etf_code': row['ts_code'],
                    'etf_name': row['name'],
                    'index_name': row.get('fund_type', ''),
                    'list_date': row.get('list_date', ''),
                    'notes': ''
                })
            
            return results
            
        except Exception as e:
            print(f"❌ 查询失败: {e}")
            return []
    
    def search_etf_by_code(self, code: str) -> Optional[Dict]:
        """
        根据代码精确查询ETF（从Tushare）
        
        Args:
            code: ETF代码（如 '159819.SZ'）
            
        Returns:
            Dict: ETF信息，未找到返回None
        """
        try:
            info = self.loader.get_etf_info(code)
            return {
                'etf_code': info['ts_code'],
                'etf_name': info.get('name', ''),
                'index_code': info.get('index_code', ''),  # 新增index_code字段
                'index_name': info.get('index_name', ''),
                'list_date': info.get('list_date', ''),
                'notes': ''
            }
        except Exception as e:
            print(f"❌ 查询失败: {e}")
            return None
    
    def add_etf_interactive(self, query: str) -> bool:
        """
        交互式添加ETF到池中
        
        支持按代码或名称查询，如果有多个匹配则显示列表供选择
        
        Args:
            query: ETF代码或名称
            
        Returns:
            bool: 是否成功添加
        """
        # 判断是代码还是名称（代码通常包含.SH或.SZ）
        if '.' in query and len(query.split('.')) == 2:
            # 按代码查询
            etf_info = self.search_etf_by_code(query)
            if etf_info is None:
                print(f"❌ 未找到ETF: {query}")
                return False
            
            candidates = [etf_info]
        else:
            # 按名称查询
            candidates = self.search_etf_by_name(query)
            if not candidates:
                print(f"❌ 未找到匹配的ETF: {query}")
                return False
        
        # 如果只有一个结果，直接添加
        if len(candidates) == 1:
            selected = candidates[0]
        else:
            # 显示候选列表
            print(f"\n找到 {len(candidates)} 个匹配的ETF:")
            for i, etf in enumerate(candidates, 1):
                print(f"{i}. {etf['etf_code']} - {etf['etf_name']} ({etf.get('index_name', 'N/A')})")
            
            # 让用户选择
            try:
                choice = input("\n请选择要添加的ETF编号（1-{}，输入0取消）: ".format(len(candidates)))
                choice = int(choice)
                
                if choice == 0:
                    print("❌ 已取消")
                    return False
                
                if choice < 1 or choice > len(candidates):
                    print("❌ 无效的选择")
                    return False
                
                selected = candidates[choice - 1]
            except ValueError:
                print("❌ 无效的输入")
                return False
        
        # 检查是否已存在
        if any(etf['etf_code'] == selected['etf_code'] for etf in self.pool):
            print(f"⚠️ ETF已存在: {selected['etf_code']}")
            return False
        
        # 添加到池中
        self.pool.append(selected)
        self.save_pool()
        
        print(f"✅ 已添加: {selected['etf_code']} - {selected['etf_name']}")
        return True
    
    def remove_etf(self, etf_code: str) -> bool:
        """
        从池中移除ETF
        
        Args:
            etf_code: ETF代码
            
        Returns:
            bool: 是否成功移除
        """
        original_len = len(self.pool)
        self.pool = [etf for etf in self.pool if etf['etf_code'] != etf_code]
        
        if len(self.pool) < original_len:
            self.save_pool()
            print(f"✅ 已移除: {etf_code}")
            return True
        else:
            print(f"⚠️ 未找到: {etf_code}")
            return False
    
    def list_pool(self) -> List[Dict]:
        """
        列出当前ETF池
        
        Returns:
            List[Dict]: 当前ETF池
        """
        return self.pool.copy()
    
    def validate_pool(self) -> List[str]:
        """
        验证池中所有ETF代码有效性
        
        Returns:
            List[str]: 无效的ETF代码列表
        """
        invalid_codes = []
        
        for etf in self.pool:
            code = etf['etf_code']
            try:
                # 尝试获取ETF信息
                self.loader.get_etf_info(code)
            except Exception:
                invalid_codes.append(code)
        
        if invalid_codes:
            print(f"⚠️ 发现 {len(invalid_codes)} 个无效代码: {invalid_codes}")
        else:
            print(f"✅ 所有 {len(self.pool)} 个ETF代码有效")
        
        return invalid_codes
    
    def display_pool(self) -> None:
        """
        格式化显示当前ETF池
        """
        if not self.pool:
            print("ETF池为空")
            return
        
        print(f"\n{'='*80}")
        print(f"当前ETF池 ({len(self.pool)}个)")
        print(f"{'='*80}")
        print(f"{'序号':<6}{'代码':<15}{'名称':<20}{'跟踪指数':<25}{'备注':<15}")
        print(f"{'-'*80}")
        
        for i, etf in enumerate(self.pool, 1):
            print(f"{i:<6}{etf['etf_code']:<15}{etf['etf_name']:<20}"
                  f"{etf.get('index_name', 'N/A'):<25}{etf.get('notes', ''):<15}")
        
        print(f"{'='*80}\n")
    
    def get_etf_codes(self) -> List[str]:
        """
        获取所有ETF代码列表
        
        Returns:
            List[str]: ETF代码列表
        """
        return [etf['etf_code'] for etf in self.pool]
    
    def get_etf_names(self) -> Dict[str, str]:
        """
        获取ETF代码到名称的映射
        
        Returns:
            Dict[str, str]: {code: name}
        """
        return {etf['etf_code']: etf['etf_name'] for etf in self.pool}
    
    def fix_pool(self, dry_run: bool = False, force: bool = False, backup: bool = False) -> bool:
        """
        修复ETF池中的字段数据
        
        功能：
        1. 验证所有ETF代码有效性
        2. 从Tushare获取真实的ETF信息
        3. 更新etf_name, index_name, list_date等字段
        4. 提供修复预览和确认
        
        Args:
            dry_run: 仅显示修复预览，不实际修改
            force: 不询问确认，直接修复
            backup: 修复前备份原文件
            
        Returns:
            bool: 是否成功修复
        """
        import shutil
        from datetime import datetime
        
        print("开始验证ETF池...")
        print(f"共 {len(self.pool)} 个ETF需要验证\n")
        
        # Step 1: 验证ETF代码并获取真实信息
        valid_etfs = []
        invalid_codes = []
        
        for i, etf in enumerate(self.pool, 1):
            code = etf['etf_code']
            print(f"[{i}/{len(self.pool)}] 验证 {code}...", end=' ')
            
            try:
                info = self.loader.get_etf_info(code)
                if info:
                    # 获取真实的ETF信息
                    # 优先使用简称(extname)，如果没有则使用全称(csname)
                    etf_name = info.get('extname') or info.get('csname', etf.get('etf_name', ''))
                    
                    fixed_etf = {
                        'etf_code': code,
                        'etf_name': etf_name,
                        'index_code': info.get('index_code', etf.get('index_code', '')),  # 新增index_code字段
                        'index_name': info.get('index_name', etf.get('index_name', '')),
                        'list_date': info.get('list_date', etf.get('list_date', '')),
                        'notes': etf.get('notes', '')  # 保留原有notes
                    }
                    valid_etfs.append((etf, fixed_etf))
                    print("✅")
                else:
                    invalid_codes.append(code)
                    print("❌ 未找到数据")
            except Exception as e:
                invalid_codes.append(code)
                print(f"❌ 错误: {str(e)[:50]}")
        
        print()
        
        # 显示验证结果
        if invalid_codes:
            print(f"⚠️  发现 {len(invalid_codes)} 个无效代码:")
            for code in invalid_codes:
                print(f"  - {code}")
            print("\n这些代码将被跳过，请手动检查。\n")
        else:
            print(f"✅ 所有 {len(self.pool)} 个ETF代码有效\n")
        
        if not valid_etfs:
            print("❌ 没有有效的ETF可以修复")
            return False
        
        # Step 2: 显示修复预览
        print("修复预览:")
        print(f"{'='*100}")
        print(f"{'代码':<15}{'字段':<15}{'当前值':<30}{'修复后值':<30}")
        print(f"{'-'*100}")
        
        has_changes = False
        for old_etf, new_etf in valid_etfs:
            # 比较每个字段
            for field in ['etf_name', 'index_code', 'index_name', 'list_date']:
                old_val = old_etf.get(field, '')
                new_val = new_etf.get(field, '')
                
                if old_val != new_val:
                    has_changes = True
                    print(f"{old_etf['etf_code']:<15}{field:<15}{old_val:<30}{new_val:<30}")
        
        print(f"{'='*100}\n")
        
        if not has_changes:
            print("✅ 所有字段都已正确，无需修复")
            return True
        
        # Step 3: 询问确认（除非force模式）
        if dry_run:
            print("🔍 预览模式：不会进行实际修改")
            return True
        
        if not force:
            confirm = input("是否应用修复? [y/N]: ")
            if confirm.lower() != 'y':
                print("❌ 已取消修复")
                return False
        
        # Step 4: 备份原文件
        if backup and os.path.exists(self.config_file):
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_file = f"{self.config_file}.backup_{timestamp}"
            shutil.copy2(self.config_file, backup_file)
            print(f"✅ 已备份原文件: {backup_file}")
        
        # Step 5: 应用修复
        fixed_pool = [new_etf for _, new_etf in valid_etfs]
        self.pool = fixed_pool
        self.save_pool()
        
        print(f"✅ 修复完成！已更新 {len(fixed_pool)} 个ETF")
        
        if invalid_codes:
            print(f"⚠️  {len(invalid_codes)} 个无效代码已跳过，请手动处理")
        
        return True
    
    @staticmethod
    def create_default_pool(config_file: str = "etf_pool.csv") -> None:
        """
        创建默认ETF池配置文件
        
        根据PRD中的9个默认ETF创建配置
        
        Args:
            config_file: 配置文件路径
        """
        default_etfs = [
            {
                'etf_code': '159819.SZ',
                'etf_name': '人工智能ETF',
                'index_code': '',  # index_code字段，后续通过pool fix填充
                'index_name': '中证人工智能产业指数',
                'list_date': '20190812',
                'notes': '科技类'
            },
            {
                'etf_code': '515050.SH',
                'etf_name': '5G通信ETF',
                'index_code': '',  # index_code字段，后续通过pool fix填充
                'index_name': '中证5G通信主题指数',
                'list_date': '20190916',
                'notes': '通信类'
            },
            {
                'etf_code': '159770.SZ',
                'etf_name': '机器人ETF',
                'index_code': '',  # index_code字段，后续通过pool fix填充
                'index_name': '中证机器人指数',
                'list_date': '20180913',
                'notes': '科技类'
            },
            {
                'etf_code': '159792.SZ',
                'etf_name': '互联网ETF',
                'index_code': '',  # index_code字段，后续通过pool fix填充
                'index_name': '中证互联网指数',
                'list_date': '20181108',
                'notes': '科技类'
            },
            {
                'etf_code': '159755.SZ',
                'etf_name': '电池ETF',
                'index_code': '',  # index_code字段，后续通过pool fix填充
                'index_name': '中证电池主题指数',
                'list_date': '20210903',
                'notes': '新能源'
            },
            {
                'etf_code': '588590.SH',
                'etf_name': '科创芯片ETF',
                'index_code': '',  # index_code字段，后续通过pool fix填充
                'index_name': '科创板芯片指数',
                'list_date': '20220801',
                'notes': '科技类'
            },
            {
                'etf_code': '159851.SZ',
                'etf_name': '金融科技ETF',
                'index_code': '',  # index_code字段，后续通过pool fix填充
                'index_name': '中证金融科技主题指数',
                'list_date': '20191223',
                'notes': '科技类'
            },
            {
                'etf_code': '513100.SH',
                'etf_name': '纳指ETF',
                'index_code': '',  # index_code字段，后续通过pool fix填充
                'index_name': 'NASDAQ100指数',
                'list_date': '20130304',
                'notes': '科技类'
            },
            {
                'etf_code': '159928.SZ',
                'etf_name': '消费ETF',
                'index_code': '',  # index_code字段，后续通过pool fix填充
                'index_name': '中证主要消费指数',
                'list_date': '20130801',
                'notes': '消费'
            }
        ]
        
        with open(config_file, 'w', encoding='utf-8', newline='') as f:
            fieldnames = ['etf_code', 'etf_name', 'index_code', 'index_name', 'list_date', 'notes']
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            
            writer.writeheader()
            for etf in default_etfs:
                writer.writerow(etf)
        
        print(f"✅ 已创建默认ETF池配置: {config_file}")
        print(f"   包含 {len(default_etfs)} 个ETF（8个科技类 + 1个消费类）")

