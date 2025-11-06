#!/usr/bin/env python3
"""
ETF池生成器

从全ETF列表中生成20组不同风格的ETF池，每组严格10个成分
允许ETF重复出现在不同池子中，但每组风格独特
"""

import pandas as pd
import numpy as np
import os
import random
from typing import List, Dict


class EtfPoolGenerator:
    """ETF池生成器"""

    def __init__(self, csv_file: str = "etf_universe.csv"):
        """初始化ETF池生成器"""
        self.df = pd.read_csv(csv_file)
        # 过滤掉货币ETF
        self.df = self.df[~self.df['extname'].str.contains('货币', na=False)]
        print(f"加载了 {len(self.df)} 个可用ETF")

    def create_etf_pools(self, num_pools: int = 20, pool_size: int = 10) -> List[Dict]:
        """生成20组不同风格的ETF池"""
        pools = []

        # 20个不同风格的ETF池策略
        strategies = [
            ("科技龙头池", self._create_tech_leaders_pool),
            ("消费核心池", self._create_consumer_core_pool),
            ("金融权重池", self._create_finance_weighted_pool),
            ("医药生物池", self._create_healthcare_pool),
            ("新能源车池", self._create_new_energy_pool),
            ("海外科技池", self._create_overseas_tech_pool),
            ("价值红利池", self._create_value_dividend_pool),
            ("小盘成长池", self._create_small_cap_growth_pool),
            ("行业均衡池", self._create_sector_balanced_pool),
            ("QDII配置池", self._create_qdii_pool),
            ("科创板池", self._create_star_pool),
            ("创业板池", self._create_growth_enterprise_pool),
            ("主题轮动池", self._create_thematic_rotation_pool),
            ("核心宽基池", self._create_core_broad_pool),
            ("债券混合池", self._create_bond_mixed_pool),
            ("商品资源池", self._create_commodity_pool),
            ("区域主题池", self._create_regional_pool),
            ("ESG主题池", self._create_esg_pool),
            ("AI概念池", self._create_ai_concept_pool),
            ("稳健配置池", self._create_stable_allocation_pool)
        ]

        for i, (name, strategy_func) in enumerate(strategies):
            pool = strategy_func(i + 1, pool_size)
            pool['name'] = name
            pools.append(pool)
            print(f"✅ 生成池子 {i+1:2d}: {name}")

        return pools

    def _create_tech_leaders_pool(self, pool_id: int, size: int) -> Dict:
        """科技龙头池：专注科技巨头和核心科技股"""
        keywords = ['芯片', '半导体', '人工智能', '科技', '计算机', '软件', '信息']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(keywords), na=False) |
            self.df['cname'].str.contains('|'.join(keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'tech_leaders', 'etfs': selected[:size]}

    def _create_consumer_core_pool(self, pool_id: int, size: int) -> Dict:
        """消费核心池：食品饮料、家电、零售等核心消费"""
        keywords = ['消费', '食品', '饮料', '家电', '零售', '白酒', '农业']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(keywords), na=False) |
            self.df['cname'].str.contains('|'.join(keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'consumer_core', 'etfs': selected[:size]}

    def _create_finance_weighted_pool(self, pool_id: int, size: int) -> Dict:
        """金融权重池：银行、保险、证券等金融股"""
        keywords = ['银行', '保险', '证券', '金融', '信托', '地产']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(keywords), na=False) |
            self.df['cname'].str.contains('|'.join(keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'finance_weighted', 'etfs': selected[:size]}

    def _create_healthcare_pool(self, pool_id: int, size: int) -> Dict:
        """医药生物池：医药、生物科技、健康产业"""
        keywords = ['医药', '生物', '健康', '医疗', '疫苗', '创新药']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(keywords), na=False) |
            self.df['cname'].str.contains('|'.join(keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'healthcare', 'etfs': selected[:size]}

    def _create_new_energy_pool(self, pool_id: int, size: int) -> Dict:
        """新能源车池：新能源、电动车、光伏、风电"""
        keywords = ['新能源', '光伏', '风电', '电池', '电动车', '储能', '环保']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(keywords), na=False) |
            self.df['cname'].str.contains('|'.join(keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'new_energy', 'etfs': selected[:size]}

    def _create_overseas_tech_pool(self, pool_id: int, size: int) -> Dict:
        """海外科技池：纳斯达克、标普科技、海外科技股"""
        keywords = ['纳斯达克', '标普', '美股', '海外', '科技', 'QDII']
        candidates = self.df[
            (self.df['etf_type'] == 'QDII') |
            (self.df['extname'].str.contains('|'.join(keywords), na=False)) |
            (self.df['cname'].str.contains('|'.join(keywords), na=False))
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'overseas_tech', 'etfs': selected[:size]}

    def _create_value_dividend_pool(self, pool_id: int, size: int) -> Dict:
        """价值红利池：高分红、价值型、稳健型ETF"""
        keywords = ['红利', '价值', '高股息', '稳健', '国企']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(keywords), na=False) |
            self.df['cname'].str.contains('|'.join(keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'value_dividend', 'etfs': selected[:size]}

    def _create_small_cap_growth_pool(self, pool_id: int, size: int) -> Dict:
        """小盘成长池：中证1000、国证2000等小盘指数"""
        keywords = ['中证1000', '国证2000', '中证500', '小盘', '创业', '中小']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(keywords), na=False) |
            self.df['cname'].str.contains('|'.join(keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'small_cap_growth', 'etfs': selected[:size]}

    def _create_sector_balanced_pool(self, pool_id: int, size: int) -> Dict:
        """行业均衡池：各大行业均衡配置"""
        sector_keywords = {
            '科技': ['芯片', '人工智能', '软件'],
            '消费': ['消费', '食品', '家电'],
            '医药': ['医药', '生物', '健康'],
            '金融': ['银行', '保险', '证券'],
            '能源': ['新能源', '光伏', '电池']
        }

        selected = []
        for sector, keywords in sector_keywords.items():
            candidates = self.df[
                self.df['extname'].str.contains('|'.join(keywords), na=False) |
                self.df['cname'].str.contains('|'.join(keywords), na=False)
            ]
            if not candidates.empty:
                etf = random.choice(candidates.to_dict('records'))
                if etf['ts_code'] not in [e['ts_code'] for e in selected]:
                    selected.append(etf)
                if len(selected) >= size:
                    break

        # 补充到目标数量
        while len(selected) < size:
            candidates = self.df[~self.df['ts_code'].isin([e['ts_code'] for e in selected])]
            if not candidates.empty:
                selected.append(random.choice(candidates.to_dict('records')))
            else:
                break

        return {'pool_id': pool_id, 'strategy': 'sector_balanced', 'etfs': selected[:size]}

    def _create_qdii_pool(self, pool_id: int, size: int) -> Dict:
        """QDII配置池：专注海外市场配置"""
        candidates = self.df[self.df['etf_type'] == 'QDII']
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'qdii', 'etfs': selected[:size]}

    def _create_star_pool(self, pool_id: int, size: int) -> Dict:
        """科创板池：科创板相关ETF"""
        keywords = ['科创', '科创板']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(keywords), na=False) |
            self.df['cname'].str.contains('|'.join(keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'star', 'etfs': selected[:size]}

    def _create_growth_enterprise_pool(self, pool_id: int, size: int) -> Dict:
        """创业板池：创业板相关ETF"""
        keywords = ['创业板', '创业']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(keywords), na=False) |
            self.df['cname'].str.contains('|'.join(keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'growth_enterprise', 'etfs': selected[:size]}

    def _create_thematic_rotation_pool(self, pool_id: int, size: int) -> Dict:
        """主题轮动池：各类主题投资ETF"""
        theme_keywords = ['军工', '传媒', '游戏', '教育', '体育', '旅游', '影视', '物流']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(theme_keywords), na=False) |
            self.df['cname'].str.contains('|'.join(theme_keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'thematic_rotation', 'etfs': selected[:size]}

    def _create_core_broad_pool(self, pool_id: int, size: int) -> Dict:
        """核心宽基池：沪深300、中证500等核心宽基指数"""
        keywords = ['沪深300', '中证500', '中证800', '上证50', '上证180']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(keywords), na=False) |
            self.df['cname'].str.contains('|'.join(keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'core_broad', 'etfs': selected[:size]}

    def _create_bond_mixed_pool(self, pool_id: int, size: int) -> Dict:
        """债券混合池：债券ETF与股票ETF混合"""
        bond_keywords = ['国债', '地方债', '信用债', '可转债']
        bond_candidates = self.df[
            self.df['extname'].str.contains('|'.join(bond_keywords), na=False) |
            self.df['cname'].str.contains('|'.join(bond_keywords), na=False)
        ]

        selected = []
        # 3个债券ETF
        if not bond_candidates.empty:
            selected.extend(random.sample(bond_candidates.to_dict('records'), min(3, len(bond_candidates))))

        # 7个股票ETF
        stock_candidates = self.df[~self.df['ts_code'].isin([e['ts_code'] for e in selected])]
        selected.extend(random.sample(stock_candidates.to_dict('records'), min(7, len(stock_candidates))))

        return {'pool_id': pool_id, 'strategy': 'bond_mixed', 'etfs': selected[:size]}

    def _create_commodity_pool(self, pool_id: int, size: int) -> Dict:
        """商品资源池：黄金、商品、资源类ETF"""
        keywords = ['黄金', '白银', '商品', '资源', '有色', '原油']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(keywords), na=False) |
            self.df['cname'].str.contains('|'.join(keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'commodity', 'etfs': selected[:size]}

    def _create_regional_pool(self, pool_id: int, size: int) -> Dict:
        """区域主题池：地域主题ETF"""
        keywords = ['京津冀', '长三角', '大湾区', '长江', '一带一路']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(keywords), na=False) |
            self.df['cname'].str.contains('|'.join(keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'regional', 'etfs': selected[:size]}

    def _create_esg_pool(self, pool_id: int, size: int) -> Dict:
        """ESG主题池：ESG、环保、社会责任主题"""
        keywords = ['ESG', '环保', '社会责任', '绿色', '低碳', '碳中和']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(keywords), na=False) |
            self.df['cname'].str.contains('|'.join(keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'esg', 'etfs': selected[:size]}

    def _create_ai_concept_pool(self, pool_id: int, size: int) -> Dict:
        """AI概念池：人工智能、大数据、云计算概念"""
        keywords = ['人工智能', 'AI', '大数据', '云计算', '数字经济', '智能']
        candidates = self.df[
            self.df['extname'].str.contains('|'.join(keywords), na=False) |
            self.df['cname'].str.contains('|'.join(keywords), na=False)
        ]
        selected = random.sample(candidates.to_dict('records'), min(size, len(candidates)))
        return {'pool_id': pool_id, 'strategy': 'ai_concept', 'etfs': selected[:size]}

    def _create_stable_allocation_pool(self, pool_id: int, size: int) -> Dict:
        """稳健配置池：各类资产稳健配置"""
        # 从各类别中选取最稳健的ETF
        stable_keywords = {
            '大盘宽基': ['沪深300', '中证500', '上证50'],
            '高股息': ['红利', '价值'],
            '债券': ['国债', '地方债'],
            '黄金': ['黄金'],
            '消费': ['消费', '食品']
        }

        selected = []
        for category, keywords in stable_keywords.items():
            candidates = self.df[
                self.df['extname'].str.contains('|'.join(keywords), na=False) |
                self.df['cname'].str.contains('|'.join(keywords), na=False)
            ]
            if not candidates.empty:
                etf = random.choice(candidates.to_dict('records'))
                if etf['ts_code'] not in [e['ts_code'] for e in selected]:
                    selected.append(etf)
                if len(selected) >= size:
                    break

        # 补充到目标数量
        while len(selected) < size:
            candidates = self.df[~self.df['ts_code'].isin([e['ts_code'] for e in selected])]
            if not candidates.empty:
                selected.append(random.choice(candidates.to_dict('records')))
            else:
                break

        return {'pool_id': pool_id, 'strategy': 'stable_allocation', 'etfs': selected[:size]}

    def save_pools_to_csv(self, pools: List[Dict], output_dir: str = "backtest/.etf_pools"):
        """将ETF池保存到CSV文件"""
        os.makedirs(output_dir, exist_ok=True)

        for pool in pools:
            filename = os.path.join(output_dir, f"pool_{pool['pool_id']:02d}_{pool['strategy']}.csv")

            csv_data = []
            for etf in pool['etfs']:
                csv_data.append({
                    'etf_code': etf['ts_code'],
                    'etf_name': etf['extname'],
                    'index_name': etf.get('index_name', ''),
                    'list_date': etf['list_date'],
                    'manager': etf['mgr_name'],
                    'exchange': etf['exchange'],
                    'type': etf['etf_type']
                })

            df_pool = pd.DataFrame(csv_data)
            df_pool.to_csv(filename, index=False, encoding='utf-8')
            print(f"💾 保存: {filename} ({len(csv_data)} 个ETF)")

    def generate_summary_report(self, pools: List[Dict], output_file: str = "etf_pools_summary.md"):
        """生成ETF池汇总报告"""
        content = f"""# ETF池生成汇总报告

**生成时间**: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}
**总池子数量**: {len(pools)}
**每个池子ETF数量**: 10个

## 📊 池子列表

| 池子ID | 池子名称 | 策略类型 |
|--------|----------|----------|
"""

        for pool in pools:
            content += f"| {pool['pool_id']:02d} | {pool['name']} | {pool['strategy']} |\n"

        content += f"""

## 🎯 策略分布

"""

        strategy_count = {}
        for pool in pools:
            strategy = pool['strategy']
            strategy_count[strategy] = strategy_count.get(strategy, 0) + 1

        for strategy, count in strategy_count.items():
            content += f"- **{strategy}**: {count} 个池子\n"

        content += """

## 📁 文件存储

所有ETF池配置文件已保存到 `backtest/.etf_pools/` 目录中，格式为：
- `pool_XX_strategy.csv`

每个CSV文件包含以下字段：
- `etf_code`: ETF代码
- `etf_name`: ETF名称
- `index_name`: 跟踪指数
- `list_date`: 上市日期
- `manager`: 基金管理人
- `exchange`: 交易所
- `type`: ETF类型

## 🔄 池子特色

这20个ETF池覆盖了不同的投资风格和策略：

**成长型池子**：
- 科技龙头池、小盘成长池、创业板池、科创板池

**价值型池子**：
- 价值红利池、稳健配置池

**主题型池子**：
- 新能源车池、医药生物池、AI概念池、主题轮动池

**区域/国际化池子**：
- 海外科技池、QDII配置池、区域主题池

**均衡配置池子**：
- 行业均衡池、核心宽基池、消费核心池、金融权重池

**特色配置池子**：
- 债券混合池、商品资源池、ESG主题池

---
*由ETF池生成器自动生成*
"""

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(content)

        print(f"📄 生成汇总报告: {output_file}")


def main():
    """主函数"""
    print("🚀 开始生成20组不同风格的ETF池...")

    # 设置随机种子以确保可重现性
    random.seed(42)
    np.random.seed(42)

    # 创建生成器
    generator = EtfPoolGenerator()

    # 生成20个ETF池
    pools = generator.create_etf_pools(num_pools=20, pool_size=10)

    # 保存到CSV文件
    generator.save_pools_to_csv(pools)

    # 生成汇总报告
    generator.generate_summary_report(pools)

    print(f"\n✅ 完成！已生成 {len(pools)} 个不同风格的ETF池")
    print("📁 文件保存在: backtest/.etf_pools/")
    print("📄 汇总报告: etf_pools_summary.md")
    print("\n💡 说明：不同池子可能包含相同的ETF，但每组都有独特的投资风格和侧重点")


if __name__ == "__main__":
    main()