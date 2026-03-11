"""
新闻分析模块
负责抓取全球新闻、分析情感、评估板块影响
"""

import time
import logging
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import requests
from bs4 import BeautifulSoup
from snownlp import SnowNLP
import jieba
from loguru import logger


class NewsAnalyzer:
    """新闻分析器"""
    
    def __init__(self, config: Dict):
        """
        初始化新闻分析器
        
        Args:
            config: 配置字典
        """
        self.config = config
        self.news_sources = config.get('strategy', {}).get('aggressive_strategy', {}).get('news_sources', [])
        self.keywords = config.get('strategy', {}).get('aggressive_strategy', {}).get('keywords', {})
        
        # 缓存
        self.news_cache = []
        self.sentiment_cache = {}
        
        logger.info("新闻分析器初始化完成")
    
    def fetch_news(self, source: str = "sina_finance", limit: int = 50) -> List[Dict]:
        """
        抓取新闻
        
        Args:
            source: 新闻源
            limit: 数量限制
            
        Returns:
            新闻列表
        """
        news_list = []
        
        try:
            if source == "sina_finance":
                news_list = self._fetch_sina_finance(limit)
            elif source == "eastmoney":
                news_list = self._fetch_eastmoney(limit)
            else:
                logger.warning(f"不支持的新闻源: {source}")
                
        except Exception as e:
            logger.error(f"抓取新闻失败: {source}, 错误: {e}")
        
        return news_list
    
    def _fetch_sina_finance(self, limit: int = 50) -> List[Dict]:
        """抓取新浪财经新闻"""
        try:
            url = "https://finance.sina.com.cn/7x24/"
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            response = requests.get(url, headers=headers, timeout=10)
            response.encoding = 'utf-8'
            
            # 简单解析（实际需要更复杂的解析逻辑）
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 这里应该解析具体的新闻列表
            # 暂时返回模拟数据
            news_list = []
            
            logger.info(f"从新浪财经抓取了 {len(news_list)} 条新闻")
            return news_list[:limit]
            
        except Exception as e:
            logger.error(f"抓取新浪财经失败: {e}")
            return []
    
    def _fetch_eastmoney(self, limit: int = 50) -> List[Dict]:
        """抓取东方财富新闻"""
        # 实现类似
        return []
    
    def analyze_sentiment(self, text: str) -> Dict:
        """
        分析文本情感
        
        Args:
            text: 待分析文本
            
        Returns:
            情感分析结果
        """
        try:
            s = SnowNLP(text)
            sentiment_score = s.sentiments
            
            # 分词
            words = list(jieba.cut(text))
            
            # 匹配关键词
            matched_keywords = []
            for keyword_info in self.keywords.get('positive', []):
                if keyword_info['keyword'] in text:
                    matched_keywords.append({
                        'keyword': keyword_info['keyword'],
                        'type': 'positive',
                        'weight': keyword_info['weight']
                    })
            
            for keyword_info in self.keywords.get('negative', []):
                if keyword_info['keyword'] in text:
                    matched_keywords.append({
                        'keyword': keyword_info['keyword'],
                        'type': 'negative',
                        'weight': keyword_info['weight']
                    })
            
            # 计算加权情感分数
            keyword_score = sum([kw['weight'] for kw in matched_keywords])
            final_score = (sentiment_score + keyword_score) / 2
            
            result = {
                'text': text,
                'sentiment_score': sentiment_score,  # 0-1, 越接近1越积极
                'keyword_score': keyword_score,
                'final_score': final_score,
                'matched_keywords': matched_keywords,
                'sentiment': 'positive' if final_score > 0.5 else 'negative'
            }
            
            return result
            
        except Exception as e:
            logger.error(f"情感分析失败: {e}")
            return {
                'text': text,
                'sentiment_score': 0.5,
                'keyword_score': 0,
                'final_score': 0.5,
                'matched_keywords': [],
                'sentiment': 'neutral'
            }
    
    def analyze_sector_impact(self, news: Dict) -> Dict:
        """
        分析新闻对板块的影响
        
        Args:
            news: 新闻字典
            
        Returns:
            板块影响分析
        """
        # 简化实现，实际需要更复杂的逻辑
        text = news.get('title', '') + news.get('content', '')
        sentiment = self.analyze_sentiment(text)
        
        # 识别相关板块（基于关键词）
        sector_keywords = {
            '新能源': ['新能源', '锂电池', '光伏', '风电', '充电桩'],
            '半导体': ['芯片', '半导体', '集成电路', '光刻机'],
            '医药': ['医药', '疫苗', '创新药', '生物科技'],
            '白酒': ['白酒', '茅台', '五粮液', '酒'],
            '银行': ['银行', '金融', '贷款', '利率']
        }
        
        affected_sectors = []
        for sector, keywords in sector_keywords.items():
            if any(kw in text for kw in keywords):
                affected_sectors.append({
                    'sector': sector,
                    'impact': sentiment['sentiment'],
                    'score': sentiment['final_score']
                })
        
        return {
            'news_id': news.get('id'),
            'affected_sectors': affected_sectors,
            'sentiment': sentiment
        }
    
    def get_hot_sectors(self, top_n: int = 5) -> List[Dict]:
        """
        获取热门板块
        
        Args:
            top_n: 返回前N个热门板块
            
        Returns:
            热门板块列表
        """
        # 抓取最新新闻
        all_news = []
        for source in self.news_sources:
            news = self.fetch_news(source, limit=20)
            all_news.extend(news)
        
        # 分析每条新闻对板块的影响
        sector_scores = {}
        for news in all_news:
            impact = self.analyze_sector_impact(news)
            for sector_info in impact.get('affected_sectors', []):
                sector = sector_info['sector']
                if sector not in sector_scores:
                    sector_scores[sector] = {
                        'sector': sector,
                        'positive_count': 0,
                        'negative_count': 0,
                        'total_score': 0
                    }
                
                if sector_info['impact'] == 'positive':
                    sector_scores[sector]['positive_count'] += 1
                else:
                    sector_scores[sector]['negative_count'] += 1
                
                sector_scores[sector]['total_score'] += sector_info['score']
        
        # 计算热度
        hot_sectors = []
        for sector, data in sector_scores.items():
            heat_score = (data['positive_count'] * 1.5 - data['negative_count'] * 0.5 + 
                         data['total_score'] / max(len(all_news), 1))
            hot_sectors.append({
                'sector': sector,
                'heat_score': heat_score,
                'positive_news': data['positive_count'],
                'negative_news': data['negative_count']
            })
        
        # 排序并返回前N个
        hot_sectors.sort(key=lambda x: x['heat_score'], reverse=True)
        
        logger.info(f"热门板块: {[s['sector'] for s in hot_sectors[:top_n]]}")
        
        return hot_sectors[:top_n]
    
    def should_buy_based_on_news(self, stock_code: str, stock_name: str) -> Dict:
        """
        基于新闻判断是否应该买入
        
        Args:
            stock_code: 股票代码
            stock_name: 股票名称
            
        Returns:
            买入建议
        """
        # 抓取相关新闻
        all_news = []
        for source in self.news_sources:
            news = self.fetch_news(source, limit=30)
            all_news.extend(news)
        
        # 筛选相关新闻
        related_news = []
        for news in all_news:
            text = news.get('title', '') + news.get('content', '')
            if stock_name in text or stock_code in text:
                related_news.append(news)
        
        if not related_news:
            return {
                'should_buy': False,
                'reason': '未找到相关新闻',
                'confidence': 0
            }
        
        # 分析情感
        positive_count = 0
        negative_count = 0
        
        for news in related_news:
            sentiment = self.analyze_sentiment(news.get('title', '') + news.get('content', ''))
            if sentiment['sentiment'] == 'positive':
                positive_count += 1
            else:
                negative_count += 1
        
        # 计算买入信号
        total = positive_count + negative_count
        positive_ratio = positive_count / total if total > 0 else 0
        
        should_buy = positive_ratio > 0.6  # 60%以上利好才买入
        confidence = positive_ratio
        
        return {
            'should_buy': should_buy,
            'positive_news': positive_count,
            'negative_news': negative_count,
            'confidence': confidence,
            'reason': f"利好新闻{positive_count}条, 利空新闻{negative_count}条"
        }


if __name__ == "__main__":
    # 测试代码
    config = {
        'strategy': {
            'aggressive_strategy': {
                'news_sources': ['sina_finance'],
                'keywords': {
                    'positive': [
                        {'keyword': '重大利好', 'weight': 1.0},
                        {'keyword': '政策支持', 'weight': 0.8}
                    ],
                    'negative': [
                        {'keyword': '重大利空', 'weight': -1.0},
                        {'keyword': '监管处罚', 'weight': -0.9}
                    ]
                }
            }
        }
    }
    
    analyzer = NewsAnalyzer(config)
    
    # 测试情感分析
    print("测试情感分析:")
    text = "某某公司发布重大利好消息，业绩大增50%"
    result = analyzer.analyze_sentiment(text)
    print(result)
