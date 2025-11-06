"""
ETF持仓管理器

用于管理当前持仓的ETF，包括读取、更新和保存持仓信息
"""

import csv
import os
from datetime import datetime
from typing import Dict, List


class EtfPositionManager:
    """ETF持仓管理器"""
    
    def __init__(self, positions_file: str = 'etf_positions.csv'):
        """
        初始化持仓管理器
        
        Args:
            positions_file: 持仓文件路径
        """
        self.positions_file = positions_file
        self.positions = []
        self.load_positions()
    
    def load_positions(self):
        """从文件加载持仓信息"""
        if not os.path.exists(self.positions_file):
            # 创建空的持仓文件
            self.create_empty_positions_file()
            return
        
        self.positions = []
        with open(self.positions_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                # 转换数据类型
                if 'entry_price' in row:
                    row['entry_price'] = float(row['entry_price'])
                self.positions.append(row)
    
    def create_empty_positions_file(self):
        """创建空的持仓文件"""
        with open(self.positions_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['code', 'name', 'entry_price', 'entry_date'])
    
    def save_positions(self):
        """保存持仓信息到文件"""
        with open(self.positions_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=['code', 'name', 'entry_price', 'entry_date'])
            writer.writeheader()
            for position in self.positions:
                writer.writerow(position)
    
    def get_positions(self) -> List[Dict]:
        """
        获取当前持仓
        
        Returns:
            List[Dict]: 持仓列表
        """
        return self.positions.copy()
    
    def get_position_by_code(self, code: str) -> Dict:
        """
        根据ETF代码获取持仓信息
        
        Args:
            code: ETF代码
            
        Returns:
            Dict: 持仓信息，如果不存在返回None
        """
        for position in self.positions:
            if position['code'] == code:
                return position
        return None
    
    def add_position(self, code: str, name: str = None, entry_price: float = None, entry_date: str = None):
        """
        添加持仓信息
        
        Args:
            code: ETF代码
            name: ETF名称（可选）
            entry_price: 入场价格（可选）
            entry_date: 入场日期（可选）
        """
        # 如果没有提供name、entry_price或entry_date，则使用默认值
        if name is None:
            name = code
        if entry_date is None:
            entry_date = datetime.now().strftime('%Y%m%d')
        
        position_data = {
            'code': code,
            'name': name,
            'entry_price': entry_price,
            'entry_date': entry_date
        }
        
        # 添加新持仓
        self.positions.append(position_data)
    
    def remove_position(self, code: str):
        """
        移除持仓
        
        Args:
            code: ETF代码
        """
        position = self.get_position_by_code(code)
        if position:
            self.positions.remove(position)
    
    def clear_positions(self):
        """清空所有持仓"""
        self.positions = []
    
    def display_positions(self):
        """显示当前持仓"""
        if not self.positions:
            print("当前无持仓")
            return
        
        print("当前持仓:")
        print(f"{'代码':<12} {'名称':<20} {'入场价格':<10} {'入场日期':<10}")
        print("-" * 60)
        
        for position in self.positions:
            code = position['code']
            name = position['name'][:18]  # 限制名称长度
            entry_price = position['entry_price'] if position['entry_price'] else 'N/A'
            entry_date = position['entry_date']
            
            if entry_price != 'N/A':
                print(f"{code:<12} {name:<20} {entry_price:<10.3f} {entry_date:<10}")
            else:
                print(f"{code:<12} {name:<20} {entry_price:<10} {entry_date:<10}")


if __name__ == '__main__':
    # 测试持仓管理器
    position_manager = EtfPositionManager()
    
    print("=== 测试持仓管理器 ===")
    position_manager.display_positions()
    
    # 添加持仓
    print("\n=== 添加持仓 ===")
    position_manager.add_position('513100.SH', '纳指ETF', 4.45, '20241104')
    position_manager.add_position('159934.SZ', '黄金ETF', 3.80, '20241104')
    position_manager.save_positions()
    
    print("添加后的持仓:")
    position_manager.display_positions()
